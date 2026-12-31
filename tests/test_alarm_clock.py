# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""AlarmClock: one sensor for the next alarm, everything else as attributes and actions."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
import voluptuous as vol
from homeassistant.const import STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone import irc_actions
from custom_components.loxone.const import DOMAIN

ENTRIES = {
    "1": {"name": "Früh & Büro", "isActive": True, "alarmTime": 23400, "modes": [4, 3], "nightLight": False,
          "daily": False},
    "2": {"name": "Nap", "isActive": False, "alarmTime": 50400, "nightLight": True, "daily": True},
}
NEXT = datetime(2027, 1, 4, 5, 30, tzinfo=UTC)
NEXT_LOXONE = (NEXT - datetime(2009, 1, 1, tzinfo=UTC)).total_seconds()


@pytest.fixture
def control(loxapp3):
    return next(c for c in loxapp3["controls"].values() if c["type"] == "AlarmClock")


@pytest.fixture
async def clock(hass, mock_connection, mock_entry, setup_loxone_entry, control):
    await setup_loxone_entry(mock_entry)

    class Clock:
        entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, control["uuidAction"])
        sent = mock_connection.sent

        async def feed(self, **states):
            for name, value in states.items():
                mock_connection.feed(control["states"][name], value)
            await hass.async_block_till_done()

        @property
        def state(self):
            return hass.states.get(self.entity_id)

        @property
        def commands(self):
            return [command["value"] for command in self.sent]

        async def call(self, service, **data):
            await hass.services.async_call(
                DOMAIN, f"alarm_clock_{service}", {"entity_id": self.entity_id, **data}, blocking=True
            )
            for _ in range(10):
                await asyncio.sleep(0)

        async def set_entry(self, stored, **data):
            """Call the action and answer with the entries ``stored``."""
            task = asyncio.ensure_future(self.call("set_entry", **data))
            async with asyncio.timeout(2):
                while not self.sent and not task.done():
                    await asyncio.sleep(0)
            assert not task.done(), "the action must wait for the Miniserver"
            mock_connection.feed(control["states"]["entryList"], json.dumps(stored))
            await task

    clock = Clock()
    clock.sent.clear()
    return clock


async def test_one_entity_with_the_next_alarm(hass, clock, control):
    entities = [e for e in er.async_get(hass).entities.values() if e.unique_id.startswith(control["uuidAction"])]
    assert [e.entity_id for e in entities] == [clock.entity_id]
    assert clock.state.state == STATE_UNKNOWN
    assert clock.state.attributes["entries"] is None

    await clock.feed(
        entryList=json.dumps(ENTRIES), nextEntry=1.0, nextEntryTime=NEXT_LOXONE, currentEntry=-1.0, isEnabled=1.0,
        isAlarmActive=0.0, ringDuration=300.0,
        wakeAlarmSoundSettings='{"sound": 1, "volume": 40, "isSloping": false}',
    )
    assert datetime.fromisoformat(clock.state.state) == NEXT
    attributes = clock.state.attributes
    assert attributes["next_entry"] == "Früh & Büro"
    assert attributes["current_entry"] is None
    assert (attributes["enabled"], attributes["ringing"]) == (True, False)
    assert attributes["confirmation_needed"] is None
    assert attributes["ring_duration"] == 300
    assert (attributes["wake_sound"], attributes["wake_volume"]) == ("Bells", 40)
    assert attributes["wake_volume_rising"] is False
    assert attributes["wake_sounds"] == ["Birds", "Bells"]
    assert attributes["entries"] == [
        {"id": "1", "name": "Früh & Büro", "active": True, "time": "06:30:00", "modes": [3, 4]},
        {"id": "2", "name": "Nap", "active": False, "time": "14:00:00", "daily": True},
    ]


@pytest.fixture
def berlin_host(monkeypatch):
    """A host that is not in UTC, as in test_helpers_epoch.py."""
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    yield
    monkeypatch.delenv("TZ", raising=False)
    time.tzset()


