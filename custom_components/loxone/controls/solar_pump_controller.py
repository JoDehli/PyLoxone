"""Thermal solar controller (SolarPumpController), structure file 17.3
"SolarPumpController".

Details: ``buffers`` (``[{"name": "Buffer 1"}, ...]``). States:
``bufferTemp0`` ... ``bufferTemp4`` and ``bufferState0`` ... ``bufferState4``
(0 waiting, 1 heating, 2 cooling, 3 OK), ``collectorTemp``,
``logicOverride``, ``heatOverload``. No commands. Temperatures use the
Miniserver's unit; buffers are named after the ``buffers`` detail.
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform

from .base import SetupContext
from .spec import BinarySpec, SensorSpec, SpecSensor, build_spec_entities, mapped, spec_controls, temperature_unit

BUFFER_STATE = {0: "waiting", 1: "heating", 2: "cooling", 3: "ok"}


def _sensors(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)
    buffers = (control.get("details") or {}).get("buffers") or []
    specs = [SensorSpec(key="collector", state="collectorTemp", name="Collector temperature",
                        device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                        state_class=SensorStateClass.MEASUREMENT, icon="mdi:solar-panel")]
    for n in range(5):
        buffer = buffers[n] if n < len(buffers) and isinstance(buffers[n], dict) else {}
        label = buffer.get("name") or f"Buffer {n + 1}"
        specs.append(SensorSpec(key=f"buffer-{n}-temp", state=f"bufferTemp{n}", name=f"{label} temperature",
                                device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                                state_class=SensorStateClass.MEASUREMENT))
        specs.append(SensorSpec(key=f"buffer-{n}-state", state=f"bufferState{n}", name=f"{label} state",
                                device_class=SensorDeviceClass.ENUM, options=tuple(BUFFER_STATE.values()),
                                value=mapped(BUFFER_STATE)))
    return build_spec_entities(control, specs, SpecSensor)


CONTROLS = spec_controls(
    ("SolarPumpController",),
    binary_sensors=(
        BinarySpec(key="logic-override", state="logicOverride", name="Overridden by logic", icon="mdi:link-variant"),
        BinarySpec(key="heat-overload", state="heatOverload", name="Heat overload",
                   device_class=BinarySensorDeviceClass.PROBLEM),
    ),
    extra={Platform.SENSOR: _sensors},
)
