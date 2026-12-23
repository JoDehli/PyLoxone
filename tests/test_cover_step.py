"""The ``loxone.step_cover`` action sends what the Loxone web interface sends."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone.cover import (LoxoneGate, LoxoneJalousie,
                                            LoxoneWindow, _async_step_cover)


def _entity(cls):
    entity = cls.__new__(cls)
    entity.hass = MagicMock()
    entity.uuidAction = "ctrl"
    entity.entity_id = "cover.test"
    return entity


@pytest.mark.parametrize(
    ("cls", "direction", "commands"),
    [
        (LoxoneJalousie, "open", ["up/pulse"]),
        (LoxoneJalousie, "close", ["down/pulse"]),
        (LoxoneWindow, "open", ["open/on", "open/off"]),
        (LoxoneWindow, "close", ["close/on", "close/off"]),
    ],
)
async def test_commands(cls, direction, commands):
    entity = _entity(cls)
    await _async_step_cover(entity, SimpleNamespace(data={"direction": direction}))
    assert [c.args[1]["value"] for c in entity.hass.bus.fire.call_args_list] == commands


@pytest.mark.parametrize(
    ("cls", "direction", "action", "commands"),
    [
        (LoxoneJalousie, "open", "start", ["up"]),
        (LoxoneJalousie, "open", "stop", ["UpOff"]),
        (LoxoneJalousie, "close", "start", ["down"]),
        (LoxoneJalousie, "close", "stop", ["DownOff"]),
        (LoxoneWindow, "close", "start", ["close/on"]),
        (LoxoneWindow, "close", "stop", ["close/off"]),
    ],
)
async def test_holding(cls, direction, action, commands):
    entity = _entity(cls)
    await _async_step_cover(
        entity, SimpleNamespace(data={"direction": direction, "action": action})
    )
    assert [c.args[1]["value"] for c in entity.hass.bus.fire.call_args_list] == commands


async def test_a_gate_is_rejected():
    with pytest.raises(ServiceValidationError):
        await _async_step_cover(
            _entity(LoxoneGate), SimpleNamespace(data={"direction": "open"})
        )
