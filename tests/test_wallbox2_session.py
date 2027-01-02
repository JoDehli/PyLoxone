"""The values, session and unplug mode of a wallbox (``Wallbox2``).

States and commands are those of the Structure File 17.0; what it does not
describe is read as the Loxone web interface 17.3 does.
"""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.wallbox2 import (
    LoxoneWallbox2Select,
    LoxoneWallbox2Switch,
    merge_modes,
    parse_modes,
    switches_for,
)

UUID = "63746c3a-0300-96d6-ffff-0416c61726d30001c1"
STATES = {
    name: f"w-{name}"
    for name in (
        "enabled",
        "connected",
        "active",
        "loadshed",
        "phaseSwitching",
        "mode",
        "limit",
        "modes",
        "actual",
        "total",
        "session",
        "modeUnplug",
        "priority",
        "pricePerHour",
        "pricePerkWh",
        "limitedBy",
        "temporaryLimitation",
        "stateOfCharge",
    )
}
DETAILS = {
    "min": 1.4,
    "max": 11.0,
    "actualFormat": "%.2f kW",
    "totalFormat": "%.1f kWh",
    "connectedInputs": 31,
    "modes": [{"id": 1, "name": "Eco"}, {"id": 2}, {"id": 3, "name": "Fast"}, {"id": 99, "name": "Manual"}],
}
# 2026-01-15 07:00:00 UTC
SESSION = {
    "connect": 1768460400,
    "disconnect": 0,
    "start": 1768460460,
    "energy": 4.2,
    "power": 10.9,
    "price": 1.26,
    "user": "7",
}


@pytest.fixture
def loxapp3(loxapp3) -> dict:
    structure = copy.deepcopy(loxapp3)
    structure["controls"][UUID] = {
        "name": "Carport",
        "type": "Wallbox2",
        "uuidAction": UUID,
        "details": DETAILS,
        "states": STATES,
    }
    structure["msInfo"]["currency"] = "CHF"
    return structure


@pytest.fixture
async def push(hass, mock_connection, mock_entry, setup_loxone_entry):
    """Set up the entry and return a function that sends state values the way
    the Miniserver does, and returns the attributes of the switch."""
    await hass.config.async_set_time_zone("Europe/Vienna")
    await setup_loxone_entry(mock_entry)

    async def _push(**values):
        api = hass.data["loxone"][mock_entry.entry_id].api
        await api._fake_callback({STATES[name]: value for name, value in values.items()})  # noqa: SLF001
        await hass.async_block_till_done()
        return hass.states.get(_entity_id(hass, "switch", "allow")).attributes

    return _push


def _entity_id(hass, domain, key):
    return er.async_get(hass).async_get_entity_id(domain, "loxone", f"{UUID}-{key}")


def _switch(details=DETAILS, states=STATES) -> LoxoneWallbox2Switch:
    return LoxoneWallbox2Switch(
        {"name": "W", "type": "Wallbox2", "uuidAction": UUID, "details": details, "states": states}
    )


# --- Attributes ------------------------------------------------------------


async def test_values(push):
    attributes = await push(
        actual=10.9,
        total=1234.5,
        pricePerkWh=0.3,
        pricePerHour=0.0,
        priority=1.0,
        limitedBy=10.0,
        loadshed=2.0,
        temporaryLimitation=4.0,
        stateOfCharge=55.0,
    )
    expected = {
        "state_key": "enabled",
        "charging_power": 10.9,
        "power_unit": "kW",
        "meter_reading": 1234.5,
        "energy_unit": "kWh",
        "price_per_kwh": 0.3,
        "price_per_hour": 0.0,
        "priority": True,
        "limited_by": ["line_protection", "max_total_power"],
        "load_shedding": "reduced",
        "temporary_limitation": "start_delayed",
        "state_of_charge": 55.0,
        "allowed_by_logic": True,
        "managed": False,
    }
    assert {name: attributes[name] for name in expected} == expected


async def test_no_limitation(push):
    attributes = await push(limitedBy=0.0, loadshed=0.0, temporaryLimitation=0.0)
    assert attributes["limited_by"] == []
    assert attributes["load_shedding"] == "none"
    assert attributes["temporary_limitation"] == "none"
    attributes = await push(loadshed=1.0, temporaryLimitation=9.0)
    assert attributes["load_shedding"] == "paused"
    assert attributes["temporary_limitation"] is None


