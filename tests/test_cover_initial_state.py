"""Blinds and gates are unknown until the Miniserver sends a position."""

from __future__ import annotations

import pytest
from homeassistant.components.cover import CoverEntityFeature

BLIND = "cover.parlour_terrace_jalousie"
BLIND_POSITION = "36333734-01c8-9336-ffff-d303137282d3000c01"
GATE = "cover.garden_garden_gate"
GATE_POSITION = "36333734-0180-9336-ffff-d303137662d3000128"


@pytest.mark.parametrize(
    ("entity_id", "position_uuid", "open_value"),
    [(BLIND, BLIND_POSITION, 0.0), (GATE, GATE_POSITION, 1.0)],
)
async def test_open_cover_is_never_reported_closed_at_startup(
    hass, mock_connection, mock_entry, setup_loxone_entry, entity_id, position_uuid, open_value
):
    states = []

    def _record(event):
        if event.data["entity_id"] == entity_id:
            states.append(event.data["new_state"].state)

    hass.bus.async_listen("state_changed", _record)
    await setup_loxone_entry(mock_entry)
    assert hass.states.get(entity_id).state == "unknown"

    mock_connection.feed(position_uuid, open_value)
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == "open"
    assert "closed" not in states


@pytest.mark.parametrize(
    ("service", "command"), [("close_cover", "FullDown"), ("open_cover", "FullUp")]
)
async def test_blind_commands_are_sent_before_the_first_position(
    hass, mock_connection, mock_entry, setup_loxone_entry, service, command
):
    await setup_loxone_entry(mock_entry)
    mock_connection.sent.clear()

    await hass.services.async_call("cover", service, {"entity_id": BLIND}, blocking=True)
    await hass.async_block_till_done()

    assert [sent["value"] for sent in mock_connection.sent] == [command]


async def test_blind_can_set_position_before_the_first_position(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """HomeKit picks the accessory type from the features present at startup."""
    await setup_loxone_entry(mock_entry)

    features = hass.states.get(BLIND).attributes["supported_features"]
    assert features & CoverEntityFeature.SET_POSITION
