"""Simple leaf controls: one entity class per control, no subcontrols.

Factories import the entity classes lazily. The platform modules import this
package at their top, so a top-level import of them would be circular.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _info_only_analog(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneSensor

    # The Miniserver's temperature unit, for a bare degree sign (%.1f°).
    ms_temp_unit = getattr(ctx.miniserver, "temp_unit", None)
    return [LoxoneSensor(**{**control, "type": "analog", "ms_temp_unit": ms_temp_unit, "model": control.get("type")})]


def _info_only_digital(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    return [LoxoneDigitalSensor({**control, "type": "digital", "model": control.get("type")})]


def _presence(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    # Motion (Detected / Clear): the device class presence would show Home / Away.
    return [LoxoneDigitalSensor({**control, "type": "presence", "model": control.get("type"), "device_class": "motion"})]


def _smoke(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    return [LoxoneDigitalSensor({**control, "type": "smoke", "model": control.get("type")})]


def _text_sensor(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextSensor

    return [LoxoneTextSensor(**control)]


def _info_only_text(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextSensor

    return [LoxoneTextSensor(**control)]


def _text_state(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextStateSensor

    return [LoxoneTextStateSensor(**control)]


def _text(control: dict, ctx: SetupContext) -> list:
    from ..text import LoxoneText

    return [LoxoneText(control)]


def _switch(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneSwitch

    return [LoxoneSwitch(control)]


def _timed_switch(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneTimedSwitch

    return [LoxoneTimedSwitch(control)]


def _button(control: dict, ctx: SetupContext) -> list:
    from ..button import LoxoneButton

    return [LoxoneButton(control)]


def _number(control: dict, ctx: SetupContext) -> list:
    from ..number import LoxoneNumber

    return [LoxoneNumber(control)]


CONTROLS = (
    ControlDef(types=("InfoOnlyAnalog",), platform=Platform.SENSOR, factory=_info_only_analog),
    ControlDef(types=("InfoOnlyDigital",), platform=Platform.BINARY_SENSOR, factory=_info_only_digital),
    ControlDef(types=("PresenceDetector",), platform=Platform.BINARY_SENSOR, factory=_presence),
    ControlDef(types=("SmokeAlarm",), platform=Platform.BINARY_SENSOR, factory=_smoke),
    ControlDef(types=("TextInput",), platform=Platform.SENSOR, factory=_text_sensor),
    ControlDef(types=("InfoOnlyText",), platform=Platform.SENSOR, factory=_info_only_text),
    ControlDef(types=("TextState",), platform=Platform.SENSOR, factory=_text_state),
    ControlDef(types=("TextInput",), platform=Platform.TEXT, factory=_text),
    ControlDef(types=("Switch",), platform=Platform.SWITCH, factory=_switch),
    ControlDef(types=("TimedSwitch",), platform=Platform.SWITCH, factory=_timed_switch),
    ControlDef(types=("Pushbutton",), platform=Platform.BUTTON, factory=_button),
    ControlDef(types=("Slider", "ValueSelector"), platform=Platform.NUMBER, factory=_number),
)
