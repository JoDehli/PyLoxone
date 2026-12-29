"""The heating and cooling schedule of the room controller V2 (read only)."""

from __future__ import annotations

import pytest

from custom_components.loxone.const import DOMAIN, EVENT
from custom_components.loxone.irc_schedule import build_schedule, decode_value, parse_mode_list

ENTRIES = "37333735-0139-9336-ffff-d303133382d3000057"
MODE = "37333735-013a-9336-ffff-d303133382d3000058"
MODE_LIST = "37333735-013b-9336-ffff-d303133382d3000059"
NAMES = '0:mode=0;name="Holiday",1:mode=3;name="Monday",2:mode=4;name="Tuesday"'


def entry(mode, start, end, value):
    return {"mode": mode, "from": start, "to": end, "need_activate": False, "value": value}


TABLE = {
    "default_value": 0.0,
    "entries": [entry(3, 960, 1320, 1.0), entry(3, 360, 480, 1.0), entry(4, 0, 1440, 57648.0)],
}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0, {"temperature_mode": "eco"}),
        (1.0, {"temperature_mode": "comfort"}),
        (2.0, {"temperature_mode": "building_protection"}),
        (9.0, {"temperature_mode": None}),
        # The example of Loxone's structure file document: 22.5 degrees, heating only.
        (57648.0, {"temperature_mode": "fixed", "temperature": 22.5, "heating": True, "cooling": False}),
        # -5 degrees, heating and cooling.
        (
            float((0xFFCE << 8) | 0x70),
            {"temperature_mode": "fixed", "temperature": -5.0, "heating": True, "cooling": True},
        ),
    ],
)
def test_value_of_an_entry(value, expected):
    assert decode_value(value) == expected


def test_mode_list_keeps_the_priority():
    assert parse_mode_list('1:mode=3;name="Monday",0:mode=7;name="Away, far"') == [
        {"id": 7, "name": "Away, far"},
        {"id": 3, "name": "Monday"},
    ]
    assert parse_mode_list(None) == []
    assert parse_mode_list(0.0) == []


def test_mode_list_as_the_miniserver_sends_it():
    raw = r'0:mode=-8;name=\"Ferie bolig\",1:mode=-14;name=\"Kortferie\",2:mode=3;name=\"Mandag\"'
    assert parse_mode_list(raw) == [
        {"id": -8, "name": "Ferie bolig"},
        {"id": -14, "name": "Kortferie"},
        {"id": 3, "name": "Mandag"},
    ]


def test_no_schedule_before_the_table_arrives():
    assert build_schedule(None, NAMES, 3.0) is None
    assert build_schedule(0.0, NAMES, 3.0) is None


def _climate(hass):
    return hass.states.get("climate.bedroom_bedroom_controller")


async def _push(hass, entry, uuid, value):
    """Deliver a message the way the listener does."""
    await hass.data[DOMAIN][entry.entry_id].api._fake_callback({uuid: value})
    await hass.async_block_till_done()


async def test_schedule_attribute(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    coordinator = hass.data[DOMAIN][mock_entry.entry_id]
    assert coordinator.api.forward_daytimer_weather is True
    assert "schedule" not in _climate(hass).attributes
    on_bus = []
    hass.bus.async_listen(EVENT, lambda event: on_bus.append(event.data))

    await _push(hass, mock_entry, ENTRIES, TABLE)
    await _push(hass, mock_entry, MODE_LIST, NAMES)
    await _push(hass, mock_entry, MODE, 3.0)

    assert _climate(hass).attributes["schedule"] == {
        "active_mode": 3,
        "modes": [
            {"id": 0, "name": "Holiday"},
            {"id": 3, "name": "Monday"},
            {"id": 4, "name": "Tuesday"},
        ],
        "default": {"temperature_mode": "eco"},
        "entries": [
            {"mode": 3, "from": 360, "to": 480, "temperature_mode": "comfort"},
            {"mode": 3, "from": 960, "to": 1320, "temperature_mode": "comfort"},
            {
                "mode": 4, "from": 0, "to": 1440, "temperature_mode": "fixed",
                "temperature": 22.5, "heating": True, "cooling": False,
            },
        ],
    }
    # The table itself stays off the event bus, where entities expect values.
    assert not any(ENTRIES in data for data in on_bus)

    await _push(hass, mock_entry, MODE, 4.0)
    assert _climate(hass).attributes["schedule"]["active_mode"] == 4


def test_entry_that_waits_for_presence():
    table = {"default_value": 0.0, "entries": [{**entry(3, 0, 60, 1.0), "need_activate": True}]}
    assert build_schedule(table, NAMES, 3.0)["entries"] == [
        {"mode": 3, "from": 0, "to": 60, "temperature_mode": "comfort", "need_activate": True}
    ]


async def test_weather_tables_are_ignored(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    on_bus = []
    hass.bus.async_listen(EVENT, lambda event: on_bus.append(event.data))
    await _push(hass, mock_entry, "weather-uuid", {"last_update": 1, "entries": []})
    assert on_bus == []
    assert hass.data[DOMAIN][mock_entry.entry_id].daytimers == {}
