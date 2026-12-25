"""Wallbox manager (WallboxManager), structure file 17.3 "WallboxManager".

Details: ``nodes`` (tree of wallboxes and groups; root nodes carry
``title``, ``actualState`` and ``limitedByState``, the names of their live
states). States: ``Cp`` (power used by the wallboxes), ``Ap`` (power
assigned), ``Peco``, ``Pmax``, ``priceEco``, ``pricePrio``, ``priceHour``,
``actual0`` ... (assigned power per root node), ``limitedBy0`` ...
(bitmask per root node: 1 eco, 2 strand, 4 parent strand, 8 Pmax).

The spec gives no units; the powers are read as kW like the other energy
blocks. Per root node: assigned power and the charging limit reason
(``none`` or the reasons joined, all in the ``reasons`` attribute).
No commands.

``getNodeValue/{nodes}`` (a request, polled every 30 s while the entities
exist, one request for all nodes): per node the used power; per child node
the assigned power and why it is limited (the root nodes have states for
that); per group the fuse power (diagnostic); per wallbox node the binary
sensors demand and priority demand. Unavailable while the request fails.

A sensor "Wallboxes" lists the wallboxes of the node tree (number as state,
``wallboxes`` attribute with title, control uuid, name and group). The
Wallbox2 controls with ``details.manager`` have their device below the
manager's device (see wallbox2.py), so the manager's device page shows them
as connected devices.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfPower

from homeassistant.helpers.event import async_track_time_interval

from ..const import DOMAIN
from .base import ControlEntity, SetupContext
from .spec import SensorSpec, SpecSensor, build_spec_entities, integer, number, spec_controls

_LOGGER = logging.getLogger(__name__)

LIMITS = ((1, "eco"), (2, "strand"), (4, "parent_strand"), (8, "pmax"))


def limit_reasons(value: Any) -> list[str] | None:
    bits = integer(value)
    if bits is None:
        return None
    return [name for mask, name in LIMITS if bits & mask]


def _limit(value: Any) -> str | None:
    reasons = limit_reasons(value)
    return None if reasons is None else (", ".join(reasons) or "none")


def _power(key, state, name, **kw) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.POWER,
                      unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT, **kw)


def wallbox_nodes(nodes: Any, path: tuple[str, ...] = ()) -> list[dict]:
    """The wallboxes in the node tree, with the groups they are in."""
    found = []
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        title = node.get("title") or node.get("uuid") or "Node"
        if node.get("nodeType") == "Wallbox":
            found.append({"title": title, "node": node.get("uuid"), "control": node.get("ctrlUuid"),
                          "group": " / ".join(path) or None})
        found.extend(wallbox_nodes(node.get("nodes"), path + ((title,) if node.get("nodeType") == "Group" else ())))
    return found


class WallboxManagerWallboxes(ControlEntity, SensorEntity):
    """The wallboxes the manager controls: their number, and the list."""

    _attr_icon = "mdi:ev-station"
    _attr_native_unit_of_measurement = None

    def __init__(self, control: dict, loxconfig: dict | None) -> None:
        super().__init__(control, key="wallboxes", suffix="Wallboxes")
        controls = (loxconfig or {}).get("controls") or {}
        self._wallboxes = []
        for node in wallbox_nodes((control.get("details") or {}).get("nodes")):
            wallbox = controls.get(node["control"]) if node["control"] else None
            self._wallboxes.append({**node, "name": (wallbox or {}).get("name") or node["title"]})
        self._attr_native_value = len(self._wallboxes)

    def _extra_attributes(self) -> dict[str, Any]:
        return {"wallboxes": self._wallboxes}


# --- Live values of every node (getNodeValue) ----------------------------------

NODE_POLL_INTERVAL = timedelta(seconds=30)
NODE_REQUEST_TIMEOUT = 10.0


def all_nodes(nodes: Any, depth: int = 0) -> list[tuple[dict, int]]:
    """Every node of the tree with its depth (0 = root)."""
    found = []
    for node in nodes or []:
        if isinstance(node, dict) and node.get("uuid"):
            found.append((node, depth))
            found.extend(all_nodes(node.get("nodes"), depth + 1))
    return found


def node_value_command(manager_uuid: str, node_uuids: list[str]) -> str:
    return f"jdev/sps/io/{manager_uuid}/getNodeValue/{';'.join(node_uuids)}"


def parse_node_values(body: str | bytes) -> dict[str, dict]:
    """The reply ``{"LL": {"value": {node uuid: {assigned, used, fuse, limitedBy, demand, priority}}}}``."""
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    envelope = json.loads(body)["LL"]
    code = int(envelope.get("Code", envelope.get("code", 0)) or 0)
    if code != 200:
        raise ValueError(f"getNodeValue failed with code {code}")
    value = envelope.get("value")
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else {}
    if not isinstance(value, dict):
        raise ValueError("getNodeValue: no node values")
    result = {}
    for uuid, fields in value.items():
        if isinstance(fields, dict):
            fields = dict(fields)
            # The structure file's own example writes "assignedl".
            if "assigned" not in fields and "assignedl" in fields:
                fields["assigned"] = fields["assignedl"]
            result[uuid] = fields
    return result


class NodePoller:
    """Asks the manager for the values of its nodes while entities need them.

    The child nodes have no states of their own; ``getNodeValue`` is a
    request. One request covers every node of the manager.
    """

    def __init__(self, manager_uuid: str, node_uuids: list[str]) -> None:
        self.manager_uuid = manager_uuid
        self.node_uuids = node_uuids
        self.values: dict[str, dict] = {}
        self.available = False
        self._entities: set = set()
        self._unsub = None

    def add(self, entity) -> None:
        self._entities.add(entity)
        if self._unsub is None:
            self._unsub = async_track_time_interval(entity.hass, self._refresh, NODE_POLL_INTERVAL)
            entity.hass.async_create_task(self._refresh())

    def remove(self, entity) -> None:
        self._entities.discard(entity)
        if not self._entities and self._unsub is not None:
            self._unsub()
            self._unsub = None

    async def _refresh(self, *_: Any) -> None:
        if not self._entities:
            return
        entity = next(iter(self._entities))
        coordinator = entity.hass.data.get(DOMAIN, {}).get(getattr(entity.platform.config_entry, "entry_id", None))
        api = getattr(coordinator, "api", None)
        command = node_value_command(self.manager_uuid, self.node_uuids)
        matcher = re.compile(r'\s*\{\s*"LL"\s*:.*?"control"\s*:\s*"j?dev/sps/io/' + re.escape(self.manager_uuid)
                             + r'/getNodeValue', re.S)
        try:
            if api is None or not getattr(api, "is_connected", True):
                raise ConnectionError("not connected")
            body = await api._request_bare_reply(command, matcher, NODE_REQUEST_TIMEOUT)  # noqa: SLF001
            self.values = parse_node_values(body)
            self.available = True
        except Exception as err:  # noqa: BLE001 - a failed poll only makes the values unavailable
            _LOGGER.debug("Wallbox manager %s: getNodeValue failed: %s", self.manager_uuid, err)
            self.available = False
        for listener in list(self._entities):
            listener.async_write_ha_state()


class NodeValueEntity(ControlEntity):
    """One value of one node, from the poller."""

    _attr_should_poll = False

    def __init__(self, control: dict, poller: NodePoller, node: dict, field: str, label: str) -> None:
        title = node.get("title") or node["uuid"]
        super().__init__(control, key=f"node-{node['uuid']}-{field}".lower(), suffix=f"{title} {label}")
        self.poller = poller
        self.node = node
        self.field = field

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.poller.add(self)

    async def async_will_remove_from_hass(self) -> None:
        self.poller.remove(self)
        await super().async_will_remove_from_hass()

    async def event_handler(self, e) -> None:
        return  # the values come from the poller

    @property
    def available(self) -> bool:
        return self.poller.available and self.field in self.poller.values.get(self.node["uuid"], {})

    @property
    def raw(self) -> Any:
        return self.poller.values.get(self.node["uuid"], {}).get(self.field)

    def _extra_attributes(self) -> dict[str, Any]:
        return {"node_uuid": self.node["uuid"], "node_type": self.node.get("nodeType"),
                "wallbox_uuid": self.node.get("ctrlUuid")}


class NodePowerSensor(NodeValueEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        return number(self.raw)


class NodeLimitSensor(NodeValueEntity, SensorEntity):
    _attr_icon = "mdi:speedometer-slow"

    @property
    def native_value(self) -> str | None:
        return _limit(self.raw)

    def _extra_attributes(self) -> dict[str, Any]:
        return {**super()._extra_attributes(), "reasons": limit_reasons(self.raw)}


class NodeFlag(NodeValueEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        value = self.raw
        if value is None:
            return None
        return bool(number(value)) if not isinstance(value, bool) else value


def _poller(control: dict) -> NodePoller | None:
    nodes = all_nodes((control.get("details") or {}).get("nodes"))
    if not nodes:
        return None
    uuids = tuple(n["uuid"] for n, _ in nodes)
    key = (control["uuidAction"], uuids)
    if key not in POLLERS:
        POLLERS[key] = NodePoller(control["uuidAction"], list(uuids))
    return POLLERS[key]


# One poller per manager (and node list), shared by the sensor and binary sensor platforms.
POLLERS: dict[tuple[str, tuple[str, ...]], NodePoller] = {}


def _node_sensors(control: dict, poller: NodePoller) -> list:
    entities = []
    for node, depth in all_nodes((control.get("details") or {}).get("nodes")):
        entities.append(NodePowerSensor(control, poller, node, "used", "used power"))
        if depth:  # the root nodes have the actualN / limitedByN states
            entities.append(NodePowerSensor(control, poller, node, "assigned", "assigned power"))
            entities.append(NodeLimitSensor(control, poller, node, "limitedBy", "limited by"))
        if node.get("nodeType") == "Group":
            fuse = NodePowerSensor(control, poller, node, "fuse", "fuse")
            fuse._attr_entity_category = EntityCategory.DIAGNOSTIC
            entities.append(fuse)
    return entities


def _node_flags(control: dict, ctx: SetupContext) -> list:
    poller = _poller(control)
    if poller is None:
        return []
    entities = []
    for node, _ in all_nodes((control.get("details") or {}).get("nodes")):
        if node.get("nodeType") == "Wallbox":
            entities.append(NodeFlag(control, poller, node, "demand", "demand"))
            priority = NodeFlag(control, poller, node, "priority", "priority demand")
            priority._attr_icon = "mdi:priority-high"
            entities.append(priority)
    return entities


def _nodes(control: dict, ctx: SetupContext) -> list:
    specs = []
    for node in (control.get("details") or {}).get("nodes") or []:
        if not isinstance(node, dict):
            continue
        title = node.get("title") or node.get("uuid") or "Node"
        if node.get("actualState"):
            specs.append(_power(node["actualState"].lower(), node["actualState"], f"{title} assigned power"))
        if node.get("limitedByState"):
            specs.append(SensorSpec(key=node["limitedByState"].lower(), state=node["limitedByState"],
                                    name=f"{title} limited by", value=_limit, icon="mdi:speedometer-slow",
                                    attributes=lambda v, c: {"reasons": limit_reasons(v)}))
    poller = _poller(control)
    return [*build_spec_entities(control, specs, SpecSensor), WallboxManagerWallboxes(control, ctx.loxconfig),
            *(_node_sensors(control, poller) if poller else [])]


CONTROLS = spec_controls(
    ("WallboxManager",),
    sensors=(
        _power("used-power", "Cp", "Used power", icon="mdi:ev-station"),
        _power("assigned-power", "Ap", "Assigned power"),
        _power("eco-power", "Peco", "Eco power", category=EntityCategory.DIAGNOSTIC),
        _power("max-power", "Pmax", "Maximum power", category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="price-eco", state="priceEco", name="Eco price", category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="price-prio", state="pricePrio", name="Priority price", category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="price-hour", state="priceHour", name="Current price", state_class=SensorStateClass.MEASUREMENT,
                   icon="mdi:cash"),
    ),
    extra={Platform.SENSOR: _nodes, Platform.BINARY_SENSOR: _node_flags},
)
