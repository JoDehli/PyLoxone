"""Music Server zone (AudioZone, V1), structure file 17.3 "AudioZone".

A media player. States used: ``serverState`` (2 = online), ``playState``
(0 stopped, 1 paused, 2 playing), ``power``, ``volume``, ``shuffle``,
``repeat`` (0 off, 1 all, 3 track), ``songName``, ``artist``, ``album``,
``station``, ``duration``, ``progress`` (s), ``source``, ``sourceList``
(JSON zone favourites: ``getroomfavs_result[0].items[]`` with ``slot`` and
``name``).

Commands used: ``play``, ``pause``, ``next``, ``prev``, ``on``, ``off``,
``volume/{n}``, ``volstep/{+-n}``, ``shuffle`` (toggles), ``repeat/{0|1|3}``,
``progress/{s}``, ``source/{1-8}``. Not exposed: the cover (``cover`` is a
path on the Music Server) and setting the equalizer.

Sub-entities on the zone's device: the Music Server and client state, the
maximum volume and the equalizer settings (sensors), the client power
(binary sensor), AirPlay and Spotify Connect (switches,
``enableairplay/{1|0}``, ``enablespotifyconnect/{1|0}``), the default,
alarm, bell, buzzer, TTS and group volume (numbers, ``<name>volume/{n}``)
and the Music Server power (buttons, ``svpower/on|off``).

The V2 zone (AudioZoneV2, Audioserver) is handled in media_player.py.
"""

from __future__ import annotations

import datetime
from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    RepeatMode,
)
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform
from homeassistant.util import dt as dt_util

from .base import ControlDef, ControlEntity, SetupContext
from .spec import (BinarySpec, ButtonSpec, NumberSpec, SensorSpec, SwitchSpec,
                   flag, online, integer, json_value, mapped, number, spec_controls,
                   text)

REPEAT = {0: RepeatMode.OFF, 1: RepeatMode.ALL, 3: RepeatMode.ONE}
REPEAT_COMMAND = {RepeatMode.OFF: 0, RepeatMode.ALL: 1, RepeatMode.ONE: 3}

FEATURES = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.SHUFFLE_SET
    | MediaPlayerEntityFeature.REPEAT_SET
    | MediaPlayerEntityFeature.SEEK
    | MediaPlayerEntityFeature.SELECT_SOURCE
)


def favourites(value: Any) -> dict[int, str]:
    """Zone favourites (slot -> name) from the ``sourceList`` state."""
    decoded = json_value(value)
    result: dict[int, str] = {}
    if not isinstance(decoded, dict):
        return result
    for group in decoded.get("getroomfavs_result") or []:
        for item in (group.get("items") if isinstance(group, dict) else None) or []:
            slot = integer(item.get("slot")) if isinstance(item, dict) else None
            if slot is not None and 1 <= slot <= 8:
                result[slot] = str(item.get("name") or f"Favourite {slot}")
    return dict(sorted(result.items()))


class AudioZoneV1(ControlEntity, MediaPlayerEntity):
    _attr_supported_features = FEATURES
    _attr_icon = "mdi:speaker"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        self._by_uuid = {uuid: name for name, uuid in (control.get("states") or {}).items() if uuid}
        self._values: dict[str, Any] = {}
        self._favourites: dict[int, str] = {}
        self._progress_at: datetime.datetime | None = None
        self._attr_volume_step = 0.05

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, value in e.data.items():
            name = self._by_uuid.get(uuid)
            if name is None:
                continue
            self._values[name] = value
            if name == "sourceList":
                self._favourites = favourites(value)
            elif name == "progress":
                self._progress_at = dt_util.utcnow()
            elif name == "volumeStep" and number(value):
                self._attr_volume_step = number(value) / 100
            changed = True
        if changed:
            self.async_write_ha_state()

    def _text(self, name: str) -> str | None:
        value = self._values.get(name)
        return str(value) if value not in (None, "") else None

    @property
    def state(self) -> MediaPlayerState | None:
        if not self._values:
            return None
        if self._values.get("power") is not None and not flag(self._values["power"]):
            return MediaPlayerState.OFF
        play = integer(self._values.get("playState"))
        if play == 2:
            return MediaPlayerState.PLAYING
        if play == 1:
            return MediaPlayerState.PAUSED
        return MediaPlayerState.IDLE

    @property
    def volume_level(self) -> float | None:
        volume = number(self._values.get("volume"))
        return None if volume is None else max(0.0, min(volume / 100, 1.0))

    @property
    def shuffle(self) -> bool | None:
        return flag(self._values.get("shuffle"))

    @property
    def repeat(self) -> RepeatMode | None:
        return REPEAT.get(integer(self._values.get("repeat")))

    @property
    def media_title(self) -> str | None:
        return self._text("songName") or self._text("station")

    @property
    def media_artist(self) -> str | None:
        return self._text("artist")

    @property
    def media_album_name(self) -> str | None:
        return self._text("album")

    @property
    def media_duration(self) -> float | None:
        duration = number(self._values.get("duration"))
        return duration if duration is not None and duration >= 0 else None

    @property
    def media_position(self) -> float | None:
        return number(self._values.get("progress"))

    @property
    def media_position_updated_at(self) -> datetime.datetime | None:
        return self._progress_at

    @property
    def source_list(self) -> list[str]:
        return list(self._favourites.values())

    @property
    def source(self) -> str | None:
        return self._favourites.get(integer(self._values.get("source")))

    async def async_media_play(self) -> None:
        self.send("play")

    async def async_media_pause(self) -> None:
        self.send("pause")

    async def async_media_stop(self) -> None:
        self.send("pause")

    async def async_media_next_track(self) -> None:
        self.send("next")

    async def async_media_previous_track(self) -> None:
        self.send("prev")

    async def async_turn_on(self) -> None:
        self.send("on")

    async def async_turn_off(self) -> None:
        self.send("off")

    async def async_set_volume_level(self, volume: float) -> None:
        self.send(f"volume/{round(volume * 100)}")

    async def async_volume_up(self) -> None:
        self.send(f"volstep/{round(self._attr_volume_step * 100)}")

    async def async_volume_down(self) -> None:
        self.send(f"volstep/-{round(self._attr_volume_step * 100)}")

    async def async_set_shuffle(self, shuffle: bool) -> None:
        if self.shuffle != shuffle:
            self.send("shuffle")

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        self.send(f"repeat/{REPEAT_COMMAND[RepeatMode(repeat)]}")

    async def async_media_seek(self, position: float) -> None:
        self.send(f"progress/{round(position)}")

    async def async_select_source(self, source: str) -> None:
        for slot, name in self._favourites.items():
            if name == source:
                self.send(f"source/{slot}")
                return
        raise ValueError(f"Unknown source {source!r}")

    def _extra_attributes(self) -> dict[str, Any]:
        return {"server_state": integer(self._values.get("serverState"))}


