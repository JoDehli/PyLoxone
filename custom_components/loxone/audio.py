"""Adapters of PyLoxone-Audio to this integration.

``AudioMetadataCoordinator``: the library's metadata owner, scheduled in the
config entry. ``AudioServerCommands``: the library's command client plus the
loudness of a zone, which 0.1.1 does not offer, over the same authenticated,
serial connection (``_async_request``; the library version is pinned in the
manifest): ``audio/{player}/loudness`` (reply ``loudness_result``) and
``audio/{player}/loudness/{1|0}`` (Audioserver 18.1 or newer), from the
community documentation (https://github.com/mr-manuel/Loxone_api_documentation).
Setting it is confirmed by the Audioserver's echo of the command; an error in
the echo rejects it. Nothing is retried.

The Audioservers of the structure file and the zone's one: ``setup_audioservers``
(with the entry, before the platforms), ``zone_server`` and ``zone_audio``.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from pyloxone_audio.metadata import AudioMetadataCoordinator as NativeMetadataCoordinator
from pyloxone_audio.native import AudioCommandError, audio_player_id
from pyloxone_audio.native import AudioServerCommands as NativeAudioServerCommands

from .const import (
    AUDIOSERVER_PORT,
    CONF_AUDIOSERVER,
    CONF_AUDIOSERVER_HOST,
    CONF_AUDIOSERVER_PLAYBACK,
    DEFAULT_AUDIOSERVER,
    DEFAULT_AUDIOSERVER_PLAYBACK,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class AudioMetadataCoordinator(NativeMetadataCoordinator):
    """Keep HA scheduling in the existing config entry; library owns cleanup."""

    def async_start(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Use HA's existing background-task ownership without another setup."""
        super().async_start(lambda coroutine: entry.async_create_background_task(
            hass, coroutine, name=f"loxone audio metadata {entry.entry_id}"
        ))


def loudness_value(result: Any) -> bool | None:
    """The loudness of a ``loudness_result``: a flag, or an object (or list) holding one."""
    if isinstance(result, list) and result:
        result = result[0]
    if isinstance(result, dict):
        for key in ("loudness", "value", "active", "enabled", "state"):
            if key in result:
                return loudness_value(result[key])
        return None
    if isinstance(result, bool):
        return result
    if isinstance(result, (int, float)):
        return bool(result)
    if isinstance(result, str):
        text = result.strip().lower()
        if text in ("1", "true", "on"):
            return True
        if text in ("0", "false", "off"):
            return False
    return None


def _player(player_id: object) -> int:
    target = audio_player_id(player_id)
    if target is None:
        raise ValueError("An exact Audioserver player is required")
    return target


class AudioServerCommands(NativeAudioServerCommands):
    """The library's commands, plus the loudness of a zone."""

    async def async_loudness(self, player_id: object) -> bool | None:
        """Whether loudness is on; None if the Audioserver does not say (older than 18.1)."""
        target = _player(player_id)
        return loudness_value(await self._async_request(f"audio/{target}/loudness", "loudness_result"))

    async def async_set_loudness(self, player_id: object, enabled: bool) -> None:
        """Switch loudness on or off; confirmed by the command's echo."""
        if type(enabled) is not bool:
            raise ValueError("Loudness is on or off")
        await self._async_request(f"audio/{_player(player_id)}/loudness/{1 if enabled else 0}", None)