async def test_session(push):
    attributes = await push(session=json.dumps(SESSION))
    assert attributes["session_connected_at"] == "2026-01-15T08:00:00+01:00"
    assert attributes["session_disconnected_at"] is None
    assert attributes["session_started_at"] == "2026-01-15T08:01:00+01:00"
    assert attributes["session_energy"] == 4.2
    assert attributes["session_power"] == 10.9
    assert attributes["session_price"] == 1.26
    assert attributes["session_user"] == "7"
    assert not {"session_approved_by", "session_requested_energy", "session_vehicle"} & set(attributes)


async def test_optional_fields_of_the_session(push):
    extra = {"extAuthority": "Plugin", "requestedEnergy": 20, "vehicle": "AB12"}
    attributes = await push(session=json.dumps(SESSION | extra))
    assert attributes["session_approved_by"] == "Plugin"
    assert attributes["session_requested_energy"] == 20
    assert attributes["session_vehicle"] == "AB12"
    # Not known
    attributes = await push(session=json.dumps(SESSION | {"requestedEnergy": -1, "vehicle": "-1"}))
    assert not {"session_requested_energy", "session_vehicle"} & set(attributes)


@pytest.mark.parametrize("raw", ["", "not json", "[1]", "null"])
async def test_the_session_ends(push, raw):
    await push(session=json.dumps(SESSION))
    attributes = await push(session=raw)
    assert {value for name, value in attributes.items() if name.startswith("session_")} == {None}


async def test_no_price(push):
    attributes = await push(pricePerkWh=-1337.0, pricePerHour=-1337.0, session=json.dumps(SESSION | {"price": -1337}))
    assert attributes["price_per_kwh"] is None
    assert attributes["price_per_hour"] is None
    assert attributes["session_price"] is None


def test_only_what_the_wallbox_has():
    attributes = _switch(details={}, states={"enabled": "w-enabled"}).extra_state_attributes
    assert set(attributes) - {"uuid", "room", "category"} == {
        "state_key",
        "state_uuid",
        "device_type",
        "platform",
        "managed",
    }


def test_values_without_a_connected_input_are_left_out():
    attributes = _switch(details=DETAILS | {"connectedInputs": 0, "manager": "m"}).extra_state_attributes
    missing = {"charging_power", "session_power", "power_unit", "meter_reading", "session_energy", "energy_unit"}
    missing |= {"session_connected_at", "session_disconnected_at", "vehicle_connected"}
    assert not missing & set(attributes)
    assert "session_price" in attributes
    assert attributes["allowed_by_logic"] is False
    assert attributes["managed"] is True


def test_older_miniservers_do_not_tell_the_connected_inputs():
    details = {key: value for key, value in DETAILS.items() if key != "connectedInputs"}
    attributes = _switch(details=details).extra_state_attributes
    assert "charging_power" in attributes
    assert "allowed_by_logic" not in attributes


def test_every_attribute_has_a_name():
    texts = json.loads(
        (Path(__file__).parent.parent / "custom_components/loxone/translations/en.json").read_text(encoding="utf-8")
    )["entity"]["switch"]["wallbox"]["state_attributes"]
    switch = _switch()
    optional = {name for name, _ in switch._SESSION_OPTIONAL.values()} | {"state_of_charge"}  # noqa: SLF001
    assert (set(switch.extra_state_attributes) | optional) - set(texts) == set()


async def test_every_entity_tells_its_state(hass, push):
    await push(enabled=1.0)
    keys = {
        entry.entity_id: hass.states.get(entry.entity_id).attributes["state_key"]
        for entry in er.async_get(hass).entities.values()
        if entry.unique_id.startswith(UUID)
    }
    assert sorted(keys.values()) == sorted(
        ["enabled", "mode", "limit", "connected", "active", "loadshed", "phaseSwitching"]
    )


# --- Modes -----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        '[{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]',
        '{"id": 1, "name": "A"}, {"id": 2, "name": "B"}',
        [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}],
    ],
)
def test_modes_with_and_without_brackets(raw):
    assert parse_modes(raw) == [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]


