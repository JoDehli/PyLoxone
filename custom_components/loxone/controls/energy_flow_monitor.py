# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Energy flow monitor (EFM): one sensor, everything else as attributes.

The entity class stays in energy_flow_monitor.py; the factory imports it lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _sensor(control: dict, ctx: SetupContext) -> list:
    from ..energy_flow_monitor import LoxoneEnergyFlowMonitor

    return [LoxoneEnergyFlowMonitor(control)]


CONTROLS = (
    # Miniservers send "EFM"; the structure file documentation and the Loxone
    # app also know "EnergyFlowMonitor".
    ControlDef(types=("EFM", "EnergyFlowMonitor"), platform=Platform.SENSOR, factory=_sensor),
)
