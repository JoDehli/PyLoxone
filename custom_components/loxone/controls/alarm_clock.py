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

With the option "Show schedules and alarm clocks as calendars", the
calendar "Schedule" shows the alarms as events, titled "<alarm clock>:
<entry name>", from the alarm time for the ring duration (at least a
minute). An active entry rings every day when ``daily`` is set, else on the
days of its operating modes (``modes``): the operating mode that the
operating mode schedule switches on that day, if an entry uses it, else
the weekday (modes 3-9). A switched off alarm clock (``isEnabled``) has no
events.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.components.calendar import CalendarEvent
from homeassistant.const import EntityCategory, Platform, UnitOfTime
from homeassistant.util import dt as dt_util

from .base import SetupContext
from .daytimer import OPERATING_MODE_SCHEDULE, ScheduleCalendar, _number, _operating_mode_names, day_mode

from .spec import (
    BinarySpec,
    online,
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


# An alarm event lasts the ring duration, at least this long.
MIN_ALARM_EVENT = dt.timedelta(minutes=1)


def _modes(entry: dict) -> set[int]:
    modes = set()
    for mode in entry.get("modes") or []:
        value = integer(mode)
        if value is not None:
            modes.add(value)
    return modes


class AlarmClockCalendar(ScheduleCalendar):
    """The alarms of an alarm clock as events."""

    _attr_icon = "mdi:alarm"

    def __init__(self, control: dict, mode_names: dict[int, str], schedule: Any = None) -> None:
        super().__init__(control, mode_names, schedule)
        states = control.get("states") or {}
        self._entries_uuid = states.get("entryList")
        self._enabled_uuid = states.get("isEnabled")
        self._ring_uuid = states.get("ringDuration")
        self._entries: list[dict] = []
        self._enabled = True
        self._ring = MIN_ALARM_EVENT

    async def event_handler(self, e) -> None:
        changed = False
        if self._entries_uuid and self._entries_uuid in e.data:
            decoded = json_value(e.data[self._entries_uuid])
            self._entries = [
                {**entry, "id": entry_id}
                for entry_id, entry in (decoded.items() if isinstance(decoded, dict) else ())
                if isinstance(entry, dict)
            ]
            changed = True
        if self._enabled_uuid and self._enabled_uuid in e.data:
            self._enabled = bool(_number(e.data[self._enabled_uuid]))
            changed = True
        if self._ring_uuid and self._ring_uuid in e.data:
            seconds = _number(e.data[self._ring_uuid]) or 0
            self._ring = max(dt.timedelta(seconds=seconds), MIN_ALARM_EVENT)
            changed = True
        if changed:
            self.async_write_ha_state()

    def _alarms(self) -> list[tuple[dict, int]]:
        alarms = []
        for entry in self._entries:
            seconds = integer(entry.get("alarmTime"))
            if entry.get("isActive") is False or seconds is None or not 0 <= seconds < 24 * 3600:
                continue
            alarms.append((entry, seconds))
        return sorted(alarms, key=lambda alarm: alarm[1])

    def _events(self, first: dt.date, after_last: dt.date) -> list[CalendarEvent]:
        alarms = self._alarms() if self._enabled else []
        if not alarms:
            return []
        used = set().union(*(_modes(entry) for entry, _ in alarms))
        active = self._active_modes(first, after_last)
        events = []
        day = first
        while day < after_last:
            mode = day_mode(day, active.get(day, []), used, [])
            midnight = dt_util.start_of_local_day(day)
            for entry, seconds in alarms:
                daily = bool(entry.get("daily"))
                if not daily and mode not in _modes(entry):
                    continue
                start = midnight + dt.timedelta(seconds=seconds)
                events.append(
                    CalendarEvent(
                        start=start,
                        end=start + self._ring,
                        summary=self._summary(entry.get("name") or "Alarm"),
                        description="Every day" if daily else f"Operating mode: {self._mode_name(mode)}",
                        uid=f"{self.unique_id}-{day.isoformat()}-{entry['id']}",
                    )
                )
            day += dt.timedelta(days=1)
        return events


def _calendar(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("entryList"):
        return []
    return [AlarmClockCalendar(control, _operating_mode_names(ctx), ctx.cache.get(OPERATING_MODE_SCHEDULE))]


CONTROLS = spec_controls(
    ("AlarmClock",),
    extra={Platform.CALENDAR: _calendar},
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
        # The Touch Nightlight: 0 none connected, 1 offline, 2 online.
        online("deviceState", (2,), key="nightlight-online", name="Nightlight online", unknown=(0,),
               when=lambda c: (c.get("details") or {}).get("hasNightLight", False)),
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
