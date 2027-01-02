# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Component to create an interface to the Loxone Miniserver.

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import asyncio
import base64
import logging
import re
from functools import cached_property, partial

import homeassistant.components.group as group
import voluptuous as vol
import websockets
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME,
                                 EVENT_HOMEASSISTANT_STARTED,
                                 EVENT_HOMEASSISTANT_STOP)
from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.exceptions import (ConfigEntryAuthFailed, ConfigEntryError,
                                      ConfigEntryNotReady, HomeAssistantError,
                                      ServiceValidationError)
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.dispatcher import (async_dispatcher_connect,
                                              async_dispatcher_send)
from homeassistant.helpers.entity import Entity
from homeassistant.setup import async_setup_component

from .audio_provider import async_watch_audio_provider
from .const import (ATTR_AREA_CREATE, ATTR_CODE, ATTR_DEVICE,
                    ATTR_UUID, ATTR_VALUE, CONF_AUDIO_PROVIDER,
                    CONF_IRC_OVERRIDE_HOURS,
                    CONF_IRC_SETPOINT_MODE,
                    CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, CONF_SCENE_GEN,
                    CONF_SCENE_GEN_DELAY, CONF_VERIFY_SSL, DEFAULT,
                    DEFAULT_AUDIO_PROVIDER, DEFAULT_DELAY_SCENE,
                    DEFAULT_IRC_OVERRIDE_HOURS,
                    DEFAULT_IRC_SETPOINT_MODE, DEFAULT_PORT, DEFAULT_VERIFY_SSL,
                    DOMAIN, EVENT, LOXONE_PLATFORMS,
                    SECUREDSENDDOMAIN, SENDDOMAIN, SERVICE_REFRESH_TOKEN, cfmt)
from .coordinator import (LoxoneCoordinator, clear_stored_token,
                          is_user_blocked, is_user_disabled,
                          user_block_retry_delay)
from .issues import (create_public_key_issue, create_remote_connect_issue,
                     delete_all_issues, delete_public_key_issue,
                     delete_remote_connect_issue, update_https_issues)
from .helpers import (forget_devices, history_max_entries, is_placeholder_value_table,
                      parse_control_lock)
from .miniserver import get_miniserver_from_hass
from .structure_cache import async_remove_structure_cache
from .structure_changes import (StructureWatcher, apply_structure, device_keys,
                                forget_structure, take_snapshot)
from .tracker import (miniserver_time_uuid, miniserver_time_zone,
                      parse_tracker_entries, tracker_state_uuid)
from pyloxone_api.exceptions import (LoxoneAuthEscalatedError,
                                      LoxoneCommandError,
                                      LoxoneConnectionClosedOk,
                                      LoxoneConnectionError, LoxoneException,
                                      LoxoneOutOfServiceException,
                                      LoxonePublicKeyMismatchError,
                                      LoxoneRemoteConnectDeniedError,
                                      LoxoneServiceUnAvailableError,
                                      LoxoneTimeOutError,
                                      LoxoneTokenError,
                                      LoxoneTwoStepError,
                                      LoxoneUnauthorisedError)

REQUIREMENTS = ["websockets", "pycryptodome", "numpy"]

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_USERNAME): cv.string,
                vol.Required(CONF_PASSWORD): cv.string,
                vol.Required(CONF_HOST): cv.string,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): cv.port,
                vol.Optional(
                    CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL
                ): cv.boolean,
                vol.Optional(CONF_SCENE_GEN, default=True): cv.boolean,
                vol.Optional(
                    CONF_SCENE_GEN_DELAY, default=DEFAULT_DELAY_SCENE
                ): cv.positive_int,
                vol.Required(CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, default=False): bool,
            }
        ),
    },
    extra=vol.ALLOW_EXTRA,
)

_UNDEF: dict = {}

# Seconds to wait before reloading an entry whose listening task died
# from an error ``run()`` does not retry itself.
UNEXPECTED_FAILURE_RELOAD_DELAY = 30


async def _async_handle_refresh_token(hass: HomeAssistant, call) -> None:
    """Refresh the token for exactly the selected Loxone entry."""
    entry_id = call.data.get("config_entry_id")
    coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
    config_entry = getattr(coordinator, "config_entry", None)
    if (
        coordinator is None
        or config_entry is None
        or config_entry.entry_id != entry_id
        or config_entry.domain != DOMAIN
        or coordinator.api is None
    ):
        raise HomeAssistantError(
            "The selected Loxone config entry is not loaded"
        )

    try:
        await coordinator.api.async_refresh_token()
    except Exception as err:
        raise HomeAssistantError(
            f"Token refresh failed for '{config_entry.title}': {err}"
        ) from err


def connection_state_signal(entry_id: str) -> str:
    """Dispatcher signal sent when the entry's connection goes up or down."""
    return f"{DOMAIN}_connection_state_{entry_id}"


# Consecutive 4003 blocks per entry (entry_id -> count). Kept in hass.data
# outside DOMAIN: every retry reloads the entry, which builds a new
# coordinator, so a counter on the coordinator would be lost.
USER_BLOCK_ATTEMPTS_KEY = f"{DOMAIN}_user_block_attempts"


def _user_block_attempts(hass: HomeAssistant) -> dict[str, int]:
    return hass.data.setdefault(USER_BLOCK_ATTEMPTS_KEY, {})


def intercom_state_signal(entry_id: str) -> str:
    """Dispatcher signal carrying Intercom Gen 2 state values of one entry."""
    return f"{DOMAIN}_intercom_state_{entry_id}"


def daytimer_signal(entry_id: str) -> str:
    """Dispatcher signal carrying the daytimer tables (schedules) of one entry."""
    return f"{DOMAIN}_daytimer_{entry_id}"


def _async_listen_once_until_unload(
    hass: HomeAssistant, config_entry: ConfigEntry, event_type, listener
) -> None:
    """``hass.bus.async_listen_once`` that is removed when the entry unloads.

    HA logs an exception when the unsubscribe of a ``listen_once`` is
    called after the event has fired, so it is only called while the
    listener is still pending.
    """
    fired = False

    async def _once(event) -> None:
        nonlocal fired
        fired = True
        await listener(event)

    unsub = hass.bus.async_listen_once(event_type, _once)

    def _remove() -> None:
        if not fired:
            unsub()

    config_entry.async_on_unload(_remove)


def _loaded_coordinators(hass: HomeAssistant) -> list[LoxoneCoordinator]:
    return [
        co
        for co in hass.data.get(DOMAIN, {}).values()
        if isinstance(co, LoxoneCoordinator)
    ]


def _coordinator_for_uuid(
    hass: HomeAssistant, uuid: str
) -> LoxoneCoordinator | None:
    """Find the coordinator of the Miniserver that owns ``uuid``.

    With a single Miniserver every UUID goes to it (also UUIDs that are
    not in the structure file, as before). With several, the UUID must
    belong to exactly that Miniserver's structure file.
    """
    coordinators = _loaded_coordinators(hass)
    if len(coordinators) == 1:
        return coordinators[0]
    for co in coordinators:
        if co.owns_uuid(uuid):
            return co
    return None