def audioserver_addresses(structure: dict | None) -> dict[str, str]:
    """``{mediaServer uuid: host}`` of the Audioservers (``type`` 2) of the structure file.

    ``host`` is ``{address}:7091`` (17.3: "IP and port used for communicating
    with the server"); ``localIP``, when sent, wins for the address. Type 2
    also covers the Miniserver Compact and Loxone's wireless speakers, which
    serve the same API. PyLoxone-Audio always uses port 7091: a server on
    another port is skipped.
    """
    addresses: dict[str, str] = {}
    servers = (structure or {}).get("mediaServer") or {}
    for uuid, server in servers.items() if isinstance(servers, dict) else ():
        if not isinstance(server, dict) or str(server.get("type")) != "2":
            continue
        given = server.get("host") if isinstance(server.get("host"), str) else ""
        local = server.get("localIP") if isinstance(server.get("localIP"), str) else ""
        try:
            parsed = urlsplit(f"//{given.strip()}") if given.strip() else None
            port = parsed.port if parsed else None
            host = urlsplit(f"//{local.strip()}").hostname if local.strip() else (parsed.hostname if parsed else None)
        except ValueError:
            continue
        if not host:
            continue
        if port not in (None, AUDIOSERVER_PORT):
            _LOGGER.warning("Audioserver %s uses port %s; PyLoxone-Audio only connects to %s",
                            server.get("name", uuid), port, AUDIOSERVER_PORT)
            continue
        addresses[uuid] = host
    return addresses


def zone_server(control: dict, addresses: dict[str, str]) -> str | None:
    """The mediaServer uuid of an AudioZoneV2 (``details.server``), else the only Audioserver.

    Miniservers send the all-zero uuid for some zones of a single Audioserver.
    """
    server = (control.get("details") or {}).get("server")
    if isinstance(server, str) and server in addresses:
        return server
    return next(iter(addresses)) if len(addresses) == 1 else None


def setup_audioservers(coordinator, config_entry: ConfigEntry, structure: dict) -> dict:
    """PyLoxone-Audio for the Audioservers of the structure file, on the coordinator.

    ``{mediaServer uuid: (metadata, commands or None)}``. On by default:
    ``audioserver`` (off: no Audioserver connection at all),
    ``audioserver_playback`` (off: metadata only) and ``audioserver_host``
    (an address used instead of the structure file's, for every zone).
    """
    coordinator.audio_servers = {}
    if config_entry.options.get(CONF_AUDIOSERVER, DEFAULT_AUDIOSERVER) is not True:
        return {}
    addresses = audioserver_addresses(structure)
    if override := config_entry.options.get(CONF_AUDIOSERVER_HOST):
        # One address for every zone: the structure file's servers become it.
        addresses = {uuid: override for uuid in addresses} or {"": override}
    playback = config_entry.options.get(CONF_AUDIOSERVER_PLAYBACK, DEFAULT_AUDIOSERVER_PLAYBACK) is True
    diagnostics = getattr(coordinator, "audio_diagnostics", None)
    by_host: dict[str, tuple] = {}
    for uuid, host in addresses.items():
        if host not in by_host:
            try:
                audio_metadata = AudioMetadataCoordinator(host)
            except ValueError:
                _LOGGER.warning("Invalid Audioserver address %r; its zones keep the Miniserver controls", host)
                continue
            audio_metadata.diagnostics = diagnostics
            audio_commands = None
            if playback:
                try:
                    audio_commands = AudioServerCommands(
                        host,
                        # The Audioserver accepts the Miniserver user's token.
                        lambda: (coordinator.api.username, coordinator.api.get_token_dict().get("token", "")),
                    )
                except ValueError:
                    _LOGGER.warning("Audioserver playback unavailable for %r; using the Miniserver", host)
                else:
                    audio_commands.diagnostics = diagnostics
            by_host[host] = (audio_metadata, audio_commands)
        coordinator.audio_servers[uuid] = by_host[host]
    return coordinator.audio_servers


def zone_audio(hass: HomeAssistant, config_entry: ConfigEntry | None, control: dict) -> tuple[Any, Any]:
    """(metadata, commands or None) of an AudioZoneV2's Audioserver, or (None, None)."""
    coordinator = hass.data.get(DOMAIN, {}).get(config_entry.entry_id) if config_entry is not None and hass else None
    servers = getattr(coordinator, "audio_servers", None) or {}
    server = servers.get(zone_server(control, servers)) if servers else None
    return server if server is not None else (None, None)


__all__ = [
    "AudioCommandError",
    "AudioMetadataCoordinator",
    "AudioServerCommands",
    "audioserver_addresses",
    "loudness_value",
    "setup_audioservers",
    "zone_audio",
    "zone_server",
]
