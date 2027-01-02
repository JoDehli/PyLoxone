"""Changes in Loxone are taken over without a restart (#595)."""

from __future__ import annotations

import asyncio
import copy
import json
import time

import pytest
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.loxone import structure_changes
from custom_components.loxone.issues import ISSUE_REMOVED_CONTROLS, issue_id
from custom_components.loxone.structure_changes import is_relevant_modification, take_snapshot
from pyloxone_api.connection import LoxoneConnection

MODIFICATIONS = "4d53676c-616c-6c4e-ffff-4e4f474c31303099"
OLD, NEW = "2026-12-30 10:00:00", "2026-12-31 10:00:00"
NEW_UUID = "1a2b3c4d-0001-0002-ffff0123456789ab"


@pytest.fixture
def structure(loxapp3):
    """The structure file of the Miniserver, restored after the test."""
    saved = copy.deepcopy(loxapp3)
    loxapp3["lastModified"] = OLD
    loxapp3["globalStates"]["modifications"] = MODIFICATIONS
    yield loxapp3
    loxapp3.clear()
    loxapp3.update(saved)


@pytest.fixture
def switch(structure):
    return next(k for k, c in structure["controls"].items() if c["type"] == "Switch" and c.get("room"))


@pytest.fixture
async def loxone(hass, structure, mock_connection, mock_entry, setup_loxone_entry, monkeypatch):
    """The entry, set up, with helpers for what the Miniserver does."""
    monkeypatch.setattr(structure_changes, "STRUCTURE_RELOAD_DELAY", 0.05)
    states = []
    fake_run = LoxoneConnection.run

    async def _run(self, on_state=None, callback=None, **kwargs):
        states.append(on_state)
        await fake_run(self, on_state=on_state, callback=callback, **kwargs)

    monkeypatch.setattr(LoxoneConnection, "run", _run)
    await setup_loxone_entry(mock_entry)

    class Loxone:
        entry = mock_entry

        @property
        def api(self):
            return hass.data["loxone"][mock_entry.entry_id].api

        @property
        def setups(self):
            return len(states)

        def save(self, date=NEW):
            """Save in Loxone Config: the connection drops and comes back."""
            states[-1]("disconnected")
            structure["lastModified"] = date
            self.api.structure_file = copy.deepcopy(structure)
            states[-1]("connected")

        def state(self, value):
            states[-1](value)

        async def app(self, modification):
            await self.api._fake_callback({MODIFICATIONS: json.dumps(modification)})

        async def settle(self):
            await asyncio.sleep(0.15)
            await hass.async_block_till_done()
            await asyncio.sleep(0.05)
            await hass.async_block_till_done()

        def device(self, key):
            for device in dr.async_entries_for_config_entry(dr.async_get(hass), mock_entry.entry_id):
                if ("loxone", key) in device.identifiers:
                    return device
            return None

        def area(self, key):
            area_id = self.device(key).area_id
            return ar.async_get(hass).async_get_area(area_id).name if area_id else None

        @property
        def issue(self):
            return ir.async_get(hass).async_get_issue("loxone", issue_id(ISSUE_REMOVED_CONTROLS, mock_entry))

    return Loxone()


async def test_rename_and_new_control_after_saving_in_loxone_config(hass, loxone, structure, switch):
    added = copy.deepcopy(structure["controls"][switch])
    added.update(name="Brand new", uuidAction=NEW_UUID)
    structure["controls"][NEW_UUID] = added
    structure["controls"][switch]["name"] = "Renamed"

    loxone.save()
    await loxone.settle()

    assert loxone.setups == 2
    assert loxone.device(switch).name == "Renamed"
    assert loxone.device(NEW_UUID).name == "Brand new"


async def test_same_content_does_not_reload(loxone, structure, switch):
    structure["controls"][switch]["isFavorite"] = True
    structure["controls"][switch]["defaultRating"] = 5
    next(iter(structure["rooms"].values()))["color"] = "#123456"
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 1


async def test_saving_repeatedly_reloads_once(loxone, structure, switch):
    for number in range(5):
        structure["controls"][switch]["name"] = f"Name {number}"
        loxone.save(f"2026-12-31 10:00:0{number}")
    await loxone.settle()
    assert loxone.setups == 2
    assert loxone.device(switch).name == "Name 4"


async def test_unimportant_change_does_not_hide_the_one_before(loxone, structure, switch):
    """Compared with what the entities were built from, not with the file before."""
    structure["controls"][switch]["name"] = "Renamed"
    loxone.save("2026-12-31 10:00:00")
    structure["controls"][switch]["isFavorite"] = True
    loxone.save("2026-12-31 10:00:01")
    await loxone.settle()
    assert loxone.setups == 2


