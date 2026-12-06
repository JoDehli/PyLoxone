import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL
from .intercom.device import intercom_state_uuids
from .miniserver import MiniServer
from pyloxone_api.connection import LoxoneConnection, LoxoneException

_LOGGER = logging.getLogger(__name__)

# Sent as client info with the token request; shown in the Miniserver's
# list of tokens.
CLIENT_INFO = "Home Assistant"

# Websocket close code the Miniserver sends right after opening the socket
# while this user is blocked after too many failed logins. The block is
# temporary: the stored token is still valid and must be kept.
USER_BLOCKED_CLOSE_CODE = 4003
# Websocket close code for a user that the Miniserver has disabled. Retrying
# cannot succeed until an administrator enables the user again.
USER_DISABLED_CLOSE_CODE = 4006
# Seconds to wait before the first retry after a block. Attempts during the
# block can extend it, so the delay doubles with every consecutive block up
# to USER_BLOCK_RETRY_MAX_DELAY (10, 20, 40, then 60 min).
USER_BLOCK_RETRY_DELAY = 600
USER_BLOCK_RETRY_MAX_DELAY = 3600


def user_block_retry_delay(attempt: int) -> int:
    """Seconds to wait after the ``attempt``-th consecutive block (0-based)."""
    return min(USER_BLOCK_RETRY_DELAY * 2 ** min(attempt, 16), USER_BLOCK_RETRY_MAX_DELAY)


def _close_code(err: BaseException) -> int | None:
    """Websocket close code behind ``err``, if the library raised it for one.

    pyloxone-api raises ``LoxoneUnauthorisedError`` ``from`` the websocket
    ``ConnectionClosed``, so the close code is read from the cause.
    """
    return getattr(getattr(err.__cause__, "rcvd", None), "code", None)


def is_user_blocked(err: BaseException) -> bool:
    """True if ``err`` was raised for a 4003 close (temporary user block)."""
    return _close_code(err) == USER_BLOCKED_CLOSE_CODE


def is_user_disabled(err: BaseException) -> bool:
    """True if ``err`` was raised for a 4006 close (user disabled)."""
    return _close_code(err) == USER_DISABLED_CLOSE_CODE


# The token itself. ``binding``, ``public_key_pin`` and ``client_uuid``
# describe the Miniserver and this client, not the token: they must survive
# a token reset. The library reads the pin and the uuid only for a matching
# ``binding``; without it a reset would drop the pin and register a new
# client on the Miniserver.
_EMPTY_TOKEN_FIELDS = {"token": "", "hash_alg": "", "valid_until": ""}
_TOKEN_ONLY_FIELDS = ("unsecure_password",)


def cleared_token_data(data: dict) -> dict:
    """``data`` without the token, keeping the binding, pin and client uuid."""
    new_data = {**data, **_EMPTY_TOKEN_FIELDS}
    for key in _TOKEN_ONLY_FIELDS:
        new_data.pop(key, None)
    return new_data


def clear_stored_token(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """Drop the stored token of ``config_entry`` (see ``cleared_token_data``)."""
    hass.config_entries.async_update_entry(
        config_entry, data=cleared_token_data(dict(config_entry.data))
    )


class _ConfigEntryTokenStore:
    """Persist the Loxone token in the ConfigEntry (``TokenStore`` protocol).

    ``load()`` hands the library the stored dict (it checks the binding
    itself and ignores a token that does not match). ``save()`` is called
    after every login and refresh with the new token, and with ``None``
    when the token is reset.

    Errors are logged, never raised: a persistence failure must not break
    the live websocket path.
    """

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry, before_save=None) -> None:
        self._hass = hass
        self._entry = config_entry
        self._before_save = before_save

    def load(self) -> dict | None:
        # Also returned without a token: the library reads the public key
        # pin and client uuid from it and ignores an empty token itself.
        data = self._entry.data
        if not data:
            return None
        return dict(data)

    def save(self, token: dict | None) -> None:
        # The API has already updated its live token, including reset(None).
        # No await: obsolete audio must be revoked before HA persistence runs.
        if self._before_save is not None:
            self._before_save()
        try:
            if token is None:
                new_data = cleared_token_data(dict(self._entry.data))
            else:
                # token, valid_until, hash_alg, unsecure_password, binding
                new_data = {**self._entry.data, **token}
            # The password is only needed for the first login. Once a token
            # is stored, it leaves the options in the same update.
            new_options = dict(self._entry.options)
            if token is not None:
                new_options.pop(CONF_PASSWORD, None)
            # ``async_update_entry`` is the supported way to mutate a
            # ConfigEntry's data from a coordinator.
            self._hass.config_entries.async_update_entry(
                self._entry, data=new_data, options=new_options
            )
            _LOGGER.info(
                "Persisted Loxone token for config entry %s (valid until %s)",
                self._entry.entry_id,
                "reset" if token is None else token.get("valid_until", "unknown"),
            )
        except Exception as e:
            _LOGGER.warning(
                "Failed to persist Loxone token (%s)", type(e).__name__
            )


