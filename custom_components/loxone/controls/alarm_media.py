"""Alarm panels (Alarm) and audio zones (AudioZoneV2).

An Alarm also gets, on its device: sensors Next alarm level (``nextLevel``:
silent ... remote), Next level at (``nextLevelAt``, unix time), Next level
delay total (``nextLevelDelayTotal`` s) and Alarm started (``startTime``),
and the switch Motion detection (``disabledMove`` off = on; ``dismv/1``
enables, ``dismv/0`` disables the motion sensors).

An AudioZoneV2 also gets, on the zone's device: buttons for play, pause,
next, previous and volume up/down and a number "Volume" (not with external
volume pulses), the same as the media player's controls; sensors of the
play state and current volume, and of the settings in ``details``
(speaker configuration, disabled features, group: ``groupName``,
``playerGroup``, ``groupObjects``); the Audioserver and client state (sensors); the zone's volume settings
(numbers in the configuration section: default, maximum, alarm, bell, buzzer and TTS volume, with the
AudioZone V1 commands, experimental: 17.3 lists none for AudioZoneV2) and Loudness (a switch on the
Audioserver, controls/audio_settings.py), the
client power and the reset input (binary sensors), Bluetooth (switch,
``bluetooth/{1|0}``), and buttons for ``resetbluetoothpairings`` and
``presence/{on,off}`` (the latter when the block uses presence).

The entity classes stay in alarm_control_panel.py and media_player.py; the
factories import them lazily.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfTime
from homeassistant.util import dt as dt_util

from .base import ControlDef, ControlEntity, SetupContext
from .smoke_alarm import NEXT_LEVELS, alarm_time
from .spec import (BinarySpec, ButtonSpec, NumberSpec, SensorSpec, SwitchSpec, flag,
                   integer, loxone_time, number, online, mapped, spec_controls, text, unix_time)


def _alarm(control: dict, ctx: SetupContext) -> list:
    from ..alarm_control_panel import LoxoneAlarm

    return [LoxoneAlarm(hass=ctx.hass, **control)]


def _audio_zone(control: dict, ctx: SetupContext) -> list:
    # With an Audioserver host in the options: the zone with its features.
    from ..media_player import audio_zone_entity

    return [audio_zone_entity(ctx.hass, ctx.config_entry, {**control, "hass": ctx.hass})]


# AudioZoneV2 (structure file 17.3): the states next to the media player.
SERVER_STATES = {-5: "rebooting", -2: "not_reachable", -1: "unknown", 0: "offline", 1: "initializing", 2: "online"}
CLIENT_STATES = {-5: "rebooting", -4: "updating", -2: "not_reachable", 0: "offline", 1: "initializing",
                 2: "online"}
_DIAG = {"category": EntityCategory.DIAGNOSTIC}
_CONFIG = {"category": EntityCategory.CONFIG}


def _zone_volume(key: str, state: str, name: str, command: str, icon: str = "mdi:volume-medium") -> NumberSpec:
    # Experimental: 17.3 lists these commands for the AudioZone (V1) only
    # (maxvolume not even there). The value is always the Miniserver's state,
    # so a command the block does not take shows the old value again.
    return NumberSpec(key=key, state=state, name=name, command=f"{command}/{{value}}", min=0, max=100, step=1,
                      unit=PERCENTAGE, mode=NumberMode.SLIDER, icon=icon, **_CONFIG)


def _presence_used(control: dict) -> bool:
    """details.presence bit 2: presence is used on the block (input connected)."""
    return bool((integer((control.get("details") or {}).get("presence")) or 0) & 0x04)


PLAY_STATES = {0: "stopped", 1: "paused", 2: "playing"}

# details.speakerConfig bits (0 = no speakers).
SPEAKER_CONFIG = {1: "Stereo extension", 2: "Master speakers", 3: "Audioserver channel", 9: "Subwoofer",
                  10: "Client speaker", 11: "Any speaker", 12: "Bluetooth supported"}


def speaker_config(mask: Any) -> list[str] | None:
    """The names of the bits of ``details.speakerConfig``; [] for no speakers."""
    value = integer(mask)
    if value is None:
        return None
    return [name for bit, name in SPEAKER_CONFIG.items() if value & (1 << bit)]


class ZoneDetailSensor(ControlEntity, SensorEntity):
    """A setting of the zone from the structure file (``details``); it has no state.

    It changes when Loxone Config changes it and the structure is read again.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, control: dict, key: str, name: str, value: Any, attributes: dict, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        self._attr_native_value = value
        self._detail_attributes = attributes

    def _extra_attributes(self) -> dict[str, Any]:
        return {**super()._extra_attributes(), **self._detail_attributes}


