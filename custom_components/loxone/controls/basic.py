# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Simple leaf controls: one entity class per control, no subcontrols.

Factories import the entity classes lazily. The platform modules import this
package at their top, so a top-level import of them would be circular.
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext
from .scheme_cells import text_entity


def _info_only_analog(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneSensor

    return [LoxoneSensor(**{**control, "type": "analog"})]


def _info_only_digital(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    return [LoxoneDigitalSensor({**control, "type": "digital"})]


def _presence(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxonePresenceSensor

    return [LoxonePresenceSensor({**control, "type": "presence"})]


def _smoke(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneSmokeAlarm

    return [LoxoneSmokeAlarm({**control, "type": "smoke"})]


def _text_sensor(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextSensor

    return [LoxoneTextSensor(**control)]


def _info_only_text(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextSensor

    return [text_entity(LoxoneTextSensor, control, ctx)]


def _text_state(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneTextStateSensor

    return [text_entity(LoxoneTextStateSensor, control, ctx)]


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
    ControlDef(
        types=("Slider", "ValueSelector", "UpDownAnalog", "LeftRightAnalog"),
        platform=Platform.NUMBER,
        factory=_number,
    ),
)
