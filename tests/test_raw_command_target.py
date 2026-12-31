"""A raw command addressed to an aspect uses the Loxone control UUID."""
from custom_components.loxone.const import DOMAIN


async def test_raw_command_resolves_wallbox_aspect(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    entity = "select.parlour_wallbox_charging_mode"
    uuid = hass.states.get(entity).attributes["uuid"]
    mock_connection.sent.clear()
    await hass.services.async_call(
        DOMAIN, "event_websocket_command",
        {"device": entity, "value": "test-command"}, blocking=True,
    )
    assert mock_connection.sent == [{"uuid": uuid, "value": "test-command", "code": None}]


async def test_secured_command_resolves_wallbox_aspect(hass, mock_connection, mock_entry, setup_loxone_entry):
    from unittest.mock import AsyncMock, patch

    await setup_loxone_entry(mock_entry)
    entity = "select.parlour_wallbox_charging_mode"
    uuid = hass.states.get(entity).attributes["uuid"]
    api = hass.data[DOMAIN][mock_entry.entry_id].api
    with patch.object(api, "send_secured_websocket_command", new_callable=AsyncMock) as send:
        await hass.services.async_call(
            DOMAIN, "event_secured_websocket_command",
            {"device": entity, "value": "test-command", "code": "1234"}, blocking=True,
        )
        send.assert_awaited_once_with(uuid, "test-command", "1234")
