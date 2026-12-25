"""The operating mode schedule actions."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.loxone import schedule_actions as actions
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.coordinator import LoxoneCoordinator

STRUCTURE = {"operatingModes": {"3": "Holiday", "11": "Vacation"}}


def _ll(control, value="", code="200"):
    return json.dumps({"LL": {"control": control, "value": value, "Code": code}})


def _hass(reply, entries=1):
    hass = SimpleNamespace(data={DOMAIN: {}})
    for i in range(entries):
        co = LoxoneCoordinator.__new__(LoxoneCoordinator)
        co.api = SimpleNamespace(structure_file=STRUCTURE, _request_bare_reply=AsyncMock(return_value=reply))
        hass.data[DOMAIN][f"entry{i}"] = co
    return hass


def _sent(hass, entry="entry0"):
    return hass.data[DOMAIN][entry].api._request_bare_reply.await_args.args[0]


async def test_get_returns_entries_with_mode_names():
    entries = [{"uuid": "e1", "name": "Christmas", "operatingMode": 3, "calMode": 0}]
    hass = _hass(_ll("dev/sps/calendargetentries", json.dumps(entries)))
    response = await actions.async_handle_get_schedule(hass, SimpleNamespace(data={}))
    assert response["entries"] == [{**entries[0], "operatingModeName": "Holiday"}]
    assert response["operating_modes"] == {"3": "Holiday", "11": "Vacation"}
    assert _sent(hass) == "jdev/sps/calendargetentries"


async def test_create_with_names():
    hass = _hass(_ll("dev/sps/calendarcreateentry/x"))
    await actions.async_handle_create_entry(hass, SimpleNamespace(data={
        "name": "Christmas Eve", "operating_mode": "holiday", "calendar_mode": "yearly_date", "attributes": "12-24"}))
    assert _sent(hass) == "jdev/sps/calendarcreateentry/Christmas%20Eve/3/0/12/24"


async def test_update_and_delete():
    hass = _hass(_ll("dev/sps/calendarupdateentry/e1"))
    await actions.async_handle_update_entry(hass, SimpleNamespace(data={
        "entry_uuid": "e1", "name": "Easter Monday", "operating_mode": 3, "calendar_mode": 1, "attributes": "1"}))
    assert _sent(hass) == "jdev/sps/calendarupdateentry/e1/Easter%20Monday/3/1/1"
    hass = _hass(_ll("dev/sps/calendardeleteentry/e1"))
    await actions.async_handle_delete_entry(hass, SimpleNamespace(data={"entry_uuid": "e1"}))
    assert _sent(hass) == "jdev/sps/calendardeleteentry/e1"


@pytest.mark.parametrize("data", [
    {"name": "x", "operating_mode": "Unknown", "calendar_mode": 0, "attributes": "1/1"},
    {"name": "x", "operating_mode": 3, "calendar_mode": "monthly", "attributes": "1/1"},
    {"name": "x", "operating_mode": 3, "calendar_mode": 0, "attributes": "1"},
])
async def test_bad_input_is_refused_before_sending(data):
    hass = _hass(_ll("dev/sps/calendarcreateentry/x"))
    with pytest.raises(HomeAssistantError):
        await actions.async_handle_create_entry(hass, SimpleNamespace(data=data))
    hass.data[DOMAIN]["entry0"].api._request_bare_reply.assert_not_awaited()


async def test_refused_by_the_miniserver():
    """A user without administrative rights: the Miniserver answers 403."""
    hass = _hass(_ll("dev/sps/calendargetentries", code="403"))
    with pytest.raises(HomeAssistantError, match="403"):
        await actions.async_handle_get_schedule(hass, SimpleNamespace(data={}))


async def test_several_miniservers_need_the_entry():
    hass = _hass(_ll("dev/sps/calendardeleteentry/e1"), entries=2)
    with pytest.raises(HomeAssistantError, match="config_entry_id"):
        await actions.async_handle_delete_entry(hass, SimpleNamespace(data={"entry_uuid": "e1"}))
    await actions.async_handle_delete_entry(hass, SimpleNamespace(data={"entry_uuid": "e1", "config_entry_id": "entry1"}))
    assert _sent(hass, "entry1") == "jdev/sps/calendardeleteentry/e1"


async def test_actions_are_registered(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    for service in ("get_operating_mode_schedule", "create_operating_mode_entry",
                    "update_operating_mode_entry", "delete_operating_mode_entry"):
        assert hass.services.has_service(DOMAIN, service)
