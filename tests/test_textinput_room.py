"""TextInput is converted by sensor.py and text.py; both must see the room name.

Regression: both platforms used to convert the same control dict in place, so
whichever ran second got an empty room (depending on setup order).
"""

import copy

from homeassistant.helpers import entity_registry as er


async def test_textinput_entities_get_their_room_name(hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry):
    raw = copy.deepcopy(loxapp3)  # the setup below converts the structure it is given
    await setup_loxone_entry(mock_entry)

    rooms = raw.get("rooms", {})
    expected = {
        control["uuidAction"]: rooms[control["room"]]["name"]
        for control in raw["controls"].values()
        if control.get("type") == "TextInput" and control.get("room") in rooms
    }
    assert expected, "fixture has no TextInput control with a known room"

    registry = er.async_get(hass)
    found = {}
    for entry in registry.entities.values():
        if entry.platform == "loxone" and entry.unique_id in expected:
            state = hass.states.get(entry.entity_id)
            found.setdefault(entry.unique_id, []).append(state.attributes.get("room") if state else None)

    for uuid, room in expected.items():
        assert found.get(uuid), f"no entity for TextInput {uuid}"
        assert all(value == room for value in found[uuid]), (uuid, room, found[uuid])
