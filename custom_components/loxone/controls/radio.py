"""Radio blocks (one output selected at a time), shown as a select entity.

The entity is built in select.py (radio_entities); this module only registers it.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _radio(control: dict, ctx: SetupContext) -> list:
    from ..select import radio_entities

    return radio_entities(control)


def _light_controller_v1(control: dict, ctx: SetupContext) -> list:
    from ..select import light_controller_v1_entities

    return light_controller_v1_entities(control)


CONTROLS = (
    ControlDef(types=("Radio",), platform=Platform.SELECT, factory=_radio),
    # The scene selection of a LightController V1: also a select of numbered
    # options, built in select.py.
    ControlDef(types=("LightController",), platform=Platform.SELECT, factory=_light_controller_v1),
)
