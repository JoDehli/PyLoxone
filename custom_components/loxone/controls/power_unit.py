"""Power supply & backup (PowerUnit), structure file 17.3 "PowerUnit".

Details: ``Outputs`` (name per output, "East (1)"; empty = unused),
``supplyMode``, ``meterRefs``. States: ``outputPower`` (kW), ``CP1`` ...
``CP7`` (kW per output), ``fuse`` (bitmask of tripped fuses, "Bit 1: Fuse for
Output 1"), ``supplyTimeRemaining`` (unix time, end of supply in backup
mode, 0 = unknown), ``batteryStateOfCharge`` (%), ``deviceInfo`` (bitmask,
"Bit 1: Backup-Mode active" ... "Bit 10: Device is overheating").

The spec numbers the bits from 1; bit ``n`` is read as ``1 << (n - 1)``
(not verified on a device). Unused outputs (empty name) get no entities.
Its Tracker sub-control is built by the Tracker definition. No commands.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfPower

from .base import SetupContext
from .spec import (
    BinarySpec,
    SensorSpec,
    SpecBinarySensor,
    SpecSensor,
    build_spec_entities,
    integer,
    spec_controls,
    unix_time,
)

PROBLEM = BinarySensorDeviceClass.PROBLEM
DEVICE_INFO = (
    # (bit, key, name, device class, diagnostic)
    (1, "backup-mode", "Backup mode", None, False),
    (2, "overcurrent", "Overcurrent", PROBLEM, False),
    (3, "battery-missing", "Battery missing", PROBLEM, True),
    (4, "battery-empty", "Battery empty", BinarySensorDeviceClass.BATTERY, False),
    (5, "battery-test", "Battery test active", None, True),
    (6, "battery-test-finished", "Battery test finished", None, True),
    (7, "battery-service", "Battery needs service", PROBLEM, True),
    (8, "battery-defective", "Battery defective", PROBLEM, True),
    (9, "battery-test-ok", "Battery test OK", None, True),
    (10, "overheating", "Overheating", BinarySensorDeviceClass.HEAT, False),
)


def bit(n: int):
    """``is_on`` for spec bit ``n`` (numbered from 1)."""

    def is_on(value: Any) -> bool | None:
        bits = integer(value)
        return None if bits is None else bool(bits & (1 << (n - 1)))

    return is_on


def outputs(control: dict) -> list[tuple[int, str]]:
    names = (control.get("details") or {}).get("Outputs") or []
    return [(index + 1, str(name)) for index, name in enumerate(names) if name]


def _sensors(control: dict, ctx: SetupContext) -> list:
    specs = [
        SensorSpec(key="", state="outputPower", name="", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT, icon="mdi:power-plug-battery"),
        SensorSpec(key="battery", state="batteryStateOfCharge", name="Battery", device_class=SensorDeviceClass.BATTERY,
                   unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="supply-end", state="supplyTimeRemaining", name="Backup supply until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=unix_time),
    ]
    for output, name in outputs(control):
        specs.append(SensorSpec(key=f"output-{output}", state=f"CP{output}", name=name,
                                device_class=SensorDeviceClass.POWER, unit=UnitOfPower.KILO_WATT,
                                state_class=SensorStateClass.MEASUREMENT))
    return build_spec_entities(control, specs, SpecSensor)


def _binary_sensors(control: dict, ctx: SetupContext) -> list:
    specs = [
        BinarySpec(key=key, state="deviceInfo", name=name, device_class=device_class, is_on=bit(n),
                   category=EntityCategory.DIAGNOSTIC if diagnostic else None)
        for n, key, name, device_class, diagnostic in DEVICE_INFO
    ]
    for output, name in outputs(control):
        specs.append(BinarySpec(key=f"fuse-{output}", state="fuse", name=f"{name} fuse tripped", device_class=PROBLEM,
                                is_on=bit(output)))
    return build_spec_entities(control, specs, SpecBinarySensor)


CONTROLS = spec_controls(("PowerUnit",), extra={Platform.SENSOR: _sensors, Platform.BINARY_SENSOR: _binary_sensors})
