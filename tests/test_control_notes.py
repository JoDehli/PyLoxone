"""The ``loxone.get_control_notes`` action."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError
from pyloxone_api.exceptions import (LoxoneCommandError, LoxoneConnectionError,
                                     LoxoneTimeOutError)

from custom_components.loxone import _async_handle_get_control_notes
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.coordinator import LoxoneCoordinator

STRUCTURE = {
    "controls": {
        "ctrl-a": {
            "hasControlNotes": True,
            "subControls": {"ctrl-a/AI1": {"hasControlNotes": True}},
        },
        "ctrl-b": {},
    }
}


def _setup(notes: AsyncMock):
    coordinator = LoxoneCoordinator.__new__(LoxoneCoordinator)
    coordinator.api = SimpleNamespace(get_control_notes=notes, structure_file=STRUCTURE)
    coordinator._control_uuids = frozenset({"ctrl-a", "ctrl-a/AI1", "ctrl-b"})
    return SimpleNamespace(data={DOMAIN: {"a": coordinator}})


def _call(**data):
    return SimpleNamespace(data=data)


@pytest.mark.parametrize("uuid", ["ctrl-a", "ctrl-a/AI1"])
async def test_returns_the_note(uuid):
    notes = AsyncMock(return_value="Hint")
    response = await _async_handle_get_control_notes(_setup(notes), _call(uuid=uuid))
    assert response == {"notes": "Hint"}
    notes.assert_awaited_once_with(uuid)


async def test_a_control_without_note_is_not_asked_for():
    notes = AsyncMock()
    response = await _async_handle_get_control_notes(_setup(notes), _call(uuid="ctrl-b"))
    assert response == {"notes": ""}
    notes.assert_not_awaited()


@pytest.mark.parametrize(
    "error",
    [
        LoxoneCommandError(404, "controlnotes failed"),
        LoxoneConnectionError("Not connected"),
        LoxoneTimeOutError("No reply"),
    ],
)
async def test_library_errors_become_home_assistant_errors(error):
    hass = _setup(AsyncMock(side_effect=error))
    with pytest.raises(HomeAssistantError):
        await _async_handle_get_control_notes(hass, _call(uuid="ctrl-a"))
