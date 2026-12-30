"""Sidebar panel and the read-only WebSocket commands behind it.

Based on the panel of https://github.com/diederich/PyLoxone (Apache-2.0),
reduced to its read-only views and adapted to this integration. All commands
are for admins only; none of them sends anything to a Miniserver.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.diagnostics import async_redact_data
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import CONF_SHOW_PANEL, DEFAULT_SHOW_PANEL, DOMAIN
from .intercom.device import intercom_devices

_LOGGER = logging.getLogger(__name__)

PANEL_FILE = Path(__file__).parent / "frontend" / "loxone-panel.js"
PANEL_URL = "/loxone_static/loxone-panel.js"
PANEL_KEY = f"{DOMAIN}_panel"

# The library is a package of its own, outside ``custom_components.loxone``.
LOGGERS = ("custom_components.loxone", "pyloxone_api")

# Intercom controls carry the camera login in their details.
TO_REDACT = {"user", "username", "pass", "password", "pwd", "token"}

_MINISERVER = {vol.Optional("miniserver"): str}


def monitor_signal(entry_id: str) -> str:
    """Dispatcher signal with the value updates of one Miniserver."""
    return f"{DOMAIN}_monitor_{entry_id}"


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Register the WebSocket commands and serve the panel's bundle (once)."""
    for command in (
        ws_list_entries,
        ws_get_devices,
        ws_get_areas,
        ws_get_status,
        ws_get_control_detail,
        ws_get_structure,
        ws_subscribe_events,
        ws_subscribe_logs,
    ):
        websocket_api.async_register_command(hass, command)

    if "frontend" not in hass.config.components:
        _LOGGER.debug("Frontend not loaded, no Loxone panel")
        return
    try:
        content = await hass.async_add_executor_job(PANEL_FILE.read_bytes)
    except OSError as err:
        _LOGGER.warning("Loxone panel not available: %s", err)
        return
    await hass.http.async_register_static_paths([StaticPathConfig(PANEL_URL, str(PANEL_FILE), cache_headers=False)])
    hass.data[PANEL_KEY] = {
        "url": f"{PANEL_URL}?v={hashlib.sha256(content).hexdigest()[:8]}",
        "shown": False,
    }


async def async_update_panel(hass: HomeAssistant) -> None:
    """Show the panel while at least one enabled entry has the option set."""
    if (panel := hass.data.get(PANEL_KEY)) is None:
        return
    wanted = any(
        entry.disabled_by is None and entry.options.get(CONF_SHOW_PANEL, DEFAULT_SHOW_PANEL)
        for entry in hass.config_entries.async_entries(DOMAIN)
    )
    if wanted == panel["shown"]:
        return
    panel["shown"] = wanted
    if not wanted:
        frontend.async_remove_panel(hass, DOMAIN)
        return
    try:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=DOMAIN,
            webcomponent_name="loxone-panel",
            module_url=panel["url"],
            sidebar_title="Loxone",
            sidebar_icon="mdi:home-automation",
            require_admin=True,
        )
    except ValueError as err:
        # The user has a panel of their own at /loxone.
        panel["shown"] = False
        _LOGGER.warning("Loxone panel not added: %s", err)


def _loaded(hass: HomeAssistant) -> Iterator[tuple[Any, Any]]:
    """Yield (config entry, coordinator) of every loaded Miniserver."""
    coordinators = hass.data.get(DOMAIN, {})
    for entry in hass.config_entries.async_entries(DOMAIN):
        coordinator = coordinators.get(entry.entry_id)
        if getattr(coordinator, "miniserver", None) is not None:
            yield entry, coordinator


