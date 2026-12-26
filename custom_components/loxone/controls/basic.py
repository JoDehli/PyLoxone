"""Simple leaf controls: one entity class per control, no subcontrols.

Factories import the entity classes lazily. The platform modules import this
package at their top, so a top-level import of them would be circular.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform

from .base import ControlDef, SetupContext
from .spec import BinarySpec, spec_controls


def _info_only_analog(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneSensor

    # The Miniserver's temperature unit, for a bare degree sign (%.1f°).
    ms_temp_unit = getattr(ctx.miniserver, "temp_unit", None)
    return [LoxoneSensor(**{**control, "type": "analog", "ms_temp_unit": ms_temp_unit, "model": control.get("type")})]


def _info_only_digital(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    return [LoxoneDigitalSensor({**control, "type": "digital", "model": control.get("type")})]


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


# Spec (Pushbutton): details.type 511 scene, 71 virtual input shown as a push
# button, missing for the push-button block.
PUSHBUTTON_TYPES = {511: "scene", 71: "virtual_input"}
PUSHBUTTON_BLOCK = "push_button"


def _pushbutton_details(control: dict, ctx: SetupContext) -> list:
    """The details of a Pushbutton as the diagnostic sensor "Button type"; the
    other details (not in the spec) are its attributes."""
    from .alarm_media import ZoneDetailSensor

    details = control.get("details") or {}
    raw = details.get("type")
    kind = PUSHBUTTON_BLOCK if raw is None else PUSHBUTTON_TYPES.get(_int(raw))
    attributes = {"raw_type": raw, "lockable": details.get("jLockable"),
                  "control_history": details.get("controlHistory"), "has_history": details.get("hasHistory")}
    sensor = ZoneDetailSensor(control, "button-type", "Button type", kind,
                              {k: v for k, v in attributes.items() if v is not None}, "mdi:gesture-tap-button")
    sensor._attr_device_class = SensorDeviceClass.ENUM  # noqa: SLF001
    sensor._attr_options = [PUSHBUTTON_BLOCK, *PUSHBUTTON_TYPES.values()]  # noqa: SLF001
    return [sensor]


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _number(control: dict, ctx: SetupContext) -> list:
    from ..number import LoxoneNumber

    return [LoxoneNumber(control)]


CONTROLS = (
    ControlDef(types=("InfoOnlyAnalog",), platform=Platform.SENSOR, factory=_info_only_analog),
    ControlDef(types=("InfoOnlyDigital",), platform=Platform.BINARY_SENSOR, factory=_info_only_digital),
    ControlDef(types=("TextInput",), platform=Platform.SENSOR, factory=_text_sensor),
    ControlDef(types=("InfoOnlyText",), platform=Platform.SENSOR, factory=_info_only_text),
    ControlDef(types=("TextState",), platform=Platform.SENSOR, factory=_text_state),
    ControlDef(types=("TextInput",), platform=Platform.TEXT, factory=_text),
    ControlDef(types=("Switch",), platform=Platform.SWITCH, factory=_switch),
    # Spec (Switch): "lockedOn" is active when the switch can't be deactivated
    # because of a constant on by logic. Also the switch's attribute locked_on.
    *spec_controls(("Switch",), binary_sensors=(
        BinarySpec(key="locked-on", state="lockedOn", name="Locked on", icon="mdi:lock-check",
                   category=EntityCategory.DIAGNOSTIC),
    )),
    ControlDef(types=("TimedSwitch",), platform=Platform.SWITCH, factory=_timed_switch),
    ControlDef(types=("Pushbutton",), platform=Platform.BUTTON, factory=_button),
    # Spec (Pushbutton): "active" is the current state of the button.
    *spec_controls(("Pushbutton",), binary_sensors=(
        BinarySpec(key="active", state="active", name="Active", icon="mdi:gesture-tap-button"),
    ), extra={Platform.SENSOR: _pushbutton_details}),
    ControlDef(types=("Slider", "ValueSelector"), platform=Platform.NUMBER, factory=_number),
)
