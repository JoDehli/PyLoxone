"""Radio (structure file 17.3): the active output as a sensor; all off, next and previous as buttons."""

import pytest

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "4a000000-0000-0000-ffff000000000001"


def _radio(**details):
    return make_control("Radio", UUID, ["activeOutput", "jLocked"], name="Mode",
                        details={"outputs": {"1": "Comfort", "2": "Eco", "5": "Away"}, **details})


async def test_active_output_sensor_shows_the_output_name():
    (sensor,) = build(Platform.SENSOR, _radio(allOff="Off"))
    assert sensor.device_class == SensorDeviceClass.ENUM
    assert sensor.options == ["Off", "Comfort", "Eco", "Away"]
    await push([sensor], activeOutput=5)
    assert sensor.native_value == "Away"
    assert sensor.extra_state_attributes["output_id"] == 5
    await push([sensor], activeOutput=0)
    assert sensor.native_value == "Off"


async def test_without_all_off_zero_is_unknown():
    (sensor,) = build(Platform.SENSOR, _radio())
    await push([sensor], activeOutput=0)
    assert sensor.native_value is None
    assert sensor.extra_state_attributes["output_id"] == 0


@pytest.mark.parametrize("details, expected", [
    ({"allOff": "Off"}, ["all-off", "next", "prev"]),
    ({"allOff": ""}, ["next", "prev"]),
    ({}, ["next", "prev"]),
])
async def test_buttons(details, expected):
    buttons = build(Platform.BUTTON, _radio(**details))
    assert sorted(buttons.by_key()) == expected
    for key in expected:
        await buttons.by_key()[key].async_press()
    assert buttons.sent == [{"all-off": "reset", "next": "next", "prev": "prev"}[k] for k in expected]


def test_radio_without_outputs_gets_nothing():
    control = make_control("Radio", UUID, ["activeOutput"], details={"outputs": {}})
    assert build(Platform.SENSOR, control) == [] and build(Platform.BUTTON, control) == []


# Pushbutton (structure file 17.3): the state "active" and the details.
PB_UUID = "9b000000-0000-0000-ffff000000000001"


@pytest.mark.parametrize("details, kind", [
    ({"jLockable": True, "controlHistory": True, "hasHistory": 0}, "push_button"),
    ({"type": 511}, "scene"),
    ({"type": 71}, "virtual_input"),
    ({"type": 5}, None),
])
async def test_pushbutton_active_and_details(details, kind):
    from homeassistant.const import EntityCategory

    control = make_control("Pushbutton", PB_UUID, ["active", "jLocked"], name="Bell", details=details)
    (active,) = build(Platform.BINARY_SENSOR, control)
    await push([active], active=1)
    assert active.is_on is True
    await push([active], active=0)
    assert active.is_on is False
    (button_type,) = build(Platform.SENSOR, control)
    assert button_type.entity_category == EntityCategory.DIAGNOSTIC
    assert button_type.native_value == kind
    assert button_type.options == ["push_button", "scene", "virtual_input"]
    attributes = button_type.extra_state_attributes
    if "jLockable" in details:
        assert (attributes["lockable"], attributes["control_history"], attributes["has_history"]) == (True, True, 0)
