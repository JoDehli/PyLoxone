"""The ``loxone.sync_areas`` action."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.coordinator import LoxoneCoordinator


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


GROUPS = [
    {"uuid": "house", "name": "House"},
    {"uuid": "ground", "name": "Ground floor", "parentGroup": "house"},
    {"uuid": "first", "name": "First floor", "parentGroup": "house"},
    {"uuid": "guests", "name": "Guests", "parentGroup": "first"},
    {"uuid": "stairs", "name": "Staircase"},
]


@pytest.fixture
def miniserver(hass, mock_connection):
    """Load a Miniserver with ``rooms`` (name, group) and return its structure."""

    def _load(*rooms, groups=GROUPS, entry_id="one"):
        structure = {
            "rooms": {
                str(i): {"name": name} | ({"parentGroup": group} if group else {})
                for i, (name, group) in enumerate(rooms)
            }
        }
        if groups is not None:
            structure["roomGroups"] = groups
        coordinator = Mock(spec=LoxoneCoordinator)
        coordinator.api = SimpleNamespace(structure_file=structure)
        hass.data.setdefault(DOMAIN, {})[entry_id] = coordinator
        return structure

    return _load


@pytest.fixture
def floors(hass):
    return {
        name: fr.async_get(hass).async_create(name).floor_id
        for name in ("Ground floor", "First floor")
    }


def _floor(hass, area="Kitchen"):
    return ar.async_get(hass).async_get_area_by_name(area).floor_id


async def test_floors_are_off_by_default(hass, miniserver, floors):
    ar.async_get(hass).async_create("Kitchen")
    miniserver(("Kitchen", "ground"))
    await _sync(hass)
    await _sync(hass, overwrite_existing=True)
    assert _floor(hass) is None


@pytest.mark.parametrize(
    ("group", "expected"),
    [
        ("ground", "Ground floor"),
        ("guests", "First floor"),  # the closest group with a floor
        ("stairs", None),
        ("house", None),
        ("unknown", None),
        (None, None),
    ],
)
async def test_floor_of_the_room_group(hass, miniserver, floors, group, expected):
    ar.async_get(hass).async_create("Kitchen")
    miniserver(("Kitchen", group))
    await _sync(hass, assign_floors=True)
    assert _floor(hass) == floors.get(expected)
    assert len(fr.async_get(hass).floors) == 2


async def test_closest_group_wins(hass, miniserver, floors):
    guests = fr.async_get(hass).async_create("Guests").floor_id
    ar.async_get(hass).async_create("Kitchen")
    miniserver(("Kitchen", "guests"))
    await _sync(hass, assign_floors=True)
    assert _floor(hass) == guests


async def test_moved_room_needs_overwrite(hass, miniserver, floors):
    """Only the group of the room changes, as after a move in Loxone Config."""
    ar.async_get(hass).async_create("Kitchen")
    structure = miniserver(("Kitchen", "ground"))
    await _sync(hass, assign_floors=True)
    structure["rooms"]["0"]["parentGroup"] = "first"
    await _sync(hass, assign_floors=True)
    assert _floor(hass) == floors["Ground floor"]
    await _sync(hass, assign_floors=True, overwrite_existing=True)
    assert _floor(hass) == floors["First floor"]


@pytest.mark.parametrize(
    "rooms",
    [
        [("Kitchen", "stairs")],
        [("Kitchen", None)],
        [("Kitchen", "ground"), ("Kitchen", "first")],
        [("Kitchen", "first"), ("kitchen", None)],
    ],
)
async def test_overwrite_keeps_floor_without_a_clear_match(hass, miniserver, floors, rooms):
    attic = fr.async_get(hass).async_create("Attic").floor_id
    ar.async_get(hass).async_create("Kitchen", floor_id=attic)
    miniserver(*rooms)
    await _sync(hass, assign_floors=True, overwrite_existing=True)
    assert _floor(hass) == attic


async def test_overwrite_changes_only_floors(hass, add, miniserver, floors):
    ar.async_get(hass).async_create("Kitchen")
    hall = ar.async_get(hass).async_create("Hall").id
    entity_id, device_id = add("Lamp")
    dr.async_get(hass).async_update_device(device_id, area_id=hall)
    miniserver(("Kitchen", "ground"))
    await _sync(hass, assign_floors=True, overwrite_existing=True)
    assert _areas(hass, entity_id, device_id) == (None, hall)
    assert _floor(hass) == floors["Ground floor"]
    assert _floor(hass, "Hall") is None


@pytest.mark.parametrize(("other", "expected"), [("ground", "Ground floor"), ("first", None)])
async def test_two_miniservers_must_agree(hass, miniserver, floors, other, expected):
    ar.async_get(hass).async_create("Kitchen")
    miniserver(("Kitchen", "ground"))
    miniserver(("Kitchen", other), entry_id="two")
    await _sync(hass, assign_floors=True)
    assert _floor(hass) == floors.get(expected)


async def test_new_area_gets_its_floor(hass, add, miniserver, floors):
    add("Lamp")
    miniserver(("Kitchen", "ground"))
    await _sync(hass, create_areas=True, assign_floors=True)
    assert _floor(hass) == floors["Ground floor"]


@pytest.mark.parametrize(
    "groups",
    [
        None,
        [{"uuid": "a", "name": "A", "parentGroup": "b"}, {"uuid": "b", "name": "B", "parentGroup": "a"}],
    ],
)
async def test_no_groups_or_a_loop(hass, miniserver, floors, groups):
    ar.async_get(hass).async_create("Kitchen")
    miniserver(("Kitchen", "a"), groups=groups)
    await _sync(hass, assign_floors=True)
    assert _floor(hass) is None
