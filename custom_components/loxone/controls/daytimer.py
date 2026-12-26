"""Schedules (Daytimer and its variants), structure file 17.3 "Daytimer".

* ``Daytimer``: the Schedule block (standalone).
* ``IRCDaytimer``, ``IRCV2Daytimer``: the schedules inside the intelligent
  room controllers; ``PoolDaytimer``: the schedule of the pool controller.
  They inherit states and details from the Daytimer and only exist as
  sub-controls. They get their own device (model = their type) below the
  parent's device. Their current value is shown; the other entities are
  disabled by default.

The value of an IRCV2Daytimer is the id of a temperature mode (0 Economy,
1 Comfort temperature, 2 Building protection) or, since newer Configs, a
custom temperature: bit 5 of the lowest byte marks it, bits 6 and 7 allow
heating and cooling, the next 16 bits are the target in °C * 10. The sensor
shows the mode or e.g. "22.5 °C (heating)", with ``temperature``,
``heating`` and ``cooling`` (or ``mode``) as attributes. An IRCDaytimer
value is a temperature id of the room controller V1.

Details: ``analog`` (analog or digital output), ``format`` (analog),
``text.on``/``text.off`` (digital). States used: ``value``, ``mode``
(current operating mode), ``override`` (remaining override time),
``resetActive``, ``needsActivation``. Commands used: ``pulse`` (activate
an entry that needs activation), ``stopOverride``.

The sensor "Operating mode" shows the current operating mode (state
``mode``) by its name, from ``modeList``, the structure's
``operatingModes`` or the weekday (modes 3-9); the number is the
attribute ``mode_id``.

The entries (state ``entriesAndDefaultValue``, a daytimer event table) are
shown by the sensor "Schedule": its state is what the schedule gives now
(the value of the entry of the current operating mode that covers this
minute, else the default value, e.g. "Comfort temperature"), with the
entries per operating mode and their number as attributes. Mode names come from ``modeList`` or the
structure's ``operatingModes``.

The calendar "Schedule" (only with the option "Show schedules and alarm
clocks as calendars") shows the entries as timed events, titled with the
name of the schedule, e.g. "Office Heating and Cooling: Comfort
temperature". A day uses the
entries of one operating mode: an operating mode that the operating mode
schedule switches on that day and that the schedule has entries for (the
first in the order of ``modeList``), otherwise the weekday (modes 3-9,
Monday to Sunday). Today uses the ``mode`` state, the mode the Miniserver
reports. Without the operating mode schedule (it needs administrative
rights) the other days use the weekdays only.

Not exposed: editing entries (``set``), ``startOverride``, ``default``.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, Platform, UnitOfTime
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .. import operating_mode_schedule as oms
from .base import ControlEntity, SetupContext

from .spec import BinarySpec, ButtonSpec, SensorSpec, spec_controls, unit_from_format


# IRCV2Daytimer (structure file 17.3): an entry value is the id of a
# temperature mode, or, newer, a custom temperature packed into the number.
IRC_V2_MODES = {0: "Economy", 1: "Comfort temperature", 2: "Building protection"}
# IRCDaytimer: the temperature ids of the room controller (V1).
IRC_MODES = {0: "Economy", 1: "Comfort heating", 2: "Comfort cooling", 3: "Empty house", 4: "Heat protection",
             5: "Increased heat", 6: "Party", 7: "Manual"}
CUSTOM_TEMPERATURE = 0x10  # bit 5: the value carries a custom temperature
HEATING_ALLOWED = 0x20  # bit 6
COOLING_ALLOWED = 0x40  # bit 7


def decode_irc_v2_value(value: object) -> dict | None:
    """An IRCV2Daytimer value: ``{"mode": ...}`` or a custom temperature.

    A custom temperature (bit 5 of the lowest byte) gives
    ``{"temperature": 22.5, "heating": bool, "cooling": bool}``: the next
    16 bits are the target temperature * 10 (INT16). Otherwise the value is
    the id of a temperature mode (0 Economy, 1 Comfort, 2 Building
    protection). ``None`` for a non-number.
    """
    number = _number(value)
    if number is None:
        return None
    raw = int(number) & 0xFFFFFFFF
    flags = raw & 0xFF
    if flags & CUSTOM_TEMPERATURE:
        temperature = (raw >> 8) & 0xFFFF
        if temperature >= 0x8000:
            temperature -= 0x10000
        return {"temperature": temperature / 10, "heating": bool(flags & HEATING_ALLOWED),
                "cooling": bool(flags & COOLING_ALLOWED)}
    return {"mode": IRC_V2_MODES.get(raw, f"Mode {raw}")}


def irc_v2_text(value: object, unit: str = "°C") -> str | None:
    """An IRCV2Daytimer value as text: the mode, or "22.5 °C (heating)"."""
    decoded = decode_irc_v2_value(value)
    if decoded is None:
        return None
    if "mode" in decoded:
        return decoded["mode"]
    allowed = [name for name in ("heating", "cooling") if decoded[name]]
    suffix = f" ({' and '.join(allowed)})" if allowed else ""
    return f"{decoded['temperature']:g} {unit}{suffix}"


def irc_text(value: object) -> str | None:
    number = _number(value)
    return None if number is None else IRC_MODES.get(int(number), f"Mode {int(number)}")


def _number(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _value_spec(control_type: str, enabled: bool) -> SensorSpec:
    """The current value: decoded for the room controller schedules."""
    if control_type == "IRCV2Daytimer":
        return SensorSpec(key="", state="value", name="", value=irc_v2_text, enabled=enabled,
                          icon="mdi:calendar-clock",
                          attributes=lambda raw, control: decode_irc_v2_value(raw) or {})
    if control_type == "IRCDaytimer":
        return SensorSpec(key="", state="value", name="", value=irc_text, enabled=enabled,
                          icon="mdi:calendar-clock")
    return SensorSpec(key="", state="value", name="", unit_fn=unit_from_format("format"), when=_analog,
                      enabled=enabled, icon="mdi:calendar-clock")


# --- The schedule (entries) -------------------------------------------------------

MODE_LIST = re.compile(r'(\d+):mode=(\d+);name=\\?"(.*?)\\?"(?=,\d+:|$)')


def mode_names_from_list(value: object) -> dict[int, str]:
    """The ``modeList`` state: ``0:mode=0;name="Holiday",1:mode=1;name="Vacation"``."""
    return {int(mode): name for _, mode, name in MODE_LIST.findall(str(value or ""))}


def mode_order_from_list(value: object) -> list[int]:
    """The modes of the ``modeList`` state in the order of its numbering."""
    found = sorted((int(index), int(mode)) for index, mode, _ in MODE_LIST.findall(str(value or "")))
    return [mode for _, mode in found]


WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def mode_name(names: dict[int, str], mode: object) -> str:
    """The name of an operating mode: from ``names`` (``modeList``, the
    structure's ``operatingModes``), else the weekday for modes 3-9, else
    "Mode N"."""
    try:
        mode = int(mode)
    except (TypeError, ValueError):
        return str(mode)
    if mode in names:
        return names[mode]
    if 3 <= mode <= 9:
        return WEEKDAYS[mode - 3]
    return f"Mode {mode}"


def _clock(minutes: object) -> str:
    try:
        hours, mins = divmod(int(minutes), 60)
    except (TypeError, ValueError):
        return "?"
    return f"{hours:02d}:{mins:02d}"


def entry_value_text(control: dict, value: object) -> str | None:
    """The value of an entry (or the default value) as the schedule shows it."""
    control_type = control.get("type")
    if control_type == "IRCV2Daytimer":
        return irc_v2_text(value)
    if control_type == "IRCDaytimer":
        return irc_text(value)
    details = control.get("details") or {}
    if not details.get("analog"):
        return ((details.get("text") or {}).get("on")) or "on"
    number = _number(value)
    if number is None:
        return None
    unit = unit_from_format("format")(control)
    return f"{number:g} {unit}" if unit else f"{number:g}"


def default_value_text(control: dict, value: object) -> str | None:
    """What a schedule gives outside its entries: the default value, or "off"."""
    details = control.get("details") or {}
    if control.get("type") in ("IRCDaytimer", "IRCV2Daytimer") or details.get("analog"):
        return entry_value_text(control, value)
    return ((details.get("text") or {}).get("off")) or "off"


class DaytimerSchedule(ControlEntity, SensorEntity):
    """The entries of a schedule, by operating mode.

    The state is what the schedule gives now, by name: the value of the
    entry of the current operating mode (state ``mode``, else the weekday)
    that covers this minute, e.g. "Comfort temperature", else the default
    value. The attributes ``schedule`` (per operating mode, e.g.
    ``"06:00-22:00 Comfort temperature"``), ``entries``, ``entry_count`` and
    ``default_value`` show the entries. The Miniserver sends them as a
    daytimer event table (state ``entriesAndDefaultValue``).
    """

    _attr_icon = "mdi:calendar-week"

    def __init__(self, control: dict, mode_names: dict[int, str]) -> None:
        super().__init__(control, key="schedule", suffix="Schedule")
        states = control.get("states") or {}
        self._entries_uuid = states.get("entriesAndDefaultValue")
        self._modes_uuid = states.get("modeList")
        self._mode_uuid = states.get("mode")
        self._mode_names = dict(mode_names)
        self._current_mode: int | None = None
        self._table: dict | None = None
        self._attr_native_value = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The entry that covers "now" changes with the clock.
        self.async_on_remove(async_track_time_interval(self.hass, self._async_tick, dt.timedelta(minutes=1)))

    @callback
    def _async_tick(self, _now: dt.datetime) -> None:
        value = self._current_value()
        if value != self._attr_native_value:
            self._attr_native_value = value
            self.async_write_ha_state()

    async def event_handler(self, e) -> None:
        changed = False
        if self._modes_uuid and self._modes_uuid in e.data:
            names = mode_names_from_list(e.data[self._modes_uuid])
            if names:
                self._mode_names.update(names)
                changed = True
        if self._mode_uuid and self._mode_uuid in e.data:
            mode = _number(e.data[self._mode_uuid])
            self._current_mode = None if mode is None else int(mode)
            changed = True
        if self._entries_uuid and isinstance(e.data.get(self._entries_uuid), dict):
            self._table = e.data[self._entries_uuid]
            changed = True
        if changed:
            self._attr_native_value = self._current_value()
            self.async_write_ha_state()

    def _now_mode(self) -> int:
        return self._current_mode if self._current_mode is not None else weekday_mode(dt_util.now().date())

    def _current_value(self) -> str | None:
        if self._table is None:
            return None
        now = dt_util.now()
        minute = now.hour * 60 + now.minute
        mode = self._now_mode()
        for entry in self._table.get("entries") or []:
            try:
                if int(entry.get("mode")) == mode and int(entry.get("from")) <= minute < int(entry.get("to")):
                    return entry_value_text(self.control, entry.get("value"))
            except (TypeError, ValueError):
                continue
        return default_value_text(self.control, self._table.get("default_value"))

    def _mode_name(self, mode: object) -> str:
        return mode_name(self._mode_names, mode)

    def _extra_attributes(self) -> dict[str, Any]:
        if self._table is None:
            return {}
        entries = []
        schedule: dict[str, list[str]] = {}
        for entry in sorted(self._table.get("entries") or [], key=lambda e: (e.get("mode", 0), e.get("from", 0))):
            mode = self._mode_name(entry.get("mode"))
            value = entry_value_text(self.control, entry.get("value"))
            start, end = _clock(entry.get("from")), _clock(entry.get("to"))
            entries.append({"mode": mode, "from": start, "to": end, "value": value,
                            "needs_activation": bool(entry.get("need_activate"))})
            schedule.setdefault(mode, []).append(f"{start}-{end} {value}" if value else f"{start}-{end}")
        attributes = {"schedule": schedule, "entries": entries, "entry_count": len(entries),
                      "operating_mode": self._mode_name(self._now_mode())}
        if (self.control.get("details") or {}).get("analog") or self.control.get("type") in ("IRCDaytimer", "IRCV2Daytimer"):
            attributes["default_value"] = entry_value_text(self.control, self._table.get("default_value"))
        return attributes


class DaytimerOperatingMode(ControlEntity, SensorEntity):
    """The current operating mode (state ``mode``) by its name.

    The name comes from ``modeList``, the structure's ``operatingModes`` or
    the weekday; the number is the attribute ``mode_id``.
    """

    _attr_icon = "mdi:calendar-today"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, control: dict, mode_names: dict[int, str], enabled: bool) -> None:
        super().__init__(control, key="mode", suffix="Operating mode")
        states = control.get("states") or {}
        self._mode_uuid = states.get("mode")
        self._modes_uuid = states.get("modeList")
        self._mode_names = dict(mode_names)
        self._mode: int | None = None
        self._attr_native_value = None
        self._attr_entity_registry_enabled_default = enabled

    async def event_handler(self, e) -> None:
        changed = False
        if self._modes_uuid and self._modes_uuid in e.data:
            names = mode_names_from_list(e.data[self._modes_uuid])
            if names:
                self._mode_names.update(names)
                changed = True
        if self._mode_uuid and self._mode_uuid in e.data:
            mode = _number(e.data[self._mode_uuid])
            self._mode = None if mode is None else int(mode)
            changed = True
        if changed:
            self._attr_native_value = None if self._mode is None else mode_name(self._mode_names, self._mode)
            self.async_write_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        return {} if self._mode is None else {"mode_id": self._mode}


# The structure file numbers the weekdays 3 (Monday) to 9 (Sunday) (AlarmClock "modes").
FIRST_WEEKDAY_MODE = 3
# ``SetupContext.cache`` key: the coordinator of the operating mode schedule
# (``calendar.py``), or None when there is none.
OPERATING_MODE_SCHEDULE = "operating_mode_schedule"
# The calendar answers for at most this long a range at once.
MAX_RANGE = dt.timedelta(days=400)
# How far ahead the next event is looked for.
LOOKAHEAD_DAYS = 8


def weekday_mode(day: dt.date) -> int:
    return FIRST_WEEKDAY_MODE + day.weekday()


def day_mode(day: dt.date, active: list[int], with_entries: set[int], order: list[int]) -> int:
    """The operating mode whose entries a schedule uses on ``day``.

    ``active``: the modes the operating mode schedule switches on that day.
    The first of them (in ``order``, then by id) that has entries wins;
    otherwise the weekday.
    """
    rank = {mode: index for index, mode in enumerate(order)}
    for mode in sorted(set(active), key=lambda m: (rank.get(m, len(rank)), m)):
        if mode in with_entries:
            return mode
    return weekday_mode(day)


class ScheduleCalendar(ControlEntity, CalendarEntity):
    """A calendar "Schedule" of a control: its entries as events.

    Shared by the schedules (``DaytimerCalendar``) and the alarm clocks
    (``alarm_clock.py``). An event title starts with the name of the
    control, e.g. "Office Heating and Cooling: Comfort temperature", so the
    events of all calendars can be told apart. Subclasses give
    ``_events(first, after_last)``.
    """

    _attr_icon = "mdi:calendar-clock"

    def __init__(self, control: dict, mode_names: dict[int, str], schedule: Any = None) -> None:
        super().__init__(control, key="calendar", suffix="Schedule")
        # The name of the control (its device), without " Schedule".
        self._component = (self.name or "").removesuffix(" Schedule") or "Schedule"
        self._mode_names = dict(mode_names)
        # The coordinator of the operating mode schedule, or None.
        self._schedule = schedule

    def _summary(self, text: str | None) -> str:
        return f"{self._component}: {text}" if text else self._component

    def _mode_name(self, mode: int) -> str:
        return mode_name(self._mode_names, mode)

    def _events(self, first: dt.date, after_last: dt.date) -> list[CalendarEvent]:
        raise NotImplementedError

    def _active_modes(self, first: dt.date, after_last: dt.date) -> dict[dt.date, list[int]]:
        """Per day, the operating modes the operating mode schedule switches on."""
        active: dict[dt.date, list[int]] = {}
        for entry in getattr(self._schedule, "data", None) or []:
            try:
                mode = int(entry.get("operatingMode"))
            except (TypeError, ValueError):
                continue
            for start, end in oms.occurrences(entry, first, after_last):
                day = max(start, first)
                while day < min(end, after_last):
                    active.setdefault(day, []).append(mode)
                    day += dt.timedelta(days=1)
        return active

    @property
    def event(self) -> CalendarEvent | None:
        """The current event, or else the next one."""
        now = dt_util.now()
        today = now.date()
        for event in self._events(today, today + dt.timedelta(days=LOOKAHEAD_DAYS)):
            if event.end > now:
                return event
        return None

    async def async_get_events(self, hass, start_date: dt.datetime, end_date: dt.datetime) -> list[CalendarEvent]:
        end_date = min(end_date, start_date + MAX_RANGE)
        first = dt_util.as_local(start_date).date()
        after_last = dt_util.as_local(end_date).date() + dt.timedelta(days=1)
        return [event for event in self._events(first, after_last) if event.start < end_date and event.end > start_date]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._schedule is not None:
            self.async_on_remove(self._schedule.async_add_listener(self.async_write_ha_state))

    async def async_will_remove_from_hass(self) -> None:
        await super().async_will_remove_from_hass()
        # LoxoneEntity does not call on: the calendar cancels its timers of the
        # next event start and end here.
        await CalendarEntity.async_will_remove_from_hass(self)


class DaytimerCalendar(ScheduleCalendar):
    """The entries of a schedule as events: on each day those of its operating mode."""

    def __init__(self, control: dict, mode_names: dict[int, str], schedule: Any = None) -> None:
        super().__init__(control, mode_names, schedule)
        states = control.get("states") or {}
        self._entries_uuid = states.get("entriesAndDefaultValue")
        self._modes_uuid = states.get("modeList")
        self._mode_uuid = states.get("mode")
        self._order: list[int] = []
        self._current_mode: int | None = None
        self._table: dict | None = None

    async def event_handler(self, e) -> None:
        changed = False
        if self._modes_uuid and self._modes_uuid in e.data:
            names = mode_names_from_list(e.data[self._modes_uuid])
            if names:
                self._mode_names.update(names)
                self._order = mode_order_from_list(e.data[self._modes_uuid])
                changed = True
        if self._mode_uuid and self._mode_uuid in e.data:
            mode = _number(e.data[self._mode_uuid])
            self._current_mode = None if mode is None else int(mode)
            changed = True
        if self._entries_uuid and isinstance(e.data.get(self._entries_uuid), dict):
            self._table = e.data[self._entries_uuid]
            changed = True
        if changed:
            self.async_write_ha_state()

    def _entries(self) -> list[dict]:
        entries = []
        for entry in (self._table or {}).get("entries") or []:
            try:
                mode, start, end = int(entry.get("mode")), int(entry.get("from")), int(entry.get("to"))
            except (TypeError, ValueError):
                continue
            if 0 <= start < end <= 24 * 60:
                entries.append({**entry, "mode": mode, "from": start, "to": end})
        return sorted(entries, key=lambda entry: entry["from"])

    def _events(self, first: dt.date, after_last: dt.date) -> list[CalendarEvent]:
        entries = self._entries()
        if not entries:
            return []
        with_entries = {entry["mode"] for entry in entries}
        active = self._active_modes(first, after_last)
        today = dt_util.now().date()
        events = []
        day = first
        while day < after_last:
            if day == today and self._current_mode is not None:
                mode = self._current_mode
            else:
                mode = day_mode(day, active.get(day, []), with_entries, self._order)
            midnight = dt_util.start_of_local_day(day)
            for entry in entries:
                if entry["mode"] != mode:
                    continue
                details = [f"Operating mode: {self._mode_name(mode)}"]
                if entry.get("need_activate"):
                    details.append("Needs activation")
                events.append(
                    CalendarEvent(
                        start=midnight + dt.timedelta(minutes=entry["from"]),
                        end=midnight + dt.timedelta(minutes=entry["to"]),
                        summary=self._summary(entry_value_text(self.control, entry.get("value"))),
                        description="; ".join(details),
                        uid=f"{self.unique_id}-{day.isoformat()}-{entry['from']}",
                    )
                )
            day += dt.timedelta(days=1)
        return events



def _operating_mode_names(ctx: SetupContext) -> dict[int, str]:
    names = {}
    for key, name in ((ctx.loxconfig or {}).get("operatingModes") or {}).items():
        try:
            names[int(key)] = str(name)
        except (TypeError, ValueError):
            continue
    return names


def _sensors(control: dict, ctx: SetupContext) -> list:
    """The operating mode by name, and the sensor "Schedule"."""
    states = control.get("states") or {}
    names = _operating_mode_names(ctx)
    entities = []
    if states.get("mode"):
        # The room and pool controller schedules: disabled by default.
        entities.append(DaytimerOperatingMode(control, names, enabled=control.get("type") == "Daytimer"))
    if states.get("entriesAndDefaultValue"):
        entities.append(DaytimerSchedule(control, names))
    return entities


def _calendar(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("entriesAndDefaultValue"):
        return []
    return [DaytimerCalendar(control, _operating_mode_names(ctx), ctx.cache.get(OPERATING_MODE_SCHEDULE))]


def _analog(control: dict) -> bool:
    return bool((control.get("details") or {}).get("analog"))


def _specs(control_type: str, enabled: bool) -> dict:
    return {
        "sensors": (
            # The current value of a schedule is what it is for: always enabled.
            _value_spec(control_type, True),
            SensorSpec(key="override", state="override", name="Override remaining",
                       device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS, enabled=enabled),
        ),
        "binary_sensors": (
            BinarySpec(key="", state="value", name="", when=lambda c: not _analog(c), enabled=enabled,
                       icon="mdi:calendar-clock"),
            BinarySpec(key="reset", state="resetActive", name="Reset active", enabled=enabled,
                       category=EntityCategory.DIAGNOSTIC),
            BinarySpec(key="needs-activation", state="needsActivation", name="Needs activation",
                       enabled=enabled),
        ),
        "buttons": (
            ButtonSpec(key="activate", command="pulse", name="Activate", state="needsActivation",
                       enabled=enabled, icon="mdi:play"),
            ButtonSpec(key="stop-override", command="stopOverride", name="Stop override", state="override",
                       enabled=enabled, icon="mdi:timer-off"),
        ),
    }


# The operating mode, and the entries: the sensor and the calendar "Schedule".
_EXTRA = {Platform.SENSOR: _sensors, Platform.CALENDAR: _calendar}

CONTROLS = (
    *spec_controls(("Daytimer",), subcontrols=True, extra=_EXTRA,
                   **_specs("Daytimer", enabled=True)),
    *(definition
      for name in ("IRCDaytimer", "IRCV2Daytimer", "PoolDaytimer")
      for definition in spec_controls((name,), subcontrols=True, extra=_EXTRA,
                                      **_specs(name, enabled=False))),
)
