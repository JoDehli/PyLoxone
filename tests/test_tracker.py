"""Tracker against the structure file 17.3, standalone and as a sub-control."""

from homeassistant.const import Platform

from custom_components.loxone.const import DOMAIN
from tests.spec_helpers import build, make_control, push
from tests.device_info import field

UUID = "aa000000-0000-0000-ffff000000000003"
PARENT = "aa000000-0000-0000-ffff000000000004"


async def test_standalone_tracker_shows_newest_entry():
    tracker = make_control("Tracker", UUID, ["entries"], details={"maxEntries": 5}, name="Log")
    (sensor,) = build(Platform.SENSOR, tracker)
    await push([sensor], entries="12:00 Door\x14opened|11:00 Window")
    assert sensor.native_value == "12:00 Door opened"
    assert sensor.extra_state_attributes["entries"] == ["12:00 Door\nopened", "11:00 Window"]
    assert sensor.extra_state_attributes["max_entries"] == 5
    await push([sensor], entries="")
    assert sensor.native_value is None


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
