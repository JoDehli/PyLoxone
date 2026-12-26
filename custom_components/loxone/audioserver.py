"""The connection to a Loxone Audioserver (opt-in: option ``audioserver``).

The structure file 17.3 lists the Audioserver in ``mediaServer`` (type 2,
``localIP`` / ``host``) and each AudioZoneV2 in ``details.server`` with its
``details.playerid``. The Miniserver API has no command for what a zone
plays; the Audioserver tells it on its own websocket. That API is not
published by Loxone: what is used here comes from the community
documentation (https://github.com/mr-manuel/Loxone_api_documentation) and
PyLoxone issues #523 and #525, measured on Audioserver 17.2:

- ``ws://{host}:{port}/`` (``mediaServer.host``, 7091) with the subprotocol ``remotecontrol``; the first
  frame is the greeting ``LWSS V ... | Session-Token: {token}``;
- a paired Audioserver answers every command with "command not allowed when
  paired" until ``secure/authenticate/{user}/{rsa}/{aes}``: ``rsa`` is
  ``{key hex}:{iv hex}:{session token}`` RSA (PKCS#1 v1.5) encrypted with the
  key of ``audio/cfg/getkey``, ``aes`` the Miniserver token (the JWT of this
  integration's connection) AES-256-CBC encrypted with that key and iv, both
  base64;
- replies are ``{"{name}_result": ..., "command": "..."}``; pushed are
  ``audio_event`` (a zone's state: title, artist, coverurl, time, ...),
  ``audio_queue_event`` and ``roomfavchanged_event``.

The connection is plain ws (the Audioserver has no TLS port), so it is off
by default. The token only travels encrypted, but with a key the
Audioserver itself hands out: someone who can intercept the local network
could pose as the Audioserver.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from base64 import b64decode, b64encode
from collections.abc import Callable
from typing import Any
from urllib.parse import quote, urlsplit

import aiohttp
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Random import get_random_bytes
from Crypto.Util import Padding

_LOGGER = logging.getLogger(__name__)

AUDIOSERVER_PORT = 7091
SUBPROTOCOL = "remotecontrol"
REQUEST_TIMEOUT = 10.0
BACKOFF_MIN = 1.0
BACKOFF_MAX = 60.0
NOT_ALLOWED = "command not allowed"

# audiotype of an audio_event (community documentation).
AUDIO_TYPES = {0: "File", 1: "Radio", 2: "Playlist", 3: "Line-in", 4: "AirPlay", 5: "Spotify",
               6: "Bluetooth", 7: "SoundSuit"}

# What a listener is told: the zone's state, its favourites or its queue
# changed, or the connection came up or went down.
STATE, FAVORITES, QUEUE, CONNECTION = "state", "favorites", "queue", "connection"


class AudioServerError(Exception):
    """The Audioserver refused a command, or did not answer."""


def audioserver_hosts(structure: dict | None) -> dict[str, str]:
    """``{mediaServer uuid: "host:port"}`` of the Audioservers (type 2) of the structure file.

    ``host`` is "IP and port used for communicating with the server"
    (Miniservers send ``192.168.1.20:7091``, or a host name with the port);
    ``localIP`` (17.3: the resolved address, not always sent) wins for the
    address. Without a port 7091 is used. Type 2 also covers the Miniserver
    Compact and Loxone's wireless speakers (``subType``, ``deviceType``),
    which serve the same API.
    """
    hosts = {}
    servers = (structure or {}).get("mediaServer") or {}
    for uuid, server in servers.items() if isinstance(servers, dict) else ():
        if not isinstance(server, dict) or str(server.get("type")) != "2":
            continue
        given = server.get("host") if isinstance(server.get("host"), str) else ""
        local = server.get("localIP") if isinstance(server.get("localIP"), str) else ""
        try:
            parsed = urlsplit(f"//{given.strip()}") if given.strip() else None
            port = (parsed.port if parsed else None) or AUDIOSERVER_PORT
        except ValueError:
            parsed, port = None, AUDIOSERVER_PORT
        host = urlsplit(f"//{local.strip()}").hostname if local.strip() else (parsed.hostname if parsed else None)
        if host:
            hosts[uuid] = f"{f'[{host}]' if ':' in host else host}:{port}"
    return hosts


def zone_player(control: dict) -> tuple[str | None, int | None]:
    """``(details.server, details.playerid)`` of an AudioZoneV2."""
    details = control.get("details") or {}
    player = details.get("playerid")
    if isinstance(player, bool):
        player = None
    try:
        player = int(player) if player is not None else None
    except (TypeError, ValueError):
        player = None
    server = details.get("server")
    return (server if isinstance(server, str) and server else None), player


def session_token(greeting: str) -> str | None:
    """The ``Session-Token`` of the greeting frame."""
    for part in str(greeting).split("|"):
        name, _, value = part.partition(":")
        if name.strip().lower() == "session-token" and value.strip():
            return value.strip()
    return None


def public_key(result: Any) -> RSA.RsaKey:
    """The RSA key of ``getkey_result``: a hex modulus ``pubkey`` with ``exp``, or a PEM ``pubkey``."""
    item = result[0] if isinstance(result, list) and result else result
    if not isinstance(item, dict) or not item.get("pubkey"):
        raise AudioServerError(f"No public key in {result!r}")
    pubkey = str(item["pubkey"]).strip()
    if pubkey.startswith("-----BEGIN"):
        # The PEM may arrive on one line: decode its body (DER) instead.
        body = re.sub(r"-----(BEGIN|END)[A-Z ]*-----", "", pubkey)
        return RSA.import_key(b64decode("".join(body.split())))
    exponent = item.get("exp", 65537)
    if isinstance(exponent, str):
        exponent = int(exponent, 16) if exponent.lower().startswith("0x") else int(exponent)
    return RSA.construct((int(pubkey, 16), int(exponent)))


def authenticate_command(username: str, token: str, session: str, key: RSA.RsaKey,
                         random_bytes: Callable[[int], bytes] = get_random_bytes) -> str:
    """``secure/authenticate/{user}/{rsa}/{aes}`` for ``token`` (see the module docstring)."""
    aes_key, iv = random_bytes(32), random_bytes(16)
    secret = f"{aes_key.hex()}:{iv.hex()}:{session}".encode()
    rsa_part = b64encode(PKCS1_v1_5.new(key).encrypt(secret)).decode()
    aes_part = b64encode(AES.new(aes_key, AES.MODE_CBC, iv).encrypt(Padding.pad(token.encode(), 16))).decode()
    return "secure/authenticate/" + "/".join(quote(part, safe="") for part in (username, rsa_part, aes_part))


def result_of(message: dict, command: str, exact: bool = True) -> tuple[bool, Any]:
    """``(True, payload)`` when ``message`` answers ``command``.

    ``exact``: its ``command`` is ``command``; else its ``{name}_result`` is a
    part of ``command`` (``getkey_result`` answers ``audio/cfg/getkey``).
    """
    names = set(command.split("/"))
    for key, value in message.items():
        if not key.endswith("_result"):
            continue
        if message.get("command") == command if exact else key[:-7] in names:
            return True, value
    return False, None


def cover_url(host: str, url: Any) -> str | None:
    """An absolute cover url (a relative one is on the Audioserver, ``host`` is "host:port")."""
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    if "://" in url:
        return url
    return f"http://{host}/{url.lstrip('/')}"


def favorites(result: Any) -> list[dict]:
    """``getroomfavs_result`` -> ``[{"slot": n, "name": ..., "cover": ...}]``.

    ``slot`` is the favourite's number, the one ``playZoneFav/{id}`` takes.
    """
    return _items(result, "slot")


def queue_items(result: Any) -> list[dict]:
    """``getqueue_result`` -> ``[{"id": unique_id, "name": ..., "artist": ..., "cover": ...}]``."""
    return _items(result, "unique_id")


def _items(result: Any, id_key: str) -> list[dict]:
    block = result[0] if isinstance(result, list) and result and isinstance(result[0], dict) else result
    raw = block.get("items") if isinstance(block, dict) else result
    items = []
    for index, item in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(item, dict):
            continue
        ident = item.get(id_key)
        if ident is None and id_key == "slot":
            ident = index + 1
        name = item.get("name") or item.get("title") or item.get("station")
        if ident is None or not name:
            continue
        items.append({"id": ident, "name": str(name), "artist": item.get("artist") or None,
                      "cover": item.get("coverurl") or None})
    return items


def loudness(result: Any) -> bool | None:
    """The loudness of ``loudness_result`` (a flag, or an object holding one)."""
    if isinstance(result, list) and result:
        result = result[0]
    if isinstance(result, dict):
        for key in ("loudness", "value", "active", "enabled", "state"):
            if key in result:
                return loudness(result[key])
        return None
    if isinstance(result, bool):
        return result
    if isinstance(result, (int, float)):
        return bool(result)
    if isinstance(result, str) and result.strip().lower() in ("1", "true", "on"):
        return True
    if isinstance(result, str) and result.strip().lower() in ("0", "false", "off"):
        return False
    return None


class AudioServer:
    """One Audioserver: a lasting websocket, its zones' state, and commands."""

    def __init__(self, hass, host: str, credentials: Callable[[], tuple[str | None, str | None]],
                 session: aiohttp.ClientSession) -> None:
        self.hass = hass
        self.host = host
        self._credentials = credentials
        self._session = session
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._task: asyncio.Task | None = None
        self._pending: list[tuple[str, asyncio.Future]] = []
        self._listeners: dict[int | None, list[Callable[[str], None]]] = {}
        self.zones: dict[int, dict] = {}
        self.updated: dict[int, float] = {}
        self.connected = False
        self._refused_logged = False

    @property
    def url(self) -> str:
        return f"ws://{self.host}/"

    # listeners
    def add_listener(self, player: int | None, callback: Callable[[str], None]) -> Callable[[], None]:
        """Call ``callback(kind)`` on changes of ``player`` (``None``: connection only)."""
        self._listeners.setdefault(player, []).append(callback)

        def remove() -> None:
            callbacks = self._listeners.get(player) or []
            if callback in callbacks:
                callbacks.remove(callback)

        return remove

    def _notify(self, player: int | None, kind: str) -> None:
        targets = [player] if player is not None else list(self._listeners)
        for target in targets:
            for callback in list(self._listeners.get(target) or []):
                try:
                    callback(kind)
                except Exception:  # noqa: BLE001 - one listener must not stop the others
                    _LOGGER.exception("Audioserver listener failed")

    # lifecycle
    def start(self, create_task: Callable[..., asyncio.Task]) -> None:
        if self._task is None:
            self._task = create_task(self._run(), name=f"loxone audioserver {self.host}")

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        await self._close()

    async def _close(self) -> None:
        ws, self._ws = self._ws, None
        if ws is not None and not ws.closed:
            await ws.close()
        self._fail_pending()
        if self.connected:
            self.connected = False
            self._notify(None, CONNECTION)

    def _fail_pending(self) -> None:
        for _, future in self._pending:
            if not future.done():
                future.set_exception(AudioServerError("The Audioserver connection closed"))
        self._pending.clear()

    async def _run(self) -> None:
        delay = BACKOFF_MIN
        while True:
            try:
                await self._connect_and_read()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - reconnect on any failure
                _LOGGER.debug("Audioserver %s: %s", self.host, err)
            if self.connected:
                delay = BACKOFF_MIN
            await self._close()
            await asyncio.sleep(delay)
            delay = min(delay * 2, BACKOFF_MAX)

    async def _connect_and_read(self) -> None:
        username, token = self._credentials()
        if not username or not token:
            raise AudioServerError("No Miniserver token yet")
        self._ws = await self._session.ws_connect(self.url, protocols=(SUBPROTOCOL,), heartbeat=30)
        greeting = await self._ws.receive(timeout=REQUEST_TIMEOUT)
        if greeting.type != aiohttp.WSMsgType.TEXT:
            raise AudioServerError("No greeting")
        reader = asyncio.ensure_future(self._read())
        reader.add_done_callback(lambda _: self._fail_pending())
        try:
            session = session_token(greeting.data)
            if session:
                key = public_key(await self._request("audio/cfg/getkey"))
                reply = await self._request(authenticate_command(username, token, session, key))
                if "successful" not in str(reply).lower():
                    raise AudioServerError(f"Authentication refused: {reply!r}")
            self.connected = True
            self._refused_logged = False
            _LOGGER.info("Connected to the Audioserver %s", self.host)
            self._notify(None, CONNECTION)
            await reader
        finally:
            reader.cancel()

    async def _read(self) -> None:
        ws = self._ws
        while ws is not None and not ws.closed:
            message = await ws.receive()
            if message.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                raise AudioServerError("The Audioserver closed the connection")
            if message.type != aiohttp.WSMsgType.TEXT:
                continue
            try:
                payload = json.loads(message.data)
            except ValueError:
                self._refused(message.data)
                continue
            if isinstance(payload, dict):
                self._handle(payload)

    def _refused(self, text: str) -> None:
        """A plain-text answer: the Audioserver refusing an unauthenticated command."""
        if NOT_ALLOWED in str(text).lower():
            for _, future in self._pending[:1]:
                if not future.done():
                    future.set_exception(AudioServerError(str(text)))
            self._pending[:1] = []
            if not self._refused_logged:
                self._refused_logged = True
                _LOGGER.warning("The Audioserver %s refused a command: %s", self.host, text)

    def _handle(self, payload: dict) -> None:
        for exact in (True, False):
            for index, (command, future) in enumerate(self._pending):
                answered, result = result_of(payload, command, exact)
                if answered:
                    del self._pending[index]
                    if not future.done():
                        future.set_result(result)
                    return
        for item in payload.get("audio_event") or []:
            player = _player(item)
            if player is not None:
                self.zones[player] = {**self.zones.get(player, {}), **item}
                self.updated[player] = time.time()
                self._notify(player, STATE)
        for name, kind in (("roomfavchanged_event", FAVORITES), ("audio_queue_event", QUEUE)):
            for item in payload.get(name) or []:
                player = _player(item)
                if player is not None:
                    self._notify(player, kind)

    # commands
    async def request(self, command: str, timeout: float = REQUEST_TIMEOUT) -> Any:
        """Send ``command`` and return its ``*_result``."""
        if not self.connected:
            raise AudioServerError("Not connected to the Audioserver")
        return await self._request(command, timeout)

    async def _request(self, command: str, timeout: float = REQUEST_TIMEOUT) -> Any:
        if self._ws is None or self._ws.closed:
            raise AudioServerError("Not connected to the Audioserver")
        future = asyncio.get_running_loop().create_future()
        self._pending.append((command, future))
        try:
            await self._ws.send_str(command)
            return await asyncio.wait_for(future, timeout)
        except TimeoutError as err:
            raise AudioServerError(f"No answer to {command.split('/', 3)[:3]}") from err
        finally:
            self._pending = [(c, f) for c, f in self._pending if f is not future]

    async def send(self, command: str) -> None:
        """Send ``command`` (the answer is not awaited: many commands only change the state)."""
        if not self.connected or self._ws is None or self._ws.closed:
            raise AudioServerError("Not connected to the Audioserver")
        await self._ws.send_str(command)