def _zone_details(control: dict, ctx: SetupContext) -> list:
    from ..media_player import disabled_features, group_object_uuids

    details = control.get("details") or {}
    entities = []
    if "speakerConfig" in details:
        speakers = speaker_config(details["speakerConfig"]) or []
        entities.append(ZoneDetailSensor(control, "speaker_config", "Speaker configuration",
                                         ", ".join(speakers) if speakers else "none",
                                         {"speakers": speakers, "raw": details["speakerConfig"]}, "mdi:speaker"))
    if "disableFeature" in details:
        disabled = disabled_features(details["disableFeature"]) or []
        entities.append(ZoneDetailSensor(control, "disabled_features", "Disabled features",
                                         ", ".join(disabled) if disabled else "none",
                                         {"features": disabled, "raw": details["disableFeature"]},
                                         "mdi:cancel"))
    uuids = group_object_uuids(details)
    from ..media_player import player_group

    if details.get("groupName") or player_group(details) or uuids:
        controls = (ctx.loxconfig or {}).get("controls") or {}
        names = [(controls.get(uuid) or {}).get("name") or uuid for uuid in uuids]
        entities.append(ZoneDetailSensor(control, "group", "Group", details.get("groupName") or None,
                                         {"player_group": player_group(details),
                                          "zones": names, "zone_uuids": uuids}, "mdi:speaker-multiple"))
    return entities


def presence_time(value: Any) -> str | None:
    """``presenceFrom`` / ``presenceTo``: the spec only says "time".

    A text is shown as it is; a number below a day as the time of day
    (seconds after midnight, HH:MM), a larger one as a Loxone time (seconds
    since 2009, local ISO time). 0 and less: no value.
    """
    if isinstance(value, str) and number(value) is None:
        return text(value.strip()) or None
    seconds = number(value)
    if seconds is None or seconds < 0:
        return None
    if seconds < 86400:
        minutes = int(seconds) // 60
        return f"{minutes // 60:02d}:{minutes % 60:02d}"
    moment = loxone_time(seconds)
    return dt_util.as_local(moment).isoformat(timespec="minutes") if moment else None


AUDIO_ZONE_V2_SENSORS = (
    SensorSpec(key="play_state", state="playState", name="Play state", device_class=SensorDeviceClass.ENUM,
               options=list(PLAY_STATES.values()), value=mapped(PLAY_STATES), icon="mdi:play-pause"),
    SensorSpec(key="volume_level", state="volume", name="Current volume", unit=PERCENTAGE,
               icon="mdi:volume-high", **_DIAG),
    SensorSpec(key="server_state", state="serverState", name="Audioserver state", device_class=SensorDeviceClass.ENUM,
               options=list(SERVER_STATES.values()), value=mapped(SERVER_STATES), **_DIAG),
    SensorSpec(key="client_state", state="clientState", name="Client state", device_class=SensorDeviceClass.ENUM,
               options=list(CLIENT_STATES.values()), value=mapped(CLIENT_STATES), **_DIAG),
    SensorSpec(key="presence_from", state="presenceFrom", name="Presence simulation from", value=presence_time,
               attributes=lambda v, c: {"raw": v}, icon="mdi:clock-start", **_DIAG),
    SensorSpec(key="presence_to", state="presenceTo", name="Presence simulation to", value=presence_time,
               attributes=lambda v, c: {"raw": v}, icon="mdi:clock-end", **_DIAG),
)

AUDIO_ZONE_V2_BINARY_SENSORS = (
    online("serverState", (2,), key="server-online", name="Audioserver online", unknown=(-1,)),
    online("clientState", (2,), key="client-online", name="Client online", unknown=(-1,)),
    BinarySpec(key="power", state="power", name="Power", device_class=BinarySensorDeviceClass.POWER, **_DIAG),
    BinarySpec(key="locked", state="isLocked", name="Locked", device_class=BinarySensorDeviceClass.LOCK,
               is_on=lambda v: None if flag(v) is None else not flag(v), **_DIAG),
)

AUDIO_ZONE_V2_SWITCHES = (
    SwitchSpec(key="bluetooth", state="bluetooth", name="Bluetooth", on="bluetooth/1", off="bluetooth/0",
               icon="mdi:bluetooth", **_CONFIG),
)

def _loudness(control: dict, ctx: SetupContext) -> list:
    from .audio_settings import loudness_switches

    return loudness_switches(control, ctx)


def _absolute_volume(control: dict) -> bool:
    """Not with external up/down volume pulses (details.volumeModes bit 2)."""
    return not (integer((control.get("details") or {}).get("volumeModes")) or 0) & 0x04


