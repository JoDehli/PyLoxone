# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Room and air-conditioning controllers: IRoomController (V1), IRoomControllerV2
(with its sensor and override switch), AcControl and the climate controllers
(demand sensors).

The entity classes stay in their platform modules; the factories import them
lazily.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import Platform

from ..const import (
    CONF_HVAC_AUTO_MODE,
    CONF_IRC_OVERRIDE_HOURS,
    CONF_IRC_SETPOINT_MODE,
    DEFAULT_IRC_OVERRIDE_HOURS,
    DEFAULT_IRC_SETPOINT_MODE,
)
from ..helpers import get_or_create_device
from .base import ControlDef, SetupContext


def _irc_v2(control: dict, ctx: SetupContext) -> list:
    from ..climate import LoxoneRoomControllerV2

    options = ctx.config_entry.options
    return [
        LoxoneRoomControllerV2(
            **{
                **control,
                "hass": ctx.hass,
                "ms_temp_unit": ctx.miniserver.temp_unit,
                CONF_HVAC_AUTO_MODE: 0,
                CONF_IRC_SETPOINT_MODE: options.get(CONF_IRC_SETPOINT_MODE, DEFAULT_IRC_SETPOINT_MODE),
                CONF_IRC_OVERRIDE_HOURS: options.get(CONF_IRC_OVERRIDE_HOURS, DEFAULT_IRC_OVERRIDE_HOURS),
            }
        )
    ]


def _irc_v2_sensors(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneRoomControllerOverrideSensor, LoxoneRoomControllerTemperatureSensor

    irc = control
    states = irc.get("states", {})
    device_info = get_or_create_device(
        irc["uuidAction"], irc["name"], "RoomControllerV2", irc.get("room", "")
    )
    entities = []

    if "overrideReason" in states:
        entities.append(LoxoneRoomControllerOverrideSensor(
            name=f"{irc['name']} Override Reason",
            uuid=states["overrideReason"],
            device_info=device_info,
            parent_uuid=irc["uuidAction"],
        ))

    if "comfortTemperature" in states:
        entities.append(LoxoneRoomControllerTemperatureSensor(
            name=f"{irc['name']} Comfort Temperature",
            uuid=states["comfortTemperature"],
            device_info=device_info,
            parent_uuid=irc["uuidAction"],
            format_str=irc.get("details", {}).get("format"),
            ms_temp_unit=ctx.miniserver.temp_unit,
        ))

    if "comfortTemperatureCool" in states:
        entities.append(LoxoneRoomControllerTemperatureSensor(
            name=f"{irc['name']} Comfort Temperature Cool",
            uuid=states["comfortTemperatureCool"],
            device_info=device_info,
            parent_uuid=irc["uuidAction"],
            format_str=irc.get("details", {}).get("format"),
            ms_temp_unit=ctx.miniserver.temp_unit,
        ))
    return entities


def _irc_v2_override(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneRoomControllerOverride

    if "overrideEntries" not in control.get("states", {}):
        return []
    return [LoxoneRoomControllerOverride(**{**control, "type": "RoomControllerOverride"})]


def _irc_v1(control: dict, ctx: SetupContext) -> list:
    from ..climate import LoxoneRoomController

    return [LoxoneRoomController(**{**control, "hass": ctx.hass, "ms_temp_unit": ctx.miniserver.temp_unit, CONF_HVAC_AUTO_MODE: 0})]


def _ac_control(control: dict, ctx: SetupContext) -> list:
    from ..climate import LoxoneAcControl

    return [LoxoneAcControl(**{**control, "hass": ctx.hass, "ms_temp_unit": ctx.miniserver.temp_unit})]


def _climate_controller(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneClimateController, LoxoneHVACPercentageSensor

    names = ctx.cached(
        "room_controller_names",
        lambda: {
            uuid: other.get("name")
            for uuid, other in ctx.loxconfig.get("controls", {}).items()
            if other.get("type") == "IRoomControllerV2"
        },
    )
    entities: list[SensorEntity] = [
        LoxoneClimateController(
            **{
                **control,
                "type": "climate_controller",
                "hass": ctx.hass,
                "room_controller_names": names,
            }
        )
    ]
    states = control.get("states") or {}
    for state, key, label, state_class in (
        ("demandHeat", "heat-demand-percent", "Heating demand", SensorStateClass.MEASUREMENT),
        ("demandCool", "cool-demand-percent", "Cooling demand", SensorStateClass.MEASUREMENT),
        ("threshold", "demand-threshold-percent", "Switch-on threshold", None),
    ):
        if state_uuid := states.get(state):
            entities.append(
                LoxoneHVACPercentageSensor(
                    control, state_uuid, key=key, label=label, state_class=state_class
                )
            )
    return entities


CONTROLS = (
    ControlDef(types=("IRoomControllerV2",), platform=Platform.CLIMATE, factory=_irc_v2),
    ControlDef(types=("IRoomControllerV2",), platform=Platform.SENSOR, factory=_irc_v2_sensors),
    ControlDef(types=("IRoomControllerV2",), platform=Platform.SWITCH, factory=_irc_v2_override),
    ControlDef(types=("IRoomController",), platform=Platform.CLIMATE, factory=_irc_v1),
    ControlDef(types=("AcControl",), platform=Platform.CLIMATE, factory=_ac_control),
    ControlDef(
        types=("ClimateController", "ClimateControllerUS"),
        platform=Platform.SENSOR,
        factory=_climate_controller,
    ),
)
