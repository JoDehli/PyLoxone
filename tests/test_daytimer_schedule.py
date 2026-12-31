"""The schedule of a Daytimer: attribute and action."""

from __future__ import annotations

import asyncio

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone import irc_actions
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls.daytimer import LoxoneDaytimerSensor
from custom_components.loxone.daytimer_schedule import DAYS_SCHEMA

MODES = r'0:mode=3;name=\"Monday\",1:mode=4;name=\"Tuesday\",2:mode=5;name=\"Wednesday\"'


def raw(mode, start, end, value=0.0, need_activate=False):
    return {"mode": mode, "from": start, "to": end, "need_activate": need_activate, "value": value}


ANALOG = [raw(4, 0, 1440, 1.0), raw(3, 600, 700, 21.3, True), raw(3, 0, 60, 1.0)]
DIGITAL = [raw(3, 0, 1440, need_activate=True), raw(4, 60, 120)]


class Daytimer:
    """One Daytimer of the harness structure."""

    def __init__(self, hass, connection, entry, control):
        self.hass, self.connection, self.entry, self.control = hass, connection, entry, control
        self.uuid = control["uuidAction"]
        self.entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, self.uuid)

    @property
    def schedule(self):
        return self.hass.states.get(self.entity_id).attributes.get("schedule")

    async def push(self, name, value):
        await self.receive({self.control["states"][name]: value})

    async def table(self, entries):
        await self.push("entriesAndDefaultValue", {"default_value": 0.0, "entries": entries})

    async def receive(self, message):
        await self.hass.data[DOMAIN][self.entry.entry_id].api._fake_callback(message)
        await self.hass.async_block_till_done()

    def set(self, *days):
        return self.hass.async_create_task(
            self.hass.services.async_call(
                DOMAIN, "daytimer_set_schedule", {"entity_id": self.entity_id, "days": list(days)}, blocking=True
            )
        )

    async def sent(self):
        for _ in range(20):
            await asyncio.sleep(0)
        assert all(c["uuid"] == self.uuid for c in self.connection.sent)
        return [c["value"] for c in self.connection.sent]


