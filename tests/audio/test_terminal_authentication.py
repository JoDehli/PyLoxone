"""Current host terminal errors must retire pending audio before storage writes.

Invented external I/O, real config-entry task callback and audio service owners.
The OLD live API token is deliberately still readable throughout the failure.
"""
import asyncio
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import HomeAssistantError
from pyloxone_api.exceptions import (
    LoxoneAuthEscalatedError,
    LoxonePublicKeyMismatchError,
    LoxoneRemoteConnectDeniedError,
    LoxoneTokenError,
    LoxoneUnauthorisedError,
)

from custom_components.loxone.coordinator import LoxoneCoordinator, _ConfigEntryTokenStore
from test_audioserver_ha import audio_setup as audio_setup
from test_audio_grouping_ha import grouped_setup as grouped_setup
from test_pause_all import prepared


@pytest.mark.parametrize("error", [LoxoneTokenError, LoxoneUnauthorisedError, LoxoneAuthEscalatedError])
@pytest.mark.parametrize("storage_failure", [False, True])
@pytest.mark.parametrize("observer_failure", [None, "command", "group"])
async def test_terminal_task_error_revokes_pending_audio_before_storage(
    hass, grouped_setup, audio_setup, monkeypatch, error, storage_failure, observer_failure
):
    failed = asyncio.Event()
    refresh = LoxoneCoordinator.async_config_entry_first_refresh

    async def first_refresh(co):
        await refresh(co)

        async def run(**kwargs):
            grouped_setup.callbacks[co.config_entry.entry_id] = kwargs
            kwargs["on_state"]("connected")
            await failed.wait()
            raise error("synthetic terminal authentication failure")

        co.api.run = run

    monkeypatch.setattr(LoxoneCoordinator, "async_config_entry_first_refresh", first_refresh)
    entry, co, ids, current, emit = await prepared(
        hass, grouped_setup, audio_setup, monkeypatch, mode="play", active_group=True
    )
    old_live = co.api.get_token_dict()["token"]
    assert old_live
    guard = co.audio_commands.authentication_guard()
    assert guard()
    # An independent entry/coordinator keeps its own live authority.
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    other_entry = MockConfigEntry(domain="loxone", options={"username": "other", "host": "other.invalid", "port": 80})
    other_entry.add_to_hass(hass)
    other = LoxoneCoordinator(hass, other_entry)
    other.api = SimpleNamespace(get_token_dict=lambda: {"token": "other-synthetic-token"})
    waiting = asyncio.Event()
    guards = []
    commands = co.audio_commands
    capture = commands.authentication_guard

    def authentication_guard():
        pending = capture()
        guards.append(pending)
        if len(guards) == 2:
            waiting.set()
        return pending

    # The real request owns an authentication guard BEFORE awaiting its lock.
    # A caller's is_current is only the source/intent guard, not this authority.
    monkeypatch.setattr(commands, "authentication_guard", authentication_guard)
    connection_attempts = []

    def unexpected_connection():
        connection_attempts.append(True)
        raise AssertionError("obsolete queued work reached connection acquisition")

    monkeypatch.setattr(commands, "_connection", unexpected_connection)
    await commands._lock.acquire()
    writes = []
    callback_errors = []
    monkeypatch.setattr(hass.loop, "call_exception_handler", callback_errors.append)
    update = hass.config_entries.async_update_entry

    def persist(target, **kw):
        if target is entry and "data" in kw:
            writes.append({"command": guard(), "pending": [g() for g in guards],
                           "old_live_token": co.api.get_token_dict()["token"] == old_live,
                           "unrelated": other.audio_credentials() == ("other", "other-synthetic-token")})
            if storage_failure:
                raise RuntimeError("synthetic failed terminal storage")
        return update(target, **kw)

    monkeypatch.setattr(hass.config_entries, "async_update_entry", persist)
    tasks = [asyncio.create_task(hass.services.async_call(
        "media_player", "media_pause", {"entity_id": ids[p]}, blocking=True
    )) for p in (1, 3)]
    try:
        async with asyncio.timeout(5):
            await waiting.wait()
        assert all(g() for g in guards)
        if observer_failure:
            target = commands if observer_failure == "command" else co.audio_grouping.native
            method = "observe_authentication" if observer_failure == "command" else "observe_current"
            original_observer = getattr(target, method)
            def broken_observer():
                # Inject at the pre-storage observer boundary only; request
                # cleanup and entity unload are independent observation sites.
                setattr(target, method, original_observer)
                raise RuntimeError("synthetic terminal observer failure")
            monkeypatch.setattr(target, method, broken_observer)
        failed.set()
        async with asyncio.timeout(5):
            await asyncio.gather(co._listening_task, return_exceptions=True)
        # done callbacks run after the listening task settles, before reload's await.
        await asyncio.sleep(0)
        assert writes == [{"command": False, "pending": [False, False], "old_live_token": True, "unrelated": True}], "terminal revocation must precede storage with old live token"
        assert len(callback_errors) == int(storage_failure)
        if storage_failure:
            assert type(callback_errors[0]["exception"]) is RuntimeError
            assert str(callback_errors[0]["exception"]) == "synthetic failed terminal storage"
        assert not guard()
    finally:
        commands._lock.release()
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
    if observer_failure == "group":
        # Existing disabled-group notify invalidates membership and cancels the
        # sibling room task; neither cancellation nor rejection is success.
        assert isinstance(outcomes[0], HomeAssistantError)
        assert isinstance(outcomes[1], asyncio.CancelledError)
    else:
        assert all(isinstance(result, HomeAssistantError) for result in outcomes), [type(result).__name__ for result in outcomes]
    assert connection_attempts == []
    assert not co.audio_grouping.native._tasks
    assert not co.audio_grouping.native._scope
    assert all(not e._transport_tasks for e in grouped_setup.entities.values())
    assert co.api.get_token_dict()["token"] == old_live
    assert other.audio_credentials() == ("other", "other-synthetic-token")
    # Late connected callbacks and A→B→A token saves cannot revive a terminal owner.
    monkeypatch.setattr(hass.config_entries, "async_update_entry", update)
    grouped_setup.callbacks[entry.entry_id]["on_state"]("connected")
    for token in ("synthetic-later-token", old_live):
        _ConfigEntryTokenStore(hass, entry, co._observe_audio_authentication).save({"token": token})
        assert co._audio_authentication_failed
        with pytest.raises(RuntimeError, match="fresh setup required"):
            commands.authentication_guard()
        assert not guard()