def _player(item: Any) -> int | None:
    if not isinstance(item, dict):
        return None
    player = item.get("playerid")
    if isinstance(player, bool):
        return None
    try:
        return int(player)
    except (TypeError, ValueError):
        return None


def audioserver_for(ctx, control: dict) -> tuple[AudioServer | None, int | None]:
    """The (started) Audioserver of an AudioZoneV2 and its player id, if the option is on."""
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    from .const import CONF_AUDIOSERVER, DOMAIN

    entry = ctx.config_entry
    if not isinstance(entry, ConfigEntry) or not entry.options.get(CONF_AUDIOSERVER):
        return None, None
    server_uuid, player = zone_player(control)
    if player is None:
        return None, None
    hosts = audioserver_hosts(ctx.loxconfig)
    if server_uuid not in hosts:
        if len(hosts) != 1:
            return None, None
        server_uuid = next(iter(hosts))
    servers = ctx.hass.data.setdefault(f"{DOMAIN}_audioservers", {}).setdefault(entry.entry_id, {})
    if server_uuid not in servers:
        def credentials() -> tuple[str | None, str | None]:
            coordinator = ctx.hass.data.get(DOMAIN, {}).get(entry.entry_id)
            api = getattr(coordinator, "api", None)
            if api is None:
                return None, None
            try:
                token = (api.get_token_dict() or {}).get("token")
            except Exception:  # noqa: BLE001
                token = None
            return getattr(api, "username", None), token

        server = AudioServer(ctx.hass, hosts[server_uuid], credentials, async_get_clientsession(ctx.hass))
        servers[server_uuid] = server
        server.start(lambda coro, name: entry.async_create_background_task(ctx.hass, coro, name))

        async def _stop() -> None:
            await server.stop()
            ctx.hass.data.get(f"{DOMAIN}_audioservers", {}).get(entry.entry_id, {}).pop(server_uuid, None)

        entry.async_on_unload(_stop)
    return servers[server_uuid], player
