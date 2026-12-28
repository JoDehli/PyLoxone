"""PV production forecast (PVProductionForecast), structure file 17.3
"PVProductionForecast".

States: ``inputperiod`` (h), ``period``, ``today``, ``tomorrow``, ``after``
(predicted production in kWh), ``ready`` (false when locked or on errors),
``timestamp``, ``cycleFrom``, ``cycleUntil`` (seconds since 2009),
``errorInfo`` (bits: weather service error, internet error). Details:
``maxPower`` (kWp, attribute of the today sensor).

The hourly forecast (``getForecasts``) is a request, not a state, and is not
used.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfTime

from .spec import BinarySpec, SensorSpec, integer, loxone_time, spec_controls


def _forecast(key: str, state: str, name: str, **kw) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.ENERGY,
                      unit=UnitOfEnergy.KILO_WATT_HOUR, icon="mdi:solar-power-variant", **kw)


def _bit(mask: int):
    def is_on(value: Any) -> bool | None:
        bits = integer(value)
        return None if bits is None else bool(bits & mask)

    return is_on


CONTROLS = spec_controls(
    # The structure file documentation writes PVProductionForecast; Miniservers send PvProductionForecast.
    ("PVProductionForecast", "PvProductionForecast"),
    sensors=(
        _forecast("today", "today", "Today",
                  attributes=lambda v, c: {"max_power_kwp": (c.get("details") or {}).get("maxPower")}),
        _forecast("tomorrow", "tomorrow", "Tomorrow"),
        _forecast("after", "after", "Day after tomorrow"),
        _forecast("period", "period", "Next period"),
        SensorSpec(key="input-period", state="inputperiod", name="Period", device_class=SensorDeviceClass.DURATION,
                   unit=UnitOfTime.HOURS, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="timestamp", state="timestamp", name="Forecast time",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="ready", state="ready", name="Ready", category=EntityCategory.DIAGNOSTIC),
        BinarySpec(key="weather-error", state="errorInfo", name="Weather service error", is_on=_bit(2),
                   device_class=BinarySensorDeviceClass.PROBLEM, category=EntityCategory.DIAGNOSTIC),
        BinarySpec(key="internet-error", state="errorInfo", name="Internet error", is_on=_bit(1),
                   device_class=BinarySensorDeviceClass.PROBLEM, category=EntityCategory.DIAGNOSTIC),
    ),
)
