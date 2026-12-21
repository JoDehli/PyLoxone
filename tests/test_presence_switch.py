"""Characterization of the light controller's presence detection switch.

The snapshot tests cannot cover it: its factory (controls/lights.py) asks for a
top-level ``presence`` key, which the fixture does not have. The entity is
therefore built here the way the factory builds it.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from homeassistant.const import EntityCategory

from custom_components.loxone import helpers
from custom_components.loxone.const import DOMAIN, SENDDOMAIN
from custom_components.loxone.switch import LoxoneLightPresenceSwitch

CONTROL = {
    "name": "Light",
    "uuidAction": "light-uuid",
    "room": "Hall",
    "cat": "Lighting",
    "type": "LightControllerV2",
    "states": {"presence": "presence-state-uuid"},
    "details": {},
}


@pytest.fixture
def switch(monkeypatch):
    # The device cache is module-wide and the first writer wins.
    monkeypatch.setattr(helpers, "device_registry", {})
    entity = LoxoneLightPresenceSwitch({**CONTROL, "type": "PresenceDetectionSwitch"})
    entity.async_schedule_update_ha_state = lambda: None
    return entity


def test_identity_and_device(switch):
    assert switch.unique_id == "presence-state-uuid"
    assert switch.name == "Light Presence Detection"
    assert switch.entity_category == EntityCategory.CONFIG
    assert switch.extra_state_attributes == {
        "uuid": "light-uuid",
        "state_uuid": None,
        "room": "Hall",
        "category": "Lighting",
        "device_type": "Switch",
        "platform": "loxone",
    }
    assert switch.device_info == {
        "identifiers": {(DOMAIN, "light-uuid")},
        "name": "Light",
        "manufacturer": "Loxone",
        "model": "LightControllerV2",
        "suggested_area": "Hall",
    }


def test_commands(switch):
    sent = []
    switch.hass = SimpleNamespace(
        bus=SimpleNamespace(async_fire=lambda domain, data: sent.append((domain, data)))
    )

    asyncio.run(switch.async_turn_on())
    asyncio.run(switch.async_turn_off())

    assert sent == [
        (SENDDOMAIN, {"uuid": "light-uuid/presence", "value": "on"}),
        (SENDDOMAIN, {"uuid": "light-uuid/presence", "value": "off"}),
    ]


def test_presence_bit_two_is_the_switch_state(switch):
    for value, expected in ((2, True), (1, False), (3, True)):
        asyncio.run(switch.event_handler(SimpleNamespace(data={"presence-state-uuid": value})))
        assert switch.is_on is expected


def test_factory_creates_the_switch_without_presence_simulation():
    from custom_components.loxone.controls.lights import _light_presence

    # The top-level "presence" key is the "Use in presence simulation" checkbox.
    # It is absent here, but the controller still has the presence state.
    assert "presence" not in CONTROL
    entities = _light_presence(CONTROL, SimpleNamespace())
    assert len(entities) == 1
    assert isinstance(entities[0], LoxoneLightPresenceSwitch)


def test_factory_skips_controllers_without_presence_state():
    from custom_components.loxone.controls.lights import _light_presence

    control = {**CONTROL, "states": {}, "presence": True}
    assert _light_presence(control, SimpleNamespace()) == []
