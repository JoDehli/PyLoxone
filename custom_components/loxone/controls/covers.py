"""Blinds, gates and windows (Jalousie, Gate, Window).

Single-platform loop moved from cover.py. The entity classes stay there.

A Gate also gets, on its device (structure file 17.3): the binary sensors
Opening prevented (``preventOpen``) and Closing prevented
(``preventClose``), and the buttons Force open (``forceOpen``, since 12.1:
stops a moving gate, then opens it), Force close (``forceClose``) and
Partially open (``PartiallyOpen``, since 14.2). ``getState`` is a request
for the direction and position, which the states already give.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext
from .spec import BinarySpec, ButtonSpec, spec_controls


def _cover(control: dict, ctx: SetupContext) -> list:
    from ..cover import LoxoneGate, LoxoneJalousie, LoxoneWindow

    cls = {"Gate": LoxoneGate, "Window": LoxoneWindow}.get(control["type"], LoxoneJalousie)
    return [cls(control, hass=ctx.hass)]


CONTROLS = (
    ControlDef(types=("Jalousie", "Gate", "Window"), platform=Platform.COVER, factory=_cover),
) + spec_controls(
    ("Gate",),
    binary_sensors=(
        BinarySpec(key="prevent-open", state="preventOpen", name="Opening prevented", icon="mdi:gate-alert"),
        BinarySpec(key="prevent-close", state="preventClose", name="Closing prevented", icon="mdi:gate-alert"),
    ),
    buttons=(
        ButtonSpec(key="force-open", command="forceOpen", name="Force open", icon="mdi:gate-open"),
        ButtonSpec(key="force-close", command="forceClose", name="Force close", icon="mdi:gate"),
        ButtonSpec(key="partially-open", command="PartiallyOpen", name="Partially open", icon="mdi:gate-arrow-right"),
    ),
)