def _get_coordinator(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> Any | None:
    """Return the requested (default: first) Miniserver, or answer with an error."""
    wanted = msg.get("miniserver")
    for entry, coordinator in _loaded(hass):
        if wanted in (None, entry.entry_id):
            return coordinator
    connection.send_error(msg["id"], "not_connected", "Loxone Miniserver not loaded")
    return None


def _structure(coordinator: Any) -> dict[str, Any]:
    return coordinator.miniserver.lox_config.json or {}


def _name(items: dict[str, Any], uuid: str | None) -> str:
    return items.get(uuid, {}).get("name", "") if uuid else ""


def _iter_controls(structure: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any], dict[str, Any] | None]]:
    """Yield (uuid, control, parent) for all controls and subcontrols."""
    for key, control in (structure.get("controls") or {}).items():
        yield control.get("uuidAction", key), control, None
        for sub_key, sub in (control.get("subControls") or {}).items():
            yield sub.get("uuidAction", sub_key), sub, control


def _state_uuids(control: dict[str, Any]) -> Iterator[str]:
    """Yield the state UUIDs; a state may also hold a list of them."""
    for value in (control.get("states") or {}).values():
        yield from value if isinstance(value, list) else (value,)


def _entities_by_control(hass: HomeAssistant, coordinator: Any) -> dict[str, list[er.RegistryEntry]]:
    """Map control UUIDs to their entities.

    A unique ID is the UUID of a control or of one of its states, optionally
    followed by ``-<key>`` (see ``site-docs/developer/unique-ids.md``).
    """
    owner: dict[str, str] = {}
    for uuid, control, _parent in _iter_controls(_structure(coordinator)):
        for state_uuid in _state_uuids(control):
            owner.setdefault(state_uuid, uuid)
    for uuid, _control, _parent in _iter_controls(_structure(coordinator)):
        owner[uuid] = uuid
    # Intercom entities are named after their hardware, not after the control.
    for device in intercom_devices(coordinator, coordinator.config_entry):
        owner[device.key] = device.action_uuid

    result: dict[str, list[er.RegistryEntry]] = {}
    for entity in er.async_get(hass).entities.values():
        # YAML sensors belong to no config entry.
        if entity.platform != DOMAIN or entity.config_entry_id not in (coordinator.config_entry.entry_id, None):
            continue
        candidate = str(entity.unique_id)
        while candidate and candidate not in owner:
            candidate = candidate.rpartition("-")[0]
        if candidate:
            result.setdefault(owner[candidate], []).append(entity)
    return result


def _counts(hass: HomeAssistant, entry: ConfigEntry, structure: dict[str, Any]) -> dict[str, Any]:
    """Return the firmware and the number of controls, rooms and entities."""
    version = structure.get("softwareVersion", "")
    if isinstance(version, list):
        version = ".".join(str(part) for part in version)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    enabled = sum(e.disabled_by is None for e in entities)
    return {
        "software_version": version,
        "controls_count": len(structure.get("controls") or {}),
        "rooms_count": len(structure.get("rooms") or {}),
        "entities_total": len(entities),
        "entities_enabled": enabled,
        "entities_disabled": len(entities) - enabled,
    }


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/list_entries"})
@callback
def ws_list_entries(hass, connection, msg) -> None:
    """Return all configured Miniservers, also those that are not loaded."""
    loaded = {entry.entry_id: coordinator for entry, coordinator in _loaded(hass)}
    entries = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        # A failed setup may leave its coordinator behind.
        coordinator = loaded.get(entry.entry_id) if entry.state is ConfigEntryState.LOADED else None
        entries.append(
            {
                "miniserver": entry.entry_id,
                "title": entry.title,
                "host": entry.options.get(CONF_HOST, ""),
                "state": entry.state.value,
                "reason": entry.reason,
                "disabled": entry.disabled_by is not None,
                "loaded": coordinator is not None,
                "connected": coordinator is not None and coordinator.connection_available,
                "name": coordinator.miniserver.name if coordinator else None,
                **_counts(hass, entry, _structure(coordinator) if coordinator else {}),
            }
        )
    connection.send_result(msg["id"], {"entries": entries})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/get_devices", **_MINISERVER})
