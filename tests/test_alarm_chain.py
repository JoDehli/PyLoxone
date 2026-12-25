"""AlarmChain against the structure file 17.3."""

import datetime

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000005"
CONTROL = make_control(
    "AlarmChain", UUID,
    ["activeAlarmType", "nextAlarmLevelAt", "activeAlarmText", "nextAlarmText", "iterationCount"],
    name="Alarm sequence",
)


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *binary.values()], activeAlarmType=1 | 4, nextAlarmLevelAt=86400,
               activeAlarmText='["Water", "Call neighbour"]', nextAlarmText="Call service", iterationCount=2)
    assert binary[""].is_on is True
    assert binary["urgent"].is_on is True
    assert binary["ems"].is_on is False
    assert binary["acknowledged"].is_on is True
    assert sensors["active-alarm"].native_value == "Water, Call neighbour"
    assert sensors["next-alarm"].native_value == "Call service"
    assert sensors["next-level-at"].native_value == datetime.datetime(2009, 1, 2, tzinfo=datetime.UTC)
    assert sensors["iterations"].native_value == 2
    await push([*sensors.values(), *binary.values()], activeAlarmType=0, activeAlarmText="", nextAlarmLevelAt=None)
    assert binary[""].is_on is False
    assert sensors["active-alarm"].native_value is None
    assert sensors["next-level-at"].native_value is None


async def test_quit():
    buttons = build(Platform.BUTTON, CONTROL)
    await buttons[0].async_press()
    assert buttons.sent == ["quit"]
