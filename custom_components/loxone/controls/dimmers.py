# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Top-level dimmers (Dimmer, EIBDimmer).

Dimmers that belong to a light controller are still created by light.py from
the controller's subControls. Only the standalone blocks are described here.
The entity classes stay in lights/dimmer.py.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _dimmer(control: dict, ctx: SetupContext) -> list:
    from ..lights.dimmer import EIBDimmer, LoxoneDimmer

    cls = EIBDimmer if control["type"] == "EIBDimmer" else LoxoneDimmer
    return [cls({**control, "async_add_devices": ctx.async_add_entities})]


CONTROLS = (
    ControlDef(types=("Dimmer", "EIBDimmer"), platform=Platform.LIGHT, factory=_dimmer),
)