@pytest.mark.parametrize("day", [(2027, 1, 4), (2027, 7, 5)], ids=["winter", "summer"])
async def test_next_alarm_is_the_local_time_of_the_entry(clock, berlin_host, day):
    """``nextEntryTime`` is UTC, ``alarmTime`` is local: both are 06:30 in Berlin."""
    berlin = ZoneInfo("Europe/Berlin")
    alarm = datetime(*day, 6, 30, tzinfo=berlin)
    seconds = (alarm.astimezone(UTC) - datetime(2009, 1, 1, tzinfo=UTC)).total_seconds()
    await clock.feed(entryList=json.dumps(ENTRIES), nextEntry=1.0, nextEntryTime=seconds)
    shown = datetime.fromisoformat(clock.state.state).astimezone(berlin)
    assert shown == alarm
    assert shown.time().isoformat() == clock.state.attributes["entries"][0]["time"]


@pytest.mark.parametrize("states", [{"nextEntryTime": 0.0}, {"nextEntry": -1.0}])
async def test_no_next_alarm(clock, states):
    await clock.feed(nextEntry=1.0, nextEntryTime=NEXT_LOXONE)
    assert clock.state.state != STATE_UNKNOWN
    await clock.feed(**states)
    assert clock.state.state == STATE_UNKNOWN


@pytest.mark.parametrize("raw", ["", "broken", "[]", '{"1": 5}'])
async def test_unusable_entry_list(clock, raw):
    await clock.feed(entryList=raw)
    assert clock.state.attributes["entries"] == []


async def test_countdowns_show_their_end_and_do_not_write_every_second(hass, clock, freezer):
    freezer.move_to("2026-12-31 05:30:00+00:00")
    await clock.feed(isAlarmActive=1.0, ringingTime=300.0, snoozeTime=0.0)
    before = clock.state
    until = datetime.fromisoformat(before.attributes["ringing_until"])
    assert until == datetime(2026, 12, 31, 5, 35, tzinfo=UTC)
    assert before.attributes["snooze_until"] is None

    freezer.tick(1)
    await clock.feed(ringingTime=299.0)
    assert clock.state is before

    await clock.feed(snoozeTime=360.0)
    assert clock.state.attributes["ringing_until"] is None
    assert clock.state.attributes["snooze_until"] is not None

    await clock.feed(snoozeTime=0.0)
    assert clock.state.attributes["ringing_until"] is not None
    await clock.feed(isAlarmActive=0.0)
    assert clock.state.attributes["ringing_until"] is None


async def test_snooze_and_dismiss(clock):
    await clock.call("snooze")
    await clock.call("dismiss")
    assert clock.commands == ["snooze", "dismiss"]


async def test_set_entry_keeps_the_rest(clock):
    await clock.feed(entryList=json.dumps(ENTRIES))
    stored = {**ENTRIES, "1": {**ENTRIES["1"], "isActive": False}}
    await clock.set_entry(stored, entry="1", active=False)
    # The whole entry is sent, the name as it is, like the Loxone app does.
    assert clock.commands == ["entryList/put/1/Früh & Büro/23400/0/3,4"]
    assert clock.state.attributes["entries"][0]["active"] is False


async def test_set_entry_of_a_nightlight(clock):
    await clock.feed(entryList=json.dumps(ENTRIES))
    stored = {**ENTRIES, "2": {**ENTRIES["2"], "alarmTime": 54030, "daily": False}}
    await clock.set_entry(stored, entry="2", time="15:00:30", daily=False)
    assert clock.commands == ["entryList/put/2/Nap/54030/0/0"]


async def test_two_changes_at_once_keep_each_other(hass, clock, mock_connection, control):
    await clock.feed(entryList=json.dumps(ENTRIES))
    tasks = [
        asyncio.ensure_future(clock.call("set_entry", entry="1", active=False)),
        asyncio.ensure_future(clock.call("set_entry", entry="1", time="07:00:00")),
    ]
    entry = {**ENTRIES["1"]}
    for count, change in ((1, {"isActive": False}), (2, {"alarmTime": 25200})):
        async with asyncio.timeout(2):
            while len(clock.sent) < count:
                await asyncio.sleep(0)
        entry.update(change)
        mock_connection.feed(control["states"]["entryList"], json.dumps({"1": entry}))
    await asyncio.gather(*tasks)
    assert [command.split("/", 4)[4] for command in clock.commands] == ["23400/0/3,4", "25200/0/3,4"]


