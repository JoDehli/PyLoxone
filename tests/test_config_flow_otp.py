"""Setup and reauth log in themselves, and ask a two-step user for the code.

Both log in with user and password, ask for the TOTP code in a second step
when the Miniserver wants one, keep the token and drop the password.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import aiohttp
import pytest
import voluptuous as vol
from pyloxone_api.connection import LoxoneConnection
from pyloxone_api.exceptions import (
    LoxoneConnectionClosedOk,
    LoxoneConnectionError,
    LoxoneOutOfServiceException,
    LoxoneRemoteConnectDeniedError,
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
    # Raised by every login, whatever it sends.
    outcome: BaseException | None = None
    # A user with two-step verification: a login without a code gets 460.
    two_step = False

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.closed = False
        FakeConnection.instances.append(self)

    async def open(self, session=None, connect_websocket=True, max_tries=5):
        self.max_tries = max_tries
        self.session = session
        self.connect_websocket = connect_websocket
        if FakeConnection.outcome is not None:
            raise FakeConnection.outcome
        if FakeConnection.two_step and self.kwargs["otp"] is None:
            raise _two_step(460, methods=["totp"], length=6)
        self.kwargs["token_store"].save(dict(TOKEN))

    async def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def _fake_connection(monkeypatch):
    FakeConnection.instances = []
    FakeConnection.outcome = None
    FakeConnection.two_step = False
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


def _submit_code(code, flow):
    return asyncio.run(flow.async_step_reauth_otp({"otp": code}))


def _at_code_step():
    """A flow of a two-step user that has entered user and password."""
    FakeConnection.two_step = True
    flow = _flow()
    result = _confirm({"username": "new", "password": "pw"}, flow)
    assert result["step_id"] == "reauth_otp"
    assert result["errors"] == {}
    FakeConnection.instances.clear()
    return flow


def _two_step(code, **kwargs):
    return LoxoneTwoStepError(f"code {code}", code=code, **kwargs)


def _closed_with(code):
    """What the library raises for a websocket close code such as 4003."""
    err = LoxoneUnauthorisedError(f"close code {code}")
    err.__cause__ = FakeConnectionClosed(code)
    return err


class FakeConnectionClosed(Exception):
    """Stands in for ``ConnectionClosed``: only ``rcvd.code`` is read."""

    def __init__(self, code):
        super().__init__(code)
        self.rcvd = SimpleNamespace(code=code)


_STORED_OPTIONS = {
    "host": "10.0.0.2",
    "port": 80,
    "username": "new",
    "verify_ssl": False,
}


class TestWithoutTwoStep:
    def test_logs_in_and_keeps_only_the_token(self):
        result = _confirm({"username": "new", "password": "pw"})
        assert result["reason"] == "reauth_successful"
        assert result["data_updates"] == TOKEN
        assert result["options"] == _STORED_OPTIONS

    def test_connection_gets_the_entry_settings(self):
        _confirm({"username": "new", "password": "pw"})
        (conn,) = FakeConnection.instances
        assert conn.kwargs["host"] == "10.0.0.2"
        assert conn.kwargs["port"] == 80
        assert conn.kwargs["username"] == "new"
        assert conn.kwargs["password"] == "pw"
        assert conn.kwargs["verify_ssl"] is False
        assert conn.kwargs["otp"] is None
        assert conn.kwargs["executor"] == "EXECUTOR"
        assert conn.session == "SESSION"
        # Bootstrap only, like the coordinator: the supervisor opens the socket.
        assert conn.connect_websocket is False
        # A waiting user gets the error after one try, not after five.
        assert conn.max_tries == 1
        assert conn.closed

    def test_stored_uuid_and_binding_reach_the_library(self):
        """The pin and client uuid must survive, or HA registers a new client."""
        _confirm({"username": "new", "password": "pw"})
        loaded = FakeConnection.instances[0].kwargs["token_store"].load()
        assert loaded["client_uuid"] == TOKEN["client_uuid"]
        assert loaded["binding"] == TOKEN["binding"]
        assert loaded["token"] == ""

    def test_non_latin1_password_is_rejected_before_connecting(self):
        result = _confirm({"username": "new", "password": "€"})
        assert result["errors"] == {"base": "invalid_credentials_encoding"}
        assert FakeConnection.instances == []

    def test_no_token_saved_is_an_error(self, monkeypatch):
        async def open_without_token(self, session=None, **kwargs):
            return None

        monkeypatch.setattr(FakeConnection, "open", open_without_token)
        result = _confirm({"username": "new", "password": "pw"})
        assert result["type"] == "form"
        assert result["errors"] == {"base": "cannot_connect"}

    @pytest.mark.parametrize(
        ("error", "key"),
        [
            (_two_step(468), "otp_failed"),
            (_two_step(470), "otp_blocked"),
            (LoxoneUnauthorisedError("401"), "invalid_auth"),
            (LoxoneConnectionError("down"), "cannot_connect"),
            (LoxoneConnectionClosedOk("closed"), "cannot_connect"),
            (LoxoneOutOfServiceException("reboot"), "cannot_connect"),
            (OSError("unreachable"), "cannot_connect"),
            (TimeoutError(), "cannot_connect"),
            (aiohttp.ServerDisconnectedError(), "cannot_connect"),
            (ValueError("Invalid API key response format"), "cannot_connect"),
            (_closed_with(4003), "user_blocked"),
            (_closed_with(4006), "invalid_auth"),
        ],
    )
    def test_error_is_shown_on_the_first_form(self, error, key):
        FakeConnection.outcome = error
        result = _confirm({"username": "new", "password": "pw"})
        assert result["step_id"] == "reauth_confirm"
        assert result["errors"] == {"base": key}
        assert result["data_schema"][1] == {"username": "new"}
        assert "data_updates" not in result
        assert FakeConnection.instances[0].closed


class TestCodeStep:
    def test_code_logs_in_with_the_password_entered_before(self):
        flow = _at_code_step()
        result = _submit_code(" 123 456 ", flow)
        assert result["reason"] == "reauth_successful"
        assert result["data_updates"] == TOKEN
        assert result["options"] == _STORED_OPTIONS
        (conn,) = FakeConnection.instances
        assert conn.kwargs["password"] == "pw"
        assert conn.kwargs["otp"] == "123 456"
        assert conn.closed

    @pytest.mark.parametrize("code", ["", "  ", "abc"])
    def test_code_without_digits_is_not_sent(self, code):
        result = _submit_code(code, _at_code_step())
        assert result["step_id"] == "reauth_otp"
        assert result["errors"] == {"base": "otp_required"}
        assert FakeConnection.instances == []

    @pytest.mark.parametrize(
        ("error", "key"),
        [
            (_two_step(463), "otp_invalid"),
            (_two_step(464), "otp_invalid"),
            (_two_step(465), "otp_invalid"),
            (_two_step(466), "otp_blocked"),
            (_two_step(470), "otp_blocked"),
            (_two_step(469), "otp_failed"),
            (_two_step(471), "otp_failed"),
            (_two_step(472), "otp_failed"),
            (_two_step(473), "otp_failed"),
            (LoxoneConnectionError("down"), "cannot_connect"),
        ],
    )
    def test_error_is_shown_on_the_code_form(self, error, key):
        flow = _at_code_step()
        FakeConnection.outcome = error
        result = _submit_code("123456", flow)
        assert result["step_id"] == "reauth_otp"
        assert result["errors"] == {"base": key}
        assert "data_updates" not in result

    def test_next_code_works_without_the_password_again(self):
        flow = _at_code_step()
        FakeConnection.outcome = _two_step(463)
        _submit_code("000000", flow)
        FakeConnection.outcome = None
        result = _submit_code("123456", flow)
        assert result["reason"] == "reauth_successful"

    def test_rejected_password_returns_to_the_first_form(self):
        flow = _at_code_step()
        FakeConnection.outcome = LoxoneUnauthorisedError("401")
        result = _submit_code("123456", flow)
        assert result["step_id"] == "reauth_confirm"
        assert result["errors"] == {"base": "invalid_auth"}


def test_first_form_does_not_ask_for_a_code():
    result = asyncio.run(_flow().async_step_reauth({}))
    assert {str(key) for key in result["data_schema"][0].schema} == {
        "username",
        "password",
    }


async def test_two_step_reauth_in_home_assistant(
    hass, enable_custom_integrations, mock_entry
):
    """Both steps through HA's own flow manager, ending in an updated entry."""
    FakeConnection.two_step = True
    mock_entry.add_to_hass(hass)

    with patch("custom_components.loxone.async_setup_entry", return_value=True):
        mock_entry.async_start_reauth(hass)
        await hass.async_block_till_done()
        (flow,) = hass.config_entries.flow.async_progress()
        assert flow["step_id"] == "reauth_confirm"

        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"username": "new", "password": "pw"}
        )
        assert result["step_id"] == "reauth_otp"

        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"otp": "123456"}
        )
        await hass.async_block_till_done()

    assert result["reason"] == "reauth_successful"
    assert mock_entry.data["token"] == TOKEN["token"]
    assert mock_entry.options["username"] == "new"
    assert "password" not in mock_entry.options
    assert "otp" not in mock_entry.data and "otp" not in mock_entry.options


