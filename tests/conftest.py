"""Shared fixtures for the PyLoxone test suite.

Three fixtures let a test set up the real integration inside the Home
Assistant test harness (``pytest-homeassistant-custom-component``) without a
Miniserver:

* ``loxapp3``          -- the synthetic structure file ``tests/fixtures/LoxAPP3_harness.json``
                          (40 controls covering every type the platforms handle)
* ``mock_connection``  -- patches ``LoxoneConnection`` so that ``open()`` seeds
                          that structure file instead of talking to the network,
                          records every outbound command, and lets a test push a
                          state message to the entities with ``feed(uuid, value)``
* ``mock_entry``       -- a config entry shaped like a real one (version 5,
                          connection settings in ``options``)

``enable_custom_integrations`` is re-defined here so that ``custom_components``
resolves to this repository's folder (the harness's own copy of the fixture
points it at the harness's testing config, which would make
``custom_components.loxone`` un-importable).
"""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import sys
import types

# The camera component imports PyTurboJPEG (a native library) for scaling
# images. Home Assistant installs it when a camera platform loads; the test
# environments do not, so a stand-in is used when it is missing.
try:
    import turbojpeg  # noqa: F401
except ImportError:
    _turbojpeg = types.ModuleType("turbojpeg")
    _turbojpeg.TurboJPEG = type("TurboJPEG", (), {})
    sys.modules["turbojpeg"] = _turbojpeg

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def loxapp3() -> dict:
    """The synthetic structure file (the shape of ``api.structure_file``)."""
    return json.loads((FIXTURES_DIR / "LoxAPP3_harness.json").read_text())


@pytest.fixture
def enable_custom_integrations(hass):
    """Point ``custom_components`` at this repository and clear the loader cache."""
    import custom_components
    from homeassistant import loader

    original = list(custom_components.__path__)
    custom_components.__path__ = [str(REPO_ROOT / "custom_components")]
    hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)
    yield
    custom_components.__path__ = original


@pytest.fixture
def offline_firmware_check(enable_custom_integrations):
    """Keep the Miniserver firmware update check off the network.

    Every entry setup starts that check (``update.py``). The tests that cover
    it override this fixture and run the real check against a mocked answer.
    """
    with patch(
        "custom_components.loxone.update.LoxoneFirmwareCoordinator._async_update_data",
        new=AsyncMock(return_value=None),
    ):
        yield


@pytest.fixture
def offline_audioserver(enable_custom_integrations):
    """Keep PyLoxone-Audio off the network.

    It is on by default for the Audioservers of the structure file. Its
    listener is not started (the started coordinators are collected), and
    the zones' startup source discovery and the loudness read are skipped.
    """
    started = []
    with (
        patch(
            "custom_components.loxone.audio.AudioMetadataCoordinator.async_start",
            new=lambda self, hass, entry: started.append(self),
        ),
        patch(
            "custom_components.loxone.media_player.LoxoneAudioZoneV2._async_refresh_audio_sources_safely",
            new=AsyncMock(return_value=None),
        ),
        # Loudness is read from the Audioserver: not here (the switch stays unavailable).
        patch(
            "custom_components.loxone.audio.AudioServerCommands.async_loudness",
            new=AsyncMock(return_value=None),
        ),
    ):
        yield started


