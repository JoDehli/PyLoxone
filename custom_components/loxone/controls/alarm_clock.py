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

The entries (``entryList``) are listed in the ``entries`` attribute of the
sensor "Entries", with their operating modes by name. The sensors "Next
alarm" (``nextEntryTime``) and "Current alarm" (``currentEntry``) carry the
entry: its name, time, modes and, for the next alarm, the operating mode it
rings for (``nextEntryMode``); "Next alarm name" is the name alone. The
state of "Entries" is the alarms by time (``Work 06:30, Weekend 09:00``,
``off`` for one switched off, "No alarms"), their number is the attribute
``entry_count`` and every entry has a ``summary``. Select
"Wake alarm sound" (``setWakeAlarmSound/{id}``, the names from
``details.wakeAlarmSounds``) unless ``wakeAlarmSoundConnected``.

Actions on the sensor "Entries": ``loxone.set_alarm_clock_entry``
(``entryList/put/{id}/{name}/{seconds}/{1|0}/{modes|daily}``; a new entry
without ``entry``, else the fields not given are kept) and
``loxone.delete_alarm_clock_entry`` (``entryList/delete/{id}``). An entry
with ``nightLight`` takes ``daily``, the others their modes. NOT checked on
a Miniserver: ``isActive`` is sent as 1 / 0 and the name as it is (a "/" is
refused).

Nightlight settings (``deviceSettings``, JSON; only with
``details.hasNightLight``): the switch "Nightlight buzzer" (``beepUsed``,
``setBeepOn/{1|0}``) and the numbers "Display brightness inactive" /
"Display brightness active" (``brightInactive`` / ``brightActive``,
``setBrightnessInactive/{0-100}``, ``setBrightnessActive/{0-100}``; not
when the logic sets them: ``brightInactiveConnected`` /
``brightActiveConnected``).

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

from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.exceptions import ServiceValidationError
import homeassistant.helpers.config_validation as cv
import voluptuous as vol

from .base import ControlEntity, SetupContext
from .daytimer import (
    OPERATING_MODE_SCHEDULE,
    ScheduleCalendar,
    _number,
    _operating_mode_names,
    day_mode,
    mode_name,
)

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


NO_ENTRY = -1
# Operating modes an alarm can use: 0-2 (holiday ...) and the weekdays 3-9.
WEEKDAY_MODES = tuple(range(3, 10))


def _raw_entries(value: Any) -> dict[str, dict]:
    decoded = json_value(value)
    if not isinstance(decoded, dict):
        return {}
    return {str(entry_id): entry for entry_id, entry in decoded.items() if isinstance(entry, dict)}


def _clock_time(seconds: int | None) -> str | None:
    return None if seconds is None else f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"


def _entry_info(entry_id: str, entry: dict, names: dict[int, str]) -> dict:
    """An entry for the attributes: the operating modes by name, the ids beside them."""
    ids = sorted(_modes(entry))
    return {
        "id": entry_id,
        "name": entry.get("name"),
        "active": entry.get("isActive"),
        "time": _clock_time(integer(entry.get("alarmTime"))),
        "modes": [mode_name(names, mode) for mode in ids],
        "mode_ids": ids,
        "daily": entry.get("daily"),
        "night_light": entry.get("nightLight"),
    }


def _entries(value: Any, names: dict[int, str] | None = None) -> list[dict]:
    return [_entry_info(entry_id, entry, names or {}) for entry_id, entry in _raw_entries(value).items()]


def _sound_setting(key: str, convert):
    def value(raw: Any):
        decoded = json_value(raw)
        return convert(decoded.get(key)) if isinstance(decoded, dict) else None

    return value


def _has_night_light(control: dict) -> bool:
    return bool((control.get("details") or {}).get("hasNightLight", False))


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

    def _description(self, entry: dict, mode: int | None) -> str:
        """Why the alarm rings that day, and the entry's settings."""
        lines = ["Every day" if mode is None else f"Operating mode: {self._mode_name(mode)}"]
        if entry.get("modes") and not entry.get("daily"):
            lines.append("Rings on: " + ", ".join(self._mode_name(m) for m in sorted(_modes(entry))))
        return "\n".join(lines)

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
                        description=self._description(entry, None if daily else mode),
                        uid=f"{self.unique_id}-{day.isoformat()}-{entry['id']}",
                    )
                )
            day += dt.timedelta(days=1)
        return events


