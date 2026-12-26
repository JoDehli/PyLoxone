"""AalEmergency against the structure file 17.3."""

import datetime

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000001"
CONTROL = make_control("AalEmergency", UUID, ["status", "disableEndTime", "resetActive"], name="Emergency")


async def test_status_alarm_and_disable_end():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *binary.values()], status=1, disableEndTime=1700000000, resetActive="Reset 1")
    assert sensors[""].native_value == "alarm"
    assert binary["alarm"].is_on is True
    assert sensors["disable-end-time"].native_value == datetime.datetime.fromtimestamp(1700000000, datetime.UTC)
    assert sensors["reset-active"].native_value == "Reset 1"
    await push(list(binary.values()), status=3)
    assert binary["alarm"].is_on is False


async def test_buttons():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["trigger", "quit", "disable/0"]
