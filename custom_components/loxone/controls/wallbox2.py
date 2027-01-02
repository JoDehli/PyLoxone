# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Wallbox Gen. 2 (Wallbox2): switch, select, number and binary sensors per wallbox.

The per-control builders and the entity classes stay in wallbox2.py; the
factories import them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _switch(control: dict, ctx: SetupContext) -> list:
    from ..wallbox2 import switches_for

    return switches_for(control, (ctx.loxconfig.get("msInfo") or {}).get("currency"))


def _select(control: dict, ctx: SetupContext) -> list:
    from ..wallbox2 import selects_for

    return selects_for(control)


def _number(control: dict, ctx: SetupContext) -> list:
    from ..wallbox2 import numbers_for

    return numbers_for(control)


def _binary_sensor(control: dict, ctx: SetupContext) -> list:
    from ..wallbox2 import binary_sensors_for

    return binary_sensors_for(control)


CONTROLS = (
    ControlDef(types=("Wallbox2",), platform=Platform.SWITCH, factory=_switch),
    ControlDef(types=("Wallbox2",), platform=Platform.SELECT, factory=_select),
    ControlDef(types=("Wallbox2",), platform=Platform.NUMBER, factory=_number),
    ControlDef(types=("Wallbox2",), platform=Platform.BINARY_SENSOR, factory=_binary_sensor),
)
