"""The ``loxone.sync_areas`` action."""

from __future__ import annotations

import pytest
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.loxone.const import DOMAIN


@pytest.fixture
def add(hass, mock_connection):
    """Add an entity called ``name`` in the kitchen to the device "Lamp"."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)

    def _add(name, *, has_entity_name=False, device="Lamp"):
        device_id = None
        if device:
            device_id = dr.async_get(hass).async_get_or_create(
                config_entry_id=entry.entry_id, identifiers={(DOMAIN, device)}, name=device
            ).id
        entity = er.async_get(hass).async_get_or_create(
            "light", DOMAIN, f"{device}-{name}", config_entry=entry, device_id=device_id,
            original_name=name, has_entity_name=has_entity_name,
        )
        hass.states.async_set(entity.entity_id, "on", {"room": "Kitchen"})
        return entity.entity_id, device_id

    return _add


async def _sync(hass, **data):
    from custom_components.loxone import _async_sync_areas_with_loxone

    await _async_sync_areas_with_loxone(hass, data)


def _areas(hass, entity_id, device_id):
    return (
        er.async_get(hass).async_get(entity_id).area_id,
        dr.async_get(hass).async_get(device_id).area_id if device_id else None,
    )


@pytest.mark.parametrize(("name", "has_entity_name"), [("Lamp", False), (None, True)])
async def test_entity_named_like_its_device(hass, add, name, has_entity_name):
    """Home Assistant rejects an own area here, the device gets it."""
    kitchen = ar.async_get(hass).async_create("Kitchen").id
    ids = add(name, has_entity_name=has_entity_name)
    other = add("Lamp power", device="Lamp")
    await _sync(hass)
    assert _areas(hass, *ids) == (None, kitchen)
    # The one before must not stop the rest.
    assert _areas(hass, *other) == (kitchen, kitchen)


async def test_area_of_the_device_is_kept(hass, add):
    ar.async_get(hass).async_create("Kitchen")
    hall = ar.async_get(hass).async_create("Hall").id
    entity_id, device_id = add("Lamp")
    dr.async_get(hass).async_update_device(device_id, area_id=hall)
    await _sync(hass)
    assert _areas(hass, entity_id, device_id) == (None, hall)


async def test_entity_without_device(hass, add):
    kitchen = ar.async_get(hass).async_create("Kitchen").id
    ids = add("Lamp", device=None)
    await _sync(hass)
    assert _areas(hass, *ids) == (kitchen, None)


async def test_missing_area_is_only_created_on_request(hass, add):
    ids = add("Lamp")
    await _sync(hass)
    assert ar.async_get(hass).async_get_area_by_name("Kitchen") is None
    await _sync(hass, create_areas=True)
    assert _areas(hass, *ids) == (None, ar.async_get(hass).async_get_area_by_name("Kitchen").id)
