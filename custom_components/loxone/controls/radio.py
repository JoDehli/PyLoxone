# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Radio blocks (one output selected at a time), shown as a select entity.

The entity is built in select.py (radio_entities); this module only registers it.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _radio(control: dict, ctx: SetupContext) -> list:
    from ..select import radio_entities

    return radio_entities(control)


CONTROLS = (
    ControlDef(types=("Radio",), platform=Platform.SELECT, factory=_radio),
)
