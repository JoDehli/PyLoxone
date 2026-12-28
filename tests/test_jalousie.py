"""Jalousie against the structure file 17.3: entities by animation and type."""

import pytest
from homeassistant.components.cover import CoverDeviceClass
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ja000000-0000-0000-ffff000000000001"
STATES = ["up", "down", "position", "shadePosition", "safetyActive", "autoAllowed", "autoActive", "locked",
          "infoText", "deviceState", "targetPosition", "targetPositionLamelle"]


def _jalousie(animation, automatic=True, **details):
    return make_control("Jalousie", UUID, STATES, details={"animation": animation, "isAutomatic": automatic,
                                                           **details}, name="Living")


@pytest.mark.parametrize(("animation", "opened", "closed", "slats"), [
    (0, "Full up", "Full down", True),
    (1, "Full up", "Full down", False),
    (2, "Fully open", "Fully close", False),
    (4, "Full left", "Full right", False),
    (5, "Full right", "Full left", False),
])
async def test_buttons_follow_the_animation(animation, opened, closed, slats):
    buttons = build(Platform.BUTTON, _jalousie(animation))
    by_key = buttons.by_key()
    assert by_key["full-up"].name == f"Living {opened}"
    assert by_key["full-down"].name == f"Living {closed}"
    assert ("shade" in by_key) is slats
    assert ("target-slats" in build(Platform.SENSOR, _jalousie(animation)).by_key()) is slats
    for key in ("full-up", "full-down", "stop"):
        await by_key[key].async_press()
    assert buttons.sent == ["FullUp", "FullDown", "stop"]


async def test_lock_safety_and_automatic():
    control = _jalousie(0)
    binary = build(Platform.BINARY_SENSOR, control).by_key()
    sensors = build(Platform.SENSOR, control).by_key()
    switches = build(Platform.SWITCH, control)
    await push([*binary.values(), *sensors.values(), *switches], locked=1, safetyActive=0, autoAllowed=1,
               autoActive=1, infoText="Wind alarm", deviceState=2, targetPosition=0.25, targetPositionLamelle=1)
    assert binary["locked"].is_on is True
    assert binary["safety"].is_on is False
    assert binary["auto-allowed"].is_on is True
    assert sensors["info-text"].native_value == "Wind alarm"
    assert sensors["device-state"].native_value == "online"
    assert sensors["target-position"].native_value == 75.0  # Home Assistant: 100 = open
    assert sensors["target-slats"].native_value == 0.0
    (automatic,) = switches
    assert automatic.is_on is True
    await automatic.async_turn_off()
    await automatic.async_turn_on()
    assert switches.sent == ["NoAuto", "auto"]


def test_without_automatic_no_automatic_switch():
    control = _jalousie(1, automatic=False)
    assert build(Platform.SWITCH, control) == []
    assert "auto-allowed" not in build(Platform.BINARY_SENSOR, control).by_key()


async def test_cover_attributes_and_roof_shade():
    from custom_components.loxone.cover import LoxoneJalousie

    cover = LoxoneJalousie(_jalousie(4), hass=None)
    cover.schedule_update_ha_state = lambda: None
    await cover.event_handler(type("E", (), {"data": {"s-locked": 1.0, "s-safetyActive": 0.0,
                                                      "s-infoText": "Locked by the alarm"}})())
    attributes = cover.extra_state_attributes
    assert attributes["open_direction"] == "left"
    assert attributes["locked"] is True
    assert attributes["safety_active"] is False
    assert attributes["locked_reason"] == "Locked by the alarm"
    assert cover.device_class == CoverDeviceClass.CURTAIN
    assert LoxoneJalousie(_jalousie(0, type=502), hass=None).device_class == CoverDeviceClass.SHADE
    no_animation = make_control("Jalousie", UUID, ["position"], details={})
    assert LoxoneJalousie(no_animation, hass=None).device_class is None
