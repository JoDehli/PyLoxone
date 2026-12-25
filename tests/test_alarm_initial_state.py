"""The alarm panel is unknown until the Miniserver sends the armed state."""

from __future__ import annotations

import pytest

ALARM = "alarm_control_panel.hall_entrance_alarm"
ARMED = "36333734-01cb-9336-ffff-d303161372d3000c11"
LEVEL = "36333734-01cb-9336-ffff-d303161372d3000c12"


@pytest.mark.parametrize(("armed", "expected"), [(1.0, "armed_away"), (0.0, "disarmed")])
async def test_alarm_is_unknown_until_the_armed_state_arrives(
    hass, mock_connection, mock_entry, setup_loxone_entry, armed, expected
):
    states = []

    def _record(event):
        if event.data["entity_id"] == ALARM:
            states.append(event.data["new_state"].state)

    hass.bus.async_listen("state_changed", _record)
    await setup_loxone_entry(mock_entry)
    assert hass.states.get(ALARM).state == "unknown"

    mock_connection.feed(ARMED, armed)
    await hass.async_block_till_done()

    assert hass.states.get(ALARM).state == expected
    assert set(states) == {"unknown", expected}


async def test_alarm_is_triggered_before_the_armed_state_arrives(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)

    mock_connection.feed(LEVEL, 1.0)
    await hass.async_block_till_done()

    assert hass.states.get(ALARM).state == "triggered"