@pytest.mark.parametrize("raw", ['{"id": 1, "name": "A"}', {"id": 1, "name": "A"}])
def test_a_single_mode(raw):
    assert parse_modes(raw) == [{"id": 1, "name": "A"}]


def test_merge_modes():
    configured = [{"id": 1, "name": "A", "value": 3}, {"id": 2, "name": "B"}]
    pushed = [{"id": 1, "value": 5}, {"id": 4, "name": "D"}, 7, {"name": "no id"}, {"id": [1]}]
    assert merge_modes(configured, pushed) == [
        {"id": 1, "name": "A", "value": 5},
        {"id": 2, "name": "B"},
        {"id": 4, "name": "D"},
    ]


async def test_pushed_names_without_brackets_reach_the_select(hass, push):
    await push(mode=1.0, modes='{"id": 1, "name": "Solar"}, {"id": 2, "name": "Night"}')
    state = hass.states.get(_entity_id(hass, "select", "mode"))
    assert state.state == "Solar"
    assert state.attributes["options"] == ["Solar", "Night", "Fast", "Manual"]


def test_the_structure_file_is_not_changed():
    before = copy.deepcopy(DETAILS)
    select = LoxoneWallbox2Select({"uuidAction": UUID, "details": DETAILS, "states": STATES})
    select._apply_modes([{"id": 1, "name": "Other"}])  # noqa: SLF001
    assert before == DETAILS


async def test_limit_is_rounded(push):
    assert (await push(limit=4.159999999999999))["limit"] == 4.16
    # What the Miniserver sends while charging is not allowed.
    assert (await push(enabled=0.0, limit=0.0))["limit"] == 0


async def test_currency(push):
    assert (await push(pricePerkWh=0.3))["currency"] == "CHF"


def test_no_currency_without_a_price_or_a_currency():
    control = {"name": "W", "type": "Wallbox2", "uuidAction": UUID, "details": DETAILS}
    [switch] = switches_for({**control, "states": {"enabled": "w-enabled"}}, "CHF")
    assert "currency" not in switch.extra_state_attributes
    for currency in (None, ""):
        [switch] = switches_for({**control, "states": STATES}, currency)
        assert "currency" not in switch.extra_state_attributes


# --- Mode after unplugging -------------------------------------------------


async def test_unplug_modes(push):
    # Without the mode that has no name, and without the manual one.
    assert (await push(modeUnplug=0.0))["unplug_modes"] == {"1": "Eco", "3": "Fast"}


async def test_unplug_mode(push):
    attributes = await push(modeUnplug=3.0)
    assert (attributes["unplug_mode_id"], attributes["unplug_mode"]) == (3, "Fast")
    attributes = await push(modes='{"id": 3, "name": "Turbo"}')
    assert attributes["unplug_mode"] == "Turbo"
    attributes = await push(modeUnplug=0.0)
    assert (attributes["unplug_mode_id"], attributes["unplug_mode"]) == (0, None)


async def _call(hass, action, entity_id, **data):
    await hass.services.async_call("loxone", action, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()
    # Commands are sent from a background task; a few loop turns let it finish.
    for _ in range(10):
        await asyncio.sleep(0)


async def _set_unplug_mode(hass, entity_id, **data):
    await _call(hass, "set_wallbox_unplug_mode", entity_id, **data)


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(("mode", "command"), [("Fast", "3"), (" Eco ", "1"), ("3", "3"), (1, "1"), (0, "0")])
async def test_set_unplug_mode(hass, mock_connection, mode, command):
    await _set_unplug_mode(hass, _entity_id(hass, "switch", "allow"), mode=mode)
    assert mock_connection.sent == [{"uuid": UUID, "value": f"modeUnplug/{command}", "code": None}]


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize("mode", ["Manual", 99, 2, 7, "nope", "", "1.5"])
async def test_set_unplug_mode_refuses_other_modes(hass, mock_connection, mode):
    with pytest.raises(ServiceValidationError, match=r"one of: Eco \(1\), Fast \(3\)"):
        await _set_unplug_mode(hass, _entity_id(hass, "switch", "allow"), mode=mode)
    assert mock_connection.sent == []


@pytest.mark.usefixtures("push")
async def test_set_unplug_mode_needs_a_mode(hass):
    with pytest.raises(vol.Invalid):
        await _set_unplug_mode(hass, _entity_id(hass, "switch", "allow"))


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("set_wallbox_mode", {"mode": "Eco"}),
        ("set_wallbox_limit", {"limit": 5}),
        ("set_wallbox_unplug_mode", {"mode": "Eco"}),
    ],
)
async def test_actions_are_only_for_wallboxes(hass, mock_connection, action, data):
    other = next(
        entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "switch" and entry.platform == "loxone" and not entry.unique_id.startswith(UUID)
        and hass.states.get(entry.entity_id).state != "unavailable"
    )
    with pytest.raises(ServiceValidationError, match="not a Loxone wallbox"):
        await _call(hass, action, other, **data)
    assert mock_connection.sent == []