@pytest.fixture
def slow_comparison(monkeypatch):
    """The comparison is certainly still running right after the reconnect."""
    compare = structure_changes._fingerprint

    def _slow(structure):
        time.sleep(0.05)
        return compare(structure)

    monkeypatch.setattr(structure_changes, "_fingerprint", _slow)


async def test_change_survives_a_lost_connection(loxone, structure, switch, slow_comparison):
    """The same file is used again after a reconnect, it was not checked yet."""
    structure["controls"][switch]["name"] = "Renamed"
    loxone.save()
    loxone.state("disconnected")
    await loxone.settle()
    assert loxone.setups == 1
    loxone.state("connected")
    await loxone.settle()
    assert loxone.setups == 2


def _record(hass, entity_id):
    """The states ``entity_id`` goes through, unavailable or not."""
    from homeassistant.core import callback

    seen = []

    @callback
    def _changed(event):
        if event.data["entity_id"] == entity_id:
            new = event.data["new_state"]
            away = new is None or new.state == "unavailable"
            if not seen or seen[-1] != away:
                seen.append(away)

    hass.bus.async_listen("state_changed", _changed)
    return seen


@pytest.fixture
async def entity_id(hass, loxone, mock_connection, structure, switch):
    """The switch, with a value: it is unavailable until the first one."""
    from homeassistant.helpers import entity_registry as er

    entity_id = er.async_get(hass).async_get_entity_id("switch", "loxone", switch)
    mock_connection.feed(structure["controls"][switch]["states"]["active"], 1.0)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "on"
    return entity_id


async def test_entities_are_unavailable_only_once(hass, loxone, mock_connection, structure, switch, entity_id):
    structure["controls"][switch]["name"] = "Renamed"
    seen = _record(hass, entity_id)
    loxone.state("disconnected")
    await hass.async_block_till_done()
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 2
    # The Miniserver sends all values after the login.
    mock_connection.feed(structure["controls"][switch]["states"]["active"], 1.0)
    await hass.async_block_till_done()
    assert seen == [True, False]


async def test_entities_return_without_a_relevant_change(hass, loxone, structure, switch, entity_id):
    structure["controls"][switch]["isFavorite"] = True
    seen = _record(hass, entity_id)
    loxone.state("disconnected")
    await hass.async_block_till_done()
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 1
    assert seen == [True, False]


async def test_entities_return_if_the_comparison_fails(hass, loxone, structure, switch, entity_id, monkeypatch):
    def _fail(_):
        raise ValueError("odd file")

    monkeypatch.setattr(structure_changes, "_fingerprint", _fail)
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 1
    assert hass.states.get(entity_id).state != "unavailable"


async def test_change_announced_during_the_comparison(loxone, structure, switch, slow_comparison):
    structure["controls"][switch]["isFavorite"] = True
    loxone.save()
    await loxone.app({"lastModified": "2026-12-31 12:00:00", "controls": {switch: {"name": "Renamed"}}})
    await loxone.settle()
    assert loxone.setups == 2


async def test_change_with_the_app(loxone, structure, switch):
    structure["controls"][switch]["name"] = "Renamed"
    structure["lastModified"] = NEW
    await loxone.app({"lastModified": NEW, "controls": {switch: {"name": "Renamed"}}})
    await loxone.settle()
    assert loxone.setups == 2
    assert loxone.device(switch).name == "Renamed"


async def test_old_change_of_the_app_is_ignored(loxone, switch):
    await loxone.app({"lastModified": OLD, "controls": {switch: {"name": "Renamed"}}})
    await loxone.settle()
    assert loxone.setups == 1


async def test_repeated_change_of_the_app_never_loops(loxone, switch):
    """The structure file keeps its old date here, and the change comes again."""
    for _ in range(3):
        await loxone.app({"lastModified": NEW, "controls": {switch: {"name": "Renamed"}}})
        await loxone.settle()
    assert loxone.setups == 2


@pytest.mark.parametrize("text", ["", "{", "[]", "1", '{"lastModified": null}'])
async def test_unreadable_change_is_ignored(loxone, text):
    await loxone.api._fake_callback({MODIFICATIONS: text})
    await loxone.settle()
    assert loxone.setups == 1


@pytest.mark.parametrize(
    ("modification", "relevant"),
    [
        ({"controls": {"a": {"name": "x"}}}, True),
        ({"controls": {"a": None}}, True),
        ({"rooms": {"a": {"name": "x"}}}, True),
        ({"controls": {"a": {"isFavorite": True}}}, False),
        ({"rooms": {"a": {"image": "x"}}}, False),
        ({"mediaServer": {"a": {"name": "x"}}}, False),
        ({"controls": None}, False),
    ],
)
def test_relevant_modification(modification, relevant):
    assert is_relevant_modification(modification) is relevant


def _other_room(structure, switch):
    return next(
        (uuid, room["name"]) for uuid, room in structure["rooms"].items()
        if uuid != structure["controls"][switch]["room"]
    )


