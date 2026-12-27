"""The "Schedule" sensor of a daytimer: its entries per operating mode."""

import datetime as dt

from homeassistant.const import Platform
from homeassistant.util import dt as dt_util

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.daytimer import mode_name, mode_names_from_list
from tests.spec_helpers import build, loxconfig, make_control, push

IRC = "ds000000-0000-0000-ffff000000000001"
UUID = "ds000000-0000-0000-ffff000000000002"


def _local(year, month, day, hour=0, minute=0):
    return dt.datetime(year, month, day, hour, minute, tzinfo=dt_util.get_default_time_zone())


def _schedule(control, operating_modes=None):
    structure = loxconfig(control)
    if operating_modes:
        structure["operatingModes"] = operating_modes
    entities = build_control_entities(Platform.SENSOR, SetupContext(None, None, None, structure, None))
    for entity in entities:
        entity.async_write_ha_state = lambda: None
    return next(e for e in entities if e.unique_id.endswith("-schedule"))


async def test_room_controller_schedule(freezer):
    freezer.move_to(_local(2026, 12, 21, 12))  # a Monday, noon
    sub = {"name": "Heating and Cooling", "type": "IRCV2Daytimer", "uuidAction": f"{IRC}/daytimer",
           "details": {"analog": True, "format": "%.1f °"},
           "states": {"value": "s-value", "entriesAndDefaultValue": "s-entries", "modeList": "s-modes",
                      "mode": "s-mode"}}
    parent = make_control("IRoomControllerV2", IRC, ["tempActual"], name="Office", subControls={sub["uuidAction"]: sub})
    schedule = _schedule(parent, {"3": "Monday"})
    assert schedule.name == "Office Heating and Cooling Schedule"
    assert schedule.entity_registry_enabled_default is True
    table = {"default_value": 0.0, "entries": [
        {"mode": 3, "from": 360, "to": 1320, "need_activate": False, "value": 1.0},
        {"mode": 1, "from": 0, "to": 1440, "need_activate": False, "value": 57648.0},
    ]}
    await push([schedule], entries=table, modes='0:mode=0;name=\\"Holiday\\",1:mode=1;name=\\"Vacation\\"')
    # The state is what the schedule gives now: Monday noon, by name.
    assert schedule.native_value == "Comfort temperature"
    attributes = schedule.extra_state_attributes
    assert attributes["entry_count"] == 2
    assert attributes["operating_mode"] == "Monday"
    assert attributes["schedule"] == {"Vacation": ["00:00-24:00 22.5 °C (heating)"],
                                      "Monday": ["06:00-22:00 Comfort temperature"]}
    assert attributes["default_value"] == "Economy"
    assert attributes["entries"][0] == {"mode": "Vacation", "from": "00:00", "to": "24:00",
                                        "value": "22.5 °C (heating)", "needs_activation": False}
    # The Miniserver switches to Vacation: its entry applies.
    await push([schedule], mode=1)
    assert schedule.native_value == "22.5 °C (heating)"
    # Outside the entries: the default value.
    freezer.move_to(_local(2026, 12, 21, 23))
    await push([schedule], mode=3)
    assert schedule.native_value == "Economy"


async def test_digital_schedule_and_unknown_mode():
    control = make_control("Daytimer", UUID, ["value", "entriesAndDefaultValue"],
                           details={"analog": False, "text": {"on": "Open", "off": "Closed"}}, name="Gate")
    schedule = _schedule(control)
    await push([schedule], entriesAndDefaultValue={"default_value": 0.0, "entries": [
        {"mode": 12, "from": 450, "to": 480, "need_activate": True, "value": 0.0}]})
    assert schedule.extra_state_attributes["schedule"] == {"Mode 12": ["07:30-08:00 Open"]}
    assert schedule.native_value == "Closed"  # no entry now: the off text
    assert "default_value" not in schedule.extra_state_attributes
    assert schedule.extra_state_attributes["entries"][0]["needs_activation"] is True


def test_without_entries_state_no_schedule():
    control = make_control("Daytimer", UUID, ["value"], details={"analog": True})
    assert not [e for e in build(Platform.SENSOR, control) if e.unique_id.endswith("-schedule")]


def test_mode_list():
    assert mode_names_from_list('0:mode=0;name=\\"Feiertag\\",1:mode=1;name=\\"Urlaub\\"') == {0: "Feiertag", 1: "Urlaub"}
    assert mode_names_from_list("") == {}


async def test_entries_reach_the_schedule_through_the_bus(hass, mock_connection, mock_entry, setup_loxone_entry):
    """The connection forwards daytimer tables; the integration fires them as events."""
    await setup_loxone_entry(mock_entry)
    assert hass.data[DOMAIN][mock_entry.entry_id].api.forward_daytimer_weather is True
    entity = next(e for e in hass.data["entity_components"]["sensor"].entities if e.unique_id.endswith("-schedule"))
    uuid = entity.control["states"]["entriesAndDefaultValue"]
    mock_connection.feed(uuid, {"default_value": 0.0, "entries": [
        {"mode": 3, "from": 360, "to": 1320, "need_activate": False, "value": 1.0}]})
    await hass.async_block_till_done()
    state = hass.states.get(entity.entity_id)
    assert state.attributes["entry_count"] == 1
    assert list(state.attributes["schedule"].values()) == [["06:00-22:00 Comfort temperature"]]


def _operating_mode(control, operating_modes=None):
    structure = loxconfig(control)
    if operating_modes:
        structure["operatingModes"] = operating_modes
    entities = build_control_entities(Platform.SENSOR, SetupContext(None, None, None, structure, None))
    for entity in entities:
        entity.async_write_ha_state = lambda: None
    return next(e for e in entities if e.unique_id.endswith("-mode"))


async def test_room_controller_operating_mode_by_name():
    """The operating mode of a room controller schedule is a name, not its number."""
    sub = {"name": "Heating and Cooling", "type": "IRCV2Daytimer", "uuidAction": f"{IRC}/daytimer",
           "details": {"analog": True, "format": "%.1f °"},
           "states": {"value": "s-value", "mode": "s-mode", "modeList": "s-modes"}}
    parent = make_control("IRoomControllerV2", IRC, ["tempActual"], name="Office", subControls={sub["uuidAction"]: sub})
    sensor = _operating_mode(parent, {"10": "Party"})
    assert sensor.name == "Office Heating and Cooling Operating mode"
    assert sensor.entity_registry_enabled_default is False
    await push([sensor], mode=10)
    assert sensor.native_value == "Party"
    assert sensor.extra_state_attributes["mode_id"] == 10
    await push([sensor], modes='0:mode=1;name=\\"Vacation\\"', mode=1)
    assert sensor.native_value == "Vacation"


def test_mode_name_fallbacks():
    assert mode_name({3: "Montag"}, 3) == "Montag"
    assert mode_name({}, 9.0) == "Sunday"
    assert mode_name({}, 12) == "Mode 12"
