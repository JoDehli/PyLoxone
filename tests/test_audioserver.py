"""The Audioserver connection (audioserver.py), the AudioZoneV2 media player with it, and Loudness."""

from __future__ import annotations

import asyncio
import json
from base64 import b64decode
from types import SimpleNamespace
from urllib.parse import unquote

import aiohttp
import pytest
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util import Padding
from homeassistant.components.media_player import MediaPlayerEntityFeature, RepeatMode
from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone import audioserver as audio
from custom_components.loxone.audioserver import (AudioServer, audioserver_hosts, authenticate_command, cover_url,
                                                  favorites, loudness, public_key, queue_items, result_of,
                                                  session_token, zone_player)
from custom_components.loxone.controls.audio_loudness import LoudnessSwitch
from custom_components.loxone.media_player import LoxoneAudioZoneV2

KEY = RSA.generate(1024)


def test_hosts_and_zone():
    # As a Miniserver sends them: an Audioserver by host name and a wireless
    # speaker by address, both with the port, no localIP.
    structure = {"mediaServer": {
        "as": {"type": 2, "subType": 1, "deviceType": "Audioserver", "host": "audioserver.local:7091"},
        "sp": {"type": 2, "subType": 40, "deviceType": "Wireless Speaker", "host": "10.0.0.10:7091"},
        "ip": {"type": 2, "host": "192.168.1.20:7091", "localIP": "192.168.1.21"},
        "np": {"type": 2, "host": "audio.local"},
        "m": {"type": 1, "host": "10.0.0.1"},
        "v6": {"type": "2", "host": "[fe80::1]:7091"},
        "bad": {"type": 2, "host": "x:port"},
    }}
    assert audioserver_hosts(structure) == {"as": "audioserver.local:7091", "sp": "10.0.0.10:7091",
                                            "ip": "192.168.1.21:7091", "np": "audio.local:7091",
                                            "v6": "[fe80::1]:7091"}  # an unreadable port is skipped
    assert audioserver_hosts({}) == {}
    assert zone_player({"details": {"server": "s1", "playerid": "3"}}) == ("s1", 3)
    assert zone_player({"details": {"playerid": True}}) == (None, None)


def test_greeting_and_results():
    assert session_token("LWSS V 17.2.08.28 | ~API:1.6~ | Session-Token: abc123") == "abc123"
    assert session_token("LWSS V 17.2") is None
    assert result_of({"getkey_result": [1], "command": "audio/cfg/getkey"}, "audio/cfg/getkey") == (True, [1])
    assert result_of({"getkey_result": [1]}, "audio/cfg/getkey", exact=False) == (True, [1])
    assert result_of({"getkey_result": [1]}, "audio/cfg/getkey") == (False, None)
    assert result_of({"audio_event": []}, "audio/cfg/getkey", exact=False) == (False, None)


def test_public_key_hex_and_pem():
    hex_key = public_key([{"pubkey": format(KEY.n, "x"), "exp": KEY.e}])
    assert (hex_key.n, hex_key.e) == (KEY.n, KEY.e)
    pem = KEY.publickey().export_key().decode().replace("\n", "")
    assert public_key({"pubkey": pem}).n == KEY.n
    assert public_key([{"pubkey": format(KEY.n, "x"), "exp": "65537"}]).e == 65537
    with pytest.raises(audio.AudioServerError):
        public_key([{}])


def test_authenticate_command_round_trip():
    random = iter([bytes(range(32)), bytes(range(16))])
    command = authenticate_command("ha user", "the-jwt", "session1", KEY.publickey(), lambda n: next(random))
    prefix, user, rsa_part, aes_part = command.rsplit("/", 3)
    assert prefix == "secure/authenticate" and unquote(user) == "ha user"
    secret = PKCS1_v1_5.new(KEY).decrypt(b64decode(unquote(rsa_part)), None).decode()
    key_hex, iv_hex, session = secret.split(":")
    assert (key_hex, iv_hex, session) == (bytes(range(32)).hex(), bytes(range(16)).hex(), "session1")
    plain = AES.new(bytes.fromhex(key_hex), AES.MODE_CBC, bytes.fromhex(iv_hex)).decrypt(b64decode(unquote(aes_part)))
    assert Padding.unpad(plain, 16) == b"the-jwt"


