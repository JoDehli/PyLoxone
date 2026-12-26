"""AlarmClock against the structure file 17.3."""

import datetime

import pytest
from homeassistant.exceptions import ServiceValidationError

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000006"
STATES = ["isEnabled", "isAlarmActive", "confirmationNeeded", "entryList", "nextEntryTime", "snoozeTime",
          "ringingTime", "prepareDuration", "ringDuration", "snoozeDuration", "wakeAlarmSoundSettings",
          "deviceState", "nextEntry", "currentEntry", "nextEntryMode"]
SOUNDS = [{"id": 0, "name": "Beep"}, {"id": 2, "name": "Birds"}]
CONTROL = make_control("AlarmClock", UUID, STATES, details={"hasNightLight": True, "wakeAlarmSounds": SOUNDS},
                       name="Wake up")
ENTRIES = ('{"3": {"name": "Work", "isActive": true, "alarmTime": 23400, "modes": [3,4,5,6,7]},'
           ' "5": {"name": "Night", "isActive": false, "alarmTime": 25200, "nightLight": true, "daily": 0}}')


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    numbers = build(Platform.NUMBER, CONTROL).by_key()
    switches = build(Platform.SWITCH, CONTROL).by_key()
    await push(
        [*sensors.values(), *binary.values(), *numbers.values(), *switches.values()],
        isEnabled=1, isAlarmActive=0, confirmationNeeded=0, nextEntryTime=86400, snoozeTime=0, deviceState=2,
        entryList='{"3": {"name": "Work", "isActive": true, "alarmTime": 23400, "modes": [3,4,5,6,7]}}',
        nextEntry=3, currentEntry=-1, nextEntryMode=5,
        prepareDuration=300, ringDuration=600, snoozeDuration=540,
        wakeAlarmSoundSettings='{"sound": 2, "volume": 40, "isSloping": true}',
    )
    assert binary[""].is_on is False
    assert binary["enabled"].is_on is True
    assert sensors["next-entry"].native_value == datetime.datetime(2009, 1, 2, tzinfo=datetime.UTC)
    assert sensors["entries"].native_value == "Work 06:30"
    assert sensors["entries"].extra_state_attributes["entry_count"] == 1
    assert sensors["entries"].extra_state_attributes["entries"][0]["summary"] == (
        "Work 06:30 (Monday, Tuesday, Wednesday, Thursday, Friday)")
    entry = sensors["entries"].extra_state_attributes["entries"][0]
    assert entry["time"] == "06:30"
    assert entry["modes"] == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    assert entry["mode_ids"] == [3, 4, 5, 6, 7]
    next_alarm = sensors["next-entry"].extra_state_attributes
    assert next_alarm["name"] == "Work" and next_alarm["entry_id"] == "3"
    assert next_alarm["operating_mode"] == "Wednesday"
    assert sensors["next-entry-name"].native_value == "Work"
    assert sensors["current-entry"].native_value is None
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


async def test_wake_alarm_sound_by_name():
    built = build(Platform.SELECT, CONTROL)
    (sound,) = built
    await push([sound], wakeAlarmSoundSettings='{"sound": 2, "volume": 40, "isSloping": true}')
    assert sound.options == ["Beep", "Birds"]
    assert sound.current_option == "Birds"
    await sound.async_select_option("Beep")
    assert built.sent == ["setWakeAlarmSound/0"]
    connected = make_control("AlarmClock", UUID, STATES,
                             details={"wakeAlarmSounds": SOUNDS, "wakeAlarmSoundConnected": True})
    assert build(Platform.SELECT, connected) == []


async def _entries_sensor():
    built = build(Platform.SENSOR, CONTROL)
    sensor = built.by_key()["entries"]
    sensor.entity_id = "sensor.wake_up_entries"
    await push([sensor], entryList=ENTRIES)
    return built, sensor


async def test_add_change_and_delete_entries():
    built, sensor = await _entries_sensor()
    sensor.set_alarm_clock_entry(name="Weekend", time=datetime.time(9, 0), modes=["Saturday", "9"])
    sensor.set_alarm_clock_entry(entry="work", time=datetime.time(6, 45))  # by name, any case
    sensor.set_alarm_clock_entry(entry="3", active=False, daily=True)
    sensor.set_alarm_clock_entry(entry="Night", daily=True)  # a nightlight entry: daily
    sensor.delete_alarm_clock_entry("5")
    assert built.sent == [
        "entryList/put/6/Weekend/32400/1/8,9",
        "entryList/put/3/Work/24300/1/3,4,5,6,7",
        "entryList/put/3/Work/23400/0/3,4,5,6,7,8,9",
        "entryList/put/5/Night/25200/0/1",
        "entryList/delete/5",
    ]


async def test_entry_errors():
    _, sensor = await _entries_sensor()
    with pytest.raises(ServiceValidationError):
        sensor.set_alarm_clock_entry(name="New")  # no time
    with pytest.raises(ServiceValidationError):
        sensor.set_alarm_clock_entry(name="New", time=datetime.time(7))  # no modes
    with pytest.raises(ServiceValidationError):
        sensor.set_alarm_clock_entry(name="a/b", time=datetime.time(7), modes=["Monday"])
    with pytest.raises(ServiceValidationError):
        sensor.set_alarm_clock_entry(entry="3", modes=["Someday"])
    with pytest.raises(ServiceValidationError):
        sensor.delete_alarm_clock_entry("Missing")


async def test_entries_state_lists_the_alarms():
    _, sensor = await _entries_sensor()
    # By time; a switched off nightlight entry rings once.
    assert sensor.native_value == "Work 06:30, Night 07:00 off"
    summaries = [e["summary"] for e in sensor.extra_state_attributes["entries"]]
    assert "Night 07:00 (once) off" in summaries
    await push([sensor], entryList="{}")
    assert sensor.native_value == "No alarms"
    assert sensor.extra_state_attributes["entry_count"] == 0
