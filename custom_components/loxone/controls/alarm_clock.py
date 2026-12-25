"""Alarm clock (AlarmClock), structure file 17.3 "AlarmClock".

States used: ``isEnabled``, ``isAlarmActive`` (ringing), ``confirmationNeeded``,
``entryList`` (JSON object of entries), ``nextEntryTime`` (seconds since
2009), ``snoozeTime``, ``ringingTime``, ``prepareDuration``, ``ringDuration``,
``snoozeDuration`` (seconds), ``wakeAlarmSoundSettings`` (JSON: sound,
volume, isSloping), ``deviceState`` (Touch Nightlight: 0 none, 1 offline,
2 online).

Commands used: ``snooze``, ``dismiss``, ``setPrepDuration/{s}``,
``setRingDuration/{s}``, ``setSnoozeDuration/{s}`` (at least 60),
``setWakeAlarmVolume/{n}``, ``setWakeAlarmSlopingOn/{0|1}``.

Not exposed: editing entries (``entryList/put``, ``entryList/delete``) and
the nightlight settings (``deviceSettings``). The entries are listed in the
``entries`` attribute of the entries sensor.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTime

from .spec import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SensorSpec,
    SwitchSpec,
    flag,
    integer,
    json_value,
    loxone_time,
    mapped,
    number,
    spec_controls,
)

DEVICE_STATE = {0: "none", 1: "offline", 2: "online"}


def _entries(value: Any) -> list[dict]:
    decoded = json_value(value)
    if not isinstance(decoded, dict):
        return []
    result = []
    for entry_id, entry in decoded.items():
        if not isinstance(entry, dict):
            continue
        seconds = integer(entry.get("alarmTime"))
        result.append(
            {
                "id": entry_id,
                "name": entry.get("name"),
                "active": entry.get("isActive"),
                "time": None if seconds is None else f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}",
                "modes": entry.get("modes"),
                "daily": entry.get("daily"),
                "night_light": entry.get("nightLight"),
            }
        )
    return result


def _sound_setting(key: str, convert):
    def value(raw: Any):
        decoded = json_value(raw)
        return convert(decoded.get(key)) if isinstance(decoded, dict) else None

    return value


def _seconds(key: str, state: str, name: str, command: str, minimum: float = 0) -> NumberSpec:
    return NumberSpec(key=key, state=state, name=name, command=command, min=minimum, max=3600, step=1,
                      unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX,
                      category=EntityCategory.CONFIG)


def _not_connected(detail: str):
    return lambda control: not (control.get("details") or {}).get(detail)


CONTROLS = spec_controls(
    ("AlarmClock",),
    sensors=(
        SensorSpec(key="next-entry", state="nextEntryTime", name="Next alarm",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, icon="mdi:alarm"),
        SensorSpec(key="entries", state="entryList", name="Entries", value=lambda v: len(_entries(v)),
                   attributes=lambda v, c: {"entries": _entries(v)}, icon="mdi:format-list-bulleted"),
        SensorSpec(key="snooze-remaining", state="snoozeTime", name="Snooze remaining",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="ringing-remaining", state="ringingTime", name="Ringing remaining",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="nightlight", state="deviceState", name="Nightlight", device_class=SensorDeviceClass.ENUM,
                   options=tuple(DEVICE_STATE.values()), value=mapped(DEVICE_STATE),
                   category=EntityCategory.DIAGNOSTIC,
                   when=lambda c: (c.get("details") or {}).get("hasNightLight", False)),
    ),
    binary_sensors=(
        BinarySpec(key="", state="isAlarmActive", name="", device_class=BinarySensorDeviceClass.SOUND,
                   icon="mdi:alarm-bell"),
        BinarySpec(key="enabled", state="isEnabled", name="Enabled", icon="mdi:alarm-check"),
        BinarySpec(key="confirmation-needed", state="confirmationNeeded", name="Confirmation needed",
                   icon="mdi:alarm-note"),
    ),
    buttons=(
        ButtonSpec(key="snooze", command="snooze", name="Snooze", icon="mdi:alarm-snooze"),
        ButtonSpec(key="dismiss", command="dismiss", name="Dismiss", icon="mdi:alarm-off"),
    ),
    numbers=(
        _seconds("prepare-duration", "prepareDuration", "Prepare duration", "setPrepDuration/{value}"),
        _seconds("ring-duration", "ringDuration", "Ring duration", "setRingDuration/{value}"),
        _seconds("snooze-duration", "snoozeDuration", "Snooze duration", "setSnoozeDuration/{value}", minimum=60),
        NumberSpec(key="volume", state="wakeAlarmSoundSettings", name="Wake alarm volume",
                   command="setWakeAlarmVolume/{value}", min=0, max=100, step=1, unit="%",
                   value=_sound_setting("volume", number), category=EntityCategory.CONFIG,
                   when=_not_connected("wakeAlarmVolumeConnected"), icon="mdi:volume-high"),
    ),
    switches=(
        SwitchSpec(key="sloping", state="wakeAlarmSoundSettings", name="Wake alarm sloping",
                   on="setWakeAlarmSlopingOn/1", off="setWakeAlarmSlopingOn/0",
                   is_on=_sound_setting("isSloping", flag), category=EntityCategory.CONFIG,
                   when=_not_connected("wakeAlarmSlopingConnected"), icon="mdi:volume-plus"),
    ),
)
