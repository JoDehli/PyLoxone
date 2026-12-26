"""Top-level dimmers (Dimmer, EIBDimmer), structure file 17.3 "Dimmer".

Dimmers that belong to a light controller are still created by light.py from
the controller's subControls. Only the standalone blocks are described here.
The entity classes stay in lights/dimmer.py.

The light: ``on`` (the last position), ``off``, ``{pos}`` (the brightness
as 0-100; the Miniserver keeps it between ``min`` and ``max``); attributes
``position``, ``min``, ``max``, ``step``. On the dimmer's device also the
number "Position" (``{pos}``, 0-100) and the
diagnostic sensors "Minimum position", "Maximum position" and "Step". The
EIBDimmer is not in the structure file; it gets what its states allow.
"""

from __future__ import annotations

from homeassistant.components.number import NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, Platform

from .base import ControlDef, SetupContext
from .spec import NumberSpec, SensorSpec, SpecNumber, SpecSensor, build_spec_entities, number, spec_controls

_DIAG = {"category": EntityCategory.DIAGNOSTIC}

SENSORS = (
    SensorSpec(key="min", state="min", name="Minimum position", unit=PERCENTAGE, value=number, **_DIAG),
    SensorSpec(key="max", state="max", name="Maximum position", unit=PERCENTAGE, value=number, **_DIAG),
    SensorSpec(key="step", state="step", name="Step", unit=PERCENTAGE, value=number, **_DIAG),
)
NUMBERS = (
    NumberSpec(key="position", state="position", name="Position", command="{value}", min=0, max=100, step=1,
               unit=PERCENTAGE, mode=NumberMode.SLIDER, icon="mdi:brightness-percent"),
)


def _with_light_model(control: dict) -> dict:
    # The light gives both dimmer types the device model "Dimmer"; the
    # platforms are set up in parallel, so all entities must use it.
    return {**control, "device_model": "Dimmer"}


def _sensors(control: dict, ctx: SetupContext) -> list:
    return build_spec_entities(_with_light_model(control), SENSORS, SpecSensor)


def _numbers(control: dict, ctx: SetupContext) -> list:
    return build_spec_entities(_with_light_model(control), NUMBERS, SpecNumber)


def _dimmer(control: dict, ctx: SetupContext) -> list:
    from ..lights.dimmer import EIBDimmer, LoxoneDimmer

    cls = EIBDimmer if control["type"] == "EIBDimmer" else LoxoneDimmer
    return [cls({**control, "async_add_devices": ctx.async_add_entities})]


CONTROLS = (
    ControlDef(types=("Dimmer", "EIBDimmer"), platform=Platform.LIGHT, factory=_dimmer),
) + spec_controls(
    ("Dimmer", "EIBDimmer"),
    extra={Platform.SENSOR: _sensors, Platform.NUMBER: _numbers},
)
