# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Config Flow for PyLoxone

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import logging
import re
from typing import Any, Mapping, cast

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME)
from homeassistant.data_entry_flow import section
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaCommonFlowHandler, SchemaConfigFlowHandler, SchemaFlowError,
    SchemaFlowFormStep)
from homeassistant.helpers.selector import (BooleanSelector, NumberSelector,
                                            NumberSelectorConfig,
                                            NumberSelectorMode, SelectSelector,
                                            SelectSelectorConfig,
                                            SelectSelectorMode, TextSelector,
                                            TextSelectorConfig,
                                            TextSelectorType)

from pyloxone_api.connection import LoxoneConnection
from pyloxone_api.exceptions import (LoxoneConnectionClosedOk,
                                     LoxoneConnectionError, LoxoneException,
                                     LoxoneOutOfServiceException,
                                     LoxoneRemoteConnectDeniedError,
                                     LoxoneTwoStepError,
                                     LoxoneUnauthorisedError)

from .const import (AUDIO_PROVIDER_BUILTIN, AUDIO_PROVIDER_EXTERNAL,
                    CONF_AUDIO_PROVIDER, CONF_INVERTED_CONTACTS,
                    CONF_IRC_OVERRIDE_HOURS,
                    CONF_IRC_SETPOINT_MODE,
                    CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, CONF_SCENE_GEN,
                    CONF_OTP, CONF_SCENE_GEN_DELAY, CONF_SENSOR_KEYWORDS,
                    CONF_VERIFY_SSL, DEFAULT_AUDIO_PROVIDER,
                    DEFAULT_DELAY_SCENE, DEFAULT_IP,
                    DEFAULT_IRC_OVERRIDE_HOURS, DEFAULT_IRC_SETPOINT_MODE,
                    DEFAULT_PORT, DEFAULT_SENSOR_KEYWORDS,
                    DEFAULT_VERIFY_SSL, DOMAIN,
                    IRC_SETPOINT_COMFORT_OFFSET, IRC_SETPOINT_MANUAL_OVERRIDE,
                    SECTION_SENSOR_KEYWORDS)
from .coordinator import CLIENT_INFO, cleared_token_data, is_user_blocked
from .helpers import digital_input_choices, parse_sensor_keyword_rules

_LOGGER = logging.getLogger(__name__)


