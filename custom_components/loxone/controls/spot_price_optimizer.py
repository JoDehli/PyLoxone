"""Spot price optimizer (SpotPriceOptimizer), structure file 17.3
"SpotPriceOptimizer".

Details: ``format`` (unit of the price, e.g. ``%.3f€/kWh``). States:
``active`` (output on), ``current`` (price), ``demand``, ``period``,
``minRuntime`` (parameters), ``manualMax``, ``forecastsTimestamp`` (the
diagnostic sensor "Forecast time"; "timestamp", read as seconds since 2009
like the others, unverified), ``cycleFrom``, ``cycleUntil`` (seconds since
2009).

Commands used: ``cancel``, ``start/{demand h}/{period h}``. The start button
uses the current ``demand`` and ``period`` parameters (0 for a demand set by
logic, as the spec asks). The forecasts (``getForecasts``,
``getCheapestForecasts``) are requests and not used.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import SetupContext
from .spec import (
    BinarySpec,
    ButtonSpec,
    SensorSpec,
    SpecButton,
    format_value,
    loxone_time,
    number,
    spec_controls,
    unit_from_format,
)


class StartButton(SpecButton):
    """``start/{demand}/{period}`` with the current parameters."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, ButtonSpec(key="start", command="start", name="Start cycle", icon="mdi:play"))
        states = control.get("states") or {}
        self._uuids = {states.get("demand"): "demand", states.get("period"): "period"}
        self._uuids.pop(None, None)
        self._values: dict[str, float] = {}
        self._demand_by_logic = bool((control.get("details") or {}).get("demandByLogic"))

    async def event_handler(self, e) -> None:
        for uuid, name in self._uuids.items():
            if uuid in e.data and (value := number(e.data[uuid])) is not None:
                self._values[name] = value

    async def async_press(self) -> None:
        demand = 0 if self._demand_by_logic else self._values.get("demand", 0)
        self.send(f"start/{format_value(demand)}/{format_value(self._values.get('period', 0))}")


def _start(control: dict, ctx: SetupContext) -> list[Any]:
    states = control.get("states") or {}
    return [StartButton(control)] if states.get("period") else []


def _hours(key, state, name):
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.DURATION,
                      unit=UnitOfTime.HOURS, category=EntityCategory.DIAGNOSTIC)


CONTROLS = spec_controls(
    ("SpotPriceOptimizer",),
    binary_sensors=(BinarySpec(key="", state="active", name="", icon="mdi:cash-clock"),),
    sensors=(
        SensorSpec(key="price", state="current", name="Current price", unit_fn=unit_from_format("format"),
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:cash"),
        SensorSpec(key="manual-max", state="manualMax", name="Maximum price", unit_fn=unit_from_format("format"),
                   category=EntityCategory.DIAGNOSTIC),
        _hours("demand", "demand", "Demand"),
        _hours("period", "period", "Period"),
        _hours("min-runtime", "minRuntime", "Minimum runtime"),
        SensorSpec(key="cycle-from", state="cycleFrom", name="Cycle start", device_class=SensorDeviceClass.TIMESTAMP,
                   value=loxone_time),
        SensorSpec(key="cycle-until", state="cycleUntil", name="Cycle end", device_class=SensorDeviceClass.TIMESTAMP,
                   value=loxone_time),
        SensorSpec(key="forecasts-time", state="forecastsTimestamp", name="Forecast time",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, category=EntityCategory.DIAGNOSTIC),
    ),
    buttons=(ButtonSpec(key="cancel", command="cancel", name="Cancel cycle", icon="mdi:stop"),),
    extra={Platform.BUTTON: _start},
)
