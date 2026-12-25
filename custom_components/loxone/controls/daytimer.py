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

The entries (state ``entriesAndDefaultValue``, a daytimer event table) are
shown by the sensor "Schedule": the number of entries, with the entries per
operating mode as attributes. Mode names come from ``modeList`` or the
structure's ``operatingModes``.

Not exposed: editing entries (``set``), ``startOverride``, ``default``.
"""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import ControlEntity, SetupContext

from .spec import BinarySpec, ButtonSpec, SensorSpec, integer, spec_controls, unit_from_format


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


class DaytimerSchedule(ControlEntity, SensorEntity):
    """The entries of a schedule, by operating mode.

    The state is the number of entries; the attributes ``schedule`` (per
    operating mode, e.g. ``"06:00-22:00 Comfort temperature"``), ``entries``
    and ``default_value`` show them. The Miniserver sends the entries as a
    daytimer event table (state ``entriesAndDefaultValue``).
    """

    _attr_icon = "mdi:calendar-week"

    def __init__(self, control: dict, mode_names: dict[int, str]) -> None:
        super().__init__(control, key="schedule", suffix="Schedule")
        states = control.get("states") or {}
        self._entries_uuid = states.get("entriesAndDefaultValue")
        self._modes_uuid = states.get("modeList")
        self._mode_names = dict(mode_names)
        self._table: dict | None = None
        self._attr_native_value = None

    async def event_handler(self, e) -> None:
        changed = False
        if self._modes_uuid and self._modes_uuid in e.data:
            names = mode_names_from_list(e.data[self._modes_uuid])
            if names:
                self._mode_names.update(names)
                changed = True
        if self._entries_uuid and isinstance(e.data.get(self._entries_uuid), dict):
            self._table = e.data[self._entries_uuid]
            self._attr_native_value = len(self._table.get("entries") or [])
            changed = True
        if changed:
            self.async_write_ha_state()

    def _mode_name(self, mode: object) -> str:
        try:
            mode = int(mode)
        except (TypeError, ValueError):
            return str(mode)
        return self._mode_names.get(mode, f"Mode {mode}")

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
        attributes = {"schedule": schedule, "entries": entries}
        if (self.control.get("details") or {}).get("analog") or self.control.get("type") in ("IRCDaytimer", "IRCV2Daytimer"):
            attributes["default_value"] = entry_value_text(self.control, self._table.get("default_value"))
        return attributes


def _schedule(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("entriesAndDefaultValue"):
        return []
    names = {}
    for key, name in ((ctx.loxconfig or {}).get("operatingModes") or {}).items():
        try:
            names[int(key)] = str(name)
        except (TypeError, ValueError):
            continue
    return [DaytimerSchedule(control, names)]


def _analog(control: dict) -> bool:
    return bool((control.get("details") or {}).get("analog"))


def _specs(control_type: str, enabled: bool) -> dict:
    return {
        "sensors": (
            # The current value of a schedule is what it is for: always enabled.
            _value_spec(control_type, True),
            SensorSpec(key="mode", state="mode", name="Operating mode", value=integer, enabled=enabled,
                       category=EntityCategory.DIAGNOSTIC),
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


CONTROLS = (
    *spec_controls(("Daytimer",), subcontrols=True, extra={Platform.SENSOR: _schedule},
                   **_specs("Daytimer", enabled=True)),
    *(definition
      for name in ("IRCDaytimer", "IRCV2Daytimer", "PoolDaytimer")
      for definition in spec_controls((name,), subcontrols=True, extra={Platform.SENSOR: _schedule},
                                      **_specs(name, enabled=False))),
)