# The transport and volume of the media player, also as buttons and a number
# on the zone's device (Home Assistant shows a media player there as a state).
AUDIO_ZONE_V2_NUMBERS = (
    NumberSpec(key="volume", state="volume", name="Volume", command="volume/{value}", min=0, max=100, step=1,
               unit=PERCENTAGE, mode=NumberMode.SLIDER, when=_absolute_volume, icon="mdi:volume-high"),
    # The zone's volume settings, in the configuration section.
    _zone_volume("default_volume", "defaultVolume", "Default volume", "defaultvolume"),
    _zone_volume("max_volume", "maxVolume", "Maximum volume", "maxvolume", icon="mdi:volume-high"),
    _zone_volume("alarm_volume", "alarmVolume", "Alarm volume", "alarmvolume", icon="mdi:alarm-light"),
    _zone_volume("bell_volume", "bellVolume", "Bell volume", "bellvolume", icon="mdi:bell-ring"),
    _zone_volume("buzzer_volume", "buzzerVolume", "Buzzer volume", "buzzervolume", icon="mdi:alarm-bell"),
    _zone_volume("tts_volume", "ttsVolume", "TTS volume", "ttsvolume", icon="mdi:account-voice"),
)

AUDIO_ZONE_V2_BUTTONS = (
    ButtonSpec(key="play", name="Play", command="play", icon="mdi:play"),
    ButtonSpec(key="pause", name="Pause", command="pause", icon="mdi:pause"),
    ButtonSpec(key="next", name="Next", command="next", icon="mdi:skip-next"),
    ButtonSpec(key="previous", name="Previous", command="prev", icon="mdi:skip-previous"),
    ButtonSpec(key="volume_up", name="Volume up", command="volUp", icon="mdi:volume-plus"),
    ButtonSpec(key="volume_down", name="Volume down", command="volDown", icon="mdi:volume-minus"),
    # Not in the structure file 17.3; from the community API documentation
    # (mr-manuel/Loxone_api_documentation): the next zone favourite in turn.
    ButtonSpec(key="next_favorite", name="Next favourite", command="roomfav/plus", icon="mdi:playlist-play"),
    ButtonSpec(key="reset_bluetooth", name="Reset Bluetooth pairings", command="resetbluetoothpairings",
               state="bluetooth", icon="mdi:bluetooth-off", enabled=False, **_CONFIG),
    # presence/{on,off} has no state: two buttons, when the block uses presence.
    ButtonSpec(key="presence_on", name="Presence on", command="presence/on", icon="mdi:account-check",
               when=_presence_used, **_CONFIG),
    ButtonSpec(key="presence_off", name="Presence off", command="presence/off", icon="mdi:account-off",
               when=_presence_used, **_CONFIG),
)

ALARM_SENSORS = (
    SensorSpec(key="next-level", state="nextLevel", name="Next alarm level", device_class=SensorDeviceClass.ENUM,
               options=tuple(NEXT_LEVELS.values()), value=mapped(NEXT_LEVELS), icon="mdi:stairs-up"),
    SensorSpec(key="next-level-at", state="nextLevelAt", name="Next level at", device_class=SensorDeviceClass.TIMESTAMP,
               value=unix_time),
    SensorSpec(key="next-level-delay-total", state="nextLevelDelayTotal", name="Next level delay total",
               device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS, **_DIAG),
    SensorSpec(key="start-time", state="startTime", name="Alarm started", device_class=SensorDeviceClass.TIMESTAMP,
               value=alarm_time),
)
ALARM_SWITCHES = (
    SwitchSpec(key="motion", state="disabledMove", name="Motion detection", on="dismv/1", off="dismv/0",
               is_on=lambda v: None if flag(v) is None else not flag(v), icon="mdi:motion-sensor",
               category=EntityCategory.CONFIG),
)

CONTROLS = spec_controls(("Alarm",), sensors=ALARM_SENSORS, switches=ALARM_SWITCHES) + (
    ControlDef(types=("Alarm",), platform=Platform.ALARM_CONTROL_PANEL, factory=_alarm),
    ControlDef(types=("AudioZoneV2",), platform=Platform.MEDIA_PLAYER, factory=_audio_zone),
) + spec_controls(
    ("AudioZoneV2",),
    sensors=AUDIO_ZONE_V2_SENSORS,
    extra={Platform.SENSOR: _zone_details, Platform.SWITCH: _loudness},
    binary_sensors=AUDIO_ZONE_V2_BINARY_SENSORS,
    switches=AUDIO_ZONE_V2_SWITCHES,
    buttons=AUDIO_ZONE_V2_BUTTONS,
    numbers=AUDIO_ZONE_V2_NUMBERS,
)
