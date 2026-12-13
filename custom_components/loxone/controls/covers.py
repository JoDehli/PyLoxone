"""Blinds, gates and windows (Jalousie, Gate, Window).

Single-platform loop moved from cover.py. The entity classes stay there.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _cover(control: dict, ctx: SetupContext) -> list:
    from ..cover import LoxoneGate, LoxoneJalousie, LoxoneWindow

    if control["type"] == "Gate":
        return [LoxoneGate(control, hass=ctx.hass)]
    # Window and Jalousie still take the legacy keyword form.
    classes = {"Window": LoxoneWindow}
    cls = classes.get(control["type"], LoxoneJalousie)
    return [cls(**{**control, "hass": ctx.hass})]


CONTROLS = (
    ControlDef(types=("Jalousie", "Gate", "Window"), platform=Platform.COVER, factory=_cover),
)
