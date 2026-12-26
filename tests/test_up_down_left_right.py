"""UpDownLeftRight digital and analog against the structure file 17.3."""

import pytest
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ud000000-0000-0000-ffff000000000001"


async def test_digital_buttons():
    up_down = build(Platform.BUTTON, make_control("UpDownDigital", UUID, [], name="Stairs"))
    left_right = build(Platform.BUTTON, make_control("LeftRightDigital", UUID.replace("01", "02"), [], name="Pan"))
    assert [b.name for b in up_down] == ["Stairs Up", "Stairs Down"]
    assert [b.name for b in left_right] == ["Pan Right", "Pan Left"]
    for button in up_down:
        await button.async_press()
    assert up_down.sent == ["PulseUp", "PulseDown"]


@pytest.mark.parametrize("control_type", ["UpDownAnalog", "LeftRightAnalog"])
async def test_analog_number(control_type):
    control = make_control(control_type, UUID, ["value", "error"],
                           details={"format": "%.1f°", "min": -5, "max": 5, "step": 0.5}, name="Offset")
    numbers = build(Platform.NUMBER, control)
    (value,) = numbers
    assert (value.native_min_value, value.native_max_value, value.native_step) == (-5, 5, 0.5)
    assert value.native_unit_of_measurement == "°"
    binary = build(Platform.BINARY_SENSOR, control)
    await push([value, *binary], value=1.5, error=0)
    assert value.native_value == 1.5
    assert binary[0].is_on is False
    await value.async_set_native_value(-2.5)
    assert numbers.sent == ["-2.5"]
