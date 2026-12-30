"""The heating and cooling schedule of the room controller V2."""

from __future__ import annotations

import asyncio

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.loxone.const import DOMAIN, EVENT
from custom_components.loxone import irc_actions
from custom_components.loxone.irc_schedule import (DAYS_SCHEMA, all_modes, build_schedule, decode_value,
                                                   encode_value, parse_mode_list)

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
        "other_modes": [],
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


# --- changing it -------------------------------------------------------------

ROOM = "63746c3a-0126-9647-ffff-f6f6d20436f6000038"
MORNING = {"from": 300, "to": 420, "temperature_mode": "comfort"}


@pytest.mark.parametrize("value", [0, 1, 2, 57648, (0xFFCE << 8) | 0x70])
def test_encoding_is_the_opposite_of_decoding(value):
    assert encode_value(decode_value(float(value))) == value


@pytest.mark.parametrize(
    "entries",
    [
        [{**MORNING, "to": 300}],
        [{**MORNING, "to": 1441}],
        [{**MORNING, "from": -1}],
        [MORNING, {**MORNING, "from": 400, "to": 500}],
        [{**MORNING, "temperature": 21}],
        [{**MORNING, "temperature_mode": "fixed"}],
        [{**MORNING, "temperature_mode": "party"}],
    ],
)
def test_refused_entries(entries):
    with pytest.raises(vol.Invalid):
        DAYS_SCHEMA([{"mode": 3, "entries": entries}])


def test_an_operating_mode_can_be_given_once():
    with pytest.raises(vol.Invalid):
        DAYS_SCHEMA([{"mode": 3, "entries": []}, {"mode": 3, "entries": []}])


