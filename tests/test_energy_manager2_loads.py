"""EnergyManager2: a select per managed load, added when the load appears."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.controls.energy_manager2 import EnergyLoadSelect, load_mode
from tests.spec_helpers import make_control, push

FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3_harness.json"
UUID = "e2000000-0000-0000-ffff000000000001"
LOADS = [
    {"id": 0, "name": "Boiler", "uuid": "load-boiler", "prio": 1, "pwr": 2.0, "active": True,
     "activatedManually": True},
    {"id": 1, "name": "Car", "uuid": "load-car", "prio": 2, "pwr": 11.0, "active": False},
]


def test_load_modes():
    assert load_mode({"activatedManually": True}) == "On until midnight"
    assert load_mode({"deactivatedManually": True}) == "Off until midnight"
    assert load_mode({}) == "Automatic"


async def test_load_select_commands():
    control = make_control("EnergyManager2", UUID, ["loads"], name="Energy")
    select = EnergyLoadSelect(control, LOADS[1])
    sent = []
    select.send = sent.append
    select.async_write_ha_state = lambda: None
    await push([select], loads=json.dumps([{**LOADS[1], "deactivatedManually": True}]))
    assert select.current_option == "Off until midnight"
    for option in ("On until midnight", "Off until midnight", "Automatic"):
        await select.async_select_option(option)
    assert sent == ["load-car/activate", "load-car/deactivate", "load-car/automatic"]
    await push([select], loads="[]")  # the load is gone
    assert select.current_option is None


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    structure["controls"][UUID] = {"name": "Energy", "type": "EnergyManager2", "uuidAction": UUID, "room": "",
                                   "cat": "", "details": {}, "states": {"loads": f"{UUID}-loads"}}
    return structure


async def test_selects_appear_with_the_loads(hass, mock_connection, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("select", "loxone", f"{UUID}-load-load-boiler") is None
    mock_connection.feed(f"{UUID}-loads", json.dumps(LOADS))
    await hass.async_block_till_done()
    boiler = registry.async_get_entity_id("select", "loxone", f"{UUID}-load-load-boiler")
    car = registry.async_get_entity_id("select", "loxone", f"{UUID}-load-load-car")
    assert hass.states.get(boiler).state == "On until midnight"
    assert hass.states.get(car).state == "Automatic"
    await hass.services.async_call("select", "select_option", {"entity_id": car, "option": "On until midnight"},
                                   blocking=True)
    assert [c["value"] for c in mock_connection.sent if c["uuid"] == UUID] == ["load-car/activate"]
    mock_connection.feed(f"{UUID}-loads", json.dumps(LOADS))  # again: no duplicates
    await hass.async_block_till_done()
    assert len([e for e in er.async_entries_for_config_entry(registry, mock_entry.entry_id)
                if e.unique_id.startswith(f"{UUID}-load-")]) == 2
    await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()