def _resolve_command_target(
    hass: HomeAssistant, call
) -> tuple[LoxoneCoordinator, str]:
    """Return (coordinator, uuid) for a websocket-command service call."""
    entity_id = call.data.get(ATTR_DEVICE)
    if entity_id is not None:
        entity = er.async_get(hass).async_get(entity_id)
        if entity is None:
            raise HomeAssistantError(f"Unknown entity '{entity_id}'")
        coordinator = hass.data.get(DOMAIN, {}).get(entity.config_entry_id)
        if not isinstance(coordinator, LoxoneCoordinator):
            raise HomeAssistantError(
                f"The Loxone entry of '{entity_id}' is not loaded"
            )
        return coordinator, entity.unique_id

    uuid = call.data.get(ATTR_UUID, DEFAULT)
    coordinator = _coordinator_for_uuid(hass, uuid)
    if coordinator is None:
        raise HomeAssistantError(
            f"No loaded Loxone Miniserver has a control with uuid '{uuid}'"
        )
    return coordinator, uuid


async def _async_handle_websocket_command(hass: HomeAssistant, call) -> None:
    """Handle websocket command services."""
    value = call.data.get(ATTR_VALUE, DEFAULT)
    coordinator, entity_uuid = _resolve_control(hass, call)
    await coordinator.api.send_websocket_command(entity_uuid, value)


async def _async_handle_secured_websocket_command(
    hass: HomeAssistant, call
) -> None:
    """Handle secured websocket command services."""
    value = call.data.get(ATTR_VALUE, DEFAULT)
    code = call.data.get(ATTR_CODE, DEFAULT)
    coordinator, entity_uuid = _resolve_control(hass, call)
    await coordinator.api.send_secured_websocket_command(entity_uuid, value, code)


def _resolve_control(hass: HomeAssistant, call) -> tuple[LoxoneCoordinator, str]:
    """The coordinator and the control's own uuid for an entity or uuid."""
    coordinator, uuid = _resolve_command_target(hass, call)
    entity_id = call.data.get(ATTR_DEVICE)
    if entity_id is not None:
        # An entity with several aspects (wallbox, load manager, ...) has the
        # unique ID "<uuid>-<aspect>". Its state attribute "uuid" is the
        # control's own. Without a state (disabled entity) the unique ID stays.
        state = hass.states.get(entity_id)
        uuid = (state.attributes.get("uuid") if state else None) or uuid
    return coordinator, uuid


def _find_control(structure_file: dict | None, uuid: str) -> dict:
    """The control or subcontrol with ``uuid``, empty if there is none."""
    controls = list(((structure_file or {}).get("controls") or {}).items())
    while controls:
        key, control = controls.pop()
        if key == uuid:
            return control
        controls.extend((control.get("subControls") or {}).items())
    return {}


async def _async_handle_get_control_history(hass: HomeAssistant, call) -> dict:
    """Return the activity log of a control, empty if it has none."""
    coordinator, uuid = _resolve_control(hass, call)
    control = _find_control(coordinator.api.structure_file, uuid)
    if tracker_uuid := tracker_state_uuid(control):
        states = coordinator.presence_log_states
        if tracker_uuid not in states:
            raise HomeAssistantError(
                f"The Miniserver has not sent the activity log of '{uuid}' yet"
            )
        time_zone = miniserver_time_zone(
            states.get(miniserver_time_uuid(coordinator.api.structure_file))
        )
        return {"entries": parse_tracker_entries(states[tracker_uuid], time_zone)}
    # Without ``hasHistory``, some controls answer with something else than a
    # list and the request ends in a timeout.
    if not (control.get("details") or {}).get("hasHistory"):
        return {"entries": []}
    try:
        entries = await coordinator.api.get_control_history(uuid)
    except (
        LoxoneCommandError,
        LoxoneConnectionError,
        LoxoneTimeOutError,
        ValueError,
    ) as err:
        raise HomeAssistantError(
            f"Could not get the activity log of '{uuid}': {err}"
        ) from err
    return {"entries": entries}


async def _async_handle_get_energy_flow(hass: HomeAssistant, call) -> dict:
    """Return the values of an energy flow monitor for a period."""
    # Imported here: the module needs LoxoneEntity from this package.
    from .energy_flow_monitor import async_get_energy_flow

    if not (call.data.get("uuid") or call.data.get(ATTR_DEVICE)):
        raise ServiceValidationError(
            "Specify the energy flow monitor with 'device' or 'uuid'"
        )
    coordinator, uuid = _resolve_control(hass, call)
    try:
        return await async_get_energy_flow(
            coordinator.api, uuid, call.data["period"], call.data.get("nodes")
        )
    except (LoxoneException, LoxoneConnectionError) as err:
        raise HomeAssistantError(
            f"Could not get the energy flow of '{uuid}': {err}"
        ) from err


async def _async_handle_get_price_forecast(hass: HomeAssistant, call) -> dict:
    """Return the prices a spot price optimizer knows."""
    # Imported here: the module needs LoxoneEntity from this package.
    from .controls.spot_price_optimizer import async_get_price_forecast

    if not (call.data.get("uuid") or call.data.get(ATTR_DEVICE)):
        raise ServiceValidationError(
            "Specify the spot price optimizer with 'device' or 'uuid'"
        )
    coordinator, uuid = _resolve_control(hass, call)
    try:
        return await async_get_price_forecast(
            coordinator.api,
            _find_control(coordinator.api.structure_file, uuid),
            call.data.get("demand"),
            call.data.get("period"),
        )
    except (LoxoneException, LoxoneConnectionError) as err:
        raise HomeAssistantError(
            f"Could not get the prices of '{uuid}': {err}"
        ) from err


async def _async_handle_get_control_notes(hass: HomeAssistant, call) -> dict:
    """Return the note ("help text") of a control, empty if it has none."""
    coordinator, uuid = _resolve_control(hass, call)
    if not _find_control(coordinator.api.structure_file, uuid).get("hasControlNotes"):
        return {"notes": ""}
    try:
        notes = await coordinator.api.get_control_notes(uuid)
    except (
        LoxoneCommandError,
        LoxoneConnectionError,
        LoxoneTimeOutError,
        ValueError,
    ) as err:
        raise HomeAssistantError(
            f"Could not get the note of '{uuid}': {err}"
        ) from err
    return {"notes": notes}


async def _async_handle_get_icon(hass: HomeAssistant, call) -> dict:
    """Return the picture that an entity's ``loxone_icon`` names."""
    coordinator, _ = _resolve_command_target(hass, call)
    entity_id = call.data[ATTR_DEVICE]
    state = hass.states.get(entity_id)
    path = state.attributes.get("loxone_icon") if state else None
    if not path:
        raise ServiceValidationError(f"'{entity_id}' has no icon from Loxone")
    try:
        content_type, content = await coordinator.icons.async_get(
            coordinator.api, path
        )
    except (LoxoneException, LoxoneConnectionError, ValueError) as err:
        raise HomeAssistantError(
            f"Could not get the icon of '{entity_id}': {err}"
        ) from err
    return {
        "content_type": content_type,
        "content": base64.b64encode(content).decode("ascii"),
    }


