"""Mixing valve controller (Heatmixer), structure file 17.3 "Heatmixer".

States: ``tempTarget`` (the temperature the controller aims for) and
``tempActual`` (the sensor at the input). No commands. The block has no
format, so the unit is the Miniserver's temperature unit.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform

from .base import SetupContext
from .spec import SensorSpec, SpecSensor, build_spec_entities, spec_controls, temperature_unit


def _sensors(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)
    specs = [
        SensorSpec(key="", state="tempActual", name="", device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                   state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="target", state="tempTarget", name="Target temperature",
                   device_class=SensorDeviceClass.TEMPERATURE, unit=unit, state_class=SensorStateClass.MEASUREMENT),
    ]
    return build_spec_entities(control, specs, SpecSensor)


CONTROLS = spec_controls(("Heatmixer",), extra={Platform.SENSOR: _sensors})