_SETUP_INPUT = {"host": "10.0.0.2", "port": 80, "username": "new", "password": "pw"}


async def _start_setup(hass):
    result = await hass.config_entries.flow.async_init(
        "loxone", context={"source": "user"}
    )
    assert result["step_id"] == "user"
    return result["flow_id"]


async def _submit(hass, flow_id, user_input):
    with patch("custom_components.loxone.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(flow_id, user_input)
        await hass.async_block_till_done()
    return result


def _assert_token_only_entry(result):
    assert result["type"] == "create_entry"
    assert result["title"] == "PyLoxone (10.0.0.2)"
    assert result["data"] == TOKEN
    assert result["options"]["username"] == "new"
    assert "password" not in result["options"]
    assert "otp" not in result["options"]


class TestSetup:
    @pytest.mark.parametrize("opening_contacts", [None, False])
    async def test_without_two_step(self, hass, enable_custom_integrations, opening_contacts):
        flow_id = await _start_setup(hass)
        user_input = dict(_SETUP_INPUT)
        if opening_contacts is not None:
            user_input["automatic_opening_contacts"] = opening_contacts
        result = await _submit(hass, flow_id, user_input)
        _assert_token_only_entry(result)
        assert result["options"]["automatic_opening_contacts"] is (opening_contacts is None)

    async def test_code_is_asked_without_a_reauth(
        self, hass, enable_custom_integrations
    ):
        FakeConnection.two_step = True
        flow_id = await _start_setup(hass)
        result = await _submit(hass, flow_id, _SETUP_INPUT)
        assert result["step_id"] == "user_otp"
        assert result["errors"] == {}

        result = await _submit(hass, flow_id, {"otp": "abc"})
        assert result["errors"] == {"base": "otp_required"}

        FakeConnection.outcome = _two_step(463)
        result = await _submit(hass, flow_id, {"otp": "000000"})
        assert result["step_id"] == "user_otp"
        assert result["errors"] == {"base": "otp_invalid"}

        FakeConnection.outcome = None
        _assert_token_only_entry(await _submit(hass, flow_id, {"otp": "123456"}))

    @pytest.mark.parametrize(
        ("error", "key"),
        [
            (LoxoneUnauthorisedError("401"), "invalid_auth"),
            (LoxoneConnectionError("down"), "cannot_connect"),
            (_two_step(470), "otp_blocked"),
        ],
    )
    async def test_error_stays_on_the_first_form(
        self, hass, enable_custom_integrations, error, key
    ):
        FakeConnection.outcome = error
        flow_id = await _start_setup(hass)
        result = await _submit(hass, flow_id, _SETUP_INPUT)
        assert result["step_id"] == "user"
        assert result["errors"] == {"base": key}
        assert not hass.config_entries.async_entries("loxone")

    @pytest.mark.parametrize("host", ["", "http://"])
    async def test_unusable_host_stays_on_the_first_form(
        self, hass, enable_custom_integrations, monkeypatch, host
    ):
        """The library's own constructor refuses the host."""
        monkeypatch.setattr(config_flow, "LoxoneConnection", LoxoneConnection)
        flow_id = await _start_setup(hass)
        result = await _submit(hass, flow_id, {**_SETUP_INPUT, "host": host})
        assert result["step_id"] == "user"
        assert result["errors"] == {"base": "cannot_connect"}

    async def test_rejected_password_returns_to_the_first_form(
        self, hass, enable_custom_integrations
    ):
        FakeConnection.two_step = True
        flow_id = await _start_setup(hass)
        await _submit(hass, flow_id, _SETUP_INPUT)
        FakeConnection.outcome = LoxoneUnauthorisedError("401")
        result = await _submit(hass, flow_id, {"otp": "123456"})
        assert result["step_id"] == "user"
        assert result["errors"] == {"base": "invalid_auth"}


@pytest.mark.parametrize(
    ("code", "key"),
    [
        (400, "remote_connect_invalid_serial"),
        (403, "remote_connect_not_permitted"),
        (405, "remote_connect_not_reporting"),
        (409, "remote_connect_unsecure_password"),
        (412, "remote_connect_port_closed"),
        (418, "remote_connect_denied"),
        (None, "remote_connect_denied"),
    ],
)
def test_remote_connect_refusal_has_a_translated_reason(code, key):
    FakeConnection.outcome = LoxoneRemoteConnectDeniedError("refused", code=code)
    result = _confirm({"username": "new", "password": "pw"})
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": key}
    translations = Path(config_flow.__file__).parent / "translations"
    for language in ("en", "de"):
        texts = json.loads((translations / f"{language}.json").read_text("utf-8"))
        assert texts["config"]["error"][key]


async def test_user_setup_rejects_an_existing_endpoint(hass, enable_custom_integrations):
    flow_id = await _start_setup(hass)
    _assert_token_only_entry(await _submit(hass, flow_id, _SETUP_INPUT))
    FakeConnection.instances.clear()

    flow_id = await _start_setup(hass)
    result = await _submit(hass, flow_id, _SETUP_INPUT)
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"
    assert not FakeConnection.instances
    assert len(hass.config_entries.async_entries("loxone")) == 1


async def test_user_setup_allows_another_endpoint(hass, enable_custom_integrations):
    flow_id = await _start_setup(hass)
    _assert_token_only_entry(await _submit(hass, flow_id, _SETUP_INPUT))

    flow_id = await _start_setup(hass)
    result = await _submit(hass, flow_id, {**_SETUP_INPUT, "host": "10.0.0.3"})
    assert result["type"] == "create_entry"
    assert len(hass.config_entries.async_entries("loxone")) == 2