async def _async_sync_areas_with_loxone(hass: HomeAssistant, data={}) -> None:
    create_areas = data.get(ATTR_AREA_CREATE, DEFAULT)
    if create_areas not in [True, False]:
        create_areas = False
    er_registry = er.async_get(hass)
    dr_registry = dr.async_get(hass)
    ar_registry = ar.async_get(hass)
    for entry in list(er_registry.entities.values()):
        if entry.platform != DOMAIN:
            continue
        state = hass.states.get(entry.entity_id)
        if state is None or "room" not in state.attributes:
            continue
        area = ar_registry.async_get_area_by_name(state.attributes["room"])
        if area is None and create_areas:
            area = ar_registry.async_get_or_create(state.attributes["room"])
        if area is None or entry.area_id is not None:
            continue
        # An entity without a name of its own, or named like its device, stands
        # for the device: Home Assistant rejects an area on the entity. Older
        # versions have no ``entity_name`` and accept it.
        own_name = getattr(entry, "entity_name", entry.name or entry.original_name)
        if own_name or entry.device_id is None:
            er_registry.async_update_entity(entry.entity_id, area_id=area.id)
        elif (device := dr_registry.async_get(entry.device_id)) and device.area_id is None:
            dr_registry.async_update_device(device.id, area_id=area.id)


async def _async_handle_sync_areas_with_loxone(hass: HomeAssistant, call) -> None:
    await _async_sync_areas_with_loxone(hass, call.data)


async def _async_handle_reload(hass: HomeAssistant, call) -> None:
    """Handle the service call to reload the integration."""
    _LOGGER.info("Reloading Loxone integration via service call")
    # ``async_reload`` unloads and sets up again; an extra unload
    # beforehand would only unload every entry twice.
    await asyncio.gather(
        *(
            hass.config_entries.async_reload(entry.entry_id)
            for entry in hass.config_entries.async_entries(DOMAIN)
        )
    )
    _LOGGER.info("Loxone integration reload complete")


async def async_remove_entry(hass, config_entry) -> None:
    """Invalidate the Loxone token when the entry is removed for good.

    Runs *after* ``async_unload_entry``, so the websocket is usually
    already closed and ``kill_token`` becomes a no-op — the token then
    simply expires on the Miniserver. A kill is attempted while the
    connection is still open (e.g. a removal triggered from a
    config-flow retry while the entry is loaded).

    Also removes the entry's repair issues and cached structure file.
    """
    try:
        delete_all_issues(hass, config_entry)
    except Exception as err:  # noqa: BLE001 - cleanup must not block the removal
        _LOGGER.warning("Removing the repair issues failed: %s", err)
    try:
        await async_remove_structure_cache(hass, config_entry.entry_id)
    except Exception as err:  # noqa: BLE001 - cleanup must not block the removal
        _LOGGER.warning("Removing the cached structure file failed: %s", err)
    forget_structure(hass, config_entry.entry_id)
    coordinator = None
    for co in getattr(hass.data.get(DOMAIN, {}), "values", lambda: [])():
        if (
            hasattr(co, "config_entry")
            and co.config_entry.entry_id == config_entry.entry_id
        ):
            coordinator = co
            break

    if coordinator is None or getattr(coordinator, "api", None) is None:
        return

    try:
        if coordinator.api.is_connected:
            await coordinator.api.kill_token()
        else:
            _LOGGER.debug(
                "Token not invalidated: connection already closed. "
                "The token expires on its own."
            )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("kill_token on entry removal failed: %s", err)


