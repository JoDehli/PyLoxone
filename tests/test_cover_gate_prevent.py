"""A Gate shows whether the Miniserver prevents opening or closing."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.loxone.cover import LoxoneGate

STATES = {
    "position": "uuid-position",
    "active": "uuid-active",
    "preventOpen": "uuid-prevent-open",
    "preventClose": "uuid-prevent-close",
}


def _gate(states=STATES):
    gate = LoxoneGate(
        {
            "name": "Gate",
            "uuidAction": "gate-uuid",
            "room": "",
            "cat": "",
            "type": "Gate",
            "states": dict(states),
            "details": {"animation": 0},
        },
        hass=None,
    )
    gate.writes = 0

    def write():
        gate.writes += 1

    gate.schedule_update_ha_state = write
    return gate


def _event(gate, data):
    asyncio.run(gate.event_handler(SimpleNamespace(data=data)))


def test_unknown_until_the_first_value():
    attributes = _gate().extra_state_attributes
    assert attributes["prevent_open"] is None
    assert attributes["prevent_close"] is None


def test_values_follow_the_miniserver():
    gate = _gate()
    _event(gate, {"uuid-prevent-open": 1.0, "uuid-prevent-close": 0.0})
    assert gate.extra_state_attributes["prevent_open"] is True
    assert gate.extra_state_attributes["prevent_close"] is False

    _event(gate, {"uuid-prevent-open": 0.0})
    assert gate.extra_state_attributes["prevent_open"] is False
    assert gate.writes == 2


def test_position_and_movement_are_untouched():
    gate = _gate()
    _event(gate, {"uuid-position": 0.0, "uuid-active": 1})
    _event(gate, {"uuid-prevent-close": 1.0})
    assert gate.is_closed is True
    assert gate.is_opening is True


def test_no_attributes_without_the_states():
    gate = _gate({"position": "uuid-position", "active": "uuid-active"})
    assert "prevent_open" not in gate.extra_state_attributes
    assert "prevent_close" not in gate.extra_state_attributes