async def validate_loxone_setup(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Validate Loxone setup."""
    # Validate latin-1 encoding for username and password
    try:
        if CONF_USERNAME in user_input:
            user_input[CONF_USERNAME].encode("latin-1")
    except UnicodeEncodeError as err:
        raise SchemaFlowError(
            "Username contains characters that are not latin-1 compatible"
        ) from err

    try:
        if CONF_PASSWORD in user_input:
            user_input[CONF_PASSWORD].encode("latin-1")
    except UnicodeEncodeError as err:
        raise SchemaFlowError(
            "Password contains characters that are not latin-1 compatible"
        ) from err

    # Ensure port is stored as int
    if CONF_PORT in user_input:
        user_input[CONF_PORT] = int(user_input[CONF_PORT])
    if CONF_SCENE_GEN_DELAY in user_input:
        user_input[CONF_SCENE_GEN_DELAY] = int(user_input[CONF_SCENE_GEN_DELAY])
    if CONF_IRC_OVERRIDE_HOURS in user_input:
        user_input[CONF_IRC_OVERRIDE_HOURS] = float(user_input[CONF_IRC_OVERRIDE_HOURS])
    if CONF_SENSOR_KEYWORDS in user_input:
        try:
            parse_sensor_keyword_rules(user_input[CONF_SENSOR_KEYWORDS])
        except ValueError as err:
            raise SchemaFlowError("invalid_sensor_keywords") from err

    return user_input


DATA_SCHEMA_SETUP = vol.Schema(
    {
        vol.Required(CONF_USERNAME, default=""): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_PASSWORD, default=""): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_HOST, default=DEFAULT_IP): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1, max=65535)
        ),
        vol.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): BooleanSelector(),
        vol.Required(CONF_SCENE_GEN, default=True): BooleanSelector(),
        vol.Optional(CONF_SCENE_GEN_DELAY, default=DEFAULT_DELAY_SCENE): NumberSelector(
            NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=3)
        ),
        vol.Required(
            CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, default=False
        ): BooleanSelector(),
        vol.Optional(
            CONF_IRC_SETPOINT_MODE, default=DEFAULT_IRC_SETPOINT_MODE
        ): SelectSelector(
            SelectSelectorConfig(
                options=[IRC_SETPOINT_COMFORT_OFFSET, IRC_SETPOINT_MANUAL_OVERRIDE],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=CONF_IRC_SETPOINT_MODE,
            )
        ),
        vol.Optional(
            CONF_IRC_OVERRIDE_HOURS, default=DEFAULT_IRC_OVERRIDE_HOURS
        ): NumberSelector(
            NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=0.5, max=168, step=0.5)
        ),
    }
)

# The groups of the options form. Only the form is grouped: the values are
# stored flat in the entry options (see ``validate_loxone_options``).
SECTION_CONNECTION = "connection"
SECTION_LIGHTS = "lights"
SECTION_ROOM_CONTROLLER = "room_controller"
SECTION_AUDIO = "audio"
SECTION_CONTACTS = "contacts"


def _inverted_contacts_selector(handler: SchemaCommonFlowHandler) -> SelectSelector:
    """All digital inputs of the Miniserver, to choose those to turn round."""
    entry = handler.parent_handler.config_entry
    coordinator = handler.parent_handler.hass.data.get(DOMAIN, {}).get(entry.entry_id)
    config = coordinator.miniserver.lox_config.json if coordinator else None
    choices = dict(digital_input_choices(config or {}))
    # Keep what is stored: the Miniserver may be offline, or the control gone.
    for uuid in handler.options.get(CONF_INVERTED_CONTACTS) or ():
        choices.setdefault(uuid, uuid)
    return SelectSelector(
        SelectSelectorConfig(
            options=[{"value": uuid, "label": label} for uuid, label in choices.items()],
            multiple=True,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


async def options_schema(handler: SchemaCommonFlowHandler) -> vol.Schema:
    """Return the options form: sections with the stored values.

    Only the connection section is open at first.
    """

    def key(marker: type[vol.Marker], name: str, default: Any) -> vol.Marker:
        # The stored value is the default, so that a field the user did not
        # touch keeps it. Home Assistant fills in suggested values from
        # nested options only, and ours are flat.
        return marker(name, default=handler.options.get(name, default))

    sections = {
        # No password here: it is only entered at setup or reauth and is
        # not kept once a token exists.
        SECTION_CONNECTION: {
            key(vol.Required, CONF_USERNAME, ""): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
            key(vol.Required, CONF_HOST, DEFAULT_IP): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
            key(vol.Required, CONF_PORT, DEFAULT_PORT): NumberSelector(
                NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1, max=65535)
            ),
            key(vol.Required, CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL): BooleanSelector(),
        },
        SECTION_LIGHTS: {
            key(vol.Required, CONF_SCENE_GEN, True): BooleanSelector(),
            key(vol.Optional, CONF_SCENE_GEN_DELAY, DEFAULT_DELAY_SCENE): NumberSelector(
                NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=3)
            ),
            key(
                vol.Required, CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, False
            ): BooleanSelector(),
        },
        SECTION_ROOM_CONTROLLER: {
            key(
                vol.Optional, CONF_IRC_SETPOINT_MODE, DEFAULT_IRC_SETPOINT_MODE
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[IRC_SETPOINT_COMFORT_OFFSET, IRC_SETPOINT_MANUAL_OVERRIDE],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_IRC_SETPOINT_MODE,
                )
            ),
            key(
                vol.Optional, CONF_IRC_OVERRIDE_HOURS, DEFAULT_IRC_OVERRIDE_HOURS
            ): NumberSelector(
                NumberSelectorConfig(
                    mode=NumberSelectorMode.BOX, min=0.5, max=168, step=0.5
                )
            ),
        },
        SECTION_AUDIO: {
            key(vol.Optional, CONF_AUDIO_PROVIDER, DEFAULT_AUDIO_PROVIDER): SelectSelector(
                SelectSelectorConfig(
                    options=[AUDIO_PROVIDER_BUILTIN, AUDIO_PROVIDER_EXTERNAL],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_AUDIO_PROVIDER,
                )
            ),
        },
        SECTION_CONTACTS: {
            # Suggested instead of default, for the same reason as the keywords.
            vol.Optional(
                CONF_INVERTED_CONTACTS,
                default=[],
                description={"suggested_value": handler.options.get(CONF_INVERTED_CONTACTS, [])},
            ): _inverted_contacts_selector(handler),
        },
        SECTION_SENSOR_KEYWORDS: {
            # Suggested instead of default: an emptied field is left out, and
            # the stored value as default would bring the rules back.
            vol.Optional(
                CONF_SENSOR_KEYWORDS,
                default=DEFAULT_SENSOR_KEYWORDS,
                description={
                    "suggested_value": handler.options.get(
                        CONF_SENSOR_KEYWORDS, DEFAULT_SENSOR_KEYWORDS
                    )
                },
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT, multiline=True)),
        },
    }
    return vol.Schema(
        {
            vol.Required(name): section(
                vol.Schema(fields), {"collapsed": name != SECTION_CONNECTION}
            )
            for name, fields in sections.items()
        }
    )


async def validate_loxone_options(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Validate the options form and take the values out of its sections."""
    flat = {name: value for fields in user_input.values() for name, value in fields.items()}
    return await validate_loxone_setup(handler, flat)


DATA_SCHEMA_REAUTH = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

# Second step of setup and reauth, only for a user with two-step verification (TOTP).
DATA_SCHEMA_OTP = vol.Schema(
    {
        vol.Required(CONF_OTP): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.TEXT, autocomplete="one-time-code"
            )
        ),
    }
)

