"""Energy flow monitor (EFM) against the Loxone structure file spec.

Spec: structure file 17.0, section "EnergyFlowMonitor" (pp. 63-66). The
structures follow two real installations shared in #636: the type is "EFM",
``actualEfmState`` holds the uuid of a state, and only root nodes have it for
one of the ``actualN`` states.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities

UUID = "00000000-0000-0000-ffff000000000010"
STATES = {
    "Gpwr": "s-grid",
    "Ppwr": "s-production",
    "Spwr": "s-storage",
    "Pri": "s-import",
    "Pre": "s-export",
    "CO2": "s-co2",
    "actual0": "s-actual0",
    "actual1": "s-actual1",
    "jLocked": "s-locked",
}
NODES = [
    {
        "uuid": "n-grid",
        "title": "Grid",
        "nodeType": "Grid",
        "icon": "IconsFilled/power-grid.svg",
        "actualEfmState": "s-actual0",
        "ctrlUuid": "c-grid",
    },
    {
        "uuid": "n-floor",
        "title": "Ground floor",
        "nodeType": "Group",
        "icon": "",
        "actualEfmState": "s-actual1",
        "rest": True,
        "restName": "Other",
        "nodes": [
            {
                "uuid": "n-kitchen",
                "title": "Kitchen",
                "nodeType": "Load",
                "actualEfmState": "s-not-sent",
                "ctrlUuid": "c-kitchen",
            }
        ],
    },
]


def _control(**over):
    return {
        "name": "Energy Flow",
        "type": "EFM",
        "uuidAction": UUID,
        "room": "room-uuid",
        "cat": "cat-uuid",
        "details": {"actualFormat": "%.3fkW", "totalFormat": "%.1fkWh", "nodes": NODES},
        "states": STATES,
        **over,
    }


def _build(**over):
    config = {
        "controls": {UUID: _control(**over)},
        "rooms": {"room-uuid": {"name": "Technical room"}},
        "cats": {"cat-uuid": {"name": "Energy"}},
    }
    entities = build_control_entities(Platform.SENSOR, SetupContext(None, None, None, config, None))
    assert len(entities) == 1
    entity = entities[0]
    entity.writes = 0

    def write():
        entity.writes += 1

    entity.async_write_ha_state = write
    return entity


async def _push(entity, **values):
    await entity.event_handler(SimpleNamespace(data=values))


@pytest.mark.parametrize("control_type", ["EFM", "EnergyFlowMonitor"])
def test_one_sensor_per_control(control_type):
    entity = _build(type=control_type)
    assert entity.unique_id == UUID
    assert entity.native_unit_of_measurement == "kW"
    assert entity.device_class is SensorDeviceClass.POWER
    assert entity.native_value is None
    assert entity.extra_state_attributes["device_type"] == control_type


async def test_values_keep_the_sign_of_the_miniserver():
    entity = _build()
    await _push(
        entity,
        **{"s-grid": -1.9, "s-production": 6.4, "s-storage": -1.5, "s-import": 0.3, "s-export": 0.08, "s-co2": 0.38},
    )
    assert entity.native_value == -1.9
    attributes = entity.extra_state_attributes
    assert attributes["grid_power"] == -1.9
    assert attributes["production_power"] == 6.4
    assert attributes["storage_power"] == -1.5
    assert attributes["price_import"] == 0.3
    assert attributes["price_export"] == 0.08
    assert attributes["co2_factor"] == 0.38


async def test_node_tree():
    entity = _build()
    await _push(entity, **{"s-actual0": -1.9, "s-actual1": 0.5, "s-not-sent": 7})
    grid, floor = entity.extra_state_attributes["nodes"]
    assert grid == {
        "uuid": "n-grid",
        "title": "Grid",
        "type": "Grid",
        "icon": "IconsFilled/power-grid.svg",
        "control_uuid": "c-grid",
        "value": -1.9,
        "show_rest": False,
        "rest_name": None,
        "nodes": [],
    }
    assert (floor["value"], floor["show_rest"], floor["rest_name"]) == (0.5, True, "Other")
    kitchen = floor["nodes"][0]
    assert kitchen["title"] == "Kitchen"
    # Only root nodes have a live value.
    assert kitchen["value"] is None


async def test_node_state_by_name():
    """The structure file documents the name of the state, not its uuid."""
    nodes = [{"uuid": "n", "title": "Grid", "nodeType": "Grid", "actualEfmState": "actual0"}]
    entity = _build(details={"nodes": nodes})
    await _push(entity, **{"s-actual0": 2})
    assert entity.extra_state_attributes["nodes"][0]["value"] == 2


async def test_state_is_written_once_and_only_on_a_change():
    entity = _build()
    await _push(entity, **{"s-grid": 1, "s-production": 2, "s-actual0": 1})
    assert entity.writes == 1
    await _push(entity, **{"s-grid": 1, "s-production": 2})
    await _push(entity, **{"s-locked": 1, "other": 5})
    assert entity.writes == 1


@pytest.mark.parametrize("value", ["", None, "nan", float("inf")])
async def test_unreadable_value_is_unknown(value):
    entity = _build()
    await _push(entity, **{"s-grid": 1})
    await _push(entity, **{"s-grid": value})
    assert entity.native_value is None


@pytest.mark.parametrize(
    ("details", "unit", "device_class"),
    [
        ({"actualFormat": "%.0f W"}, "W", SensorDeviceClass.POWER),
        ({"actualFormat": "%.1f PS"}, "PS", None),
        ({}, "kW", SensorDeviceClass.POWER),
        (None, "kW", SensorDeviceClass.POWER),
    ],
)
def test_unit_follows_the_format(details, unit, device_class):
    entity = _build(details=details)
    assert entity.native_unit_of_measurement == unit
    assert entity.extra_state_attributes["power_unit"] == unit
    assert entity.device_class is device_class


def test_rest_and_missing_states():
    entity = _build(details={"rest": True, "restName": "Untracked"}, states=None)
    attributes = entity.extra_state_attributes
    assert (attributes["show_rest"], attributes["rest_name"]) == (True, "Untracked")
    assert attributes["nodes"] == []
    assert attributes["production_power"] is None
    assert entity.native_value is None


async def test_attributes_keep_the_unit_when_the_user_picks_another(hass):
    """Only the state is converted, so a card can calculate with the attributes."""
    config = {"controls": {UUID: _control()}, "rooms": {}, "cats": {}}
    entity = build_control_entities(Platform.SENSOR, SetupContext(None, None, None, config, None))[0]
    entity.hass = hass
    entity.entity_id = "sensor.energy_flow"
    entity._sensor_option_unit_of_measurement = "W"
    await entity.event_handler(SimpleNamespace(data={"s-grid": 1.5, "s-production": 2}))
    state = hass.states.get("sensor.energy_flow")
    assert float(state.state) == 1500
    assert state.attributes["unit_of_measurement"] == "W"
    assert state.attributes["grid_power"] == 1.5
    assert state.attributes["production_power"] == 2
    assert state.attributes["power_unit"] == "kW"


def test_live_attributes_are_not_recorded():
    entity = _build()
    assert {"nodes", "grid_power", "production_power", "storage_power"} <= entity._unrecorded_attributes
