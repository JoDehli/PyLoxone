"""Diagnostic room-controller sensors must follow connection availability."""
from homeassistant.helpers.dispatcher import async_dispatcher_send

from custom_components.loxone import connection_state_signal
from custom_components.loxone.const import DOMAIN


async def test_irc_diagnostics_become_unavailable(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    entities = [
        "sensor.bedroom_bedroom_controller_comfort_temperature",
        "sensor.bedroom_bedroom_controller_override_reason",
    ]
    assert all(hass.states.get(entity).state != "unavailable" for entity in entities)
    coordinator = hass.data[DOMAIN][mock_entry.entry_id]
    coordinator.connection_available = False
    async_dispatcher_send(hass, connection_state_signal(mock_entry.entry_id))
    await hass.async_block_till_done()
    assert [hass.states.get(entity).state for entity in entities] == ["unavailable", "unavailable"]
    coordinator.connection_available = True
    async_dispatcher_send(hass, connection_state_signal(mock_entry.entry_id))
    await hass.async_block_till_done()
    assert all(hass.states.get(entity).state != "unavailable" for entity in entities)
