"""Energy monitor (Fronius), structure file 17.3 "Fronius".

States: production (``prodCurr`` kW; ``prodCurrDay``, ``prodCurrMonth``,
``prodCurrYear``, ``prodTotal`` kWh), consumption (``consCurr`` kW,
``consCurrDay`` kWh), ``gridCurr`` (kW, negative = export), ``batteryCurr``
(kW, negative = charging), ``stateOfCharge`` (%), earnings (``earningsDay``,
``earningsMonth``, ``earningsYear``, ``earningsTotal``), ``priceDelivery``,
``priceConsumption``, ``co2Factor``, ``generatorType`` (0 Fronius, 1 inputs,
2 Kostal), ``mode`` (bitmask of available sources), ``online`` (0 online,
1 offline). No commands.

The month and year counters restart, so they are ``total`` (not
``total_increasing``); ``prodTotal`` only grows.
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfPower

from .spec import BinarySpec, SensorSpec, integer, mapped, spec_controls

GENERATOR = {0: "fronius", 1: "inputs", 2: "kostal"}


def _power(key, state, name):
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.POWER,
                      unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT)


def _energy(key, state, name, state_class=SensorStateClass.TOTAL):
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.ENERGY,
                      unit=UnitOfEnergy.KILO_WATT_HOUR, state_class=state_class)


def _money(key, state, name):
    return SensorSpec(key=key, state=state, name=name, state_class=SensorStateClass.TOTAL, icon="mdi:cash")


CONTROLS = spec_controls(
    ("Fronius",),
    sensors=(
        _power("production-power", "prodCurr", "Production power"),
        _energy("production-day", "prodCurrDay", "Production today"),
        _energy("production-month", "prodCurrMonth", "Production this month"),
        _energy("production-year", "prodCurrYear", "Production this year"),
        _energy("production-total", "prodTotal", "Production total", SensorStateClass.TOTAL_INCREASING),
        _power("consumption-power", "consCurr", "Consumption power"),
        _energy("consumption-day", "consCurrDay", "Consumption today"),
        _power("grid-power", "gridCurr", "Grid power"),
        _power("battery-power", "batteryCurr", "Battery power"),
        SensorSpec(key="battery-soc", state="stateOfCharge", name="Battery state of charge",
                   device_class=SensorDeviceClass.BATTERY, unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
        _money("earnings-day", "earningsDay", "Earnings today"),
        _money("earnings-month", "earningsMonth", "Earnings this month"),
        _money("earnings-year", "earningsYear", "Earnings this year"),
        _money("earnings-total", "earningsTotal", "Earnings total"),
        SensorSpec(key="price-delivery", state="priceDelivery", name="Delivery price",
                   category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="price-consumption", state="priceConsumption", name="Consumption price",
                   category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="co2-factor", state="co2Factor", name="CO2 factor", unit="kg/kWh",
                   category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="generator-type", state="generatorType", name="Data source",
                   device_class=SensorDeviceClass.ENUM, options=tuple(GENERATOR.values()), value=mapped(GENERATOR),
                   category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="online", state="online", name="Online", device_class=BinarySensorDeviceClass.CONNECTIVITY,
                   is_on=lambda v: None if integer(v) is None else integer(v) == 0,
                   category=EntityCategory.DIAGNOSTIC),
    ),
)