def _zone(control: dict, ctx: SetupContext) -> list:
    return [AudioZoneV1(control)]


SERVER_STATES = {-3: "invalid_zone", -2: "not_reachable", -1: "unknown", 0: "offline", 1: "initializing", 2: "online"}
CLIENT_STATES = {0: "offline", 1: "initializing", 2: "online"}

_DIAG = {"category": EntityCategory.DIAGNOSTIC}
_CONFIG = {"category": EntityCategory.CONFIG}


def _upnp(control: dict) -> bool:
    return integer((control.get("details") or {}).get("clientType")) == 1


def _volume(key: str, state: str, name: str, command: str) -> NumberSpec:
    return NumberSpec(key=key, state=state, name=name, command=command + "/{value}", unit=PERCENTAGE,
                      icon="mdi:volume-medium", **_CONFIG)


SENSORS = (
    SensorSpec(key="server_state", state="serverState", name="Music Server state", device_class=SensorDeviceClass.ENUM,
               options=list(SERVER_STATES.values()), value=mapped(SERVER_STATES), **_DIAG),
    # Only UPnP clients report a client state.
    SensorSpec(key="client_state", state="clientState", name="Client state", device_class=SensorDeviceClass.ENUM,
               options=list(CLIENT_STATES.values()), value=mapped(CLIENT_STATES), when=_upnp, **_DIAG),
    # No command sets the maximum volume.
    SensorSpec(key="max_volume", state="maxVolume", name="Maximum volume", unit=PERCENTAGE,
               icon="mdi:volume-high", **_DIAG),
    SensorSpec(key="equalizer", state="equalizerSettings", name="Equalizer settings", value=text,
               icon="mdi:equalizer", enabled=False, **_DIAG),
)

BINARY_SENSORS = (
    BinarySpec(key="power", state="power", name="Power", device_class=BinarySensorDeviceClass.POWER, **_DIAG),
    online("serverState", (2,), key="server-online", name="Music Server online", unknown=(-1,)),
    online("clientState", (2,), key="client-online", name="Client online", when=_upnp),
)

SWITCHES = (
    SwitchSpec(key="airplay", state="enableAirPlay", name="AirPlay", on="enableairplay/1", off="enableairplay/0",
               icon="mdi:cast-audio", **_CONFIG),
    SwitchSpec(key="spotify_connect", state="enableSpotifyConnect", name="Spotify Connect",
               on="enablespotifyconnect/1", off="enablespotifyconnect/0", icon="mdi:spotify", **_CONFIG),
)

NUMBERS = (
    _volume("default_volume", "defaultVolume", "Default volume", "defaultvolume"),
    _volume("alarm_volume", "alarmVolume", "Alarm volume", "alarmvolume"),
    _volume("bell_volume", "bellVolume", "Bell volume", "bellvolume"),
    _volume("buzzer_volume", "buzzerVolume", "Buzzer volume", "buzzervolume"),
    _volume("tts_volume", "ttsVolume", "TTS volume", "ttsvolume"),
    _volume("master_volume", "mastervolume", "Group volume", "mastervolume"),
)

# The Music Server power has no state: two buttons.
BUTTONS = (
    ButtonSpec(key="server_wake", name="Wake Music Server", command="svpower/on", icon="mdi:power", **_CONFIG),
    ButtonSpec(key="server_standby", name="Music Server standby", command="svpower/off", icon="mdi:power-sleep",
               **_CONFIG),
)

CONTROLS = (ControlDef(types=("AudioZone",), platform=Platform.MEDIA_PLAYER, factory=_zone),) + spec_controls(
    ("AudioZone",), sensors=SENSORS, binary_sensors=BINARY_SENSORS, switches=SWITCHES, numbers=NUMBERS,
    buttons=BUTTONS,
)
