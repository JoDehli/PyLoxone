"""AlarmClock against the structure file 17.3."""

import datetime

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000006"
STATES = ["isEnabled", "isAlarmActive", "confirmationNeeded", "entryList", "nextEntryTime", "snoozeTime",
          "ringingTime", "prepareDuration", "ringDuration", "snoozeDuration", "wakeAlarmSoundSettings",
          "deviceState"]
CONTROL = make_control("AlarmClock", UUID, STATES, details={"hasNightLight": True}, name="Wake up")


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    numbers = build(Platform.NUMBER, CONTROL).by_key()
    switches = build(Platform.SWITCH, CONTROL).by_key()
    await push(
        [*sensors.values(), *binary.values(), *numbers.values(), *switches.values()],
        isEnabled=1, isAlarmActive=0, confirmationNeeded=0, nextEntryTime=86400, snoozeTime=0, deviceState=2,
        entryList='{"3": {"name": "Work", "isActive": true, "alarmTime": 23400, "modes": [3,4,5,6,7]}}',
        prepareDuration=300, ringDuration=600, snoozeDuration=540,
        wakeAlarmSoundSettings='{"sound": 2, "volume": 40, "isSloping": true}',
    )
    assert binary[""].is_on is False
    assert binary["enabled"].is_on is True
    assert sensors["next-entry"].native_value == datetime.datetime(2009, 1, 2, tzinfo=datetime.UTC)
    assert sensors["entries"].native_value == 1
    assert sensors["entries"].extra_state_attributes["entries"][0]["time"] == "06:30"
    assert sensors["nightlight"].native_value == "online"
    assert numbers["snooze-duration"].native_value == 540
    assert numbers["snooze-duration"].native_min_value == 60
    assert numbers["volume"].native_value == 40
    assert switches["sloping"].is_on is True


async def test_commands():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    built = build(Platform.NUMBER, CONTROL)
    numbers = built.by_key()
    await numbers["ring-duration"].async_set_native_value(120)
    await numbers["volume"].async_set_native_value(55)
    switches = build(Platform.SWITCH, CONTROL)
    await switches[0].async_turn_off()
    assert buttons.sent == ["snooze", "dismiss"]
    assert built.sent == ["setRingDuration/120", "setWakeAlarmVolume/55"]
    assert switches.sent == ["setWakeAlarmSlopingOn/0"]


def test_connected_inputs_hide_settings():
    control = make_control("AlarmClock", UUID, STATES,
                           details={"wakeAlarmVolumeConnected": True, "wakeAlarmSlopingConnected": True})
    assert "volume" not in build(Platform.NUMBER, control).by_key()
    assert build(Platform.SWITCH, control) == []
    assert "nightlight" not in build(Platform.SENSOR, control).by_key()