async def async_unload_entry(hass, config_entry):
    """Completely unloads the Loxone integration and closes all connections."""
    if not await hass.config_entries.async_unload_platforms(config_entry, LOXONE_PLATFORMS):
        return False

    # Get the Miniserver instance from hass.data
    coordinator = None
    for co in getattr(hass.data.get(DOMAIN, {}), "values", lambda: [])():
        if (
            hasattr(co, "config_entry")
            and co.config_entry.entry_id == config_entry.entry_id
        ):
            coordinator = co
            break

    # Connection close. Cancel the supervisor task first: it may be
    # sleeping in backoff between retries, which api.close() alone
    # would not interrupt. Then close the API and drop listeners
    # (owned by coordinator.async_cleanup).
    if coordinator is not None:
        task = getattr(coordinator, "_listening_task", None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                _LOGGER.debug("Listening task cancelled during unload")
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning(
                    "Error waiting for listening task to finish: %s",
                    err,
                    exc_info=True,
                )
        coordinator._listening_task = None

        try:
            await coordinator.async_cleanup()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Error closing connection: %s", err, exc_info=True)

        hass.data[DOMAIN].pop(config_entry.entry_id, None)

    # Services are not removed here: the integration-wide ones are
    # registered once in ``async_setup`` and route per call, and the
    # cover entity services belong to the platform (HA manages them).
    # Removing them would break every other loaded Miniserver.

    return True


async def async_setup(hass, config):
    """Set up integration-wide services and optional YAML import."""
    hass.data.setdefault(DOMAIN, {})
    service_schema = vol.Schema(
        {
            vol.Required("config_entry_id"): cv.string,
        }
    )
    if not hass.services.has_service(DOMAIN, SERVICE_REFRESH_TOKEN):
        hass.services.async_register(
            DOMAIN,
            SERVICE_REFRESH_TOKEN,
            partial(_async_handle_refresh_token, hass),
            schema=service_schema,
        )
    # Integration-wide services, shared by all Miniservers: each call
    # is routed to the entry that owns the target entity / uuid.
    for service, handler in (
        ("event_websocket_command", _async_handle_websocket_command),
        (
            "event_secured_websocket_command",
            _async_handle_secured_websocket_command,
        ),
        ("sync_areas", _async_handle_sync_areas_with_loxone),
        ("reload", _async_handle_reload),
    ):
        if not hass.services.has_service(DOMAIN, service):
            hass.services.async_register(DOMAIN, service, partial(handler, hass))
    if not hass.services.has_service(DOMAIN, "get_control_history"):
        hass.services.async_register(
            DOMAIN,
            "get_control_history",
            partial(_async_handle_get_control_history, hass),
            supports_response=SupportsResponse.ONLY,
        )
    if not hass.services.has_service(DOMAIN, "get_energy_flow"):
        hass.services.async_register(
            DOMAIN,
            "get_energy_flow",
            partial(_async_handle_get_energy_flow, hass),
            schema=vol.Schema(
                {
                    vol.Exclusive("uuid", "control"): cv.string,
                    vol.Exclusive(ATTR_DEVICE, "control"): cv.entity_id,
                    vol.Optional("period", default="actual"): vol.In(
                        ("actual", "day", "week", "month", "year", "lifetime")
                    ),
                    vol.Optional("nodes"): vol.All(cv.ensure_list, [cv.string]),
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
    if not hass.services.has_service(DOMAIN, "get_price_forecast"):
        hours = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False))
        hass.services.async_register(
            DOMAIN,
            "get_price_forecast",
            partial(_async_handle_get_price_forecast, hass),
            schema=vol.Schema(
                {
                    vol.Exclusive("uuid", "control"): cv.string,
                    vol.Exclusive(ATTR_DEVICE, "control"): cv.entity_id,
                    vol.Optional("demand"): hours,
                    vol.Optional("period"): hours,
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
    if not hass.services.has_service(DOMAIN, "get_control_notes"):
        hass.services.async_register(
            DOMAIN,
            "get_control_notes",
            partial(_async_handle_get_control_notes, hass),
            supports_response=SupportsResponse.ONLY,
        )
    if not hass.services.has_service(DOMAIN, "get_icon"):
        hass.services.async_register(
            DOMAIN,
            "get_icon",
            partial(_async_handle_get_icon, hass),
            schema=vol.Schema({vol.Required(ATTR_DEVICE): cv.entity_id}),
            supports_response=SupportsResponse.ONLY,
        )

    if DOMAIN in config:
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": "import"}, data=config[DOMAIN]
            )
        )
    return True


async def async_migrate_entry(hass, config_entry):
    """Migrate a config entry using Home Assistant's supported update API."""
    old_version = config_entry.version
    version = old_version
    options = dict(config_entry.options)

    if version == 1:
        options[CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN] = True
        version = 2
        _LOGGER.info("Migration to version %s successful", 2)

    if version == 2:
        options[CONF_SCENE_GEN_DELAY] = DEFAULT_DELAY_SCENE
        version = 3
        _LOGGER.info("Migration to version %s successful", 3)

    if version == 3:
        options[CONF_VERIFY_SSL] = DEFAULT_VERIFY_SSL
        version = 4
        _LOGGER.info("Migration to version %s successful", 4)

    if version == 4:
        # A stored token replaces the password, but only a token the library
        # accepts: it must carry the ``binding`` written by the token store.
        # Tokens from before 0.12 have none and are ignored, so their entry
        # keeps the password until the first login succeeds.
        if config_entry.data.get("token") and config_entry.data.get("binding"):
            options.pop(CONF_PASSWORD, None)
        version = 5
        _LOGGER.info("Migration to version %s successful", 5)

    if version != old_version:
        hass.config_entries.async_update_entry(
            config_entry, options=options, version=version
        )
    return True


async def async_set_options(hass, config_entry):
    options_in = {**config_entry.options}
    options = {
        CONF_HOST: options_in.pop(CONF_HOST, ""),
        CONF_PORT: options_in.pop(CONF_PORT, DEFAULT_PORT),
        CONF_USERNAME: options_in.pop(CONF_USERNAME, ""),
        CONF_PASSWORD: options_in.pop(CONF_PASSWORD, ""),
        CONF_VERIFY_SSL: options_in.pop(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
        CONF_SCENE_GEN: options_in.pop(CONF_SCENE_GEN, ""),
        CONF_SCENE_GEN_DELAY: options_in.pop(CONF_SCENE_GEN_DELAY, DEFAULT_DELAY_SCENE),
        CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN: options_in.pop(
            CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN, ""
        ),
        CONF_IRC_SETPOINT_MODE: options_in.pop(
            CONF_IRC_SETPOINT_MODE, DEFAULT_IRC_SETPOINT_MODE
        ),
        CONF_IRC_OVERRIDE_HOURS: options_in.pop(
            CONF_IRC_OVERRIDE_HOURS, DEFAULT_IRC_OVERRIDE_HOURS
        ),
        CONF_AUDIO_PROVIDER: options_in.pop(
            CONF_AUDIO_PROVIDER, DEFAULT_AUDIO_PROVIDER
        ),
    }
    hass.config_entries.async_update_entry(
        config_entry, data=config_entry.data, options=options
    )


def _without_password(options) -> dict:
    return {k: v for k, v in options.items() if k != CONF_PASSWORD}


def _reload_on_options_change(config_entry: ConfigEntry):
    """Update listener that reloads the entry when its *options* changed.

    The options flow stores host, credentials, port etc. in the options,
    but nothing applied them until the next restart. A plain update
    listener would also reload on every token refresh (the token is
    written to ``data``), so only an options change triggers the reload.
    (``options_flow_reloads`` would do this too, but needs HA 2025.10.)
    """
    options_at_setup = _without_password(config_entry.options)

    async def _listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
        # Dropping the password after the first login is not a change the
        # user made; it must not restart the connection.
        if _without_password(entry.options) != options_at_setup:
            _LOGGER.info("Loxone options changed; reloading %s", entry.title)
            hass.config_entries.async_schedule_reload(entry.entry_id)

    return _listener


async def create_group_for_loxone_entities(hass, entities, name, object_id):
    try:
        await group.Group.async_create_group(
            hass,
            name,
            created_by_service=False,
            entity_ids=entities,
            icon=None,
            mode=None,
            object_id=object_id,
            order=None,
        )
    except HomeAssistantError as err:
        await group.Group.async_create_group(
            hass,
            name,
            created_by_service=True,
            entity_ids=entities,
            icon=None,
            mode=None,
            object_id=object_id,
            order=None,
        )
        _LOGGER.error("Can't create group '%s' with error: %s", name, err)
    except Exception as e:
        _LOGGER.error(
            "Can't create group '%s'. Try to make at least one group manually. ("
            "https://www.home-assistant.io/integrations/group/)",
            e,
        )


async def async_setup_entry(hass, config_entry):
    if DOMAIN not in hass.data:
        hass.data[DOMAIN] = {}

    if not config_entry.options:
        await async_set_options(hass, config_entry)

    # Without a stored token the password is the only way to log in, and
    # it is not kept after the first login. Ask for it again.
    if not config_entry.data.get("token") and not config_entry.options.get(
        CONF_PASSWORD
    ):
        raise ConfigEntryAuthFailed(
            "No stored Loxone token and no password; enter the credentials again"
        )

    coordinator = LoxoneCoordinator(hass, config_entry)
    host = config_entry.options.get(CONF_HOST)

    _LOGGER.info(
        "Setting up Loxone integration for Miniserver at %s:%s",
        host,
        config_entry.options.get(CONF_PORT),
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except LoxoneRemoteConnectDeniedError as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        # Final: asking the cloud again gets the same answer.
        _LOGGER.error(
            "Loxone Remote Connect refused the address of %s: %s", host, err
        )
        create_remote_connect_issue(hass, config_entry, err)
        raise ConfigEntryError(f"Loxone Remote Connect refused: {err}") from err
    except LoxonePublicKeyMismatchError as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        # Final: retrying would only hit the same key again. A repair
        # issue lets the user accept the new key after checking it.
        _LOGGER.error(
            "Loxone Miniserver at %s presented a different public key than "
            "the pinned one. Not connecting; see Settings > Repairs",
            host,
        )
        create_public_key_issue(hass, config_entry, err)
        raise ConfigEntryError(
            "The Miniserver presented a different public key than the pinned one"
        ) from err
    except LoxoneServiceUnAvailableError as err:
        _LOGGER.warning(
            "Loxone Miniserver at %s is unavailable (service restarting?). Will retry automatically",
            host,
        )
        raise ConfigEntryNotReady from err
    except LoxoneTwoStepError as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        # The user has two-step verification: the login needs a one-time
        # code, which only the reauth flow can ask for.
        raise ConfigEntryAuthFailed(
            "Loxone Miniserver asks for a two-step verification code "
            f"(code {err.code})"
        ) from err
    except LoxoneUnauthorisedError as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        # HA starts a reauth flow: the user can enter new credentials
        # instead of deleting and re-adding the integration.
        raise ConfigEntryAuthFailed(
            "Loxone Miniserver rejected the username or password"
        ) from err
    except OSError as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        _LOGGER.warning(
            "Network error connecting to Loxone Miniserver at %s: %s. Will retry automatically",
            host,
            err,
        )
        raise ConfigEntryNotReady from err
    except (
        LoxoneConnectionError,
        LoxoneConnectionClosedOk,
        TimeoutError,
        ConnectionError,
    ) as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        _LOGGER.warning(
            "Could not connect to Loxone Miniserver at %s: %s. Will retry automatically",
            host,
            err,
        )
        raise ConfigEntryNotReady from err
    except Exception as err:
        if coordinator.api is not None:
            await coordinator.api.close()
        _LOGGER.warning(
            "Unexpected error connecting to Loxone Miniserver at %s: %s. Will retry automatically",
            host,
            err,
        )
        raise ConfigEntryNotReady from err

    _LOGGER.info(
        "Successfully connected to Loxone Miniserver at %s",
        host,
    )
    delete_remote_connect_issue(hass, config_entry)
    delete_public_key_issue(hass, config_entry)
    update_https_issues(hass, config_entry, coordinator.api)

    hass.data.setdefault(DOMAIN, {})[config_entry.entry_id] = coordinator

    def _update_miniserver_device() -> None:
        """Register the Miniserver itself as a device (firmware, serial
        number, MAC, web interface) or bring that device up to date.

        A registry problem (``ValueError`` for an invalid value,
        ``HomeAssistantError`` for a collision with another device) must
        not take the integration down.
        """
        try:
            coordinator.miniserver.async_update_device_registry()
        except (ValueError, HomeAssistantError) as err:
            _LOGGER.warning("Could not update the Miniserver device: %s", err)

    _update_miniserver_device()

    # One-time rename of unique IDs that moved to the "-" separator. Runs
    # before the platforms add their entities so the registry keeps them.
    from .intercom.device import intercom_devices
    from .unique_id_migration import migrate_config_entry, move_ventilation_sensors

    migrate_config_entry(hass, config_entry, [d.key for d in intercom_devices(coordinator, config_entry)])
    move_ventilation_sensors(hass, config_entry, coordinator.miniserver.lox_config.json)

    # Before the platforms: they change the structure file while reading it.
    structure = coordinator.miniserver.lox_config.json
    snapshot = await hass.async_add_executor_job(take_snapshot, structure)
    # The names may have changed since the last setup.
    forget_devices(
        {
            key
            for device in dr.async_entries_for_config_entry(dr.async_get(hass), config_entry.entry_id)
            for key in device_keys(device)
        }
    )

    # Config-entry platforms only. The extra ``async_load_platform``
    # per platform (with the ConfigEntry passed as ``hass_config``) ran
    # every ``async_setup_platform`` a second time with an empty config,
    # where they do nothing; YAML-defined custom sensors are loaded by
    # HA from YAML independently of this.
    await hass.config_entries.async_forward_entry_setups(config_entry, LOXONE_PLATFORMS)
    apply_structure(hass, config_entry, snapshot)

    def _structure_unchanged() -> None:
        """The new structure file needs no reload: the entities are back."""
        coordinator.connection_available = True
        async_dispatcher_send(hass, connection_state_signal(config_entry.entry_id))

    structure_watcher = StructureWatcher(
        hass, config_entry, structure, snapshot, on_unchanged=_structure_unchanged
    )

    async def _reload_after_delay(delay: float) -> None:
        await coordinator.api.close()
        await asyncio.sleep(delay)
        # Reload only this entry, and not through the ``loxone.reload``
        # service: that reloads every Miniserver. ``async_schedule_reload``
        # runs the reload in its own task — this one is an entry
        # background task and would be cancelled by the reload's unload.
        hass.config_entries.async_schedule_reload(config_entry.entry_id)

    def _schedule_reload(delay: float = 1.0) -> None:
        # Entry background task: cancelled automatically if the entry is
        # unloaded during the delay, so no reload revives an entry the
        # user just disabled or removed.
        config_entry.async_create_background_task(
            hass,
            _reload_after_delay(delay),
            name=f"loxone reload {config_entry.entry_id}",
        )

    def handle_task_result(task: asyncio.Task) -> None:
        try:
            task.result()
        except LoxoneTokenError as e:
            _LOGGER.warning(
                "Token is not valid anymore (%s). Delete token and try "
                "reloading Loxone integration.",
                e,
                exc_info=True,
            )
            # First we delete the invalid token then try to reload
            # Keeps the binding, the public key pin and the client uuid.
            clear_stored_token(hass, config_entry)
            # Loxone-Integration neu laden
            _schedule_reload()
        except (
            LoxoneUnauthorisedError,
            LoxoneAuthEscalatedError,
        ) as e:
            if is_user_disabled(e):
                # 4006: the administrator disabled this user. Neither a
                # new password nor a reload helps, so stop here (run()
                # does not retry it either). The token is kept.
                _LOGGER.error(
                    "Loxone user is disabled in the Miniserver (close code "
                    "4006). Enable the user there and reload the integration."
                )
                coordinator.connection_available = False
                return
            if is_user_blocked(e):
                # Temporary block after failed logins (4003): the token and
                # the password are still right. Keep them and try again
                # after a delay that doubles with each consecutive block.
                attempts = _user_block_attempts(hass)
                attempt = attempts.get(config_entry.entry_id, 0)
                attempts[config_entry.entry_id] = attempt + 1
                delay = user_block_retry_delay(attempt)
                _LOGGER.warning(
                    "Loxone user is blocked after too many failed login "
                    "attempts (close code 4003). Keeping the stored token; "
                    "retry %d in %d seconds.",
                    attempt + 1,
                    delay,
                )
                _schedule_reload(delay)
                return
            # Hard credential rejection (401/4003 in an auth response)
            # or a token refresh that failed TOKEN_REFRESH_MAX_FAILURES
            # times in a row. Both mean: the cached state is unusable —
            # drop the token, reload and re-authenticate from scratch.
            # A persistently wrong password ends up as a setup error on
            # the reload instead of a silent retry loop.
            _LOGGER.warning(
                "Loxone credentials rejected (%s). Delete token and reload "
                "Loxone integration.",
                e,
                exc_info=True,
            )
            # Keeps the binding, the public key pin and the client uuid.
            clear_stored_token(hass, config_entry)
            _schedule_reload()
        except LoxoneRemoteConnectDeniedError as e:
            # Final (run() does not retry it): no reload loop.
            _LOGGER.error("Loxone Remote Connect refused the address: %s", e)
            coordinator.connection_available = False
            create_remote_connect_issue(hass, config_entry, e)
        except LoxonePublicKeyMismatchError as e:
            # Final (run() does not retry it): no reload loop, the user
            # decides in Settings > Repairs.
            _LOGGER.error(
                "Loxone Miniserver presented a different public key than the "
                "pinned one (%s). Connection stopped; see Settings > Repairs",
                e,
            )
            coordinator.connection_available = False
            create_public_key_issue(hass, config_entry, e)
        except LoxoneOutOfServiceException as e:
            _LOGGER.warning(
                "Loxone out of service (%s). Reloading Loxone integration.",
                e,
                exc_info=True,
            )
            # Loxone-Integration neu laden
            _schedule_reload()
        except LoxoneConnectionError as e:
            _LOGGER.warning(
                "Loxone connection error (%s). Reloading Loxone integration.",
                e,
                exc_info=True,
            )
            # Loxone-Integration neu laden
            _schedule_reload()
        except (
            LoxoneConnectionClosedOk,
            websockets.exceptions.ConnectionClosedOK,
        ) as e:
            _LOGGER.warning(
                "Loxone connection closed (%s). Mostly a timeout problem. "
                "Reloading Loxone integration.",
                e,
                exc_info=True,
            )
            # Loxone-Integration neu laden
            _schedule_reload()
        except asyncio.exceptions.CancelledError:
            _LOGGER.debug("Loxone listening task cancelled")
        except Exception:
            # ``run()`` re-runs the full ``open()`` bootstrap on every
            # reconnect, so e.g. an HTTP 500 or a truncated LoxAPP3.json
            # while the Miniserver reboots ends up here. Without a reload
            # the entry would stay loaded with every entity unavailable.
            # The longer delay keeps a persistent failure from turning
            # into a tight reload loop; if the Miniserver is still down,
            # setup raises ConfigEntryNotReady and HA's retry backoff
            # takes over.
            _LOGGER.exception(
                "Unexpected Loxone listening task failure. Reloading "
                "Loxone integration in %s s.",
                UNEXPECTED_FAILURE_RELOAD_DELAY,
            )
            _schedule_reload(UNEXPECTED_FAILURE_RELOAD_DELAY)

    text_uuids: set[str] = set()

    async def message_callback(message):
        """Fire message on HomeAssistant Bus."""
        # Lazy %-args — this runs for every Miniserver event, so the dict
        # must not be stringified unless DEBUG is enabled. G004 already
        # bans the f-string variant; do not "simplify" it back.
        _LOGGER.debug("%s", message)
        # Daytimer and weather tables hold a dict per uuid, not a value. The
        # entities on the bus expect values, so these tables stay off it.
        if isinstance(message, dict) and any(
            isinstance(value, dict) for value in message.values()
        ):
            daytimers = coordinator.update_daytimers(message)
            if daytimers:
                async_dispatcher_send(
                    hass, daytimer_signal(config_entry.entry_id), daytimers
                )
            return
        # #613: after a program start the Miniserver sends value tables
        # that are all 0.0, text states included. Drop them, the entities
        # keep their last real value.
        if is_placeholder_value_table(message, text_uuids):
            _LOGGER.warning(
                "Ignoring a Miniserver value table with %d placeholder zeros "
                "(e.g. %s)", len(message), next(iter(message)),
            )
            return
        # #466: Intercom Gen 2 entities follow their states per config
        # entry. Without an IntercomV2 control this is one empty check.
        intercom_states = coordinator.update_intercom_states(message)
        if intercom_states:
            async_dispatcher_send(
                hass, intercom_state_signal(config_entry.entry_id), intercom_states
            )
        coordinator.update_presence_log_states(message)
        structure_watcher.message(message)
        hass.bus.async_fire(EVENT, message)

    async def loxone_discovered(event):
        _LOGGER.info("Creating groups")
        miniserver = get_miniserver_from_hass(hass, config_entry)
        if miniserver.miniserver_type < 2 and "component" in event.data:
            if event.data["component"] == DOMAIN:
                try:
                    _LOGGER.info("loxone discovered")
                    await asyncio.sleep(0.1)
                    # await sync_areas_with_loxone()
                    entity_ids = hass.states.async_all()
                    sensors_analog = []
                    sensors_digital = []
                    switches = []
                    covers = []
                    lights = []
                    dimmers = []
                    climates = []
                    fans = []
                    accontrols = []
                    numbers = []
                    texts = []
                    buttons = []

                    for s in entity_ids:
                        s_dict = s.as_dict()
                        attr = s_dict["attributes"]
                        if "platform" in attr and attr["platform"] == DOMAIN:
                            device_type = attr.get("device_type", "")
                            if device_type in ["analog_sensor", "Meter"]:
                                sensors_analog.append(s_dict["entity_id"])
                            elif device_type == "digital_sensor":
                                sensors_digital.append(s_dict["entity_id"])
                            elif device_type in ["Jalousie", "Gate", "Window"]:
                                covers.append(s_dict["entity_id"])
                            elif device_type in ["Switch", "TimedSwitch"]:
                                switches.append(s_dict["entity_id"])
                            elif device_type == "Pushbutton":
                                buttons.append(s_dict["entity_id"])
                            elif device_type in ["LightControllerV2"]:
                                lights.append(s_dict["entity_id"])
                            elif device_type == "Dimmer":
                                dimmers.append(s_dict["entity_id"])
                            elif device_type == "IRoomControllerV2":
                                climates.append(s_dict["entity_id"])
                            elif device_type == "Ventilation":
                                fans.append(s_dict["entity_id"])
                            elif device_type == "AcControl":
                                accontrols.append(s_dict["entity_id"])
                            elif device_type == "Slider":
                                numbers.append(s_dict["entity_id"])
                            elif device_type == "TextInput":
                                texts.append(s_dict["entity_id"])

                    sensors_analog.sort()
                    sensors_digital.sort()
                    covers.sort()
                    switches.sort()
                    buttons.sort()
                    lights.sort()
                    climates.sort()
                    dimmers.sort()
                    fans.sort()
                    accontrols.sort()
                    numbers.sort()
                    texts.sort()
                    await async_setup_component(hass, "group", {})
                    await create_group_for_loxone_entities(
                        hass, sensors_analog, "Loxone Analog Sensors", "loxone_analog"
                    )
                    await create_group_for_loxone_entities(
                        hass,
                        sensors_digital,
                        "Loxone Digital Sensors",
                        "loxone_digital",
                    )
                    await create_group_for_loxone_entities(
                        hass, switches, "Loxone Switches", "loxone_switches"
                    )
                    await create_group_for_loxone_entities(
                        hass, buttons, "Loxone Buttons", "loxone_buttons"
                    )
                    await create_group_for_loxone_entities(
                        hass, covers, "Loxone Covers", "loxone_covers"
                    )
                    await create_group_for_loxone_entities(
                        hass, lights, "Loxone LightControllers", "loxone_lights"
                    )
                    await create_group_for_loxone_entities(
                        hass, lights, "Loxone Dimmer", "loxone_dimmers"
                    )
                    await create_group_for_loxone_entities(
                        hass, climates, "Loxone Room Controllers", "loxone_climates"
                    )
                    await create_group_for_loxone_entities(
                        hass,
                        fans,
                        "Loxone Ventilation Controllers",
                        "loxone_ventilations",
                    )
                    await create_group_for_loxone_entities(
                        hass,
                        accontrols,
                        "Loxone AC Controllers",
                        "loxone_accontrollers",
                    )
                    await create_group_for_loxone_entities(
                        hass, numbers, "Loxone Numbers", "loxone_numbers"
                    )
                    await create_group_for_loxone_entities(
                        hass, texts, "Loxone Texts", "loxone_texts"
                    )
                    await hass.async_block_till_done()
                    await create_group_for_loxone_entities(
                        hass,
                        [
                            "group.loxone_analog",
                            "group.loxone_digital",
                            "group.loxone_switches",
                            "group.loxone_buttons",
                            "group.loxone_covers",
                            "group.loxone_lights",
                            "group.loxone_ventilations",
                            "group.loxone_numbers",
                            "group.loxone_texts",
                        ],
                        "Loxone Group",
                        "loxone_group",
                    )
                except Exception as err:
                    _LOGGER.error(
                        "Can't create group '%s'. Try to make at least one group manually. ("
                        "https://www.home-assistant.io/integrations/group/)",
                        err,
                    )

    async def start_event():
        # ``run()`` owns the listen loop with bounded
        # exponential backoff — the previous
        # ``start_listening + done_callback`` pattern
        # forced a full integration reload on every
        # transient drop. ``run()`` retries in-place and
        # only propagates unrecoverable failures (auth,
        # unexpected). The done-callback reload path is
        # kept as a safety net for anything ``run()``
        # itself can't handle.
        # Entry background task: HA cancels it on unload and shutdown
        # and does not wait for it (it runs as long as the entry).
        listening_task = config_entry.async_create_background_task(
            hass,
            coordinator.api.run(
                on_state=_on_connection_state,
                callback=message_callback,
            ),
            name=f"loxone listener {config_entry.entry_id}",
        )
        coordinator._listening_task = listening_task
        listening_task.add_done_callback(handle_task_result)

    def _on_connection_state(state: str) -> None:
        """Update entity availability on connection-state transitions.

        Called by :meth:`LoxoneConnection.run` whenever the supervisor
        changes state: ``"connected"`` (websocket established),
        ``"disconnected"`` (recoverable error, reconnect scheduled) or
        ``"failed"`` (hard auth failure — the entry will be reloaded).

        While the connection is down the entities report themselves
        unavailable; the fresh values arriving after the reconnect
        restore them. UA refresh is triggered explicitly, otherwise
        the change would only be written with the next value update.
        """
        coordinator.connection_available = state == "connected"
        if state == "connected":
            # Authenticated, so the user is not blocked (any more).
            _user_block_attempts(hass).pop(config_entry.entry_id, None)
        if not coordinator.connection_available:
            # Never show Intercom values of a session that is gone.
            coordinator.intercom_state_values.clear()
            coordinator.presence_log_states.clear()
        _LOGGER.debug("Loxone connection state: %s", state)
        # A reconnect re-reads the structure file, e.g. after the Miniserver
        # rebooted into a new firmware: let the device follow.
        if state == "connected" and coordinator.refresh_miniserver():
            _update_miniserver_device()
        if state == "connected":
            if structure_watcher.connected(coordinator.api.structure_file):
                # Either the entry is reloaded at once, or
                # ``_structure_unchanged`` follows. Showing the entities in
                # between would make them unavailable twice.
                coordinator.connection_available = False
            update_https_issues(hass, config_entry, coordinator.api)
        else:
            structure_watcher.disconnected()
        # Every loaded LoxoneEntity of this entry rewrites its state (see
        # ``LoxoneEntity.async_added_to_hass``). Previously one
        # ``async_update_entity`` task was created per registry entry -
        # disabled entities included, which HA then reported as not found.
        async_dispatcher_send(hass, connection_state_signal(config_entry.entry_id))

    async def stop_event(_):
        # The token is saved by the token store on every login/refresh,
        # so there is nothing to write here before closing.
        await coordinator.api.close()

    def _send_in_background(device_uuid, send) -> None:
        """Run a command send as a tracked entry task and log failures.

        A bare ``asyncio.create_task`` kept no reference (the task could
        be garbage collected) and nobody retrieved its exception, so a
        failed command was silent.
        """

        async def _send() -> None:
            try:
                await send
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning(
                    "Could not send command to %s: %s", device_uuid, err
                )

        config_entry.async_create_background_task(
            hass, _send(), name=f"loxone send {device_uuid}"
        )

    async def loxone_send(event):
        """Listen for change Events from Loxone Components"""
        try:
            if not isinstance(event.data, dict):
                return
            # Every loaded Miniserver listens to these events; only the
            # one that owns the control may send it, otherwise a command
            # would go out on every Miniserver.
            if (
                _coordinator_for_uuid(hass, event.data.get(ATTR_UUID, DEFAULT))
                is not coordinator
            ):
                return
            if event.event_type == SENDDOMAIN and isinstance(event.data, dict):
                value = event.data.get(ATTR_VALUE, DEFAULT)
                device_uuid = event.data.get(ATTR_UUID, DEFAULT)
                if value is None:
                    value = DEFAULT
                if device_uuid is None:
                    device_uuid = DEFAULT

                _send_in_background(
                    device_uuid,
                    coordinator.api.send_websocket_command(device_uuid, value),
                )

            elif event.event_type == SECUREDSENDDOMAIN and isinstance(event.data, dict):
                value = event.data.get(ATTR_VALUE, DEFAULT)
                device_uuid = event.data.get(ATTR_UUID, DEFAULT)
                code = event.data.get(ATTR_CODE, DEFAULT)
                if code is None:
                    code = DEFAULT
                if value is None:
                    value = DEFAULT
                if device_uuid is None:
                    device_uuid = DEFAULT
                _send_in_background(
                    device_uuid,
                    coordinator.api.send_secured_websocket_command(
                        device_uuid, value, code
                    ),
                )

        except Exception as e:
            _LOGGER.error(e)

    config_entry.async_on_unload(
        config_entry.add_update_listener(_reload_on_options_change(config_entry))
    )

    # Tied to this entry: after a reload the old listeners would keep
    # the old coordinator alive and, at shutdown, write its stale token
    # into the entry (also of an entry the user has disabled meanwhile).
    _async_listen_once_until_unload(
        hass, config_entry, EVENT_HOMEASSISTANT_STOP, stop_event
    )
    _async_listen_once_until_unload(
        hass, config_entry, EVENT_HOMEASSISTANT_STARTED, loxone_discovered
    )

    # Store listeners for cleanup
    coordinator.listeners = [
        hass.bus.async_listen(SENDDOMAIN, loxone_send),
        hass.bus.async_listen(SECUREDSENDDOMAIN, loxone_send),
    ]

    async_watch_audio_provider(hass, config_entry)

    await start_event()

    return True


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Remove a config entry from a device."""
    return True


class LoxoneEntity(Entity):
    """
    @DynamicAttrs
    """

    # Home Assistant translates attribute names per domain and translation key.
    # This one covers the common attributes; an entity with attributes of its
    # own sets its own key (see ``entity`` in translations/*.json).
    _attr_translation_key = "control"

    # The ``jLocked`` state of the control ("Locking controls" in the
    # structure file). The Miniserver itself ignores commands to a locked
    # control, but answers them like any other.
    _lock_uuid: str | None = None
    _control_locked: bool | None = None
    _control_lock_reason: str | None = None

    def __init__(self, **kwargs):
        for key in kwargs:
            if not hasattr(self, key):
                if key == "name":
                    self._attr_name = kwargs[key]
                else:
                    setattr(self, key, kwargs[key])
            else:
                # A control attribute that cannot be set is skipped, never
                # fatal: one odd control in the structure file must not
                # take down the entity setup (this used to sys.exit the
                # whole Home Assistant process). ``kwargs`` instead of
                # ``self.name``: the name may not be set yet.
                try:
                    setattr(self, key, kwargs[key])
                except AttributeError:
                    _LOGGER.error(
                        "Could not set %s for %s", key, kwargs.get("name")
                    )
                except Exception:
                    _LOGGER.exception(
                        "Could not set %s for %s", key, kwargs.get("name")
                    )

        self.listener = None

        # Initialize base extra state attributes with common Loxone fields
        self._attr_extra_state_attributes = {
            "uuid": kwargs.get("uuidAction", ""),
            "platform": "loxone",
        }

        # Add optional common attributes from Loxone JSON if they exist
        if "room" in kwargs and kwargs["room"]:
            self._attr_extra_state_attributes["room"] = kwargs["room"]
        if "cat" in kwargs and kwargs["cat"]:
            self._attr_extra_state_attributes["category"] = kwargs["cat"]
        # Only if the control has been given an icon of its own.
        loxone_icon = kwargs.get("defaultIcon")
        if loxone_icon and isinstance(loxone_icon, str):
            self._attr_extra_state_attributes["loxone_icon"] = loxone_icon
        self._set_history_max_entries(kwargs.get("details"))

    def _set_history_max_entries(self, details: dict | None) -> None:
        """Say that the control has an activity log (``get_control_history``)."""
        if maximum := history_max_entries(details):
            self._attr_extra_state_attributes["history_max_entries"] = maximum

    async def async_added_to_hass(self):
        """Subscribe to device events."""
        # ``async_on_remove`` unsubscribes when the entity is removed
        # (unload / reload); otherwise every reload would leave one
        # stale ``event_handler`` per entity on the bus.
        self._lock_uuid = self._find_lock_uuid()
        if self._lock_uuid:
            # Unknown until the first value arrives.
            self._set_lock_attributes(None, None)
        self.listener = self.hass.bus.async_listen(EVENT, self._handle_event)
        self.async_on_remove(self.listener)
        # Rewrite the state when the connection goes up or down, so
        # ``available`` follows it without waiting for the next value.
        registry_entry = getattr(self, "registry_entry", None)
        if registry_entry is not None and registry_entry.config_entry_id:
            self.async_on_remove(
                async_dispatcher_connect(
                    self.hass,
                    connection_state_signal(registry_entry.config_entry_id),
                    self.async_write_ha_state,
                )
            )

    async def async_will_remove_from_hass(self):
        """Disconnect callbacks."""
        self.listener = None

    async def event_handler(self, e):
        pass

    async def _handle_event(self, e) -> None:
        """Read the lock state, then let the entity handle its own states.

        Here and not in ``event_handler``, which most entities override
        without calling the base method.
        """
        lock_changed = bool(self._lock_uuid) and self._lock_uuid in e.data
        if lock_changed:
            locked, reason = parse_control_lock(e.data[self._lock_uuid])
            self._set_lock_attributes(bool(locked), (reason or None) if locked else None)
        await self.event_handler(e)
        if lock_changed:
            self.async_write_ha_state()

    def _find_lock_uuid(self) -> str | None:
        """The ``jLocked`` state, for the main entity of a control only."""
        uuid = getattr(self, "uuidAction", None)
        if not uuid or self.unique_id != uuid:
            return None
        states = getattr(self, "states", None)
        if not isinstance(states, dict):
            states = (getattr(self, "control", None) or {}).get("states")
        return states.get("jLocked") if isinstance(states, dict) else None

    def _set_lock_attributes(self, locked: bool | None, reason: str | None) -> None:
        self._control_locked = locked
        self._control_lock_reason = reason
        self._attr_extra_state_attributes = {
            **self._attr_extra_state_attributes,
            "locked": locked,
            "locked_reason": reason,
        }

    def _connection_available(self) -> bool:
        """Return False while the Loxone connection is down.

        Reads the flag the ``run()`` supervisor maintains on the
        coordinator (see ``_on_connection_state`` in ``__init__.py``).
        Returns True when the coordinator cannot be determined (entity
        not yet added, no registry entry) so availability is never
        blocked by a lookup failure.
        """
        try:
            coordinator = self.hass.data.get(DOMAIN, {}).get(
                self.registry_entry.config_entry_id
            )
        except AttributeError:
            # Not added to hass yet (or no registry entry available).
            return True
        if coordinator is None:
            return True
        return coordinator.connection_available

    @property
    def available(self) -> bool:
        """Return True if the entity is available and the connection is up."""
        return self._attr_available and self._connection_available()

    @cached_property
    def name(self):
        return self._attr_name

    # @name.setter
    # def name(self, n):
    #     self._attr_name = n

    @staticmethod
    def _clean_unit(lox_format):
        search = re.search(cfmt, lox_format, flags=re.X)
        if search:
            unit = lox_format.replace(search.group(0).strip(), "").strip()
            if unit == "%%":
                unit = unit.replace("%%", "%")
            return unit
        else:
            return lox_format

    @staticmethod
    def _get_format(lox_format):
        search = re.search(cfmt, lox_format, flags=re.X)
        if search:
            return search.group(0).strip()
        return None

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self.uuidAction
