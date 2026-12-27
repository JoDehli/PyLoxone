"""The operating mode schedule calendar."""

import datetime as dt
import json
from unittest.mock import AsyncMock

from homeassistant.util import dt as dt_util

from custom_components.loxone.const import DOMAIN

ENTRIES = [
    {"uuid": "e1", "name": "Christmas", "operatingMode": 3, "calMode": 0, "calModeAttr": "12/25"},
    {"uuid": "e2", "name": "Summer", "operatingMode": 11, "calMode": 3, "calModeAttr": "2026/7/20/2026/8/2"},
]


def _reply(command, matcher, timeout):
    return json.dumps({"LL": {"control": "dev/sps/calendargetentries", "value": json.dumps(ENTRIES), "Code": "200"}})


async def _setup(hass, monkeypatch, mock_entry, setup_loxone_entry, reply=_reply):
    from pyloxone_api.connection import LoxoneConnection

    monkeypatch.setattr(LoxoneConnection, "_request_bare_reply", AsyncMock(side_effect=reply), raising=True)
    await setup_loxone_entry(mock_entry)
    api = hass.data[DOMAIN][mock_entry.entry_id].api
    api.structure_file.setdefault("operatingModes", {"3": "Holiday", "11": "Vacation"})
    entity = next(iter(hass.data["entity_components"]["calendar"].entities))
    await entity.coordinator.async_refresh()
    await hass.async_block_till_done()
    return entity


async def test_events_of_the_schedule(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    entity = await _setup(hass, monkeypatch, mock_entry, setup_loxone_entry)
    entity_id = entity.entity_id
    start = dt_util.as_utc(dt.datetime(2026, 7, 1, tzinfo=dt_util.get_default_time_zone()))
    end = dt_util.as_utc(dt.datetime(2027, 1, 1, tzinfo=dt_util.get_default_time_zone()))
    events = await entity.async_get_events(hass, start, end)
    assert [(e.summary, e.start, e.end) for e in events] == [
        ("Summer (Vacation)", dt.date(2026, 7, 20), dt.date(2026, 8, 3)),
        ("Christmas (Holiday)", dt.date(2026, 12, 25), dt.date(2026, 12, 26)),
    ]
    assert events[1].description == "Operating mode: Holiday"
    assert hass.states.get(entity_id).attributes["friendly_name"].endswith("Operating mode schedule")


async def test_refused_schedule_makes_the_calendar_unavailable(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    def refused(command, matcher, timeout):
        return json.dumps({"LL": {"control": "dev/sps/calendargetentries", "value": "", "Code": "403"}})

    entity = await _setup(hass, monkeypatch, mock_entry, setup_loxone_entry, refused)
    assert hass.states.get(entity.entity_id).state == "unavailable"
    assert entity.coordinator.update_interval == dt.timedelta(hours=24)
