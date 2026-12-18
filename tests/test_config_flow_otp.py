"""Reauth with a one-time code for a user with two-step verification (TOTP).

The user step does not connect, so a 2FA user's first login fails during
setup (``LoxoneTwoStepError``, a ``LoxoneUnauthorisedError``) and HA starts
the reauth flow. There the user enters the code: the flow logs in once with
it, keeps the token and drops the password, so the entry reconnects with the
token and never stores the single-use code.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
import voluptuous as vol
from pyloxone_api.exceptions import (
    LoxoneConnectionClosedOk,
    LoxoneConnectionError,
    LoxoneOutOfServiceException,
    LoxoneTwoStepError,
    LoxoneUnauthorisedError,
)

from custom_components.loxone import config_flow
from custom_components.loxone.config_flow import LoxoneFlowHandler

TOKEN = {
    "token": "NEW",
    "valid_until": 574715259,
    "hash_alg": "SHA256",
    "unsecure_password": False,
    "client_uuid": "098802e1-02b4-603c-ffffeee000d80cfd",
    "public_key_pin": "sha256:" + "ab" * 32,
    "binding": {"url": "10.0.0.2:80", "port": 80, "user": "new"},
}


@pytest.fixture(autouse=True)
def _real_conf_keys(monkeypatch):
    """Use HA's real ``CONF_*`` values when ``homeassistant`` is stubbed."""
    for name, value in (
        ("CONF_HOST", "host"),
        ("CONF_PORT", "port"),
        ("CONF_USERNAME", "username"),
        ("CONF_PASSWORD", "password"),
    ):
        if not isinstance(getattr(config_flow, name), str):
            monkeypatch.setattr(config_flow, name, value)


class FakeConnection:
    """Stands in for ``LoxoneConnection``; ``outcome`` is raised or ignored."""

    instances: list["FakeConnection"] = []
    outcome: BaseException | None = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.closed = False
        FakeConnection.instances.append(self)

    async def open(self, session=None, connect_websocket=True):
        self.session = session
        self.connect_websocket = connect_websocket
        if FakeConnection.outcome is not None:
            raise FakeConnection.outcome
        self.kwargs["token_store"].save(dict(TOKEN))

    async def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def _fake_connection(monkeypatch):
    FakeConnection.instances = []
    FakeConnection.outcome = None
    monkeypatch.setattr(config_flow, "LoxoneConnection", FakeConnection)
    monkeypatch.setattr(config_flow, "async_get_clientsession", lambda hass: "SESSION")


def _flow():
    entry = SimpleNamespace(
        options={
            "host": "10.0.0.2",
            "port": 80,
            "username": "old",
            "password": "x",
            "verify_ssl": False,
        },
        data={
            "token": "old-token",
            "hash_alg": "SHA256",
            "valid_until": 1,
            "client_uuid": TOKEN["client_uuid"],
            "binding": TOKEN["binding"],
        },
    )
    flow = LoxoneFlowHandler.__new__(LoxoneFlowHandler)
    flow.hass = SimpleNamespace(async_add_executor_job="EXECUTOR")
    flow._get_reauth_entry = lambda: entry
    flow.add_suggested_values_to_schema = lambda schema, values: (schema, values)
    flow.async_show_form = lambda **kwargs: {"type": "form", **kwargs}
    flow.async_update_reload_and_abort = lambda entry, **kwargs: {
        "type": "abort",
        "reason": "reauth_successful",
        **kwargs,
    }
    return flow


def _confirm(user_input, flow=None):
    return asyncio.run((flow or _flow()).async_step_reauth_confirm(user_input))


def _two_step(code, **kwargs):
    return LoxoneTwoStepError(f"code {code}", code=code, **kwargs)