@pytest.fixture
async def daytimers(hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    found = {
        c["details"]["analog"]: Daytimer(hass, mock_connection, mock_entry, c)
        for c in loxapp3["controls"].values()
        if c["type"] == "Daytimer"
    }
    assert found[True].schedule is None
    for daytimer, entries in ((found[True], ANALOG), (found[False], DIGITAL)):
        await daytimer.push("modeList", MODES)
        await daytimer.push("mode", 3.0)
        await daytimer.table(entries)
    return found


async def test_analog_attribute(daytimers):
    assert daytimers[True].schedule == {
        "active_mode": 3,
        "modes": [{"id": 3, "name": "Monday"}, {"id": 4, "name": "Tuesday"}, {"id": 5, "name": "Wednesday"}],
        "other_modes": [],
        "default": {"value": 0.0},
        "entries": [
            {"mode": 3, "from": 0, "to": 60, "value": 1.0},
            {"mode": 3, "from": 600, "to": 700, "value": 21.3, "need_activate": True},
            {"mode": 4, "from": 0, "to": 1440, "value": 1.0},
        ],
    }
    await daytimers[True].push("mode", 4.0)
    assert daytimers[True].schedule["active_mode"] == 4


async def test_digital_attribute_has_no_values(daytimers):
    schedule = daytimers[False].schedule
    assert schedule["default"] == {}
    assert schedule["entries"] == [
        {"mode": 3, "from": 0, "to": 1440, "need_activate": True},
        {"mode": 4, "from": 60, "to": 120},
    ]


async def test_name_of_a_mode_the_block_does_not_use(
    hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry, monkeypatch
):
    # The structure is shared by all tests.
    monkeypatch.setitem(loxapp3, "operatingModes", {"3": "Mon", "8": "Holiday"})
    await setup_loxone_entry(mock_entry)
    control = next(c for c in loxapp3["controls"].values() if c["type"] == "Daytimer")
    daytimer = Daytimer(hass, mock_connection, mock_entry, control)
    await daytimer.push("modeList", MODES)
    # The block's own name first, then the Miniserver's, else none.
    for mode, name in ((3.0, "Monday"), (8.0, "Holiday"), (99.0, None)):
        await daytimer.push("mode", mode)
        attributes = hass.states.get(daytimer.entity_id).attributes
        assert (attributes["mode_id"], attributes["mode"]) == (int(mode), name)


def test_schedule_is_not_recorded():
    assert "schedule" in LoxoneDaytimerSensor._unrecorded_attributes  # noqa: SLF001


async def test_set_analog_schedule(daytimers):
    daytimer = daytimers[True]
    task = daytimer.set({"mode": 5, "entries": [{"from": 1040, "to": 1100, "value": 22.5, "need_activate": True}]})
    # The others as they were, the value last.
    assert await daytimer.sent() == ["set/4/4;0;1440;0;1/3;600;700;1;21.3/3;0;60;0;1/5;1040;1100;1;22.5"]
    assert not task.done()
    await daytimer.table([*ANALOG, raw(5, 1040, 1100, 22.5, True)])
    await task


async def test_set_digital_schedule(daytimers):
    daytimer = daytimers[False]
    task = daytimer.set({"mode": 4, "entries": [{"from": 30, "to": 90}]})
    assert await daytimer.sent() == ["set/2/3;0;1440;1/4;30;90;0"]
    await daytimer.table([DIGITAL[0], raw(4, 30, 90)])
    await task


async def test_weekday_without_a_mode_or_entries(daytimers):
    """Sunday is neither in the mode list nor in an entry here."""
    daytimer = daytimers[False]
    task = daytimer.set({"mode": 9, "entries": [{"from": 0, "to": 60}]})
    assert await daytimer.sent() == ["set/3/3;0;1440;1/4;60;120;0/9;0;60;0"]
    await daytimer.table([*DIGITAL, raw(9, 0, 60)])
    await task


async def test_clear_all_days(daytimers):
    daytimer = daytimers[False]
    task = daytimer.set({"mode": 3, "entries": []}, {"mode": 4, "entries": []})
    assert await daytimer.sent() == ["set/0"]
    await daytimer.table([])
    await task
    assert daytimer.schedule["entries"] == []


async def test_same_schedule_sends_nothing(daytimers):
    await daytimers[False].set({"mode": 4, "entries": [{"from": 60, "to": 120}]})
    assert await daytimers[False].sent() == []


@pytest.mark.parametrize(
    ("analog", "day", "message"),
    [
        (True, {"mode": 3, "entries": [{"from": 0, "to": 60}]}, "needs a value"),
        (False, {"mode": 3, "entries": [{"from": 0, "to": 60, "value": 1}]}, "have no value"),
        (False, {"mode": 0, "entries": [{"from": 0, "to": 60}]}, "operating mode 0"),
    ],
)
async def test_refused_before_sending(daytimers, analog, day, message):
    with pytest.raises(ServiceValidationError, match=message):
        await daytimers[analog].set(day)
    assert await daytimers[analog].sent() == []


@pytest.mark.parametrize(
    "entries",
    [
        [{"from": 60, "to": 60}],
        [{"from": 0, "to": 1441}],
        [{"from": 0, "to": 60}, {"from": 30, "to": 90}],
        [{"from": 0, "to": 60, "value": float("nan")}],
        [{"from": 0, "to": 60, "value": float("inf")}],
    ],
)
def test_unusable_entries(entries):
    with pytest.raises(vol.Invalid):
        DAYS_SCHEMA([{"mode": 3, "entries": entries}])


async def test_no_schedule_to_change(hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    control = next(c for c in loxapp3["controls"].values() if c["type"] == "Daytimer" and not c["details"]["analog"])
    with pytest.raises(ServiceValidationError, match="has no schedule"):
        await Daytimer(hass, mock_connection, mock_entry, control).set({"mode": 3, "entries": []})


async def test_refused_by_the_miniserver(daytimers):
    daytimer = daytimers[False]
    task = daytimer.set({"mode": 3, "entries": []}, {"mode": 4, "entries": []})
    await daytimer.sent()
    await daytimer.receive({"control": f"dev/sps/io/{daytimer.uuid}/set/0", "value": "", "Code": 404})
    with pytest.raises(HomeAssistantError, match="code 404"):
        await task


async def test_no_answer_is_an_error(daytimers, monkeypatch):
    monkeypatch.setattr(irc_actions, "SCHEDULE_TIMEOUT", 0.01)
    with pytest.raises(HomeAssistantError, match="did not confirm"):
        await daytimers[False].set({"mode": 3, "entries": []})


async def test_another_schedule_than_sent_is_an_error(daytimers):
    daytimer = daytimers[False]
    task = daytimer.set({"mode": 3, "entries": []})
    await daytimer.sent()
    await daytimer.table([])
    with pytest.raises(HomeAssistantError, match="another schedule"):
        await task
