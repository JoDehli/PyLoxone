"""Light controllers (LightControllerV2) and their sub-controls.

One LightControllerV2 yields its controller entity plus the switch, dimmer and
colour-picker sub-controls (the latter only if the option asks for them, see
``generate_lightcontroller_subcontrols``). Its presence switch is on SWITCH.
The entity classes stay in lights/ and switch.py; the factories import them
lazily.
"""

from __future__ import annotations

import logging

from homeassistant.const import Platform

from ..helpers import add_room_and_cat_to_value_values
from .base import ControlDef, SetupContext

_LOGGER = logging.getLogger(__name__)


def _light_controller(control: dict, ctx: SetupContext) -> list:
    from ..light import ColorPickerTypes, DimmerTypes, LoxoneLights
    from ..lights.colorpickers import LumiTech, RGBColorPicker, TunableWhiteLight
    from ..lights.dimmer import EIBDimmer, LoxoneDimmer
    from ..lights.lightcontroller import LoxoneLightControllerV2
    from ..lights.switch import LoxoneLightSwitch

    generate_subcontrols = ctx.config_entry.options.get(
        "generate_lightcontroller_subcontrols", False
    )
    light_controller = control
    light_controller.update({"async_add_devices": ctx.async_add_entities})
    entities = [LoxoneLightControllerV2(**light_controller)]

    switches = []
    dimmers = []
    color_pickers = []

    # The controller may already carry names instead of uuids.
    resolved = add_room_and_cat_to_value_values(ctx.loxconfig, light_controller)
    parent_names = {key: resolved.get(key) or light_controller.get(key) for key in ("room", "cat")}

    if "subControls" in light_controller:
        for sub_control_uuid in light_controller["subControls"]:
            if "masterValue" in sub_control_uuid or "masterColor" in sub_control_uuid:
                continue
            sub_control = light_controller["subControls"][sub_control_uuid]
            # Update for all entities
            sub_control = add_room_and_cat_to_value_values(ctx.loxconfig, sub_control)
            # Circuits carry no room of their own: use the controller's.
            for key, value in parent_names.items():
                if not sub_control.get(key):
                    sub_control[key] = value
            sub_control.update(
                {
                    "lightcontroller_id": light_controller.get("uuidAction", None),
                    "lightcontroller_name": light_controller.get("name", None),
                    "device_parent": {
                        "uuidAction": light_controller.get("uuidAction", ""),
                        "name": light_controller.get("name", ""),
                        "type": light_controller.get("type", ""),
                    },
                    "async_add_devices": ctx.async_add_entities,
                    "enabled_default": generate_subcontrols,
                }
            )

            if sub_control["type"] == LoxoneLights.SWITCH:
                switches.append(sub_control)

            elif sub_control["type"] == LoxoneLights.DIMMER:
                dimmers.append(sub_control)

            elif sub_control["type"] == LoxoneLights.COLORPICKERV2:
                color_pickers.append(sub_control)

            else:
                _LOGGER.debug(f"Not supported type found {sub_control['type']}")

    for switch in switches:
        entities.append(LoxoneLightSwitch(switch))

    for dimmer in dimmers:
        if dimmer["type"] == DimmerTypes.DIMMER:
            entities.append(LoxoneDimmer(dimmer))
        elif dimmer["type"] == DimmerTypes.EIBDIMMER:
            entities.append(EIBDimmer(dimmer))
        else:
            _LOGGER.error(f"Not implemented Dimmer Type {dimmer['type']}")

    for color_picker in color_pickers:
        if color_picker.get("details", None):
            picker_type = color_picker["details"].get("pickerType", None)
            if picker_type:
                if picker_type == ColorPickerTypes.LUMITECH:
                    entities.append(LumiTech(color_picker))
                elif picker_type == ColorPickerTypes.RGB:
                    entities.append(RGBColorPicker(color_picker))
                elif picker_type == ColorPickerTypes.TUNABLEWHITE:
                    entities.append(TunableWhiteLight(color_picker))
                else:
                    _LOGGER.error(
                        f"Not implemented Colorpicker Type {picker_type} for {color_picker}"
                    )
            else:
                _LOGGER.error("Could not read picker_type of colorpicker")
    return entities


def _light_presence(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneLightPresenceSwitch

    if not control.get("presence", None):
        return []
    return [LoxoneLightPresenceSwitch({**control, "type": "PresenceDetectionSwitch"})]


CONTROLS = (
    ControlDef(types=("LightControllerV2",), platform=Platform.LIGHT, factory=_light_controller),
    ControlDef(types=("LightControllerV2",), platform=Platform.SWITCH, factory=_light_presence),
)
