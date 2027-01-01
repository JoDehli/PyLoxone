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

STRUCTURE = {
    "controls": {
        "ctrl-a": {
            "details": {"hasHistory": 20},
            "subControls": {"ctrl-a/AI1": {"details": {"hasHistory": True}}, "ctrl-a/AI2": {}},
        },
        "ctrl-b": {"details": {"hasHistory": 0}},
        "ctrl-c": {"details": {}},
    }
}


def _setup(history: AsyncMock):
    coordinator = LoxoneCoordinator.__new__(LoxoneCoordinator)
    coordinator.api = SimpleNamespace(get_control_history=history, structure_file=STRUCTURE)
    coordinator._control_uuids = frozenset({"ctrl-a", "ctrl-a/AI1", "ctrl-a/AI2", "ctrl-b", "ctrl-c"})
    return SimpleNamespace(data={DOMAIN: {"a": coordinator}})


def _call(**data):
    return SimpleNamespace(data=data)


@pytest.mark.parametrize("uuid", ["ctrl-a", "ctrl-a/AI1"])
async def test_returns_the_entries(uuid):
    history = AsyncMock(return_value=ENTRIES)
    response = await _async_handle_get_control_history(
        _setup(history), _call(uuid=uuid)
    )
    assert response == {"entries": ENTRIES}
    history.assert_awaited_once_with(uuid)


@pytest.mark.parametrize("uuid", ["ctrl-a/AI2", "ctrl-b", "ctrl-c"])
async def test_a_control_without_log_is_not_asked_for(uuid):
    history = AsyncMock()
    response = await _async_handle_get_control_history(
        _setup(history), _call(uuid=uuid)
    )
    assert response == {"entries": []}
    history.assert_not_awaited()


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


def _give_log(api, uuid: str) -> None:
    """The controls of the fixture have no ``hasHistory``."""
    api.structure_file["controls"][uuid].setdefault("details", {})["hasHistory"] = 20


async def test_an_entity_with_several_aspects_asks_for_the_control(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """The wallbox select has the unique ID "<uuid>-mode"; the action needs "<uuid>"."""
    await setup_loxone_entry(mock_entry)
    history = AsyncMock(return_value=ENTRIES)
    api = hass.data[DOMAIN][mock_entry.entry_id].api
    api.get_control_history = history
    uuid = hass.states.get("select.parlour_wallbox_charging_mode").attributes["uuid"]
    _give_log(api, uuid)

    response = await hass.services.async_call(
        DOMAIN,
        "get_control_history",
        {"device": "select.parlour_wallbox_charging_mode"},
        blocking=True,
        return_response=True,
    )

    assert response == {"entries": ENTRIES}
    history.assert_awaited_once_with(uuid)
    assert not uuid.endswith("-mode")


async def test_an_entity_without_state_attributes_keeps_its_unique_id(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """An unavailable entity has no "uuid" attribute; a plain control's unique ID is its uuid."""
    from homeassistant.helpers import entity_registry as er

    await setup_loxone_entry(mock_entry)
    history = AsyncMock(return_value=ENTRIES)
    api = hass.data[DOMAIN][mock_entry.entry_id].api
    api.get_control_history = history
    entity_id = "light.bedroom_standalone_dimmer"
    uuid = er.async_get(hass).async_get(entity_id).unique_id
    _give_log(api, uuid)
    assert "uuid" not in hass.states.get(entity_id).attributes

    await hass.services.async_call(
        DOMAIN, "get_control_history", {"device": entity_id}, blocking=True, return_response=True
    )

    history.assert_awaited_once_with(uuid)