class AlarmClockSensor(ControlEntity, SensorEntity):
    """A sensor of an alarm clock that reads several of its states."""

    _uses: tuple[str, ...] = ()

    def __init__(self, control: dict, names: dict[int, str], *, key: str, name: str, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        self._names = names
        states = control.get("states") or {}
        self._uuids = {states[state]: state for state in self._uses if states.get(state)}
        self._values: dict[str, Any] = {}
        self._attr_native_value = None

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, state in self._uuids.items():
            if uuid in e.data:
                self._values[state] = e.data[uuid]
                changed = True
        if changed:
            self._refresh()
            self.async_write_ha_state()

    def _refresh(self) -> None:
        """Set ``_attr_native_value`` from ``_values``."""

    def _entry(self, state: str) -> tuple[str, dict] | None:
        """The entry whose id is in ``state`` (``nextEntry``, ``currentEntry``)."""
        entry_id = integer(self._values.get(state))
        if entry_id is None or entry_id == NO_ENTRY:
            return None
        entry = _raw_entries(self._values.get("entryList")).get(str(entry_id))
        return None if entry is None else (str(entry_id), entry)

    def _entry_attributes(self, state: str) -> dict[str, Any]:
        found = self._entry(state)
        if found is None:
            return {}
        info = _entry_info(*found, self._names)
        return {"entry_id": info.pop("id"), **info}


class NextAlarmSensor(AlarmClockSensor):
    """When the next alarm rings, with the entry and its operating mode."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _uses = ("nextEntryTime", "nextEntry", "nextEntryMode", "entryList")

    def _refresh(self) -> None:
        self._attr_native_value = loxone_time(self._values.get("nextEntryTime"))

    def _extra_attributes(self) -> dict[str, Any]:
        attributes = self._entry_attributes("nextEntry")
        mode = integer(self._values.get("nextEntryMode"))
        if mode is not None and mode >= 0:
            attributes["operating_mode"] = mode_name(self._names, mode)
        return attributes


class AlarmNameSensor(AlarmClockSensor):
    """The name of the entry in ``nextEntry`` / ``currentEntry``."""

    def __init__(self, control: dict, names: dict[int, str], state: str, **kwargs) -> None:
        self._uses = (state, "entryList")
        self._state = state
        super().__init__(control, names, **kwargs)

    def _refresh(self) -> None:
        found = self._entry(self._state)
        self._attr_native_value = None if found is None else found[1].get("name") or found[0]

    def _extra_attributes(self) -> dict[str, Any]:
        return self._entry_attributes(self._state)


MAX_STATE = 255
NO_ALARMS = "No alarms"


def _days(info: dict) -> str:
    if info.get("night_light") is not None and not info.get("modes"):
        return "every day" if info.get("daily") else "once"
    return ", ".join(info["modes"])


def entry_summary(info: dict) -> str:
    """``Work 06:30 (Monday, Tuesday)``; ``off`` for an entry that is switched off."""
    text = f"{info.get('name') or info['id']} {info.get('time') or '--:--'}"
    days = _days(info)
    if days:
        text += f" ({days})"
    if info.get("active") is False:
        text += " off"
    return text


def entries_state(infos: list[dict]) -> str:
    """The alarms by time, each ``name time``, at most 255 characters."""
    if not infos:
        return NO_ALARMS
    parts = []
    for info in sorted(infos, key=lambda i: (i.get("time") or "99:99", str(i.get("name")))):
        part = f"{info.get('name') or info['id']} {info.get('time') or '--:--'}"
        parts.append(part + (" off" if info.get("active") is False else ""))
    text = ", ".join(parts)
    return text if len(text) <= MAX_STATE else text[:MAX_STATE - 1] + "…"


class AlarmEntriesSensor(AlarmClockSensor):
    """The alarms (``Work 06:30, Weekend 09:00``); in detail in the
    attribute ``entries``, their number in ``entry_count``.

    The actions ``loxone.set_alarm_clock_entry`` and
    ``loxone.delete_alarm_clock_entry`` change them.
    """

    _uses = ("entryList",)

    def _refresh(self) -> None:
        if "entryList" not in self._values:
            self._attr_native_value = None
            return
        self._attr_native_value = entries_state(_entries(self._values.get("entryList"), self._names))

    def _extra_attributes(self) -> dict[str, Any]:
        infos = _entries(self._values.get("entryList"), self._names)
        return {"entries": [{**info, "summary": entry_summary(info)} for info in infos], "entry_count": len(infos)}

    # --- Actions ----------------------------------------------------------------

    def _find(self, entry: str) -> tuple[str, dict]:
        """An entry by its id or its name."""
        entries = _raw_entries(self._values.get("entryList"))
        key = str(entry).strip()
        if key in entries:
            return key, entries[key]
        matches = [(entry_id, item) for entry_id, item in entries.items()
                   if str(item.get("name", "")).casefold() == key.casefold()]
        if len(matches) == 1:
            return matches[0]
        raise ServiceValidationError(
            f"{self.entity_id}: no alarm entry {entry!r}" if not matches
            else f"{self.entity_id}: several alarm entries are named {entry!r}; give the id"
        )

    def _mode_id(self, value: Any) -> int:
        try:
            mode = int(value)
        except (TypeError, ValueError):
            known = {*self._names, *range(0, 10)}
            for mode in sorted(known):
                if mode_name(self._names, mode).casefold() == str(value).strip().casefold():
                    return mode
            raise ServiceValidationError(f"Unknown operating mode {value!r}") from None
        if mode < 0:
            raise ServiceValidationError(f"Unknown operating mode {value!r}")
        return mode

    def set_alarm_clock_entry(self, entry: str | None = None, name: str | None = None,
                              time: dt.time | None = None, active: bool | None = None,
                              modes: list | None = None, daily: bool | None = None) -> None:
        """Create an entry (no ``entry``) or change one; fields left out are kept."""
        if entry is None:
            existing: dict = {}
            entries = _raw_entries(self._values.get("entryList"))
            ids = [int(entry_id) for entry_id in entries if entry_id.isdigit()]
            entry_id = str(max(ids, default=0) + 1)
            if name is None or time is None:
                raise ServiceValidationError("A new alarm entry needs a name and a time")
            if not modes and not daily:
                raise ServiceValidationError("A new alarm entry needs its operating modes (or daily)")
        else:
            entry_id, existing = self._find(entry)
        name = existing.get("name", "") if name is None else name.strip()
        if not name or "/" in name:
            raise ServiceValidationError(f"The alarm name {name!r} must not be empty or contain '/'")
        seconds = (integer(existing.get("alarmTime")) if time is None
                   else time.hour * 3600 + time.minute * 60 + time.second)
        is_active = bool(existing.get("isActive", True)) if active is None else active
        if "nightLight" in existing or (not existing and daily is not None and not modes):
            # Nightlight entries ring once or daily instead of by operating mode.
            last = str(int(bool(existing.get("daily")) if daily is None else daily))
        else:
            mode_ids = sorted(_modes(existing)) if modes is None else sorted({self._mode_id(m) for m in modes})
            if daily:
                mode_ids = sorted({*mode_ids, *WEEKDAY_MODES})
            if not mode_ids:
                raise ServiceValidationError("An alarm entry needs at least one operating mode")
            last = ",".join(str(mode) for mode in mode_ids)
        self.send(f"entryList/put/{entry_id}/{name}/{seconds}/{int(is_active)}/{last}")

    def delete_alarm_clock_entry(self, entry: str) -> None:
        entry_id, _ = self._find(entry)
        self.send(f"entryList/delete/{entry_id}")


ACTIONS = {
    "set_alarm_clock_entry": (
        {
            vol.Optional("entry"): cv.string,
            vol.Optional("name"): cv.string,
            vol.Optional("time"): cv.time,
            vol.Optional("active"): cv.boolean,
            vol.Optional("modes"): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional("daily"): cv.boolean,
        },
        "set_alarm_clock_entry",
    ),
    "delete_alarm_clock_entry": ({vol.Required("entry"): cv.string}, "delete_alarm_clock_entry"),
}


async def async_handle_action(entity: Any, call, method: str, fields: list[str]) -> None:
    """Registered for the whole sensor platform: other sensors get a clear error."""
    if not isinstance(entity, AlarmEntriesSensor):
        raise ServiceValidationError(f"{entity.entity_id} is not the Entries sensor of a Loxone alarm clock")
    getattr(entity, method)(**{name: call.data[name] for name in fields if name in call.data})


def _sensors(control: dict, ctx: SetupContext) -> list:
    states = control.get("states") or {}
    names = _operating_mode_names(ctx)
    entities = []
    if states.get("nextEntryTime"):
        entities.append(NextAlarmSensor(control, names, key="next-entry", name="Next alarm", icon="mdi:alarm"))
    if states.get("entryList"):
        entities.append(AlarmEntriesSensor(control, names, key="entries", name="Entries",
                                           icon="mdi:format-list-bulleted"))
        if states.get("nextEntry"):
            entities.append(AlarmNameSensor(control, names, "nextEntry", key="next-entry-name",
                                            name="Next alarm name", icon="mdi:alarm"))
        if states.get("currentEntry"):
            entities.append(AlarmNameSensor(control, names, "currentEntry", key="current-entry",
                                            name="Current alarm", icon="mdi:alarm-bell"))
    return entities


class WakeAlarmSoundSelect(ControlEntity, SelectEntity):
    """The wake alarm sound by name (``details.wakeAlarmSounds``)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:music-note"

    def __init__(self, control: dict, sounds: dict[int, str]) -> None:
        super().__init__(control, key="sound", suffix="Wake alarm sound")
        self._sounds = sounds
        self._attr_options = list(sounds.values())
        self._attr_current_option = None
        self._uuid = (control.get("states") or {}).get("wakeAlarmSoundSettings")

    async def event_handler(self, e) -> None:
        if self._uuid in e.data:
            sound = _sound_setting("sound", integer)(e.data[self._uuid])
            self._attr_current_option = self._sounds.get(sound)
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        for sound, name in self._sounds.items():
            if name == option:
                self.send(f"setWakeAlarmSound/{sound}")
                return
        raise ServiceValidationError(f"Unknown wake alarm sound {option!r}")


def _sound_select(control: dict, ctx: SetupContext) -> list:
    details = control.get("details") or {}
    if details.get("wakeAlarmSoundConnected") or not (control.get("states") or {}).get("wakeAlarmSoundSettings"):
        return []
    sounds = {}
    for sound in details.get("wakeAlarmSounds") or []:
        if isinstance(sound, dict) and integer(sound.get("id")) is not None:
            sounds[integer(sound["id"])] = str(sound.get("name") or sound["id"])
    return [WakeAlarmSoundSelect(control, sounds)] if sounds else []


def _calendar(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("entryList"):
        return []
    return [AlarmClockCalendar(control, _operating_mode_names(ctx), ctx.cache.get(OPERATING_MODE_SCHEDULE))]


CONTROLS = spec_controls(
    ("AlarmClock",),
    extra={Platform.CALENDAR: _calendar, Platform.SENSOR: _sensors, Platform.SELECT: _sound_select},
    sensors=(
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
        *(NumberSpec(key=f"nightlight-{key}", state="deviceSettings", name=name, command=f"{command}/{{value}}",
                     min=0, max=100, step=1, unit="%", value=_sound_setting(setting, number),
                     category=EntityCategory.CONFIG, icon="mdi:brightness-6",
                     when=lambda c, connected=connected: _has_night_light(c) and _not_connected(connected)(c))
          for key, setting, name, command, connected in (
              ("brightness-inactive", "brightInactive", "Display brightness inactive", "setBrightnessInactive",
               "brightInactiveConnected"),
              ("brightness-active", "brightActive", "Display brightness active", "setBrightnessActive",
               "brightActiveConnected"))),
    ),
    switches=(
        SwitchSpec(key="sloping", state="wakeAlarmSoundSettings", name="Wake alarm sloping",
                   on="setWakeAlarmSlopingOn/1", off="setWakeAlarmSlopingOn/0",
                   is_on=_sound_setting("isSloping", flag), category=EntityCategory.CONFIG,
                   when=_not_connected("wakeAlarmSlopingConnected"), icon="mdi:volume-plus"),
        SwitchSpec(key="nightlight-beep", state="deviceSettings", name="Nightlight buzzer", on="setBeepOn/1",
                   off="setBeepOn/0", is_on=_sound_setting("beepUsed", flag), category=EntityCategory.CONFIG,
                   when=lambda c: _has_night_light(c), icon="mdi:bullhorn"),
    ),
)
