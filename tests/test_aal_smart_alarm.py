"""AalSmartAlarm against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000002"
CONTROL = make_control(
    "AalSmartAlarm", UUID, ["alarmLevel", "alarmCause", "isLocked", "isLeaveActive", "disableEndTime"]
)


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *binary.values()], alarmLevel=2, alarmCause="No movement",
               isLocked=0, isLeaveActive=1, disableEndTime=0)
    assert sensors[""].native_value == "delayed"
    assert sensors["alarm-cause"].native_value == "No movement"
    assert sensors["disable-end-time"].native_value is None
    assert binary["alarm"].is_on is True
    assert binary["locked"].is_on is False
    assert binary["leave"].is_on is True


async def test_buttons():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["confirm", "startDrill", "disable/0"]