async def test_set_entry_without_a_change_sends_nothing(clock):
    await clock.feed(entryList=json.dumps(ENTRIES))
    await clock.call("set_entry", entry="1", active=True, time="06:30:00", modes=[4, 3])
    assert clock.commands == []


@pytest.mark.parametrize(
    "data", [{"entry": "9", "active": True}, {"entry": "1"}, {"entry": "1", "daily": True}, {"entry": "2", "modes": [3]}]
)
async def test_set_entry_refuses(clock, data):
    await clock.feed(entryList=json.dumps(ENTRIES))
    with pytest.raises(ServiceValidationError):
        await clock.call("set_entry", **data)
    assert clock.commands == []


@pytest.mark.parametrize("name", ["", "a/b", "a?b", "a\n"])
async def test_set_entry_refuses_names_the_app_does_not_allow(clock, name):
    await clock.feed(entryList=json.dumps(ENTRIES))
    with pytest.raises(vol.Invalid):
        await clock.call("set_entry", entry="1", name=name)
    assert clock.commands == []


async def test_a_slash_in_a_stored_name_is_not_sent(clock):
    await clock.feed(entryList=json.dumps({"1": {**ENTRIES["1"], "name": "a/b"}}))
    with pytest.raises(ServiceValidationError, match="slash"):
        await clock.call("set_entry", entry="1", active=False)
    assert clock.commands == []
    await clock.set_entry({"1": {**ENTRIES["1"], "name": "Früh"}}, entry="1", name="Früh")
    assert clock.commands == ["entryList/put/1/Früh/23400/1/3,4"]


async def test_set_entry_before_the_entries_arrived(clock):
    with pytest.raises(ServiceValidationError):
        await clock.call("set_entry", entry="1", active=True)
    assert clock.commands == []


async def test_set_entry_reports_another_result(clock):
    await clock.feed(entryList=json.dumps(ENTRIES))
    stored = {**ENTRIES, "1": {**ENTRIES["1"], "name": "Fr%C3%BCh"}}
    with pytest.raises(HomeAssistantError, match="another entry"):
        await clock.set_entry(stored, entry="1", active=False)


async def test_set_entry_without_an_answer(clock, monkeypatch):
    monkeypatch.setattr(irc_actions, "SCHEDULE_TIMEOUT", 0.01)
    await clock.feed(entryList=json.dumps(ENTRIES))
    with pytest.raises(HomeAssistantError, match="did not confirm"):
        await clock.call("set_entry", entry="1", active=False)


async def test_set_options(clock):
    await clock.call(
        "set_options", ring_duration="00:05:00", prepare_duration=0, snooze_duration=60, wake_sound="Bells",
        wake_volume=40, wake_volume_rising=True,
    )
    assert sorted(clock.commands) == [
        "setPrepDuration/0", "setRingDuration/300", "setSnoozeDuration/60", "setWakeAlarmSlopingOn/1",
        "setWakeAlarmSound/1", "setWakeAlarmVolume/40",
    ]


@pytest.mark.parametrize(
    ("data", "error"),
    [
        ({}, ServiceValidationError),
        ({"wake_volume": 40, "wake_sound": "Nothing"}, ServiceValidationError),
        ({"snooze_duration": 59}, vol.Invalid),
        ({"wake_volume": 101}, vol.Invalid),
        ({"wake_volume": 4}, vol.Invalid),
    ],
)
async def test_set_options_refuses_and_sends_nothing(clock, data, error):
    with pytest.raises(error):
        await clock.call("set_options", **data)
    assert clock.commands == []


async def test_set_options_the_logic_sets(hass, clock, monkeypatch):
    entity = hass.data["entity_components"]["sensor"].get_entity(clock.entity_id)
    monkeypatch.setitem(entity.control["details"], "snoozeDurationConnected", True)
    with pytest.raises(ServiceValidationError, match="logic"):
        await clock.call("set_options", ring_duration=300, snooze_duration=120)
    assert clock.commands == []


async def test_a_schedule_does_not_get_the_actions(hass, clock, loxapp3):
    daytimer = next(c for c in loxapp3["controls"].values() if c["type"] == "Daytimer")
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, daytimer["uuidAction"])
    try:
        await hass.services.async_call(DOMAIN, "alarm_clock_snooze", {"entity_id": entity_id}, blocking=True)
    except HomeAssistantError:
        pass
    assert clock.commands == []
