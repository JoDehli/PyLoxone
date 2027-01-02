"""Virtual inputs with up-down or left-right buttons: two buttons, or a number."""

import asyncio

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import DOMAIN


def _control(loxapp3, control_type):
    return next(c for c in loxapp3["controls"].values() if c["type"] == control_type)


async def _call(hass, mock_connection, domain, service, data):
    await hass.services.async_call(domain, service, data, blocking=True)
    for _ in range(10):
        await asyncio.sleep(0)
    return [(command["uuid"], command["value"]) for command in mock_connection.sent]


@pytest.mark.parametrize(
    ("control_type", "direction", "command"),
    [
        ("UpDownDigital", "up", "PulseUp"),
        ("UpDownDigital", "down", "PulseDown"),
        ("LeftRightDigital", "right", "PulseUp"),
        ("LeftRightDigital", "left", "PulseDown"),
    ],
)
async def test_buttons(hass, mock_connection, mock_entry, setup_loxone_entry, loxapp3, control_type, direction, command):
    await setup_loxone_entry(mock_entry)
    control = _control(loxapp3, control_type)
    uuid = control["uuidAction"]
    entity_id = er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{uuid}-{direction}")
    assert hass.states.get(entity_id).name == f"{control['name']} {direction.capitalize()}"
    assert await _call(hass, mock_connection, "button", "press", {"entity_id": entity_id}) == [(uuid, command)]


@pytest.mark.parametrize(("language", "names"), [("de", {"Hoch", "Runter"}), ("cs", {"Nahoru", "Dolů"})])
async def test_button_names_follow_the_language(
    hass, mock_connection, mock_entry, setup_loxone_entry, loxapp3, language, names
):
    hass.config.language = language
    await setup_loxone_entry(mock_entry)
    uuid = _control(loxapp3, "UpDownDigital")["uuidAction"]
    entries = [e for e in er.async_get(hass).entities.values() if e.unique_id in (f"{uuid}-up", f"{uuid}-down")]
    assert {entry.original_name for entry in entries} == names
    # Both on the one device of the control.
    assert len({entry.device_id for entry in entries}) == 1
    assert dr.async_get(hass).async_get(entries[0].device_id).model == "UpDownDigital"


@pytest.mark.parametrize("control_type", ["UpDownAnalog", "LeftRightAnalog"])
async def test_number(hass, mock_connection, mock_entry, setup_loxone_entry, loxapp3, control_type):
    await setup_loxone_entry(mock_entry)
    control = _control(loxapp3, control_type)
    uuid = control["uuidAction"]
    entity_id = er.async_get(hass).async_get_entity_id("number", DOMAIN, uuid)
    mock_connection.feed(control["states"]["value"], 21.5)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert float(state.state) == 21.5
    assert [state.attributes[name] for name in ("min", "max", "step", "unit_of_measurement")] == [5, 30, 0.5, "°C"]
    data = {"entity_id": entity_id, "value": 22.5}
    assert await _call(hass, mock_connection, "number", "set_value", data) == [(uuid, "22.5")]
    with pytest.raises(ServiceValidationError):
        await _call(hass, mock_connection, "number", "set_value", {**data, "value": 31})
