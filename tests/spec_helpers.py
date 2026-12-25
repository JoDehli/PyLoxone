"""Helpers for the tests of control types built from specs (controls/spec.py)."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.loxone.controls import SetupContext, build_control_entities

ROOMS = {"room-1": {"name": "Living room"}}
CATS = {"cat-1": {"name": "General"}}


def loxconfig(*controls: dict) -> dict:
    """A minimal structure with ``controls`` at the top level."""
    return {
        "controls": {c["uuidAction"]: c for c in controls},
        "rooms": ROOMS,
        "cats": CATS,
    }


def make_control(control_type: str, uuid: str, states, details=None, **over) -> dict:
    """A control of ``control_type`` whose state uuids are ``s-{name}``."""
    control = {
        "name": over.pop("name", control_type),
        "type": control_type,
        "uuidAction": uuid,
        "room": "room-1",
        "cat": "cat-1",
        "details": details or {},
        "states": {name: f"s-{name}" for name in states},
    }
    control.update(over)
    return control


class Built(list):
    """The entities of one platform, with the commands they sent."""

    sent: list[str]

    def by_key(self) -> dict:
        """Entities by unique-ID suffix ("" for the main entity)."""
        result = {}
        for entity in self:
            uuid = entity.control["uuidAction"]
            result[entity.unique_id.removeprefix(uuid).removeprefix("-")] = entity
        return result


def build(platform, *controls: dict) -> Built:
    """Build ``platform`` for ``controls``; commands are recorded in ``.sent``."""
    entities = Built(
        build_control_entities(platform, SetupContext(None, None, None, loxconfig(*controls), None))
    )
    entities.sent = []
    for entity in entities:
        entity.async_write_ha_state = lambda: None
        entity.send = entities.sent.append
    return entities


async def push(entities, **values) -> None:
    """Send state values (by state name) to every entity."""
    event = SimpleNamespace(data={f"s-{name}": value for name, value in values.items()})
    for entity in entities:
        await entity.event_handler(event)
