"""Tracker against the structure file 17.3, standalone and as a sub-control."""

from homeassistant.const import Platform

from custom_components.loxone.const import DOMAIN
from tests.spec_helpers import build, make_control, push
from tests.device_info import field

UUID = "aa000000-0000-0000-ffff000000000003"
PARENT = "aa000000-0000-0000-ffff000000000004"


async def test_standalone_tracker_shows_newest_entry():
    tracker = make_control("Tracker", UUID, ["entries"], details={"maxEntries": 5}, name="Log")
    sensors = build(Platform.SENSOR, tracker).by_key()
    sensor = sensors[""]
    await push([sensor], entries="12:00 Door\x14opened|11:00 Window")
    assert sensor.native_value == "12:00 Door opened"
    assert sensor.extra_state_attributes["entries"] == ["12:00 Door\nopened", "11:00 Window"]
    assert sensor.extra_state_attributes["max_entries"] == 5
    await push([sensor], entries="")
    assert sensor.native_value is None


async def test_max_entries_is_a_diagnostic_sensor():
    from homeassistant.const import EntityCategory

    tracker = make_control("Tracker", UUID, ["entries"], details={"maxEntries": 5}, name="Log")
    sensors = build(Platform.SENSOR, tracker).by_key()
    maximum = sensors["max-entries"]
    assert maximum.native_value == 5
    assert maximum.entity_category == EntityCategory.DIAGNOSTIC
    assert maximum.name == "Log Maximum entries"
    assert field(maximum.device_info, "identifiers") == field(sensors[""].device_info, "identifiers")
    # No maxEntries, no sensor.
    assert set(build(Platform.SENSOR, make_control("Tracker", UUID, ["entries"])).by_key()) == {""}


async def test_tracker_below_a_parent_gets_its_own_device():
    sub = {"name": "Alarm Sensors", "type": "Tracker", "uuidAction": f"{PARENT}/sensors",
           "states": {"entries": "s-entries"}}
    parent = make_control("Alarm", PARENT, ["armed"], name="Alarm", subControls={sub["uuidAction"]: sub})
    (sensor,) = build(Platform.SENSOR, parent)
    assert sensor.unique_id == f"{PARENT}/sensors"
    assert field(sensor.device_info, "model") == "Tracker"
    assert field(sensor.device_info, "via_device") == (DOMAIN, PARENT)
    assert field(sensor.device_info, "suggested_area") == "Living room"
    assert sensor.extra_state_attributes["parent_type"] == "Alarm"


WALLBOX = "aa000000-0000-0000-ffff000000000005"


async def test_wallbox_tracker_shows_charging_sessions():
    """Structure file 17.3, Wallbox2 sub-control Tracker: each entry is a session (JSON)."""
    sub = {"name": "Charging history", "type": "Tracker", "uuidAction": f"{WALLBOX}/tracker",
           "details": {"maxEntries": 20}, "states": {"entries": "s-entries"}}
    parent = make_control("Wallbox2", WALLBOX, ["enabled"], name="Carport", subControls={sub["uuidAction"]: sub})
    sensor = next(e for e in build(Platform.SENSOR, parent) if e.unique_id == sub["uuidAction"])
    newest = ('{"connect": 1700000000, "disconnect": 1700003600, "start": 1700000060, "energy": 3.25, '
              '"power": 0, "user": "u1", "price": -1337}')
    older = '{"connect": 1699900000, "disconnect": 1699910000, "start": 1699900010, "energy": 10.5, "price": 2.1}'
    await push([sensor], entries=f"{newest}|{older}")
    assert sensor.native_value == "3.25 kWh, 2023-11-14 22:13"
    sessions = sensor.extra_state_attributes["sessions"]
    assert sessions[0]["disconnect"] == "2023-11-14T23:13:20+00:00"
    assert sessions[0]["price"] is None and sessions[1]["price"] == 2.1
    assert sensor.extra_state_attributes["total_energy"] == 13.75


async def test_plain_tracker_has_no_sessions():
    tracker = make_control("Tracker", UUID, ["entries"], name="Log")
    (sensor,) = build(Platform.SENSOR, tracker)
    await push([sensor], entries="12:00 {not json")
    assert sensor.native_value == "12:00 {not json"
    assert "sessions" not in sensor.extra_state_attributes
