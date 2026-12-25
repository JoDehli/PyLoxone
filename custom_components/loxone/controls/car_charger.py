"""Wallbox Gen. 1 (CarCharger), structure file 17.3 "CarCharger".

States: ``status`` (0 offline, 1 initializing, 2 online), ``charging``,
``connected``, ``chargingFinished``, ``power`` (kW), ``energySession`` (kWh),
``limitMode``, ``currentLimit``, ``minLimit``, ``maxLimit`` (kW),
``chargeDuration`` (s). Commands: ``charge/on``, ``charge/off``,
``limitMode/{0 max limit|1 manual|2 automatic}``, ``limit/{kW}`` (between
``minLimit`` and ``maxLimit``).

The charging limit number follows ``minLimit``/``maxLimit``. The BMW
profiles (``profiles``, ``currentProfile``, ``profile/{n}``) are not
exposed.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfEnergy, UnitOfPower, UnitOfTime

from .base import SetupContext
from .spec import (
    BinarySpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    SpecNumber,
    SwitchSpec,
    mapped,
    number,
    spec_controls,
)

STATUS = {0: "offline", 1: "initializing", 2: "online"}
LIMIT_MODES = {0: "Maximum", 1: "Manual", 2: "Automatic"}

LIMIT = NumberSpec(key="limit", state="currentLimit", name="Charging limit", command="limit/{value}",
                   min=0, max=22, step=0.1, unit=UnitOfPower.KILO_WATT, device_class=NumberDeviceClass.POWER,
                   mode=NumberMode.BOX, icon="mdi:speedometer")


class ChargingLimit(SpecNumber):
    """The charging limit; its range follows ``minLimit`` and ``maxLimit``."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, LIMIT)
        states = control.get("states") or {}
        self._range_uuids = {states.get("minLimit"): "min", states.get("maxLimit"): "max"}
        self._range_uuids.pop(None, None)

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, bound in self._range_uuids.items():
            if uuid in e.data and (value := number(e.data[uuid])) is not None:
                setattr(self, f"_attr_native_{bound}_value", value)
                changed = True
        if changed and not (self._state_uuid and self._state_uuid in e.data):
            self.async_write_ha_state()
        await super().event_handler(e)


def _limit(control: dict, ctx: SetupContext) -> list[Any]:
    if not (control.get("states") or {}).get("currentLimit"):
        return []
    return [ChargingLimit(control)]


CONTROLS = spec_controls(
    ("CarCharger",),
    sensors=(
        SensorSpec(key="", state="status", name="", device_class=SensorDeviceClass.ENUM,
                   options=tuple(STATUS.values()), value=mapped(STATUS), icon="mdi:ev-station"),
        SensorSpec(key="power", state="power", name="Power", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="energy-session", state="energySession", name="Session energy",
                   device_class=SensorDeviceClass.ENERGY, unit=UnitOfEnergy.KILO_WATT_HOUR,
                   state_class=SensorStateClass.TOTAL),
        SensorSpec(key="charge-duration", state="chargeDuration", name="Charging time",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="min-limit", state="minLimit", name="Minimum limit", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="max-limit", state="maxLimit", name="Maximum limit", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="connected", state="connected", name="Connected", device_class=BinarySensorDeviceClass.PLUG),
        BinarySpec(key="charging", state="charging", name="Charging",
                   device_class=BinarySensorDeviceClass.BATTERY_CHARGING),
        BinarySpec(key="finished", state="chargingFinished", name="Charging finished", icon="mdi:battery-check"),
    ),
    switches=(
        SwitchSpec(key="charge", state="charging", name="Charge", on="charge/on", off="charge/off",
                   icon="mdi:ev-plug-type2"),
    ),
    selects=(
        SelectSpec(key="limit-mode", state="limitMode", name="Limit mode", command="limitMode/{value}",
                   options=LIMIT_MODES, icon="mdi:tune"),
    ),
    extra={Platform.NUMBER: _limit},
)