@pytest.fixture
async def room(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    await _push(hass, mock_entry, ENTRIES, TABLE)
    await _push(hass, mock_entry, MODE_LIST, NAMES)
    return mock_entry


def _set(hass, *days):
    return hass.async_create_task(
        hass.services.async_call(
            DOMAIN,
            "set_schedule",
            {"entity_id": "climate.bedroom_bedroom_controller", "days": list(days)},
            blocking=True,
        )
    )


async def _sent(mock_connection):
    for _ in range(20):
        await asyncio.sleep(0)
    return [(c["uuid"], c["value"]) for c in mock_connection.sent]


async def test_set_schedule_sends_the_others_as_they_were(hass, mock_connection, room):
    task = _set(hass, {"mode": 3, "entries": [MORNING]})
    assert await _sent(mock_connection) == [(ROOM, "set/2/4;0;1440;57648;0/3;300;420;1;0")]
    # Not done before the Miniserver has it, nor by the old one sent again.
    await hass.data[DOMAIN][room.entry_id].api._fake_callback({ENTRIES: TABLE})
    await _sent(mock_connection)
    assert not task.done()
    new = {"default_value": 0.0, "entries": [entry(3, 300, 420, 1.0), entry(4, 0, 1440, 57648.0)]}
    await hass.data[DOMAIN][room.entry_id].api._fake_callback({ENTRIES: new})
    await task
    assert _climate(hass).attributes["schedule"]["entries"][0]["from"] == 300


async def test_set_schedule_of_several_days(hass, mock_connection, room):
    fixed = {"from": 0, "to": 1440, "temperature_mode": "fixed", "temperature": 22.5, "heating": True, "need_activate": True}
    task = _set(hass, {"mode": 0, "entries": [fixed]}, {"mode": 3, "entries": []}, {"mode": 4, "entries": []})
    assert await _sent(mock_connection) == [(ROOM, "set/1/0;0;1440;57648;1")]
    await hass.data[DOMAIN][room.entry_id].api._fake_callback(
        {ENTRIES: {"default_value": 0.0, "entries": [{**entry(0, 0, 1440, 57648.0), "need_activate": True}]}}
    )
    await task


async def test_nothing_is_sent_for_the_same_schedule(hass, mock_connection, room):
    await _set(
        hass,
        {"mode": 3, "entries": [
            {"from": 960, "to": 1320, "temperature_mode": "comfort"},
            {"from": 360, "to": 480, "temperature_mode": "comfort"},
        ]},
    )
    assert await _sent(mock_connection) == []


async def test_a_schedule_that_is_not_taken_fails(hass, mock_connection, room, monkeypatch):
    monkeypatch.setattr(irc_actions, "SCHEDULE_TIMEOUT", 0.01)
    with pytest.raises(HomeAssistantError, match="did not confirm"):
        await _set(hass, {"mode": 3, "entries": [MORNING]})
    assert len(_climate(hass).attributes["schedule"]["entries"]) == 3


async def test_unknown_mode_and_temperature_are_refused(hass, mock_connection, room):
    with pytest.raises(ServiceValidationError, match="no operating mode 12"):
        await _set(hass, {"mode": 12, "entries": [MORNING]})
    with pytest.raises(ServiceValidationError, match="outside"):
        await _set(hass, {"mode": 3, "entries": [
            {"from": 0, "to": 60, "temperature_mode": "fixed", "temperature": 90, "heating": True},
        ]})
    assert await _sent(mock_connection) == []


async def test_no_schedule_to_change(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    with pytest.raises(ServiceValidationError, match="has no schedule"):
        await _set(hass, {"mode": 3, "entries": [MORNING]})


async def test_a_refused_schedule_fails_at_once(hass, mock_connection, room):
    task = _set(hass, {"mode": 3, "entries": [MORNING]})
    await _sent(mock_connection)
    callback = hass.data[DOMAIN][room.entry_id].api._fake_callback
    # The reply to another command is not about the schedule.
    await callback({"control": "dev/sps/io/other/set/1", "value": "", "Code": 404})
    await _sent(mock_connection)
    assert not task.done()
    await callback({"control": f"dev/sps/io/{ROOM}/set/2/x", "value": "", "Code": 404})
    with pytest.raises(HomeAssistantError, match="code 404"):
        await task


async def test_what_applies_anyway_is_not_sent(hass, mock_connection, room):
    # The table's default is eco, which the Miniserver does not store.
    eco = {"from": 0, "to": 360, "temperature_mode": "eco"}
    task = _set(hass, {"mode": 3, "entries": [eco]})
    assert await _sent(mock_connection) == [(ROOM, "set/1/4;0;1440;57648;0")]
    await hass.data[DOMAIN][room.entry_id].api._fake_callback(
        {ENTRIES: {"default_value": 0.0, "entries": [entry(4, 0, 1440, 57648.0)]}}
    )
    await task


async def test_another_schedule_than_sent_is_an_error(hass, mock_connection, room):
    task = _set(hass, {"mode": 3, "entries": [MORNING]})
    await _sent(mock_connection)
    await hass.data[DOMAIN][room.entry_id].api._fake_callback(
        {ENTRIES: {"default_value": 0.0, "entries": []}}
    )
    with pytest.raises(HomeAssistantError, match="stored another"):
        await task


async def test_a_mode_the_room_does_not_use_yet_is_added_first(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)
    entity = hass.data["entity_components"]["climate"].get_entity("climate.bedroom_bedroom_controller")
    entity._every_mode = all_modes(
        {"operatingModes": {"-15": "Evening", "0": "Holiday", "3": "Monday", "-1": "Alarm", "10": "Heating"}}
    )
    await _push(hass, mock_entry, ENTRIES, TABLE)
    await _push(hass, mock_entry, MODE_LIST, NAMES)
    assert _climate(hass).attributes["schedule"]["other_modes"] == [
        {"id": 10, "name": "Heating"}, {"id": -1, "name": "Alarm"}, {"id": -15, "name": "Evening"},
    ]
    task = _set(hass, {"mode": -15, "entries": [MORNING]})
    assert await _sent(mock_connection) == [(ROOM, "modeslist/-15,0,3,4")]
    callback = hass.data[DOMAIN][mock_entry.entry_id].api._fake_callback
    await callback({MODE_LIST: r'0:mode=-15;name=\"Evening\",1:mode=0;name=\"Holiday\",2:mode=3;name=\"Monday\",3:mode=4;name=\"Tuesday\"'})
    sent = await _sent(mock_connection)
    assert sent[1:] == [(ROOM, "set/4/3;960;1320;1;0/3;360;480;1;0/4;0;1440;57648;0/-15;300;420;1;0")]
    await callback({ENTRIES: {**TABLE, "entries": [*TABLE["entries"], entry(-15, 300, 420, 1.0)]}})
    await task


async def test_a_refused_mode_leaves_the_schedule_alone(hass, mock_connection, room):
    hass.data["entity_components"]["climate"].get_entity(
        "climate.bedroom_bedroom_controller"
    )._every_mode = [{"id": -1, "name": "Alarm"}]
    await _push(hass, room, MODE, 4.0)
    task = _set(hass, {"mode": -1, "entries": [MORNING]})
    await _sent(mock_connection)
    await hass.data[DOMAIN][room.entry_id].api._fake_callback(
        {"control": f"dev/sps/io/{ROOM}/modeslist/-1,0,3,4", "value": "", "Code": 404}
    )
    with pytest.raises(HomeAssistantError, match="code 404"):
        await task
    assert len(await _sent(mock_connection)) == 1


def _set_modes(hass, *modes):
    return hass.async_create_task(
        hass.services.async_call(
            DOMAIN,
            "set_schedule_modes",
            {"entity_id": "climate.bedroom_bedroom_controller", "modes": list(modes)},
            blocking=True,
        )
    )


TWO = r'0:mode=0;name=\"Holiday\",1:mode=-8;name=\"Vacation\",2:mode=3;name=\"Monday\",3:mode=4;name=\"Tuesday\"'


async def test_priority_of_the_modes(hass, mock_connection, room):
    await _push(hass, room, MODE_LIST, TWO)
    await _set_modes(hass, 0, -8)
    assert await _sent(mock_connection) == []
    task = _set_modes(hass, -8, 0)
    assert await _sent(mock_connection) == [(ROOM, "modeslist/-8,0,3,4")]
    swapped = TWO.replace("0:mode=0", "1:mode=0", 1).replace("1:mode=-8", "0:mode=-8", 1)
    await hass.data[DOMAIN][room.entry_id].api._fake_callback({MODE_LIST: swapped})
    await task
    assert len(await _sent(mock_connection)) == 1


async def test_a_removed_mode_goes_with_its_entries(hass, mock_connection, room):
    await _push(hass, room, MODE_LIST, TWO)
    await _push(hass, room, ENTRIES, {**TABLE, "entries": [entry(-8, 0, 60, 1.0), entry(4, 0, 1440, 57648.0)]})
    task = _set_modes(hass, 0)
    await _sent(mock_connection)
    callback = hass.data[DOMAIN][room.entry_id].api._fake_callback
    await callback({MODE_LIST: NAMES})
    assert await _sent(mock_connection) == [
        (ROOM, "modeslist/0,3,4"), (ROOM, "set/1/4;0;1440;57648;0")
    ]
    await callback({ENTRIES: {**TABLE, "entries": [entry(4, 0, 1440, 57648.0)]}})
    await task


@pytest.mark.parametrize("modes", [[3], [0, 0], [0, 12]])
async def test_refused_mode_lists(hass, mock_connection, room, modes):
    with pytest.raises((vol.Invalid, ServiceValidationError)):
        await _set_modes(hass, *modes)
    assert await _sent(mock_connection) == []


async def test_added_after_the_coordinator_is_gone(hass, mock_connection, room):
    """An entity that is added while its entry goes away has no schedule, and no error."""
    entity = hass.data["entity_components"]["climate"].get_entity(
        "climate.bedroom_bedroom_controller"
    )
    coordinator = hass.data[DOMAIN].pop(room.entry_id)
    try:
        await entity.async_added_to_hass()
    finally:
        hass.data[DOMAIN][room.entry_id] = coordinator