@callback
def ws_get_devices(hass, connection, msg) -> None:
    """Return all controls with their entities."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    structure = _structure(coordinator)
    rooms = structure.get("rooms") or {}
    entities = _entities_by_control(hass, coordinator)
    devices = []
    for uuid, control, parent in _iter_controls(structure):
        device = {
            "uuid": uuid,
            "name": control.get("name", ""),
            "type": control.get("type", ""),
            "room": _name(rooms, (parent or control).get("room")),
            "ha_entities": [
                {"entity_id": e.entity_id, "disabled_by": e.disabled_by, "area_id": e.area_id}
                for e in entities.get(uuid, [])
            ],
        }
        if parent is not None:
            device["parent"] = parent.get("uuidAction")
        devices.append(device)
    connection.send_result(msg["id"], {"devices": devices})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/get_areas", **_MINISERVER})
@callback
def ws_get_areas(hass, connection, msg) -> None:
    """Return the Loxone rooms and the Home Assistant areas of the same name."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    areas = {a.id: a.name for a in ar.async_get(hass).async_list_areas()}
    by_name = {name.casefold(): area_id for area_id, name in areas.items()}
    devices: dict[str | None, int] = {}
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), coordinator.config_entry.entry_id):
        devices[device.area_id] = devices.get(device.area_id, 0) + 1
    # ``sync_areas`` goes by the room of the entities, a room without any gets no area.
    entities = er.async_entries_for_config_entry(er.async_get(hass), coordinator.config_entry.entry_id)
    used = {state.attributes.get("room") for e in entities if (state := hass.states.get(e.entity_id))}
    rooms = []
    for uuid, room in (_structure(coordinator).get("rooms") or {}).items():
        name = room.get("name", "")
        area_id = by_name.get(name.casefold())
        rooms.append(
            {
                "uuid": uuid,
                "name": name,
                "ha_area_id": area_id,
                "ha_area_name": areas.get(area_id),
                "has_entities": name in used,
                "device_count": devices.get(area_id, 0) if area_id else 0,
            }
        )
    connection.send_result(
        msg["id"], {"rooms": rooms, "ha_areas": [{"id": key, "name": name} for key, name in areas.items()]}
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/get_status", **_MINISERVER})
@callback
def ws_get_status(hass, connection, msg) -> None:
    """Return the connection state and an overview of one Miniserver."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    structure = _structure(coordinator)
    info = structure.get("msInfo") or {}
    entry = coordinator.config_entry
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    enabled = [e.entity_id for e in entities if e.disabled_by is None]
    connection.send_result(
        msg["id"],
        {
            "connection_state": "connected" if coordinator.connection_available else "disconnected",
            "host": entry.options.get(CONF_HOST, ""),
            "miniserver_name": info.get("msName", ""),
            "project_name": info.get("projectName", ""),
            "location": info.get("location", ""),
            "serial_number": info.get("serialNr", ""),
            "miniserver_type": str(info.get("miniserverType", "")),
            **_counts(hass, entry, structure),
            "entities_without_state": [e for e in enabled if hass.states.get(e) is None],
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "loxone/get_control_detail", vol.Required("uuid"): str, **_MINISERVER}
)
@callback
def ws_get_control_detail(hass, connection, msg) -> None:
    """Return everything known about one control, without credentials."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    structure = _structure(coordinator)
    for uuid, control, parent in _iter_controls(structure):
        if uuid == msg["uuid"]:
            break
    else:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, f"Control {msg['uuid']} not found")
        return
    entities = []
    for entity in _entities_by_control(hass, coordinator).get(uuid, []):
        state = hass.states.get(entity.entity_id)
        entities.append(
            {
                "entity_id": entity.entity_id,
                "domain": entity.domain,
                "disabled_by": entity.disabled_by,
                "state": state.state if state else None,
                "last_changed": state.last_changed.isoformat() if state else None,
            }
        )
    shown = {"name", "type", "room", "cat", "states", "uuidAction", "subControls"}
    connection.send_result(
        msg["id"],
        {
            "uuid": uuid,
            "name": control.get("name", uuid),
            "type": control.get("type", ""),
            "room": _name(structure.get("rooms") or {}, (parent or control).get("room")),
            "category": _name(structure.get("cats") or {}, (parent or control).get("cat")),
            "parent_name": parent.get("name", "") if parent else None,
            "states": control.get("states") or {},
            "ha_entities": entities,
            "details": async_redact_data({k: v for k, v in control.items() if k not in shown}, TO_REDACT),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/get_structure", **_MINISERVER})
@callback
def ws_get_structure(hass, connection, msg) -> None:
    """Return the control tree of the structure file."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    structure = _structure(coordinator)
    rooms = structure.get("rooms") or {}
    cats = structure.get("cats") or {}

    def _node(key: str, control: dict[str, Any]) -> dict[str, Any]:
        return {
            "uuid": control.get("uuidAction", key),
            "name": control.get("name", key),
            "type": control.get("type", ""),
            "states": list(control.get("states") or {}),
        }

    controls = [
        {
            **_node(key, control),
            "room": _name(rooms, control.get("room")),
            "category": _name(cats, control.get("cat")),
            "sub_controls": [_node(k, sub) for k, sub in (control.get("subControls") or {}).items()],
        }
        for key, control in (structure.get("controls") or {}).items()
    ]
    controls.sort(key=lambda c: (c["room"], c["name"]))
    connection.send_result(
        msg["id"],
        {
            "rooms": [{"uuid": k, "name": v.get("name", k)} for k, v in rooms.items()],
            "categories": [{"uuid": k, "name": v.get("name", k)} for k, v in cats.items()],
            "controls": controls,
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/subscribe_events", **_MINISERVER})
@callback
def ws_subscribe_events(hass, connection, msg) -> None:
    """Stream the value updates of one Miniserver."""
    if (coordinator := _get_coordinator(hass, connection, msg)) is None:
        return
    structure = _structure(coordinator)
    rooms = structure.get("rooms") or {}
    known: dict[str, tuple[str, str]] = {}
    for uuid, control, parent in _iter_controls(structure):
        label = (control.get("name", ""), _name(rooms, (parent or control).get("room")))
        for key in (uuid, *_state_uuids(control)):
            known[key] = label

    @callback
    def _forward(message: dict[str, Any]) -> None:
        now = dt_util.utcnow().isoformat()
        events = []
        for uuid, value in message.items():
            name, room = known.get(uuid, ("", ""))
            events.append({"uuid": uuid, "name": name, "room": room, "value": value, "timestamp": now})
        connection.send_message(websocket_api.event_message(msg["id"], {"events": events}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, monitor_signal(coordinator.config_entry.entry_id), _forward
    )
    connection.send_result(msg["id"])


class _PanelLogHandler(logging.Handler):
    """Pass log records on to the event loop; records come from any thread."""

    def __init__(self, hass: HomeAssistant, send: Callable[[dict[str, Any]], None]) -> None:
        super().__init__()
        self._loop = hass.loop
        self._send = send

    def emit(self, record: logging.LogRecord) -> None:
        try:
            event = {
                "name": record.name,
                "level": record.levelname,
                "message": self.format(record),
                "timestamp": record.created,
            }
            self._loop.call_soon_threadsafe(self._send, event)
        except Exception:  # noqa: BLE001 - logging must never raise
            self.handleError(record)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "loxone/subscribe_logs"})
@callback
def ws_subscribe_logs(hass, connection, msg) -> None:
    """Stream the log of the integration and of pyloxone-api."""
    handler = _PanelLogHandler(
        hass, lambda event: connection.send_message(websocket_api.event_message(msg["id"], event))
    )
    for name in LOGGERS:
        logging.getLogger(name).addHandler(handler)

    @callback
    def _unsubscribe() -> None:
        for name in LOGGERS:
            logging.getLogger(name).removeHandler(handler)

    connection.subscriptions[msg["id"]] = _unsubscribe
    connection.send_result(msg["id"])