def _collect_control_uuids(structure_file: dict) -> frozenset[str]:
    """Collect the UUIDs of all controls and subcontrols (``uuidAction``).

    The message center is not in ``controls`` but in its own top-level
    ``messageCenter`` section; its UUIDs are included so that its commands
    (``getEntries/2``) are routed when several Miniservers are set up.
    """
    uuids: set[str] = set()
    for key, entry in (structure_file.get("messageCenter") or {}).items():
        uuids.add(key)
        if isinstance(entry, dict) and entry.get("uuidAction"):
            uuids.add(entry["uuidAction"])
    for key, control in (structure_file.get("controls") or {}).items():
        uuids.add(key)
        if not isinstance(control, dict):
            continue
        if control.get("uuidAction"):
            uuids.add(control["uuidAction"])
        for sub_key, sub in (control.get("subControls") or {}).items():
            uuids.add(sub_key)
            if isinstance(sub, dict) and sub.get("uuidAction"):
                uuids.add(sub["uuidAction"])
    return frozenset(uuids)


class LoxoneCoordinator(DataUpdateCoordinator):
    """Class to manage fetching data from the Loxone Miniserver."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            logger=_LOGGER,
            config_entry=config_entry,
            name="PyLoxone Coordinator",
            update_method=None,  # Not polling!
        )
        self._username = config_entry.options[CONF_USERNAME]
        # Empty once the token is stored (see ``_ConfigEntryTokenStore.save``).
        self._password = config_entry.options.get(CONF_PASSWORD, "")
        self._host = config_entry.options[CONF_HOST]
        self._port = config_entry.options[CONF_PORT]
        self._verify_ssl = config_entry.options.get(
            CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL
        )

        self.api: LoxoneConnection | None = None
        self.audio_metadata = None
        self.audio_entities = []
        self.audio_commands = None
        self.audio_grouping = None
        self.audio_diagnostics = None
        self._audio_authentication_failed = False
        self.miniserver: MiniServer | None = None
        self.listeners = []
        # Control and subcontrol UUIDs from the structure file; filled
        # by ``async_config_entry_first_refresh``. See ``owns_uuid``.
        self._control_uuids: frozenset[str] = frozenset()
        # Supervisor task running ``LoxoneConnection.run()``. Stored
        # here (instead of a local in ``start_event``) so
        # ``async_unload_entry`` can cancel it — this aborts the
        # backoff sleep between retries, which ``api.close()`` alone
        # would not interrupt.
        self._listening_task: asyncio.Task | None = None
        # False while the websocket connection is down. Entity
        # availability consults this (see ``LoxoneEntity.available``);
        # it is flipped by the ``run()`` supervisor's on_state
        # callback in ``__init__.py``.
        self.connection_available: bool = True
        # #466: last values of the Intercom Gen 2 states, for entities
        # added after the Miniserver's initial state push (an entity
        # enabled later, a reply button discovered from a state).
        # Cleared when the connection goes down.
        self.intercom_state_values: dict[str, object] = {}
        self._intercom_state_uuids: frozenset[str] = frozenset()

    def audio_credentials(self):
        """Read current entry/API authority; never retain a second token."""
        if self._audio_authentication_failed or self.api is None:
            raise RuntimeError("Audio authentication authority unavailable; fresh setup required")
        return (self.config_entry.options.get("username", ""),
                self.api.get_token_dict().get("token", ""))

    async def async_send_command(self, device_uuid, value, *, is_current=None):
        """Admit a command to the released API queue, not confirm its send.

        ``is_current`` is checked only before submission. Once accepted, work
        may still send after a context change, caller cancellation or timeout.
        Optional diagnostics never own the transport or imply completion.
        """
        kwargs = {}
        collector = self.audio_diagnostics
        try:
            if collector is not None and collector.enabled:
                observer = collector.prepare_send_observer(device_uuid, value)
                if observer is not None:
                    kwargs["send_observer"] = observer
        except Exception:
            # Optional evidence must never suppress, change or replay a command.
            # Do not log exception text or the raw control/value.
            pass
        if is_current is not None and not is_current():
            raise RuntimeError("Command authority is unavailable before queue submission")
        return await self.api.send_websocket_command(device_uuid, value, **kwargs)

    def revoke_audio_authentication(self) -> None:
        """Retire this terminally failed owner's authority before storage or repair."""
        self._audio_authentication_failed = True
        self._observe_audio_authentication()

    def _observe_audio_authentication(self) -> None:
        """Synchronous, owner-bound and independently contained pre-save hook."""
        if self.audio_commands is not None:
            try:
                self.audio_commands.observe_authentication()
            except Exception as err:
                # Poison the live provider permanently; even A→B→A cannot revive
                # existing public authentication guards after failed observation.
                self._audio_authentication_failed = True
                _LOGGER.warning("Audio authentication observation failed (%s)", type(err).__name__)
        if self.audio_grouping is not None:
            try:
                self.audio_grouping.native.observe_current()
            except Exception as err:
                self._audio_authentication_failed = True
                self.audio_grouping.disabled = True
                try:
                    self.audio_grouping.native.invalidate()
                except Exception:
                    pass
                _LOGGER.warning("Audio grouping token observation failed (%s)", type(err).__name__)

    async def async_config_entry_first_refresh(self) -> None:
        _LOGGER.debug("async_config_entry_first_refresh")
        if self.api and self.api.connection:
            await self.api.close()
            self.api.connection = None

        self.api = LoxoneConnection(
            host=self._host,
            port=self._port,
            username=self._username,
            password=self._password,
            verify_ssl=self._verify_ssl,
            # Off-load the (potentially multi-MB) ``LoxAPP3.json`` parse
            # to HA's default executor — keeps the event loop responsive
            # while ``open()`` is bootstrapping.
            executor=self.hass.async_add_executor_job,
            # The library loads the stored token (if it matches this
            # connection) and saves every new token through the store.
            token_store=_ConfigEntryTokenStore(self.hass, self.config_entry, self._observe_audio_authentication),
            client_info=CLIENT_INFO,
        )
        try:
            session = async_get_clientsession(self.hass)
            # Bootstrap only: the websocket is opened by ``run()`` once
            # the platforms are set up. Opened here, it would sit
            # unauthenticated during platform setup and the Miniserver
            # would close it (issue #527).
            await self.api.open(session, connect_websocket=False)
        except LoxoneException as e:
            _LOGGER.error("Could not connect to Loxone Miniserver")
            raise e
        except Exception as e:
            _LOGGER.error("Could not connect to Loxone Miniserver")
            raise e

        self.miniserver = MiniServer(
            self.hass,
            self.api.structure_file,
            self.config_entry,
            configuration_url=self._configuration_url,
        )
        self._control_uuids = _collect_control_uuids(self.api.structure_file)
        self._intercom_state_uuids = intercom_state_uuids(self.api.structure_file)
        self.intercom_state_values.clear()

        return None

    @property
    def _configuration_url(self) -> str:
        """The Miniserver's web interface, from the connection's normalised URL."""
        return f"{self.api.scheme}://{self.api.url}"

    def refresh_miniserver(self) -> bool:
        """Hand the Miniserver the structure file of the latest bootstrap.

        ``LoxoneConnection.run`` re-runs ``open()`` on every reconnect and
        reads the structure file (and firmware version) again. Returns
        ``True`` if there was a newer one than the Miniserver already has.
        """
        structure_file = self.api.structure_file
        if (
            self.miniserver is None
            or not structure_file
            or structure_file is self.miniserver.lox_config.json
        ):
            return False
        self.miniserver.lox_config.json = structure_file
        self.miniserver.configuration_url = self._configuration_url
        # #466: the state uuids may have changed with the new structure
        # file (e.g. after a firmware update); keep forwarding the right ones.
        self._intercom_state_uuids = intercom_state_uuids(structure_file)
        return True

    def update_intercom_states(self, message) -> dict:
        """Cache and return the Intercom Gen 2 states contained in ``message``."""
        if not self._intercom_state_uuids or not isinstance(message, dict):
            return {}
        states = {
            uuid: value
            for uuid, value in message.items()
            if uuid in self._intercom_state_uuids
        }
        self.intercom_state_values.update(states)
        return states

    def owns_uuid(self, uuid: str) -> bool:
        """Return True if ``uuid`` is a control or subcontrol of this Miniserver.

        Used to route commands when more than one Miniserver is set up:
        services and the send events only carry the control UUID.
        """
        return uuid in self._control_uuids

    async def _async_update_data(self) -> None:
        """Fetch data from API endpoint.

        This is the place to pre-process the data to lookup tables
        so entities can quickly look up their data.
        """
        print("_async_update_data")
        return None

    async def async_cleanup(self, kill_token: bool = False) -> None:
        """Clean up resources.

        ``kill_token`` defaults to ``False``: an unload (reload, HA
        restart) must keep the token valid so the value persisted by
        the token store saved survives. Only removing the config entry
        for good invalidates it on the Miniserver (see
        ``async_remove_entry`` in ``__init__.py``).
        """
        # Revoke entity guards synchronously before any socket cleanup can yield.
        # HA's real platform unload still owns request cancellation/removal later.
        for entity in getattr(self, "audio_entities", ()):
            entity._audio_removed = True
        self.audio_entities = []
        if hasattr(self, "listeners"):
            # Clean up all event listeners. One bad unsubscribe must
            # not prevent the rest (or api.close() below) from running.
            for listener in self.listeners:
                if listener is not None:
                    try:
                        listener()
                    except Exception as err:  # noqa: BLE001
                        _LOGGER.warning(
                            "Failed to unsubscribe Loxone listener %r: %s",
                            listener,
                            err,
                            exc_info=True,
                        )
            self.listeners = []

        # Optional owners are independently contained, including cancellation.
        # Commands/grouping must retire before metadata and the native token owner.
        cancellation = None
        for name, method in (("audio_grouping", "async_close"),
                             ("audio_commands", "async_close"),
                             ("audio_metadata", "async_stop"),
                             ("audio_diagnostics", "async_close")):
            owner = getattr(self, name, None)
            if owner is None:
                continue
            try:
                await getattr(owner, method)()
            except asyncio.CancelledError as err:
                cancellation = err
            except Exception as err:
                _LOGGER.warning("Optional %s cleanup failed (%s)", name, type(err).__name__)
            finally:
                setattr(self, name, None)

        # Close API connection.
        if hasattr(self, "api") and self.api is not None:
            if kill_token:
                # ``kill_token`` invalidates the JWT on the Miniserver
                # so it cannot be reused. Only wanted when the entry is
                # removed for good — otherwise the just-persisted token
                # would be dead on the next start and every restart
                # would have to fall back to username/password auth.
                try:
                    await self.api.kill_token()
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug(
                        "kill_token during cleanup failed: %s", err, exc_info=True
                    )
            try:
                await self.api.close()
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning(
                    "api.close during cleanup failed: %s", err, exc_info=True
                )