async def test_moved_control_takes_its_device_along(loxone, structure, switch):
    room, name = _other_room(structure, switch)
    assert loxone.area(switch) != name
    structure["controls"][switch]["room"] = room
    loxone.save()
    await loxone.settle()
    assert loxone.area(switch) == name


async def test_area_chosen_by_the_user_stays(hass, loxone, structure, switch):
    mine = ar.async_get(hass).async_create("Mine").id
    dr.async_get(hass).async_update_device(loxone.device(switch).id, area_id=mine)
    structure["controls"][switch]["room"] = _other_room(structure, switch)[0]
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 2
    assert loxone.area(switch) == "Mine"


async def test_renamed_room_moves_nothing(hass, loxone, structure, switch):
    before = loxone.area(switch)
    structure["rooms"][structure["controls"][switch]["room"]]["name"] = "New room name"
    loxone.save()
    await loxone.settle()
    assert loxone.setups == 2
    assert loxone.area(switch) == before
    assert ar.async_get(hass).async_get_area_by_name("New room name") is None


async def test_removed_control_is_listed_until_its_device_is_deleted(hass, loxone, structure, switch):
    assert loxone.issue is None
    name = loxone.device(switch).name
    control = structure["controls"].pop(switch)
    loxone.save()
    await loxone.settle()
    assert loxone.device(switch) is not None
    assert loxone.issue.translation_placeholders["devices"] == f"- {name}"

    # Back again: the hint disappears by itself.
    structure["controls"][switch] = control
    loxone.save("2026-12-31 11:00:00")
    await loxone.settle()
    assert loxone.issue is None

    del structure["controls"][switch]
    loxone.save("2026-12-31 12:00:00")
    await loxone.settle()
    assert loxone.issue is not None
    dr.async_get(hass).async_remove_device(loxone.device(switch).id)
    await hass.async_block_till_done()
    assert loxone.issue is None


async def test_removing_the_entry_removes_the_hint(hass, loxone, structure, switch):
    del structure["controls"][switch]
    loxone.save()
    await loxone.settle()
    assert loxone.issue is not None
    await hass.config_entries.async_remove(loxone.entry.entry_id)
    await hass.async_block_till_done()
    assert loxone.issue is None


async def test_other_miniserver_is_left_alone(hass, loxone, structure, switch, mock_entry, setup_loxone_entry):
    other = await setup_loxone_entry(
        MockConfigEntry(domain="loxone", version=5, options=dict(mock_entry.options), unique_id="OTHER")
    )
    other_coordinator = hass.data["loxone"][other.entry_id]
    first = hass.data["loxone"][mock_entry.entry_id]
    # ``save`` uses the callbacks of the last setup, which is the other one.
    await first.api._fake_callback(
        {MODIFICATIONS: json.dumps({"lastModified": NEW, "controls": {switch: {"name": "Renamed"}}})}
    )
    await loxone.settle()
    assert hass.data["loxone"][mock_entry.entry_id] is not first
    assert hass.data["loxone"][other.entry_id] is other_coordinator


def test_snapshot_knows_outputs_windows_and_intercoms():
    light, monitor, contact, intercom, hardware, gone = (
        f"1a2b3c4d-0001-000{n}-ffff0123456789ab" for n in range(6)
    )
    snapshot = take_snapshot({
        "rooms": {"r1": {"name": "Hall"}},
        "controls": {
            light: {"room": "r1", "subControls": {f"{light}/AI1": {"uuidAction": f"{light}/AI1"}}},
            monitor: {"room": "r1", "details": {"windows": [{"uuid": contact, "room": "r2"}, None]}},
            intercom: {"room": "r1", "details": {"deviceUuid": hardware}},
            "odd": None,
        },
    })
    assert snapshot.room_of(f"{light}/AI1") == "r1"
    assert snapshot.room_of(f"{light}-suffix") == "r1"
    assert snapshot.room_of(contact) == "r2"
    assert snapshot.room_of(f"504F94AABBCC_{hardware}") == "r1"
    assert snapshot.room_of("504F94AABBCC") is None
    assert not snapshot.lacks(f"{light}/AI1")
    assert snapshot.lacks(f"{light}/AI2")
    assert not snapshot.lacks(f"{light}/other")
    assert snapshot.lacks(gone)
    assert not snapshot.lacks("504F94AABBCC")


async def test_long_list_is_shortened(hass, mock_entry):
    from custom_components.loxone.issues import update_removed_controls_issue

    update_removed_controls_issue(hass, mock_entry, [f"D{n}" for n in range(23)])
    issue = ir.async_get(hass).async_get_issue("loxone", issue_id(ISSUE_REMOVED_CONTROLS, mock_entry))
    lines = issue.translation_placeholders["devices"].split("\n")
    assert len(lines) == 21 and lines[-1] == "- … (+3)"
