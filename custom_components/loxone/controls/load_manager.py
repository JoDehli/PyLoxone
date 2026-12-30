# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Load managers (LoadManager): sensors and binary sensors per load.

The entity classes and the per-control builders stay in load_manager.py; the
factories import them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _sensors(control: dict, ctx: SetupContext) -> list:
    from ..load_manager import sensors_for

    return sensors_for(control)


def _binary_sensors(control: dict, ctx: SetupContext) -> list:
    from ..load_manager import binary_sensors_for

    return binary_sensors_for(control)


CONTROLS = (
    ControlDef(types=("LoadManager",), platform=Platform.SENSOR, factory=_sensors),
    ControlDef(types=("LoadManager",), platform=Platform.BINARY_SENSOR, factory=_binary_sensors),
)
