"""Room and air-conditioning controllers: IRoomController (V1) and AcControl.

IRoomControllerV2 is still created by climate.py and by the sensor and switch
platforms (its sub-entities), so it is not part of this module yet.
The entity classes stay in climate.py; the factories import them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from ..const import CONF_HVAC_AUTO_MODE
from .base import ControlDef, SetupContext


def _irc_v1(control: dict, ctx: SetupContext) -> list:
    from ..climate import LoxoneRoomController

    return [LoxoneRoomController(**{**control, "hass": ctx.hass, CONF_HVAC_AUTO_MODE: 0})]


def _ac_control(control: dict, ctx: SetupContext) -> list:
    from ..climate import LoxoneAcControl

    return [LoxoneAcControl(**{**control, "hass": ctx.hass})]


CONTROLS = (
    ControlDef(types=("IRoomController",), platform=Platform.CLIMATE, factory=_irc_v1),
    ControlDef(types=("AcControl",), platform=Platform.CLIMATE, factory=_ac_control),
)
