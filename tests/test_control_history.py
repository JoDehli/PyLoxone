"""The ``loxone.get_control_history`` action."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError
from pyloxone_api.exceptions import (LoxoneCommandError, LoxoneConnectionError,
                                     LoxoneTimeOutError)

from custom_components.loxone import _async_handle_get_control_history
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.coordinator import LoxoneCoordinator

ENTRIES = [{"ts": 1, "what": "Mode changed", "impacts": []}]


def _setup(history: AsyncMock):
    coordinator = LoxoneCoordinator.__new__(LoxoneCoordinator)
    coordinator.api = SimpleNamespace(get_control_history=history)
    return SimpleNamespace(data={DOMAIN: {"a": coordinator}})


def _call(**data):
    return SimpleNamespace(data=data)


async def test_returns_the_entries():
    history = AsyncMock(return_value=ENTRIES)
    response = await _async_handle_get_control_history(
        _setup(history), _call(uuid="ctrl-a")
    )
    assert response == {"entries": ENTRIES}
    history.assert_awaited_once_with("ctrl-a")


@pytest.mark.parametrize(
    "error",
    [
        LoxoneCommandError(404, "gethistory failed"),
        LoxoneConnectionError("Not connected"),
        LoxoneTimeOutError("No reply"),
        ValueError("Invalid JSON"),
    ],
)
async def test_library_errors_become_home_assistant_errors(error):
    hass = _setup(AsyncMock(side_effect=error))
    with pytest.raises(HomeAssistantError):
        await _async_handle_get_control_history(hass, _call(uuid="ctrl-a"))