def test_item_lists_and_loudness():
    favs = [{"id": 3, "type": "roomfavorites", "items": [
        {"slot": 1, "name": "Radio Bob", "coverurl": "/imgcache/1.jpg"}, {"slot": 2, "name": ""}, {"name": "Jazz"}]}]
    assert favorites(favs) == [{"id": 1, "name": "Radio Bob", "artist": None, "cover": "/imgcache/1.jpg"},
                               {"id": 3, "name": "Jazz", "artist": None, "cover": None}]
    queue = [{"items": [{"unique_id": "q1", "title": "Song", "artist": "Band"}, {"title": "no id"}]}]
    assert queue_items(queue) == [{"id": "q1", "name": "Song", "artist": "Band", "cover": None}]
    assert [loudness(v) for v in (True, 0, "on", [{"loudness": 1}], {"x": 1}, "?")] == [True, False, True, True,
                                                                                         None, None]
    assert cover_url("10.0.0.2:7091", "/imgcache/1.jpg") == "http://10.0.0.2:7091/imgcache/1.jpg"
    assert cover_url("10.0.0.2:7091", "https://i.scdn.co/x") == "https://i.scdn.co/x"
    assert cover_url("10.0.0.2:7091", "") is None


class FakeWebSocket:
    """Replies like a paired Audioserver; ``pushed`` frames come after the login."""

    def __init__(self, greeting: str = "LWSS V 17.2.08.28 | ~API:1.6~ | Session-Token: s1",
                 auth_reply: str = "authentication successful") -> None:
        self.queue: asyncio.Queue = asyncio.Queue()
        self.sent: list[str] = []
        self.closed = False
        self.auth_reply = auth_reply
        self.queue.put_nowait(_text(greeting))

    async def receive(self, timeout=None):
        return await self.queue.get()

    def push(self, payload) -> None:
        self.queue.put_nowait(_text(json.dumps(payload) if not isinstance(payload, str) else payload))

    async def send_str(self, command: str) -> None:
        self.sent.append(command)
        if command == "audio/cfg/getkey":
            self.push({"getkey_result": [{"pubkey": format(KEY.n, "x"), "exp": KEY.e}], "command": command})
        elif command.startswith("secure/authenticate/"):
            self.push({"authenticate_result": self.auth_reply, "command": command})
        elif command.endswith("/loudness"):
            self.push({"loudness_result": [{"loudness": True}], "command": command})

    async def close(self) -> None:
        self.closed = True
        self.queue.put_nowait(SimpleNamespace(type=aiohttp.WSMsgType.CLOSED, data=None))


def _text(data: str):
    return SimpleNamespace(type=aiohttp.WSMsgType.TEXT, data=data)


