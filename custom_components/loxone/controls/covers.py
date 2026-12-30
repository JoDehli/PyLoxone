# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Blinds, gates and windows (Jalousie, Gate, Window).

Single-platform loop moved from cover.py. The entity classes stay there.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


# The Loxone web interface offers "partially open" for gates from here on.
GATE_PARTIALLY_OPEN_VERSION = (14, 2, 6, 12)


def _can_open_partially(loxconfig: dict) -> bool:
    try:
        version = tuple(int(part) for part in loxconfig.get("softwareVersion") or ())
    except (TypeError, ValueError):
        return False
    return version >= GATE_PARTIALLY_OPEN_VERSION


def _cover(control: dict, ctx: SetupContext) -> list:
    from ..cover import LoxoneGate, LoxoneJalousie, LoxoneWindow

    if control["type"] == "Gate":
        return [LoxoneGate(control, hass=ctx.hass, partially_open=_can_open_partially(ctx.loxconfig))]
    cls = {"Window": LoxoneWindow}.get(control["type"], LoxoneJalousie)
    return [cls(control, hass=ctx.hass)]


CONTROLS = (
    ControlDef(types=("Jalousie", "Gate", "Window"), platform=Platform.COVER, factory=_cover),
)
