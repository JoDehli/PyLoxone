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

Not exposed: editing entries (``set``), ``startOverride``, ``default``; the
``entriesAndDefaultValue`` and ``modeList`` states.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTime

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
    *spec_controls(("Daytimer",), subcontrols=True, **_specs("Daytimer", enabled=True)),
    *(definition
      for name in ("IRCDaytimer", "IRCV2Daytimer", "PoolDaytimer")
      for definition in spec_controls((name,), subcontrols=True, **_specs(name, enabled=False))),
)
