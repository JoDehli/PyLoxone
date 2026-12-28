"""Virtual inputs with up/down or left/right buttons, structure file 17.3
"UpDownLeftRight digital" and "UpDownLeftRight analog".

Digital (``UpDownDigital``, ``LeftRightDigital``): no states; commands
``PulseUp`` / ``PulseDown`` (impulse on the up/right and down/left output),
``UpOn``/``UpOff``, ``DownOn``/``DownOff``. Two buttons send the pulses.

Analog (``UpDownAnalog``, ``LeftRightAnalog``): details ``format``, ``min``,
``max``, ``step``; states ``value``, ``error``; command ``{value}``. A number
and an error binary sensor.

The section names the block "UpDownLeftRight"; the JSON types used here are
the ones Loxone structure files carry (``UpDownDigital`` is in the test
structure, the other three are inferred from it).
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import EntityCategory, Platform

from .base import SetupContext
from .spec import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SpecButton,
    SpecNumber,
    build_spec_entities,
    clean_unit,
    number,
    spec_controls,
)

DIGITAL = ("UpDownDigital", "LeftRightDigital")
ANALOG = ("UpDownAnalog", "LeftRightAnalog")


def _buttons(control: dict, ctx: SetupContext) -> list:
    left_right = control.get("type", "").startswith("LeftRight")
    up, down = ("Right", "Left") if left_right else ("Up", "Down")
    icons = ("mdi:arrow-right", "mdi:arrow-left") if left_right else ("mdi:arrow-up", "mdi:arrow-down")
    specs = (
        ButtonSpec(key="up", command="PulseUp", name=up, icon=icons[0]),
        ButtonSpec(key="down", command="PulseDown", name=down, icon=icons[1]),
    )
    return build_spec_entities(control, specs, SpecButton)


def _detail(name: str):
    return lambda control: number((control.get("details") or {}).get(name))


def _number(control: dict, ctx: SetupContext) -> list:
    details = control.get("details") or {}
    unit = clean_unit(details["format"]) if details.get("format") else None
    spec = NumberSpec(key="", state="value", name="", command="{value}", min=0, max=100,
                      step=number(details.get("step")) or 1, min_fn=_detail("min"), max_fn=_detail("max"),
                      unit=unit or None, icon="mdi:arrow-up-down")
    return build_spec_entities(control, (spec,), SpecNumber)


CONTROLS = (
    *spec_controls(DIGITAL, extra={Platform.BUTTON: _buttons}),
    *spec_controls(
        ANALOG,
        binary_sensors=(
            BinarySpec(key="error", state="error", name="Invalid value", device_class=BinarySensorDeviceClass.PROBLEM,
                       category=EntityCategory.DIAGNOSTIC),
        ),
        extra={Platform.NUMBER: _number},
    ),
)
