"""A switch is unknown (None) until the Miniserver sends its active state."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.loxone.switch import LoxoneIntercomSubControl, LoxoneSwitch


def _make_switch(cls=LoxoneSwitch, states=None):
    sent: list[str] = []
    entity = cls(
        {
            "uuidAction": "sw-uuid",
            "name": "Kitchen Switch",
            "type": "Switch",
            "room": "",
            "cat": "",
            "states": {"active": "active-uuid"} if states is None else states,
            "details": {},
        }
    )
    entity.hass = SimpleNamespace(
        bus=SimpleNamespace(fire=lambda _domain, data: sent.append(data["value"]))
    )
    entity.schedule_update_ha_state = lambda: None
    entity.async_schedule_update_ha_state = lambda: None
    return entity, sent


def test_switch_is_unknown_until_active_state_arrives():
    switch, _ = _make_switch()

    assert switch.is_on is None
    assert switch.state is None

    asyncio.run(switch.event_handler(SimpleNamespace(data={"active-uuid": 1.0})))
    assert switch.is_on == 1.0

    asyncio.run(switch.event_handler(SimpleNamespace(data={"active-uuid": 0.0})))
    assert switch.is_on == 0.0


def test_switch_turn_on_sends_command_before_first_state():
    switch, sent = _make_switch()

    switch.turn_on()

    assert sent == ["On"]
    assert switch.is_on is True


def test_switch_turn_off_sends_command_once_when_state_is_unknown():
    switch, sent = _make_switch()

    switch.turn_off()
    assert sent == ["Off"]
    assert switch.is_on is False

    switch.turn_off()
    assert sent == ["Off"]
    assert switch.is_on is False


def test_intercom_subcontrol_turn_on_sends_command_before_first_state():
    switch, sent = _make_switch(cls=LoxoneIntercomSubControl, states={})

    switch.turn_on()

    assert sent == ["on"]
    assert switch.is_on is True


def test_intercom_subcontrol_turn_off_sends_command_before_first_state():
    switch, sent = _make_switch(cls=LoxoneIntercomSubControl, states={})

    switch.turn_off()
    assert sent == ["Off"]
    assert switch.is_on is False

    switch.turn_off()
    assert sent == ["Off"]
    assert switch.is_on is False
