"""The Miniserver firmware update entity and the check behind it.

The real integration runs inside the Home Assistant test harness; Loxone's
answer is mocked, nothing leaves the machine.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.loxone import connection_state_signal
from custom_components.loxone.helpers import get_miniserver_type
from custom_components.loxone.update import (
    MINISERVER_UPDATE_TYPES,
    UPDATE_CHECK_URL,
    UPDATE_TYPE_BY_MINISERVER_TYPE,
    decode_version,
    parse_latest_version,
)

SERIAL = "TEST-SERIAL-0001"  # msInfo.serialNr of the fixture's structure file
UNIQUE_ID = f"{SERIAL}-firmware-update"


def make_xml(ms="17031110", ms2=None, msc=None, omit=()) -> bytes:
    """The shape of Loxone's update check, reduced to what matters.

    An entry left out takes the version of ``ms``; ``omit`` drops it entirely.
    """
    versions = {"ms": ms, "ms2": ms2 or ms, "msc": msc or ms}
    versions = {kind: version for kind, version in versions.items() if kind not in omit}
    entries = "".join(
        f'<update Name="x" type="{kind}"><LatestRelease Version="{version}"/>'
        f'<Beta Version="99999999"/><Test Version="99999999"/></update>'
        for kind, version in versions.items()
        if version
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Miniserversoftware Version="10">'
        '<Release Version="99.0.0.0"/>'  # Loxone Config's own entry, not firmware
        f'{entries}<update Name="Some Air device" type="air"><Release Version="1"/></update>'
        "</Miniserversoftware>"
    ).encode()


# -- parsing ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("17031110", "17.3.11.10"),
        ("10020326", "10.2.3.26"),
        ("9020326", "9.2.3.26"),  # the leading zero of the major part is not sent
        ("17.3.11.10", "17.3.11.10"),
        ("", None),
        (None, None),
        ("abc", None),
        ("1.x", None),
        ("123456789", None),
    ],
)
def test_decode_version(raw, expected):
    assert decode_version(raw) == expected


def test_parse_takes_the_entry_of_the_miniserver_type():
    xml = make_xml(ms="17031112", ms2="18000101", msc="17031110")
    assert parse_latest_version(xml, "ms") == "17.3.11.12"
    assert parse_latest_version(xml, "ms2") == "18.0.1.1"
    assert parse_latest_version(xml, "msc") == "17.3.11.10"


def test_parse_falls_back_to_the_lowest_entry_when_the_type_has_none():
    """An unknown type, or an entry Loxone dropped or garbled, must not leave
    the Miniserver without an answer, nor promise an update it cannot get."""
    xml = make_xml(ms="17031112", ms2="18000101", msc="17031110")
    assert parse_latest_version(xml, None) == "17.3.11.10"
    assert parse_latest_version(xml, "unheard-of") == "17.3.11.10"
    assert parse_latest_version(make_xml(ms="17031112", ms2="garbage", msc=None), "ms2") == "17.3.11.12"
    assert parse_latest_version(make_xml(ms="17031112", ms2="17031110", omit=("msc",)), "msc") == "17.3.11.10"


def test_every_known_miniserver_type_has_its_update_entry():
    """The assumed mapping covers Gen 1, Gen 2 and Compact, each with its Go variant, as ``helpers`` names them."""
    for miniserver_type, update_type in UPDATE_TYPE_BY_MINISERVER_TYPE.items():
        assert update_type in MINISERVER_UPDATE_TYPES
        assert get_miniserver_type(miniserver_type) != "Unknown type"
    assert {t for t in range(10) if get_miniserver_type(t) != "Unknown type"} == set(UPDATE_TYPE_BY_MINISERVER_TYPE)
    assert [UPDATE_TYPE_BY_MINISERVER_TYPE[t] for t in range(5)] == ["ms", "ms", "ms2", "ms2", "msc"]


def test_parse_takes_the_lowest_entry():
    """Without a type, never promise an update that a Miniserver may not be able to get."""
    assert parse_latest_version(make_xml(ms="17031112", ms2="18000101", msc="17031110")) == "17.3.11.10"
    assert parse_latest_version(make_xml(ms="17031112")) == "17.3.11.12"


def test_parse_compares_numbers_not_text():
    assert parse_latest_version(make_xml(ms="17031110", ms2="17030911")) == "17.3.9.11"


def test_parse_ignores_what_is_not_miniserver_firmware():
    assert parse_latest_version(make_xml(ms=None, ms2="17031110", msc=None)) == "17.3.11.10"
    assert parse_latest_version(make_xml(ms=None, ms2=None, msc=None)) is None
    assert parse_latest_version(make_xml(ms="garbage")) is None


# -- fixtures --------------------------------------------------------------------


@pytest.fixture
def offline_firmware_check():
    """Run the real check here (conftest stubs it for the other tests)."""
    return


@pytest.fixture
def miniserver_17_3_11_10(mock_connection, monkeypatch, loxapp3):
    """The mocked Miniserver reports firmware 17.3.11.10.

    ``softwareVersion`` is what ``LoxoneConnection.open`` fills in from the
    ``apiKey`` response.
    """
    monkeypatch.setitem(loxapp3, "softwareVersion", [17, 3, 11, 10])


def _entity_id(hass):
    return er.async_get(hass).async_get_entity_id("update", "loxone", UNIQUE_ID)


async def _settle(hass):
    """Let the firmware check, a background task, run to its end.

    ``async_block_till_done(wait_background_tasks=True)`` is no option: the
    mocked connection's listener is a background task that ends only when the
    entry is unloaded.
    """
    for _ in range(50):
        await hass.async_block_till_done()
        await asyncio.sleep(0)


async def _fire(hass, **delta):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(**delta))
    await _settle(hass)


@pytest.fixture
def firmware(hass, mock_entry, setup_loxone_entry, aioclient_mock, miniserver_17_3_11_10):
    """The integration against a mocked Loxone.

    ``await firmware.setup(body=..., status=...)`` answers the check as told,
    sets the integration up and returns the entity's state; ``start()`` does
    the same without registering an answer; ``requests`` is the aiohttp mock.
    """

    async def start(*, enabled=True):
        if enabled:
            # The entity is disabled by default; enable it as a user would.
            mock_entry.add_to_hass(hass)
            er.async_get(hass).async_get_or_create("update", "loxone", UNIQUE_ID, config_entry=mock_entry)
        await setup_loxone_entry(mock_entry)
        await _settle(hass)
        return hass.states.get(_entity_id(hass))

    async def setup(*, body=None, status=200):
        aioclient_mock.get(UPDATE_CHECK_URL, content=body or make_xml(), status=status)
        return await start()

    return SimpleNamespace(entry=mock_entry, requests=aioclient_mock, start=start, setup=setup)


# -- entity ----------------------------------------------------------------------


async def test_up_to_date(firmware):
    state = await firmware.setup()

    assert state.state == "off"
    assert state.attributes["installed_version"] == "17.3.11.10"
    assert state.attributes["latest_version"] == "17.3.11.10"
    assert state.attributes["release_url"].startswith("https://www.loxone.com/")
    assert state.attributes["supported_features"] == 0  # nothing can be installed from here


async def test_newer_firmware_is_an_update(firmware):
    state = await firmware.setup(body=make_xml("17031112"))

    assert state.state == "on"
    assert state.attributes["latest_version"] == "17.3.11.12"


@pytest.mark.parametrize(
    ("miniserver_type", "expected"),
    [
        (0, "17.3.11.12"),  # Gen 1 -> ms
        (1, "17.3.11.12"),  # Go (Gen 1) -> ms
        (2, "18.0.1.1"),  # Gen 2 -> ms2
        (3, "18.0.1.1"),  # Go (Gen 2) -> ms2
        (4, "17.3.11.10"),  # Compact -> msc
        (99, "17.3.11.10"),  # unknown -> the lowest of all
        (None, "17.3.11.10"),
    ],
)
async def test_latest_version_is_the_one_for_this_miniserver(firmware, loxapp3, monkeypatch, miniserver_type, expected):
    monkeypatch.setitem(loxapp3["msInfo"], "miniserverType", miniserver_type)

    state = await firmware.setup(body=make_xml(ms="17031112", ms2="18000101", msc="17031110"))

    assert state.attributes["latest_version"] == expected
    assert state.state == ("off" if expected == "17.3.11.10" else "on")  # installed: 17.3.11.10


async def test_installed_newer_than_the_release_is_no_update(firmware):
    """A Miniserver on a beta must not be told to go back to the release."""
    state = await firmware.setup(body=make_xml("17030909"))

    assert state.state == "off"


async def test_entity_sits_on_the_miniserver_device(hass, firmware):
    await firmware.setup()

    entity = er.async_get(hass).async_get(_entity_id(hass))
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), firmware.entry.entry_id)
    miniserver = next(device for device in devices if ("loxone", SERIAL) in device.identifiers)
    assert entity.device_id == miniserver.id


async def test_follows_a_firmware_update_on_reconnect(hass, firmware):
    assert (await firmware.setup(body=make_xml("17031112"))).state == "on"

    # The Miniserver was updated; on the reconnect the integration takes over the
    # new structure file (see ``LoxoneCoordinator.refresh_miniserver``) and then
    # announces the connection state.
    miniserver = hass.data["loxone"][firmware.entry.entry_id].miniserver
    miniserver.lox_config.json["softwareVersion"] = [17, 3, 11, 12]
    async_dispatcher_send(hass, connection_state_signal(firmware.entry.entry_id))
    await hass.async_block_till_done()

    state = hass.states.get(_entity_id(hass))
    assert state.state == "off"
    assert state.attributes["installed_version"] == "17.3.11.12"


async def test_unknown_until_the_first_check_succeeded(firmware):
    state = await firmware.setup(status=500)

    assert state.state == "unknown"
    assert state.attributes["installed_version"] == "17.3.11.10"
    assert firmware.entry.state is ConfigEntryState.LOADED  # a failed check never hurts the integration


async def test_failed_check_is_retried_soon(hass, firmware):
    assert (await firmware.setup(status=500)).state == "unknown"

    firmware.requests.clear_requests()
    firmware.requests.get(UPDATE_CHECK_URL, content=make_xml())
    await _fire(hass, minutes=20)  # well before the regular 6 hours

    assert hass.states.get(_entity_id(hass)).state == "off"


async def test_a_later_failure_keeps_the_last_known_version(hass, firmware):
    assert (await firmware.setup()).state == "off"

    firmware.requests.clear_requests()
    firmware.requests.get(UPDATE_CHECK_URL, status=503)
    await _fire(hass, hours=7)

    state = hass.states.get(_entity_id(hass))
    assert state.state == "off"
    assert state.attributes["latest_version"] == "17.3.11.10"


async def test_unreadable_answer_is_a_failed_check(firmware):
    state = await firmware.setup(body=b"<html>maintenance</html>")

    assert state.state == "unknown"


async def test_entity_is_disabled_by_default_and_never_contacts_loxone(hass, firmware):
    firmware.requests.get(UPDATE_CHECK_URL, content=make_xml())

    assert await firmware.start(enabled=False) is None
    await _fire(hass, hours=7)

    entity = er.async_get(hass).async_get(_entity_id(hass))
    assert entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert firmware.requests.call_count == 0


async def test_a_disabled_entity_never_contacts_loxone(hass, firmware):
    firmware.requests.get(UPDATE_CHECK_URL, content=make_xml())
    firmware.entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "update", "loxone", UNIQUE_ID, config_entry=firmware.entry, disabled_by=er.RegistryEntryDisabler.USER
    )

    await hass.config_entries.async_setup(firmware.entry.entry_id)
    await _settle(hass)
    await _fire(hass, hours=7)

    assert firmware.entry.state is ConfigEntryState.LOADED
    assert hass.states.get(_entity_id(hass)) is None
    assert firmware.requests.call_count == 0


# -- reading the answer ----------------------------------------------------------


class _PiecewiseContent:
    """A response body as it arrives from a real server: in pieces.

    One ``read(n)`` returns only what has arrived so far, i.e. the first piece
    (that truncated Loxone's real 127 kB answer to 12 kB in an early version).
    """

    def __init__(self, body: bytes, pieces: int = 3) -> None:
        size = -(-len(body) // pieces)
        self._pieces = [body[i : i + size] for i in range(0, len(body), size)]

    async def read(self, _n=-1):
        return self._pieces.pop(0) if self._pieces else b""

    async def iter_chunked(self, _n):
        while self._pieces:
            yield self._pieces.pop(0)


class _PiecewiseResponse:
    def __init__(self, body: bytes) -> None:
        self.content = _PiecewiseContent(body)

    def raise_for_status(self) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _PiecewiseSession:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def get(self, _url):
        return _PiecewiseResponse(self._body)


async def test_answer_arriving_in_pieces_is_read_completely(firmware):
    session = _PiecewiseSession(make_xml())
    with patch("custom_components.loxone.update.async_get_clientsession", return_value=session):
        state = await firmware.start()

    assert state.state == "off"
    assert state.attributes["latest_version"] == "17.3.11.10"


async def test_oversized_answer_is_refused(firmware, monkeypatch):
    monkeypatch.setattr("custom_components.loxone.update.MAX_XML_BYTES", 100)
    session = _PiecewiseSession(make_xml())
    with patch("custom_components.loxone.update.async_get_clientsession", return_value=session):
        state = await firmware.start()

    assert state.state == "unknown"
