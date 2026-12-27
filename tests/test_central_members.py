"""Central objects list their members as connected devices (structure file 17.3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3.json"
CENTRAL_JALOUSIE = "c0000000-0000-0000-ffff000000000001"
CENTRAL_PRESENCE = "c0000000-0000-0000-ffff000000000002"
CENTRAL_LIGHT = "c0000000-0000-0000-ffff000000000003"
LIVING = "63746c3a-0172-9766-ffff-e67204a616c6000114"
TERRACE = "63746c3a-019b-9766-ffff-6a616c6f756e3000c0"
PRESENCE = "63746c3a-014c-96c6-ffff-761792050726000076"
LIGHT = "63746c3a-0183-9766-ffff-e67204c69676000131"


def _central(uuid, control_type, name, members):
    return {"name": name, "type": control_type, "uuidAction": uuid, "room": "", "cat": "",
            "details": {"controls": [{"uuid": member, "id": index + 1} for index, member in enumerate(members)]},
            "states": {}}


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    structure["controls"][CENTRAL_JALOUSIE] = _central(CENTRAL_JALOUSIE, "CentralJalousie", "All blinds",
                                                       [LIVING, TERRACE])
    structure["controls"][CENTRAL_PRESENCE] = _central(CENTRAL_PRESENCE, "CentralPresence", "All presence",
                                                       [PRESENCE])
    structure["controls"][CENTRAL_LIGHT] = _central(CENTRAL_LIGHT, "CentralLightController", "All lights", [LIGHT])
    return structure


async def test_members_are_connected_devices(hass, mock_connection, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    devices = dr.async_get(hass)

    def device(uuid):
        return devices.async_get_device_by_identifier(("loxone", uuid), mock_entry.entry_id)

    for central, members in ((CENTRAL_JALOUSIE, [LIVING, TERRACE]), (CENTRAL_PRESENCE, [PRESENCE]),
                             (CENTRAL_LIGHT, [LIGHT])):
        parent = device(central)
        assert parent is not None
        for member in members:
            assert device(member).via_device_id == parent.id
    # CentralPresence has no entities: its device is made for its members.
    assert device(CENTRAL_PRESENCE).model == "CentralPresence"

    button = er.async_get(hass).async_get_entity_id("button", "loxone", f"{CENTRAL_JALOUSIE}-fullup")
    assert hass.states.get(button).attributes["members"] == ["Living Jalousie", "Terrace Jalousie"]
    await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()


async def test_a_member_keeps_its_parent(hass):
    """A member that already sits below a device (a sub-control) keeps that one."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.loxone.central_members import link_central_members

    entry = MockConfigEntry(domain="loxone")
    entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    own_parent = devices.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("loxone", "parent")})
    member = devices.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("loxone", LIVING)},
                                         via_device_id=own_parent.id)
    other = devices.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("loxone", TERRACE)})
    structure = {"controls": {CENTRAL_JALOUSIE: _central(CENTRAL_JALOUSIE, "CentralJalousie", "All blinds",
                                                         [LIVING, TERRACE])}}
    assert link_central_members(hass, entry, structure) == 1
    assert devices.async_get(member.id).via_device_id == own_parent.id
    assert devices.async_get(other.id).via_device_id is not None