def two_step_error_key(err: LoxoneTwoStepError) -> str:
    """Form error for a two-step answer of the Miniserver (codes 460 to 473)."""
    if err.otp_required:
        return "otp_required"
    if err.code in (463, 464, 465):
        return "otp_invalid"
    if err.code in (466, 470):
        return "otp_blocked"
    return "otp_failed"


# Everything a login in the flow can raise.
_LOGIN_ERRORS = (
    LoxoneException,
    LoxoneConnectionError,
    LoxoneConnectionClosedOk,
    LoxoneOutOfServiceException,
    OSError,
    TimeoutError,
    aiohttp.ClientError,
    # An unusable host, or an answer that is not from a Miniserver.
    ValueError,
)


# Status of Loxone Remote Connect -> form error. The library's message is
# English only, so each reason has its own translated text; the message is logged.
_REMOTE_CONNECT_ERRORS = {
    400: "remote_connect_invalid_serial",
    403: "remote_connect_not_permitted",
    405: "remote_connect_not_reporting",
    409: "remote_connect_unsecure_password",
    412: "remote_connect_port_closed",
}


def _login_error_key(err: BaseException) -> str:
    """Form error for a failed login, logged without credentials."""
    if isinstance(err, LoxoneTwoStepError):
        _LOGGER.warning("Two-step login refused with code %s (%s)", err.code, err)
        return two_step_error_key(err)
    if is_user_blocked(err):
        _LOGGER.warning("The Miniserver has blocked this user for a while: %s", err)
        return "user_blocked"
    if isinstance(err, LoxoneUnauthorisedError):
        return "invalid_auth"
    _LOGGER.warning("Could not log in to the Miniserver: %s", err)
    if isinstance(err, LoxoneRemoteConnectDeniedError):
        return _REMOTE_CONNECT_ERRORS.get(err.code, "remote_connect_denied")
    return "cannot_connect"


