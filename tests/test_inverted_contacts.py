"""The option ``inverted_contacts``: contacts whose 1 means "closed" (#152)."""

from __future__ import annotations

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.config_flow import SECTION_CONTACTS
from custom_components.loxone.const import CONF_INVERTED_CONTACTS
from custom_components.loxone.helpers import digital_input_choices


def _contact(uuid, name, on, room="r1", kind="InfoOnlyDigital"):
    return {
        "uuidAction": uuid, "name": name, "type": kind, "room": room, "cat": "",
        "states": {"active": uuid}, "details": {"text": {"on": on, "off": "x"}} if on else {},
    }


CONTACTS = {
    "c-window": _contact("c-window", "Window", "Verschlossen"),
    "c-door": _contact("c-door", "door", "Open", room="unknown"),
    "c-plain": _contact("c-plain", "Battery low", ""),
    "c-switch": _contact("c-switch", "Lamp", "On", kind="Switch"),
}


def test_choices_show_the_room_and_what_1_means():
    assert digital_input_choices({"controls": CONTACTS, "rooms": {"r1": {"name": "Bath"}}}) == [
        ("c-plain", "Battery low (Bath)"),
        ("c-door", "door: 1 = Open"),
        ("c-window", "Window (Bath): 1 = Verschlossen"),
    ]
    assert digital_input_choices({}) == []


@pytest.fixture
def contacts(loxapp3, monkeypatch):
    for uuid, control in CONTACTS.items():
        monkeypatch.setitem(loxapp3["controls"], uuid, control)


def _input(form, **contacts):
    """Every section untouched, except the one of the contacts."""
    return {**{str(name): {} for name in form["data_schema"].schema}, SECTION_CONTACTS: contacts}


def _offered(form):
    return {o["value"] for o in form["data_schema"].schema[SECTION_CONTACTS].schema.schema[CONF_INVERTED_CONTACTS].config["options"]}


async def test_only_the_chosen_contacts_are_inverted(
    hass, contacts, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)

    async def states(value):
        found = []
        for uuid in ("c-window", "c-door"):
            mock_connection.feed(uuid, value)
            await hass.async_block_till_done()
            entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", "loxone", uuid)
            found.append(hass.states.get(entity_id).state)
        return found

    # Nothing chosen, as after an update: every contact stays as it is.
    assert await states(1.0) == [STATE_ON, STATE_ON]

    flow = hass.config_entries.options
    form = await flow.async_init(mock_entry.entry_id)
    assert {"c-window", "c-door", "c-plain"} <= _offered(form) and "c-switch" not in _offered(form)
    await flow.async_configure(form["flow_id"], _input(form, **{CONF_INVERTED_CONTACTS: ["c-window"]}))
    await hass.async_block_till_done()
    assert mock_entry.options[CONF_INVERTED_CONTACTS] == ["c-window"]
    assert await states(1.0) == [STATE_OFF, STATE_ON]
    assert await states(0.0) == [STATE_ON, STATE_OFF]

    # Cleared again. The frontend may leave out an emptied field.
    form = await flow.async_init(mock_entry.entry_id)
    await flow.async_configure(form["flow_id"], _input(form))
    await hass.async_block_till_done()
    assert not mock_entry.options.get(CONF_INVERTED_CONTACTS)
    assert await states(1.0) == [STATE_ON, STATE_ON]


async def test_the_choice_survives_without_a_connection(hass, mock_entry):
    """The entry is not set up, so there is no list, but saving keeps the choice."""
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_entry, options={**mock_entry.options, CONF_INVERTED_CONTACTS: ["c-gone"]}
    )
    flow = hass.config_entries.options
    form = await flow.async_init(mock_entry.entry_id)
    assert _offered(form) == {"c-gone"}
    await flow.async_configure(form["flow_id"], _input(form, **{CONF_INVERTED_CONTACTS: ["c-gone"]}))
    assert mock_entry.options[CONF_INVERTED_CONTACTS] == ["c-gone"]
