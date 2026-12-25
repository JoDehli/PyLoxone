"""Intercom (V1): one switch per sub-control, named "<intercom> - <sub-control>".

Each output gets a device with its own type below the Intercom's device.

The entity class stays in switch.py; the factory imports it lazily.
IntercomV2 is handled separately (intercom/ package).
"""

from __future__ import annotations

from homeassistant.const import Platform

from ..helpers import add_room_and_cat_to_value_values
from .base import ControlDef, SetupContext, sub_control


def _intercom(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneIntercomSubControl

    entities = []
    if "subControls" in control:
        for sub_name in control["subControls"]:
            subcontrol = control["subControls"][sub_name]
            sub = add_room_and_cat_to_value_values(ctx.loxconfig, subcontrol)
            sub.update({"name": "{} - {}".format(control["name"], subcontrol["name"])})
            # Below the Intercom's device; the name already starts with it.
            sub = sub_control(sub, add_room_and_cat_to_value_values(ctx.loxconfig, control))
            entities.append(LoxoneIntercomSubControl(sub))
    return entities


CONTROLS = (
    ControlDef(types=("Intercom",), platform=Platform.SWITCH, factory=_intercom),
)