class _CapturingTokenStore:
    """``TokenStore`` that keeps the token of one login instead of saving it.

    ``load()`` returns the entry data without its token, so the library
    keeps the public key pin and client uuid; ``save()`` remembers the token
    the library got, for the flow to put into the entry.
    """

    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data
        self.token: dict[str, Any] | None = None

    def load(self) -> dict[str, Any] | None:
        return dict(self._data)

    def save(self, token: dict[str, Any] | None) -> None:
        if token is not None:
            self.token = dict(token)


OPTIONS_FLOW = {
    "init": SchemaFlowFormStep(
        schema=options_schema,
        validate_user_input=validate_loxone_options,
    ),
}


class LoxoneFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle Loxone config flow."""

    VERSION = 5
    # The user steps log in and can branch to the code step, which a schema
    # flow cannot express, so they are written out below.
    config_flow: dict[str, SchemaFlowFormStep] = {}
    options_flow = OPTIONS_FLOW

    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return config entry title."""
        host = options.get(CONF_HOST, "Loxone")
        return f"PyLoxone ({host})"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the connection settings and log in with them."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                options = await validate_loxone_setup(
                    cast(SchemaCommonFlowHandler, None), dict(user_input)
                )
            except SchemaFlowError:
                errors["base"] = "invalid_credentials_encoding"
            else:
                # Kept in the flow only: the two-step login needs the
                # password again, together with the code.
                self._login_options = options
                try:
                    return await self._async_finish_setup()
                except LoxoneTwoStepError as err:
                    if err.otp_required:
                        return self._show_otp_form("user_otp", {})
                    errors["base"] = _login_error_key(err)
                except _LOGIN_ERRORS as err:
                    errors["base"] = _login_error_key(err)
        return self._show_user_form(user_input or {}, errors)

    async def async_step_user_otp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the one-time code during setup."""
        errors: dict[str, str] = {}
        if user_input is not None:
            otp = str(user_input.get(CONF_OTP, "")).strip()
            if not re.search(r"\d", otp):
                return self._show_otp_form("user_otp", {"base": "otp_required"})
            try:
                return await self._async_finish_setup(otp)
            except _LOGIN_ERRORS as err:
                errors["base"] = _login_error_key(err)
            if errors["base"] == "invalid_auth":
                # Only the first form can correct the user or password.
                return self._show_user_form(self._login_options, errors)
        return self._show_otp_form("user_otp", errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The Miniserver rejected the credentials (``ConfigEntryAuthFailed``)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials and log in with them."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        username = entry.options.get(CONF_USERNAME, "")
        if user_input is not None:
            username = user_input.get(CONF_USERNAME, username)
            try:
                user_input = await validate_loxone_setup(
                    cast(SchemaCommonFlowHandler, None), dict(user_input)
                )
            except SchemaFlowError:
                errors["base"] = "invalid_credentials_encoding"
            else:
                # Kept in the flow only: the two-step login needs the
                # password again, together with the code.
                self._login_options = {**entry.options, **user_input}
                try:
                    return await self._async_finish_reauth(entry)
                except LoxoneTwoStepError as err:
                    if err.otp_required:
                        return self._show_otp_form("reauth_otp", {})
                    errors["base"] = _login_error_key(err)
                except _LOGIN_ERRORS as err:
                    errors["base"] = _login_error_key(err)
        return self._show_reauth_form(username, errors)

    async def async_step_reauth_otp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the one-time code of a user with two-step verification."""
        errors: dict[str, str] = {}
        if user_input is not None:
            otp = str(user_input.get(CONF_OTP, "")).strip()
            if not re.search(r"\d", otp):
                return self._show_otp_form("reauth_otp", {"base": "otp_required"})
            try:
                return await self._async_finish_reauth(self._get_reauth_entry(), otp)
            except _LOGIN_ERRORS as err:
                errors["base"] = _login_error_key(err)
            if errors["base"] == "invalid_auth":
                # Only the first form can correct the user or password.
                return self._show_reauth_form(
                    self._login_options[CONF_USERNAME], errors
                )
        return self._show_otp_form("reauth_otp", errors)

    def _show_user_form(
        self, values: Mapping[str, Any], errors: dict[str, str]
    ) -> ConfigFlowResult:
        suggested = {k: v for k, v in values.items() if k != CONF_PASSWORD}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA_SETUP, suggested
            ),
            errors=errors,
        )

    def _show_reauth_form(
        self, username: str, errors: dict[str, str]
    ) -> ConfigFlowResult:
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA_REAUTH, {CONF_USERNAME: username}
            ),
            errors=errors,
        )

    def _show_otp_form(
        self, step_id: str, errors: dict[str, str]
    ) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            data_schema=DATA_SCHEMA_OTP,
            errors=errors,
        )

    def _endpoint_configured(self, options: Mapping[str, Any]) -> bool:
        """Check for an existing entry with the same host and port."""
        return any(
            entry.options.get(CONF_HOST) == options.get(CONF_HOST)
            and entry.options.get(CONF_PORT) == options.get(CONF_PORT)
            for entry in self._async_current_entries()
        )

    async def _async_finish_setup(self, otp: str | None = None) -> ConfigFlowResult:
        """Log in once and create the entry with the token."""
        options = dict(self._login_options)
        if self._endpoint_configured(options):
            return self.async_abort(reason="already_configured")
        token = await self._async_login({}, options, otp)
        if self._endpoint_configured(options):
            return self.async_abort(reason="already_configured")
        options.pop(CONF_PASSWORD, None)
        # Not the schema flow's ``async_create_entry``: it cannot set ``data``.
        return super(SchemaConfigFlowHandler, self).async_create_entry(
            title=self.async_config_entry_title(options),
            data=token,
            options=options,
        )

    async def _async_finish_reauth(
        self, entry: Any, otp: str | None = None
    ) -> ConfigFlowResult:
        """Log in once, store the token and reload the entry with it."""
        options = dict(self._login_options)
        token = await self._async_login(dict(entry.data), options, otp)
        options.pop(CONF_PASSWORD, None)
        return self.async_update_reload_and_abort(
            entry, options=options, data_updates=token
        )

    async def _async_login(
        self, data: dict[str, Any], options: Mapping[str, Any], otp: str | None
    ) -> dict[str, Any]:
        """Log in with the password (and code) and return the token to store."""
        store = _CapturingTokenStore(cleared_token_data(data))
        api = LoxoneConnection(
            host=options[CONF_HOST],
            port=options[CONF_PORT],
            username=options[CONF_USERNAME],
            password=options[CONF_PASSWORD],
            verify_ssl=options.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            executor=self.hass.async_add_executor_job,
            token_store=store,
            client_info=CLIENT_INFO,
            otp=otp,
        )
        try:
            # Bootstrap only, as the coordinator does: no websocket is kept.
            # One try: the user is waiting, five with pauses take over a minute.
            await api.open(
                async_get_clientsession(self.hass),
                connect_websocket=False,
                max_tries=1,
            )
        finally:
            await api.close()
        if store.token is None or not store.token.get("token"):
            raise LoxoneException("The Miniserver did not return a token")
        return store.token

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import ``loxone:`` from configuration.yaml.

        ``async_setup`` starts this flow on every HA start, so an entry
        for the same host and port is only created once. The values are
        stored as options, like the ones entered in the UI.
        """
        if self._endpoint_configured(import_data):
            return self.async_abort(reason="already_configured")
        try:
            options = await validate_loxone_setup(
                cast(SchemaCommonFlowHandler, None), dict(import_data)
            )
        except SchemaFlowError:
            return self.async_abort(reason="invalid_import")
        return self.async_create_entry(options)