class TestLoginWithCode:
    def test_logs_in_with_the_code_and_keeps_the_token(self):
        result = _confirm({"username": "new", "password": "pw", "otp": "123 456"})
        assert result["reason"] == "reauth_successful"
        assert result["data_updates"] == TOKEN

    def test_password_and_code_are_not_stored(self):
        result = _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert result["options"] == {
            "host": "10.0.0.2",
            "port": 80,
            "username": "new",
            "verify_ssl": False,
        }

    def test_connection_gets_the_entry_settings_and_the_code(self):
        _confirm({"username": "new", "password": "pw", "otp": "123456"})
        (conn,) = FakeConnection.instances
        assert conn.kwargs["host"] == "10.0.0.2"
        assert conn.kwargs["port"] == 80
        assert conn.kwargs["username"] == "new"
        assert conn.kwargs["password"] == "pw"
        assert conn.kwargs["verify_ssl"] is False
        assert conn.kwargs["otp"] == "123456"
        assert conn.kwargs["executor"] == "EXECUTOR"
        assert conn.session == "SESSION"
        # Bootstrap only, like the coordinator: the supervisor opens the socket.
        assert conn.connect_websocket is False

    def test_connection_is_closed(self):
        _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert FakeConnection.instances[0].closed

    def test_connection_is_closed_after_an_error(self):
        FakeConnection.outcome = _two_step(463)
        _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert FakeConnection.instances[0].closed

    def test_stored_uuid_and_binding_reach_the_library(self):
        """The pin and client uuid must survive, or HA registers a new client."""
        _confirm({"username": "new", "password": "pw", "otp": "123456"})
        loaded = FakeConnection.instances[0].kwargs["token_store"].load()
        assert loaded["client_uuid"] == TOKEN["client_uuid"]
        assert loaded["binding"] == TOKEN["binding"]
        assert loaded["token"] == ""

    def test_no_code_keeps_the_old_behaviour(self):
        result = _confirm({"username": "new", "password": "pw"})
        assert FakeConnection.instances == []
        assert result["options"]["password"] == "pw"
        assert result["data_updates"] == {"token": "", "hash_alg": "", "valid_until": ""}

    def test_blank_code_counts_as_no_code(self):
        _confirm({"username": "new", "password": "pw", "otp": "  "})
        assert FakeConnection.instances == []

    def test_non_latin1_password_is_rejected_before_connecting(self):
        result = _confirm({"username": "new", "password": "€", "otp": "123456"})
        assert result["errors"] == {"base": "invalid_credentials_encoding"}
        assert FakeConnection.instances == []

    def test_no_token_saved_is_an_error(self, monkeypatch):
        async def open_without_token(self, session=None, connect_websocket=True):
            return None

        monkeypatch.setattr(FakeConnection, "open", open_without_token)
        result = _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert result["type"] == "form"
        assert result["errors"] == {"base": "cannot_connect"}


class TestErrors:
    @pytest.mark.parametrize(
        ("error", "key"),
        [
            (_two_step(460, methods=["totp"], length=6), "otp_required"),
            (_two_step(463), "otp_invalid"),
            (_two_step(464), "otp_invalid"),
            (_two_step(465), "otp_invalid"),
            (_two_step(466), "otp_blocked"),
            (_two_step(470), "otp_blocked"),
            (_two_step(468), "otp_failed"),
            (_two_step(469), "otp_failed"),
            (_two_step(471), "otp_failed"),
            (_two_step(472), "otp_failed"),
            (_two_step(473), "otp_failed"),
            (LoxoneUnauthorisedError("401"), "invalid_auth"),
            (LoxoneConnectionError("down"), "cannot_connect"),
            (LoxoneConnectionClosedOk("closed"), "cannot_connect"),
            (LoxoneOutOfServiceException("reboot"), "cannot_connect"),
            (OSError("unreachable"), "cannot_connect"),
            (TimeoutError(), "cannot_connect"),
        ],
    )
    def test_error_is_shown_on_the_form(self, error, key):
        FakeConnection.outcome = error
        result = _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert result["type"] == "form"
        assert result["step_id"] == "reauth_confirm"
        assert result["errors"] == {"base": key}

    def test_failed_login_does_not_change_the_entry(self):
        FakeConnection.outcome = _two_step(463)
        result = _confirm({"username": "new", "password": "pw", "otp": "123456"})
        assert "data_updates" not in result
        assert "options" not in result


def test_form_offers_an_optional_code_field():
    result = asyncio.run(_flow().async_step_reauth({}))
    schema = result["data_schema"][0]
    keys = {str(key): key for key in schema.schema}
    assert "otp" in keys
    # The code is optional: a user without two-step verification leaves it empty.
    assert isinstance(keys["otp"], vol.Optional)