def user_disabled_error(message):
    from websockets.exceptions import ConnectionClosedError
    from websockets.frames import Close
    error = LoxoneUnauthorisedError(message)
    error.__cause__ = ConnectionClosedError(Close(4006, "synthetic disabled user"), None)
    return error


@pytest.mark.parametrize("error", [LoxoneRemoteConnectDeniedError, LoxonePublicKeyMismatchError,
                                  pytest.param(user_disabled_error, id="user_disabled")])
async def test_terminal_connection_refusal_revokes_old_live_audio(
    hass, grouped_setup, audio_setup, monkeypatch, error
):
    failed = asyncio.Event()
    refresh = LoxoneCoordinator.async_config_entry_first_refresh

    async def first_refresh(co):
        await refresh(co)

        async def run(**kwargs):
            grouped_setup.callbacks[co.config_entry.entry_id] = kwargs
            kwargs["on_state"]("connected")
            await failed.wait()
            raise error("synthetic terminal refusal")

        co.api.run = run

    monkeypatch.setattr(LoxoneCoordinator, "async_config_entry_first_refresh", first_refresh)
    entry, co, *_ = await prepared(hass, grouped_setup, audio_setup, monkeypatch)
    guard = co.audio_commands.authentication_guard()
    assert guard()
    failed.set()
    await asyncio.gather(co._listening_task, return_exceptions=True)
    await asyncio.sleep(0)
    assert not guard()
    assert co.connection_available is False
    assert co.api.get_token_dict()["token"] == "synthetic-token"


async def test_healthy_refresh_does_not_terminally_poison_audio(hass, grouped_setup, audio_setup, monkeypatch):
    entry, co, *_ = await prepared(hass, grouped_setup, audio_setup, monkeypatch)
    old = co.audio_commands.authentication_guard()
    live = ["synthetic-token"]
    co.api.get_token_dict = lambda: {"token": live[0]}
    live[0] = "synthetic-refreshed-token"
    _ConfigEntryTokenStore(hass, entry, co._observe_audio_authentication).save({"token": live[0]})
    assert not old()
    assert not co._audio_authentication_failed
    assert co.audio_commands.authentication_guard()()
    assert co.audio_credentials() == ("synthetic-user", live[0])
    # Ordinary transient connection notifications are not terminal failures.
    grouped_setup.callbacks[entry.entry_id]["on_state"]("disconnected")
    grouped_setup.callbacks[entry.entry_id]["on_state"]("connected")
    assert not co._audio_authentication_failed
    assert co.audio_commands.authentication_guard()()


@pytest.mark.parametrize("error", [LoxoneTokenError, LoxoneUnauthorisedError, LoxoneAuthEscalatedError,
                                  LoxoneRemoteConnectDeniedError, LoxonePublicKeyMismatchError])
async def test_terminal_no_audio_entry_retains_native_error_policy(
    hass, mock_connection, mock_entry, setup_loxone_entry, monkeypatch, error
):
    from pyloxone_api.connection import LoxoneConnection

    async def run(self, **kwargs):
        self._token.token = "synthetic-old-live-token"
        raise error("synthetic no-audio terminal failure")

    reloads = []
    monkeypatch.setattr(hass.config_entries, "async_schedule_reload", reloads.append)
    from unittest.mock import patch
    # Nest inside mock_connection's own patch scope; a later monkeypatch
    # restoration would otherwise resurrect its temporary run on the class.
    with patch.object(LoxoneConnection, "run", new=run):
        await setup_loxone_entry(mock_entry)
    co = hass.data["loxone"][mock_entry.entry_id]
    assert co.audio_commands is None and co.audio_grouping is None
    assert co._audio_authentication_failed
    assert co.api.get_token_dict()["token"] == "synthetic-old-live-token"
    if error in (LoxoneRemoteConnectDeniedError, LoxonePublicKeyMismatchError):
        assert co.connection_available is False
        assert not reloads
    else:
        assert mock_entry.data["token"] == ""
    assert await hass.config_entries.async_unload(mock_entry.entry_id)
    assert co.api.get_token_dict()["token"] == "synthetic-old-live-token"
