"""Daytimer (Schedule block, structure file spec V17).

Details: ``analog`` (analog or digital output), ``text.on`` / ``text.off``
(digital) and ``format`` (analog). States: ``modeList``, ``mode``,
``override`` (remaining seconds), ``value``, ``entriesAndDefaultValue``
(a binary daytimer table, not used here), ``resetActive``,
``needsActivation``. Commands used: ``pulse``,
``startOverride/{value}/{seconds}``, ``stopOverride``.

The main entity is a sensor with the current output value. Overrides are
entity services (registered in ``sensor.py``), ``pulse`` is a button.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import Platform

from ..const import SUPPORT_DAYTIMER_OVERRIDE
from ..helpers import clean_unit
from .base import ControlDef, ControlEntity, SetupContext

# modeList: 0:mode=0;name=\"Feiertag\",1:mode=1;name=\"Urlaub\"
_MODE_RE = re.compile(r'(\d+):mode=(-?\d+);name=\\?"((?:[^"\\]|\\.)*?)\\?"')


def parse_mode_list(text: Any) -> dict[int, str]:
    """Mode id -> name from the proprietary ``modeList`` format."""
    if not isinstance(text, str):
        return {}
    return {int(mode): name for _index, mode, name in _MODE_RE.findall(text)}


def _number(value: Any) -> float | None:
    """A number, or None for anything that is not one."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class LoxoneDaytimerSensor(ControlEntity, SensorEntity):
    """The daytimer's output value with mode and override as attributes."""

    _attr_supported_features = SUPPORT_DAYTIMER_OVERRIDE

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:calendar-clock")
        self._state_names = {uuid: name for name, uuid in (control.get("states") or {}).items()}
        self._values: dict[str, float | None] = {}
        self._modes: dict[int, str] = {}
        self.analog = bool(self.details.get("analog"))
        self._attr_native_value = None
        if self.analog:
            self._attr_native_unit_of_measurement = clean_unit(self.details.get("format") or "") or None
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["off", "on"]

    async def event_handler(self, e) -> None:
        changed = False
        for uuid in self._state_names.keys() & e.data.keys():
            name, raw = self._state_names[uuid], e.data[uuid]
            if name == "modeList":
                self._modes = parse_mode_list(raw)
            elif name in ("value", "mode", "override", "resetActive", "needsActivation"):
                self._values[name] = _number(raw)
            else:
                continue
            changed = True
        if changed:
            value = self._values.get("value")
            if self.analog or value is None:
                self._attr_native_value = value
            else:
                self._attr_native_value = "on" if value else "off"
            self.async_schedule_update_ha_state()

    def _flag(self, name: str) -> bool | None:
        value = self._values.get(name)
        return None if value is None else bool(value)

    def _extra_attributes(self) -> dict[str, Any]:
        mode = self._values.get("mode")
        mode_id = None if mode is None else int(mode)
        attributes: dict[str, Any] = {
            "analog": self.analog,
            "mode_id": mode_id,
            "mode": self._modes.get(mode_id),
            "override_active": self._flag("override"),
            "override_remaining": self._values.get("override"),
            "reset_active": self._flag("resetActive"),
            "needs_activation": self._flag("needsActivation"),
        }
        value = self._values.get("value")
        if not self.analog and value is not None:
            attributes["value_text"] = (self.details.get("text") or {}).get("on" if value else "off")
        return attributes

    async def async_start_override(self, value: float, duration: timedelta) -> None:
        """Override the output with ``value`` for ``duration``."""
        number = f"{value:.10g}" if self.analog else str(int(bool(value)))
        self.send(f"startOverride/{number}/{int(duration.total_seconds())}")

    async def async_stop_override(self) -> None:
        self.send("stopOverride")


class LoxoneDaytimerActivateButton(ControlEntity, ButtonEntity):
    """Activates an entry of a daytimer that needs activation."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="cmd-pulse", suffix="Activate", icon="mdi:play-circle-outline")

    async def async_press(self) -> None:
        self.send("pulse")


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneDaytimerSensor(control)] if (control.get("states") or {}).get("value") else []


def _button(control: dict, ctx: SetupContext) -> list:
    # Only offered when the daytimer has the needsActivation state at all.
    return [LoxoneDaytimerActivateButton(control)] if (control.get("states") or {}).get("needsActivation") else []


CONTROLS = (
    ControlDef(types=("Daytimer",), platform=Platform.SENSOR, factory=_sensor),
    ControlDef(types=("Daytimer",), platform=Platform.BUTTON, factory=_button),
)
