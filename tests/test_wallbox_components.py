"""Wallbox components: the Wallbox2 states from structure file 17.3, the
Wallbox (meter only) and the link between a wallbox and its Wallbox Manager."""

import json

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr

from custom_components.loxone import helpers
from custom_components.loxone.const import DOMAIN
from tests.spec_helpers import build, make_control, push

MANAGER = "wb000000-0000-0000-ffff000000000001"
BOX = "wb000000-0000-0000-ffff000000000002"
OTHER = "wb000000-0000-0000-ffff000000000003"

def field(info, name):
    """A DeviceInfo field (a dict or a dataclass, by Home Assistant version)."""
    return info.get(name) if isinstance(info, dict) else getattr(info, name, None)


WALLBOX_STATES = ["actual", "total", "connected", "enabled", "active", "loadshed", "phaseSwitching", "mode",
                  "limit", "modeUnplug", "session", "priority", "pricePerHour", "pricePerkWh", "limitedBy",
                  "temporaryLimitation"]


def _wallbox(uuid=BOX, name="Carport", manager=MANAGER):
    details = {"min": 1.4, "max": 11.0, "actualFormat": "%.1f kW", "totalFormat": "%.1f kWh",
               "modes": [{"id": 1, "name": "Solar"}, {"id": 2, "name": ""}, {"id": 99, "name": ""}]}
    if manager:
        details["manager"] = manager
    return make_control("Wallbox2", uuid, WALLBOX_STATES, details=details, name=name)


def _manager():
    nodes = [
        {"uuid": "n-1", "nodeType": "Group", "title": "Garage", "actualState": "actual0", "limitedByState": "limitedBy0",
         "nodes": [{"uuid": "n-2", "nodeType": "Wallbox", "title": "Left", "ctrlUuid": BOX},
                   {"uuid": "n-3", "nodeType": "Wallbox", "title": "Right", "ctrlUuid": OTHER}]},
    ]
    return make_control("WallboxManager", MANAGER, ["Cp", "Ap", "actual0", "limitedBy0"],
                        details={"nodes": nodes}, name="Wallbox Manager")


def test_wallbox_device_is_below_its_manager():
    helpers.device_registry.clear()
    sensors = build(Platform.SENSOR, _wallbox(), _manager())
    wallbox = next(e for e in sensors if e.control["uuidAction"] == BOX)
    assert field(wallbox.device_info, "via_device") == (DOMAIN, MANAGER)
    assert field(wallbox.device_info, "model") == "Wallbox2"
    manager = next(e for e in sensors if e.control["uuidAction"] == MANAGER)
    assert field(manager.device_info, "via_device") is None


def test_wallbox_without_manager_has_no_parent_device():
    helpers.device_registry.clear()
    switch = build(Platform.SWITCH, _wallbox(manager=None))[0]
    assert field(switch.device_info, "via_device") is None


def test_manager_lists_its_wallboxes():
    helpers.device_registry.clear()
    sensors = build(Platform.SENSOR, _manager(), _wallbox())
    wallboxes = next(e for e in sensors if e.unique_id == f"{MANAGER}-wallboxes")
    assert wallboxes.native_value == 2
    assert wallboxes.extra_state_attributes["wallboxes"] == [
        {"title": "Left", "node": "n-2", "control": BOX, "group": "Garage", "name": "Carport"},
        {"title": "Right", "node": "n-3", "control": OTHER, "group": "Garage", "name": "Right"},
    ]


async def test_wallbox2_sensors():
    helpers.device_registry.clear()
    sensors = build(Platform.SENSOR, _wallbox()).by_key()
    assert set(sensors) == {"power", "energy", "session-energy", "price-kwh", "price-hour", "limited-by",
                            "temporary-limitation"}
    assert sensors["power"].native_unit_of_measurement == "kW"
    session = {"connect": 1700000000, "disconnect": 0, "start": 1700000060, "energy": 3.25, "power": 7.2,
               "user": "u1", "price": -1337}
    await push(list(sensors.values()), actual=7.2, total=1520.5, session=json.dumps(session), pricePerkWh=-1337,
               pricePerHour=0.5, limitedBy=9, temporaryLimitation=1)
    assert sensors["power"].native_value == 7.2
    assert sensors["energy"].native_value == 1520.5
    assert sensors["session-energy"].native_value == 3.25
    attributes = sensors["session-energy"].extra_state_attributes
    assert attributes["connect"] == "2023-11-14T22:13:20+00:00"
    assert attributes["disconnect"] is None
    assert attributes["price"] is None and attributes["user"] == "u1"
    assert sensors["price-kwh"].native_value is None
    assert sensors["price-hour"].native_value == 0.5
    assert sensors["limited-by"].native_value == "eco, pmax"
    assert sensors["temporary-limitation"].native_value == "blocked"
    assert sensors["temporary-limitation"].device_class == SensorDeviceClass.ENUM


async def test_wallbox2_priority_and_unplug_mode():
    helpers.device_registry.clear()
    binary = build(Platform.BINARY_SENSOR, _wallbox()).by_key()
    await push([binary["priority"]], priority=1)
    assert binary["priority"].is_on is True
    selects = build(Platform.SELECT, _wallbox())
    unplug = selects.by_key()["mode-unplug"]
    assert unplug.options == ["Keep current mode", "Solar", "Mode 2"]
    await unplug.async_select_option("Solar")
    assert selects.sent == ["modeUnplug/1"]


async def test_wallbox_meter():
    helpers.device_registry.clear()
    control = make_control("Wallbox", BOX, ["actual", "total"], details={"actualFormat": "%d W", "totalFormat": "%d kWh"},
                           name="Wallbox Garage")
    sensors = build(Platform.SENSOR, control).by_key()
    assert sensors["power"].native_unit_of_measurement == "W"
    assert sensors["energy"].native_unit_of_measurement == "kWh"
    await push(list(sensors.values()), actual=3600, total=12)
    assert sensors["power"].native_value == 3600


async def test_manager_device_exists_before_the_wallbox(hass, mock_entry):
    """Home Assistant resolves via_device when the wallbox's device is created."""
    from custom_components.loxone.controls import SetupContext, build_control_entities
    from tests.spec_helpers import loxconfig

    helpers.device_registry.clear()
    mock_entry.add_to_hass(hass)
    structure = loxconfig(_wallbox(), _manager())
    build_control_entities(Platform.SWITCH, SetupContext(hass, mock_entry, None, structure, None))
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), mock_entry.entry_id)
    manager = [d for d in devices if (DOMAIN, MANAGER) in d.identifiers]
    assert manager and manager[0].model == "WallboxManager"