@pytest.fixture
def mock_connection(hass, loxapp3, enable_custom_integrations, offline_firmware_check, offline_audioserver):
    """Replace the network side of ``LoxoneConnection``.

    ``open()`` seeds ``structure_file`` from the fixture and marks the socket
    open; ``run()`` reports "connected" until the entry is unloaded;
    the two send methods record what the integration would have sent.

    The yielded namespace offers:

    * ``feed(uuid, value)`` -- deliver one state message exactly the way the
      live listener does (the ``loxone_event`` bus event entities subscribe to)
    * ``sent`` -- list of ``{"uuid", "value", "code"}`` dicts, one per command
    """
    from custom_components.loxone import helpers
    from custom_components.loxone.const import EVENT
    from pyloxone_api.connection import LoxoneConnection

    # Devices are cached per uuid in a module-level dict in ``helpers``; a
    # previous test would otherwise decide this test's device model.
    helpers.device_registry.clear()

    namespace = SimpleNamespace(sent=[], sessions=[], callback=None)

    async def _fake_open(self, session=None, *, connect_websocket=True):
        # A copy per connection: platform setup mutates the structure it is
        # given, and the session-scoped fixture must stay pristine between tests.
        self.structure_file = copy.deepcopy(loxapp3)
        self.miniserver_version = loxapp3.get("softwareVersion")
        self.connection = Mock()
        self.connection.protocol.state.name = "OPEN"
        self._session_key = b"\x00" * 32
        self._fake_closed = asyncio.Event()
        namespace.sessions.append(self._fake_closed)
        return self.connection

    async def _fake_run(self, on_state=None, callback=None, **kwargs):
        # The integration's real message callback, for tests that push a
        # state the way the listener does (``await api._fake_callback(...)``).
        self._fake_callback = callback
        namespace.callback = callback
        # The supervisor: report "connected", then stay up until close()
        # (entry unload) ends the session.
        if on_state is not None:
            on_state("connected")
        await self._fake_closed.wait()

    async def _fake_close(self, *args, **kwargs):
        self.connection = None
        if getattr(self, "_fake_closed", None) is not None:
            self._fake_closed.set()

    async def _fake_send(self, entity_uuid, value, *args, **kwargs):
        namespace.sent.append({"uuid": entity_uuid, "value": value, "code": None})

    async def _fake_send_secured(self, entity_uuid, value, code, *args, **kwargs):
        namespace.sent.append({"uuid": entity_uuid, "value": value, "code": code})

    def feed(uuid: str, value) -> None:
        # Through the integration's own message callback, the path a live
        # message takes: it routes to the entities subscribed to the UUID
        # and fires the ``loxone_event`` bus event. Before the connection
        # runs there is no callback; then only the bus event exists.
        if namespace.callback is None:
            hass.bus.async_fire(EVENT, {uuid: value})
        else:
            hass.async_create_task(namespace.callback({uuid: value}))

    namespace.feed = feed

    with (
        patch.object(LoxoneConnection, "open", new=_fake_open),
        patch.object(LoxoneConnection, "run", new=_fake_run),
        patch.object(LoxoneConnection, "close", new=_fake_close),
        patch.object(LoxoneConnection, "send_websocket_command", new=_fake_send),
        patch.object(LoxoneConnection, "send_secured__websocket_command", new=_fake_send_secured),
    ):
        yield namespace
        # End any session a test left running so no listener task lingers.
        for session in namespace.sessions:
            session.set()
        await_pending = [s for s in namespace.sessions if not s.is_set()]
        assert not await_pending


@pytest.fixture
def mock_entry() -> MockConfigEntry:
    """A config entry as the current config flow creates it.

    ``generate_scenes`` is off because scene generation starts a delayed timer
    that would outlive the test's event loop; a test that needs scenes enables
    it explicitly.
    """
    return MockConfigEntry(
        domain="loxone",
        version=5,
        data={},
        options={
            "host": "miniserver.test",
            "port": 8080,
            "username": "admin",
            "password": "secret",
            "verify_ssl": True,
            "generate_scenes": False,
            "generate_scenes_delay": 3,
            "generate_lightcontroller_subcontrols": False,
        },
        unique_id="TEST-SERIAL-0001",
    )


@pytest.fixture
def setup_loxone_entry(hass):
    """Coroutine fixture: ``await setup_loxone_entry(entry)`` adds ``entry`` to
    ``hass``, sets it up and waits for the platforms."""

    async def _setup(entry: MockConfigEntry) -> MockConfigEntry:
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return entry

    return _setup
