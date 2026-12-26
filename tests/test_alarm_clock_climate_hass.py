"""Through Home Assistant: the alarm clock entry actions and the climate mode timer."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er

FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3_harness.json"
ALARM = "ac000000-0000-0000-ffff000000000001"
HVAC = "ac000000-0000-0000-ffff000000000002"


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    structure["controls"][ALARM] = {
        "name": "Wake up", "type": "AlarmClock", "uuidAction": ALARM, "room": "", "cat": "", "details": {},
        "states": {"entryList": f"{ALARM}-entries"},
    }
    structure["controls"][HVAC] = {
        "name": "HVAC", "type": "ClimateControllerUS", "uuidAction": HVAC, "room": "", "cat": "",
        "details": {"connectedInputs": 0},
        "states": {"mode": f"{HVAC}-mode", "modeTimerUntil": f"{HVAC}-mode-timer"},
    }
    return structure


async def _setup(hass, mock_entry):
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()


def _entity(hass, domain, unique_id):
    return er.async_get(hass).async_get_entity_id(domain, "loxone", unique_id)


async def test_alarm_entry_actions(hass, mock_connection, mock_entry, enable_custom_integrations):
    await _setup(hass, mock_entry)
    mock_connection.feed(f"{ALARM}-entries", json.dumps(
        {"1": {"name": "Work", "isActive": True, "alarmTime": 23400, "modes": [3, 4, 5, 6, 7]}}))
    await hass.async_block_till_done()
    entries = _entity(hass, "sensor", f"{ALARM}-entries")
    await hass.services.async_call("loxone", "set_alarm_clock_entry",
                                   {"entity_id": entries, "name": "Gym", "time": "05:45", "modes": ["Monday"]},
                                   blocking=True)
    await hass.services.async_call("loxone", "delete_alarm_clock_entry", {"entity_id": entries, "entry": "Work"},
                                   blocking=True)
    sent = [c["value"] for c in mock_connection.sent if c["uuid"] == ALARM]
    assert sent == ["entryList/put/2/Gym/20700/1/3", "entryList/delete/1"]
    await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()


async def test_mode_timer_uses_mode_after_timer(hass, mock_connection, mock_entry, enable_custom_integrations):
    await _setup(hass, mock_entry)
    mock_connection.feed(f"{HVAC}-mode", 2)
    mock_connection.feed(f"{HVAC}-mode-timer", 0)
    await hass.async_block_till_done()
    after = _entity(hass, "select", f"{HVAC}-mode-after-timer")
    await hass.services.async_call("select", "select_option", {"entity_id": after, "option": "Off"}, blocking=True)
    timer = _entity(hass, "datetime", f"{HVAC}-mode-timer")
    await hass.services.async_call("datetime", "set_value",
                                   {"entity_id": timer, "datetime": "2030-01-01 12:00:00+00:00"}, blocking=True)
    seconds = int((dt.datetime(2030, 1, 1, 12, tzinfo=dt.UTC) - dt.datetime(2009, 1, 1, tzinfo=dt.UTC))
                  .total_seconds())
    sent = [c["value"] for c in mock_connection.sent if c["uuid"] == HVAC]
    assert sent == [f"startmodetimer/2/{seconds}/0"]
    await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()