async def test_set_unplug_mode_without_the_state():
    switch = _switch(states={"enabled": "w-enabled"})
    switch.entity_id = "switch.w"
    with pytest.raises(ServiceValidationError, match="has no mode for an unplugged vehicle"):
        await switch.async_set_unplug_mode("0")


# --- Mode and limit ---------------------------------------------------------


async def test_what_the_other_entities_show(push):
    attributes = await push(connected=1.0, active=1.0, phaseSwitching=0.0, mode=3.0, limit=7.4)
    expected = {
        "vehicle_connected": True,
        "charging": True,
        "phase_switching": False,
        "mode": "Fast",
        "mode_id": 3,
        "modes": {"1": "Eco", "2": "Mode 2", "3": "Fast", "99": "Manual"},
        "limit": 7.4,
        "min_limit": 1.4,
        "max_limit": 11.0,
    }
    assert {name: attributes[name] for name in expected} == expected
    attributes = await push(mode=99.0, modes='{"id": 1, "name": "Solar"}')
    assert attributes["mode"] == "Manual"
    assert attributes["modes"]["1"] == "Solar"


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(
    ("action", "data", "command"),
    [
        ("set_wallbox_mode", {"mode": "Fast"}, "setmode/3"),
        ("set_wallbox_mode", {"mode": "Mode 2"}, "setmode/2"),
        ("set_wallbox_mode", {"mode": 1}, "setmode/1"),
        ("set_wallbox_mode", {"mode": "Manual"}, "setmode/99"),
        ("set_wallbox_limit", {"limit": 7.4}, "manualLimit/7.4"),
        ("set_wallbox_limit", {"limit": "11"}, "manualLimit/11.0"),
    ],
)
async def test_set_mode_and_limit(hass, mock_connection, action, data, command):
    await _call(hass, action, _entity_id(hass, "switch", "allow"), **data)
    assert mock_connection.sent == [{"uuid": UUID, "value": command, "code": None}]


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(
    ("action", "data", "error"),
    [
        ("set_wallbox_mode", {"mode": "nope"}, r"one of: Eco \(1\), Mode 2 \(2\), Fast \(3\), Manual \(99\)"),
        ("set_wallbox_mode", {"mode": 0}, "no charging mode"),
        ("set_wallbox_limit", {"limit": 1}, "from 1.4 to 11 kW"),
        ("set_wallbox_limit", {"limit": 22}, "from 1.4 to 11 kW"),
        ("set_wallbox_limit", {"limit": float("nan")}, "."),
    ],
)
async def test_set_mode_and_limit_refuse_other_values(hass, mock_connection, action, data, error):
    with pytest.raises((ServiceValidationError, vol.Invalid), match=error):
        await _call(hass, action, _entity_id(hass, "switch", "allow"), **data)
    assert mock_connection.sent == []


@pytest.mark.parametrize("details", [{}, {"min": 5, "max": 1}, {"min": None, "max": 11}])
async def test_no_limit_without_a_valid_range(details):
    switch = _switch(details=details)
    switch.entity_id = "switch.w"
    assert not {"min_limit", "max_limit"} & set(switch.extra_state_attributes)
    with pytest.raises(ServiceValidationError, match="no limit"):
        await switch.async_set_limit(5)


async def test_set_mode_without_the_state():
    switch = _switch(states={"enabled": "w-enabled"})
    switch.entity_id = "switch.w"
    with pytest.raises(ServiceValidationError, match="no charging mode"):
        await switch.async_set_mode("1")
