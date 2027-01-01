"""The ``loxone.get_icon`` action."""

from __future__ import annotations

import asyncio
import base64
import time
from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pyloxone_api.exceptions import (LoxoneCommandError, LoxoneConnectionError,
                                     LoxoneRequestError, LoxoneTimeOutError)

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.icons import IconStore, icon_content_type

ICON = "IconsFilled/house.svg"
SVG = b'<svg viewBox="0 0 24 24"><path d="M0 0h24"/></svg>'
PNG = b"\x89PNG\r\n\x1a\n\x00\xff"


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (SVG, "image/svg+xml"),
        (b'\xef\xbb\xbf<?xml version="1.0"?>\n<!-- x -->\n<!DOCTYPE svg>\n' + SVG, "image/svg+xml"),
        (
            b'<?xml version="1.0"?>\n<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "svg11.dtd" [\n'
            b'  <!ENTITY ns_svg "http://www.w3.org/2000/svg">\n]>\n' + SVG,
            "image/svg+xml",
        ),
        (PNG, "image/png"),
        (b"\xff\xd8\xff\xe0", "image/jpeg"),
        (b"<html><body><svg></svg></body></html>", None),
        (b"", None),
    ],
)
def test_content_type(data, expected):
    assert icon_content_type(data) == expected


def test_many_comments_do_not_block():
    """Each comment used to double the time for a file that is not an SVG."""
    comments = b"<!-- x -->\n" * 25
    start = time.perf_counter()
    assert icon_content_type(comments + b"<html></html>") is None
    assert icon_content_type(comments + SVG) == "image/svg+xml"
    assert time.perf_counter() - start < 1


async def test_an_icon_is_loaded_once():
    api = AsyncMock()
    api.get_file.return_value = SVG
    store = IconStore()
    results = await asyncio.gather(store.async_get(api, ICON), store.async_get(api, ICON))
    assert results == [("image/svg+xml", SVG)] * 2
    api.get_file.assert_awaited_once_with(ICON)


async def test_what_failed_is_asked_for_again():
    api = AsyncMock()
    api.get_file.side_effect = [LoxoneTimeOutError("No reply"), b"<html></html>", PNG]
    store = IconStore()
    with pytest.raises(LoxoneTimeOutError):
        await store.async_get(api, ICON)
    with pytest.raises(ValueError):
        await store.async_get(api, ICON)
    assert await store.async_get(api, ICON) == ("image/png", PNG)


@pytest.fixture
async def entities(hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry, monkeypatch):
    """A switch with an icon, a meter without, and the mocked download."""
    uuid, switch = next((u, c) for u, c in loxapp3["controls"].items() if c["type"] == "Switch")
    meter = next(c for c in loxapp3["controls"].values() if c["type"] == "Meter")
    monkeypatch.setitem(switch, "defaultIcon", ICON)
    await setup_loxone_entry(mock_entry)
    total = meter["states"]["total"]
    for state_uuid in (switch["states"]["active"], total):
        mock_connection.feed(state_uuid, 1)
    await hass.async_block_till_done()
    get_file = AsyncMock(return_value=SVG)
    hass.data[DOMAIN][mock_entry.entry_id].api.get_file = get_file
    with_icon = er.async_get(hass).async_get_entity_id("switch", DOMAIN, uuid)
    without_icon = next(s.entity_id for s in hass.states.async_all() if s.attributes.get("uuid") == total)
    return with_icon, without_icon, get_file


async def _get_icon(hass, **data) -> dict:
    return await hass.services.async_call(DOMAIN, "get_icon", data, blocking=True, return_response=True)


async def test_action_returns_the_picture(hass, entities):
    with_icon, _, get_file = entities
    for _ in range(2):
        response = await _get_icon(hass, device=with_icon)
        assert response == {"content_type": "image/svg+xml", "content": base64.b64encode(SVG).decode()}
    get_file.assert_awaited_once_with(ICON)


async def test_an_entity_without_an_icon(hass, entities):
    _, without_icon, get_file = entities
    with pytest.raises(ServiceValidationError):
        await _get_icon(hass, device=without_icon)
    with pytest.raises(vol.Invalid):
        await _get_icon(hass)
    get_file.assert_not_awaited()


@pytest.mark.parametrize(
    "error",
    [
        LoxoneCommandError(404, "HTTP command refused by the Miniserver"),
        LoxoneConnectionError("Not connected"),
        LoxoneRequestError("The reply is not a file"),
        LoxoneTimeOutError("No reply"),
        ValueError("path must be the name of an icon file"),
    ],
)
async def test_library_errors_become_home_assistant_errors(hass, entities, error):
    with_icon, _, get_file = entities
    get_file.side_effect = error
    with pytest.raises(HomeAssistantError):
        await _get_icon(hass, device=with_icon)
