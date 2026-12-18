"""
Config Flow for PyLoxone

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import logging
from typing import Any, Mapping, cast

import voluptuous as vol
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME)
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
                                     LoxoneTwoStepError,
                                     LoxoneUnauthorisedError)

from .const import (CONF_IRC_OVERRIDE_HOURS, CONF_IRC_SETPOINT_MODE,
                    CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, CONF_SCENE_GEN,
                    CONF_OTP, CONF_SCENE_GEN_DELAY, CONF_VERIFY_SSL,
                    DEFAULT_DELAY_SCENE, DEFAULT_IP,
                    DEFAULT_IRC_OVERRIDE_HOURS, DEFAULT_IRC_SETPOINT_MODE,
                    DEFAULT_PORT, DEFAULT_VERIFY_SSL, DOMAIN,
                    IRC_SETPOINT_COMFORT_OFFSET, IRC_SETPOINT_MANUAL_OVERRIDE)
from .coordinator import CLIENT_INFO, cleared_token_data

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

DATA_SCHEMA_OPTIONS = vol.Schema(
    {
        # No password here: it is only entered at setup or reauth and is
        # not kept once a token exists.
        vol.Required(CONF_USERNAME, default=""): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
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

DATA_SCHEMA_REAUTH = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        # Only for a user with two-step verification (TOTP). Left empty, the
        # entry reloads with the password as before.
        vol.Optional(CONF_OTP): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.TEXT, autocomplete="one-time-code"
            )
        ),
    }
)

# Cleared on reauth: the cached token belongs to the old credentials.
_EMPTY_TOKEN = {"token": "", "hash_alg": "", "valid_until": ""}

def two_step_error_key(err: LoxoneTwoStepError) -> str:
    """Form error for a two-step answer of the Miniserver (codes 460 to 473)."""
    if err.otp_required:
        return "otp_required"
    if err.code in (463, 464, 465):
        return "otp_invalid"
    if err.code in (466, 470):
        return "otp_blocked"
    return "otp_failed"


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


CONFIG_FLOW = {
    "user": SchemaFlowFormStep(
        schema=DATA_SCHEMA_SETUP,
        validate_user_input=validate_loxone_setup,
    ),
}

OPTIONS_FLOW = {
    "init": SchemaFlowFormStep(
        schema=DATA_SCHEMA_OPTIONS,
        validate_user_input=validate_loxone_setup,
    ),
}


class LoxoneFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle Loxone config flow."""

    VERSION = 5
    config_flow = CONFIG_FLOW
    options_flow = OPTIONS_FLOW

    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return config entry title."""
        host = options.get(CONF_HOST, "Loxone")
        return f"PyLoxone ({host})"

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The Miniserver rejected the credentials (``ConfigEntryAuthFailed``)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials and reload the entry with them."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = dict(user_input)
            otp = str(user_input.pop(CONF_OTP, "") or "").strip()
            try:
                user_input = await validate_loxone_setup(
                    cast(SchemaCommonFlowHandler, None), user_input
                )
            except SchemaFlowError:
                errors["base"] = "invalid_credentials_encoding"
            else:
                if not otp:
                    return self.async_update_reload_and_abort(
                        entry,
                        options={**entry.options, **user_input},
                        data_updates=_EMPTY_TOKEN,
                    )
                # A code is good for one login and the Miniserver wants it
                # with the password, so log in here, once, and keep the
                # token. The entry then reconnects with the token.
                options = {**entry.options, **user_input}
                try:
                    token = await self._async_login_with_otp(entry, options, otp)
                except LoxoneTwoStepError as err:
                    _LOGGER.warning(
                        "Two-step login refused with code %s (%s)", err.code, err
                    )
                    errors["base"] = two_step_error_key(err)
                except LoxoneUnauthorisedError:
                    errors["base"] = "invalid_auth"
                except (
                    LoxoneException,
                    LoxoneConnectionError,
                    LoxoneConnectionClosedOk,
                    LoxoneOutOfServiceException,
                    OSError,
                    TimeoutError,
                ) as err:
                    _LOGGER.warning("Could not log in with the code: %s", err)
                    errors["base"] = "cannot_connect"
                else:
                    options.pop(CONF_PASSWORD, None)
                    return self.async_update_reload_and_abort(
                        entry, options=options, data_updates=token
                    )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA_REAUTH,
                {CONF_USERNAME: entry.options.get(CONF_USERNAME, "")},
            ),
            errors=errors,
        )

    async def _async_login_with_otp(
        self, entry: Any, options: Mapping[str, Any], otp: str
    ) -> dict[str, Any]:
        """Log in with the one-time code and return the token to store."""
        store = _CapturingTokenStore(cleared_token_data(dict(entry.data)))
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
            await api.open(async_get_clientsession(self.hass), connect_websocket=False)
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
        for entry in self._async_current_entries():
            if entry.options.get(CONF_HOST) == import_data.get(
                CONF_HOST
            ) and entry.options.get(CONF_PORT) == import_data.get(CONF_PORT):
                return self.async_abort(reason="already_configured")
        try:
            options = await validate_loxone_setup(
                cast(SchemaCommonFlowHandler, None), dict(import_data)
            )
        except SchemaFlowError:
            return self.async_abort(reason="invalid_import")
        return self.async_create_entry(options)