class FakeSession:
    def __init__(self, ws: FakeWebSocket) -> None:
        self.ws = ws
        self.calls: list = []

    async def ws_connect(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.ws


async def _connected(ws: FakeWebSocket, credentials=("ha", "jwt")) -> tuple[AudioServer, FakeSession]:
    session = FakeSession(ws)
    server = AudioServer(None, "10.0.0.2:7091", lambda: credentials, session)
    server.start(lambda coro, name: asyncio.ensure_future(coro))
    for _ in range(100):
        if server.connected or len(ws.sent) >= 2:
            break
        await asyncio.sleep(0.01)
    await asyncio.sleep(0.01)
    return server, session


async def test_client_logs_in_and_follows_the_zones():
    ws = FakeWebSocket()
    server, session = await _connected(ws)
    try:
        assert server.connected
        assert session.calls == [("ws://10.0.0.2:7091/", {"protocols": ("remotecontrol",), "heartbeat": 30})]
        assert ws.sent[0] == "audio/cfg/getkey" and ws.sent[1].startswith("secure/authenticate/ha/")
        seen = []
        server.add_listener(3, seen.append)
        ws.push({"audio_event": [{"playerid": 3, "title": "Song", "time": 12}, {"playerid": 4, "title": "x"}]})
        ws.push({"roomfavchanged_event": [{"playerid": 3, "count": 2}]})
        await asyncio.sleep(0.02)
        assert server.zones[3]["title"] == "Song" and seen == ["state", "favorites"]
        assert await server.request("audio/3/loudness") == [{"loudness": True}]
        await server.send("audio/3/position/63")
        assert ws.sent[-1] == "audio/3/position/63"
    finally:
        await server.stop()
    assert not server.connected and ws.closed


async def test_client_refused_login_stays_disconnected():
    ws = FakeWebSocket(auth_reply="command not allowed when paired")
    server, _ = await _connected(ws)
    try:
        assert not server.connected
        with pytest.raises(audio.AudioServerError):
            await server.send("audio/3/play")
    finally:
        await server.stop()


async def test_client_waits_for_a_token():
    ws = FakeWebSocket()
    session = FakeSession(ws)
    server = AudioServer(None, "10.0.0.2:7091", lambda: ("ha", None), session)
    server.start(lambda coro, name: asyncio.ensure_future(coro))
    await asyncio.sleep(0.05)
    assert session.calls == [] and not server.connected
    await server.stop()


class FakeServer:
    host = "10.0.0.2:7091"

    def __init__(self, zone: dict | None = None) -> None:
        self.connected = True
        self.zones = {3: zone or {}}
        self.updated = {3: 1_700_000_000.0}
        self.sent: list[str] = []
        self.replies: dict[str, object] = {}

    def add_listener(self, player, callback):
        return lambda: None

    async def request(self, command):
        if command not in self.replies:
            raise audio.AudioServerError("no")
        return self.replies[command]

    async def send(self, command):
        self.sent.append(command)


def _zone(server) -> LoxoneAudioZoneV2:
    sent = []
    hass = SimpleNamespace(bus=SimpleNamespace(async_fire=lambda domain, data: sent.append(data["value"])))
    zone = LoxoneAudioZoneV2(name="Kitchen", uuidAction="z1", room="", cat="", states={}, details={"playerid": 3}, hass=hass,
                             audioserver=server, playerid=3)
    zone.async_schedule_update_ha_state = lambda *a: None
    zone.async_write_ha_state = lambda: None
    zone.entity_id = "media_player.kitchen"
    zone.miniserver_sent = sent
    return zone


async def test_media_player_now_playing_and_commands():
    server = FakeServer({"playerid": 3, "title": "Song", "artist": "Band", "album": "LP", "time": 30,
                         "duration": 200, "coverurl": "/imgcache/c.jpg", "audiopath": "spotify:track:1",
                         "audiotype": 5, "plshuffle": 1, "plrepeat": 3})
    server.replies["audio/cfg/getroomfavs/3/0/50"] = [{"items": [{"slot": 2, "name": "Jazz"}]}]
    zone = _zone(server)
    await zone._load_favorites()
    assert (zone.media_title, zone.media_artist, zone.media_album_name) == ("Song", "Band", "LP")
    assert zone.media_image_url == "http://10.0.0.2:7091/imgcache/c.jpg"
    assert (zone.media_position, zone.media_duration) == (30.0, 200.0)
    assert zone.media_position_updated_at.timestamp() == 1_700_000_000.0
    assert zone.media_content_id == "spotify:track:1"
    assert zone.shuffle is True and zone.repeat == RepeatMode.ONE
    assert zone.source == "Spotify" and zone.source_list == ["Jazz"]
    features = zone.supported_features
    for feature in ("SEEK", "SHUFFLE_SET", "REPEAT_SET", "BROWSE_MEDIA", "SELECT_SOURCE"):
        assert features & getattr(MediaPlayerEntityFeature, feature)
    await zone.async_media_seek(63.7)
    await zone.async_set_shuffle(False)
    await zone.async_set_repeat(RepeatMode.ALL)
    await zone.async_play_media("queue", "q 1")
    assert server.sent == ["audio/3/position/63", "audio/3/shuffle/0", "audio/3/repeat/1", "audio/3/queue/play/q%201"]
    await zone.async_select_source("Jazz")
    assert zone.miniserver_sent == ["playZoneFav/2"]
    with pytest.raises(ServiceValidationError):
        await zone.async_select_source("Pop")


async def test_media_player_radio_and_without_the_audioserver():
    zone = _zone(FakeServer({"playerid": 3, "title": "Song", "station": "Radio Bob", "audiotype": 1}))
    assert (zone.media_title, zone.media_artist, zone.source) == ("Song", "Radio Bob", "Radio")
    assert zone.media_position is None
    server = FakeServer({"title": "x"})
    server.connected = False
    zone = _zone(server)
    assert zone.media_title is None and zone.source_list is None
    assert not zone.supported_features & MediaPlayerEntityFeature.SEEK
    plain = _zone(None)
    assert plain.media_title is None and not plain.supported_features & MediaPlayerEntityFeature.SEEK
    with pytest.raises(ServiceValidationError):
        await plain.async_play_media("queue", "q1")


async def test_browse_media():
    server = FakeServer()
    server.replies["audio/cfg/getroomfavs/3/0/50"] = [{"items": [{"slot": 1, "name": "Jazz"}]}]
    server.replies["audio/3/getqueue/0/50"] = [{"items": [{"unique_id": "q1", "title": "Song", "artist": "Band"}]}]
    zone = _zone(server)
    root = await zone.async_browse_media()
    assert [child.title for child in root.children] == ["Favorites", "Queue"]
    favs = await zone.async_browse_media("folder", "favorites")
    assert [(c.media_content_type, c.media_content_id, c.title) for c in favs.children] == [("favorite", "1", "Jazz")]
    queue = await zone.async_browse_media("folder", "queue_folder")
    assert [(c.media_content_type, c.media_content_id, c.title) for c in queue.children] == [
        ("queue", "q1", "Song - Band")]


async def test_loudness_switch():
    server = FakeServer()
    server.replies["audio/3/loudness"] = [{"loudness": 0}]
    switch = LoudnessSwitch({"name": "Kitchen", "uuidAction": "z1", "states": {}}, server, 3)
    switch.async_write_ha_state = lambda: None
    switch._connection_available = lambda: True
    assert not switch.available
    await switch._load()
    assert switch.is_on is False and switch.available
    await switch.async_turn_on()
    assert server.sent == ["audio/3/loudness/1"] and switch.is_on
    server.connected = False
    assert not switch.available
    del server.replies["audio/3/loudness"]
    server.connected = True
    await switch._load()
    assert not switch.available  # this Audioserver does not know loudness


def test_option_in_both_schemas():
    from custom_components.loxone.config_flow import DATA_SCHEMA_OPTIONS, DATA_SCHEMA_SETUP

    for schema in (DATA_SCHEMA_SETUP, DATA_SCHEMA_OPTIONS):
        (key,) = [key for key in schema.schema if key == "audioserver"]
        assert key.default() is False


def test_audioserver_for_needs_the_option():
    ctx = SimpleNamespace(config_entry=SimpleNamespace(options={"audioserver": True}), loxconfig={})
    assert audio.audioserver_for(ctx, {"details": {"playerid": 1}}) == (None, None)


ZONE = "63746c3a-01b6-9726-ffff-f75722041756000182"
FIXTURE = __import__("pathlib").Path(__file__).parent / "fixtures" / "LoxAPP3_harness.json"


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    structure["mediaServer"] = {"srv1": {"type": 2, "subType": 40, "deviceType": "Wireless Speaker",
                                         "host": "192.168.1.20:7091"}}
    structure["controls"][ZONE]["details"].update({"server": "srv1", "playerid": 3})
    return structure


@pytest.mark.parametrize("enabled", [True, False])
async def test_the_option_connects_the_zones(hass, mock_connection, mock_entry, setup_loxone_entry, monkeypatch,
                                             enabled):
    from homeassistant.helpers import entity_registry as er

    started, stopped = [], []
    monkeypatch.setattr(AudioServer, "start", lambda self, create: started.append(self.host))

    async def stop(self):
        stopped.append(self.host)

    monkeypatch.setattr(AudioServer, "stop", stop)
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(domain="loxone", version=mock_entry.version, data=dict(mock_entry.data),
                            options={**mock_entry.options, "audioserver": enabled})
    await setup_loxone_entry(entry)
    registry = er.async_get(hass)
    loudness_id = registry.async_get_entity_id("switch", "loxone", f"{ZONE}-loudness")
    assert started == (["192.168.1.20:7091"] if enabled else [])
    assert (loudness_id is not None) is enabled
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert stopped == started
