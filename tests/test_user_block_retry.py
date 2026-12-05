"""A 4003 close (temporary user block) must not cost the stored token.

Covers:

- ``is_user_blocked`` recognises the 4003 close via the exception cause;
- the pyloxone-api contract it relies on: ``_raise_if_fatal_close`` raises
  ``LoxoneUnauthorisedError`` *from* the websocket close, so the code is
  still reachable;
- other errors (401 credential rejection, 4006, plain errors) are not
  treated as a block.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
import websockets.exceptions
from websockets.frames import Close

from custom_components.loxone import USER_BLOCK_ATTEMPTS_KEY
from custom_components.loxone.coordinator import (USER_BLOCK_RETRY_DELAY,
                                                  USER_BLOCKED_CLOSE_CODE,
                                                  is_user_blocked,
                                                  user_block_retry_delay)
from pyloxone_api.connection import LoxoneConnection, _raise_if_fatal_close
from pyloxone_api.exceptions import LoxoneUnauthorisedError


def _closed(code: int) -> websockets.exceptions.ConnectionClosedError:
    return websockets.exceptions.ConnectionClosedError(Close(code, ""), None)


def test_constants():
    assert USER_BLOCKED_CLOSE_CODE == 4003
    assert USER_BLOCK_RETRY_DELAY >= 300


def test_library_raises_unauthorised_with_close_as_cause():
    """The library behaviour ``is_user_blocked`` depends on."""
    with pytest.raises(LoxoneUnauthorisedError) as info:
        _raise_if_fatal_close(_closed(4003))

    assert isinstance(info.value.__cause__, websockets.exceptions.ConnectionClosedError)
    assert is_user_blocked(info.value)


def test_4003_is_a_block():
    err = LoxoneUnauthorisedError("blocked")
    err.__cause__ = _closed(4003)
    assert is_user_blocked(err)


def test_4006_user_disabled_is_not_a_block():
    """A disabled user stays a hard rejection (token is cleared)."""
    with pytest.raises(LoxoneUnauthorisedError) as info:
        _raise_if_fatal_close(_closed(4006))

    assert not is_user_blocked(info.value)


def test_credential_rejection_without_cause_is_not_a_block():
    """A 401 from an auth response has no websocket close as cause."""
    assert not is_user_blocked(LoxoneUnauthorisedError("unauthorised (code 401)"))


def test_other_close_code_is_not_a_block():
    err = LoxoneUnauthorisedError("x")
    err.__cause__ = _closed(1000)
    assert not is_user_blocked(err)


def test_error_without_cause_is_not_a_block():
    assert not is_user_blocked(ValueError("boom"))


# --- integration: the listening task's error path -------------------------------

STORED_TOKEN = {
    "token": "jwt",
    "valid_until": 999999999,
    "hash_alg": "SHA256",
    "unsecure_password": False,
    "binding": {"url": "miniserver.test", "port": 8080, "user": "admin"},
    "client_uuid": "0e1d2c3b-4a59-6878-ffff112233445566",
}


def _run_raising(error: Exception):
    async def run(self, on_state=None, callback=None, **kwargs):
        raise error

    return run


async def _setup_with_run_error(hass, mock_entry, error: Exception):
    """Set up the entry with a stored token; ``run()`` fails with ``error``.

    Returns the delays of the scheduled reloads; the reload coroutines are
    closed so nothing waits on the real delay.
    """

    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, data={**STORED_TOKEN})
    scheduled = []

    def capture(_hass, coro, name=None, **kwargs):
        if name and name.startswith("loxone reload"):
            scheduled.append(coro.cr_frame.f_locals["delay"])
            coro.close()
            return None
        # Other entry tasks (listening loop) run as usual.
        return original_create(_hass, coro, name=name, **kwargs)

    original_create = mock_entry.async_create_background_task
    with (
        patch.object(LoxoneConnection, "run", new=_run_raising(error)),
        patch.object(mock_entry, "async_create_background_task", side_effect=capture),
    ):
        await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()
    return scheduled


def _closed_with(code: int, *, cause: bool = True) -> LoxoneUnauthorisedError:
    err = LoxoneUnauthorisedError("Miniserver closed the connection")
    if cause:
        err.__cause__ = _closed(code)
    return err


async def test_user_block_keeps_token_and_schedules_retry(hass, mock_connection, mock_entry):
    scheduled = await _setup_with_run_error(hass, mock_entry, _closed_with(4003))

    assert mock_entry.data["token"] == "jwt"
    assert mock_entry.data["client_uuid"] == STORED_TOKEN["client_uuid"]
    assert scheduled == [USER_BLOCK_RETRY_DELAY]


@pytest.mark.parametrize(
    ("attempt", "expected"),
    [(0, 600), (1, 1200), (2, 2400), (3, 3600), (4, 3600), (1000, 3600)],
)
def test_block_retry_delay_doubles_and_is_capped(attempt, expected):
    assert user_block_retry_delay(attempt) == expected


async def test_repeated_block_waits_longer(hass, mock_connection, mock_entry):
    """The counter lives in hass.data, so it survives the reload of the entry."""
    hass.data[USER_BLOCK_ATTEMPTS_KEY] = {mock_entry.entry_id: 2}

    scheduled = await _setup_with_run_error(hass, mock_entry, _closed_with(4003))

    assert scheduled == [2400]
    assert hass.data[USER_BLOCK_ATTEMPTS_KEY][mock_entry.entry_id] == 3


async def test_user_disabled_is_not_retried(hass, mock_connection, mock_entry):
    scheduled = await _setup_with_run_error(hass, mock_entry, _closed_with(4006))

    assert scheduled == []
    assert mock_entry.data["token"] == "jwt"


async def test_credential_rejection_still_clears_token(hass, mock_connection, mock_entry):
    """No close as cause (a 401 from an auth response): old behaviour."""
    await _setup_with_run_error(hass, mock_entry, _closed_with(0, cause=False))

    assert mock_entry.data["token"] == ""
    assert mock_entry.data["client_uuid"] == STORED_TOKEN["client_uuid"]
