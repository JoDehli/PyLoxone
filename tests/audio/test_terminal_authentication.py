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
async def test_terminal_task_error_revokes_pending_audio_before_storage(
    hass, grouped_setup, audio_setup, monkeypatch, error, storage_failure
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
    assert all(isinstance(result, HomeAssistantError) for result in outcomes)
    assert connection_attempts == []
    assert not co.audio_grouping.native._tasks
    assert not co.audio_grouping.native._scope
    assert all(not e._transport_tasks for e in grouped_setup.entities.values())
    assert co.api.get_token_dict()["token"] == old_live
    assert other.audio_credentials() == ("other", "other-synthetic-token")


@pytest.mark.parametrize("error", [LoxoneRemoteConnectDeniedError, LoxonePublicKeyMismatchError])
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
