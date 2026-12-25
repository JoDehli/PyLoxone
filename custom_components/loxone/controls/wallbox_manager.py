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
``getNodeValue`` (child nodes) is a request and not used. No commands.

A sensor "Wallboxes" lists the wallboxes of the node tree (number as state,
``wallboxes`` attribute with title, control uuid, name and group). The
Wallbox2 controls with ``details.manager`` have their device below the
manager's device (see wallbox2.py), so the manager's device page shows them
as connected devices.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfPower

from .base import ControlEntity, SetupContext
from .spec import SensorSpec, SpecSensor, build_spec_entities, integer, spec_controls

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
    return [*build_spec_entities(control, specs, SpecSensor), WallboxManagerWallboxes(control, ctx.loxconfig)]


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
    extra={Platform.SENSOR: _nodes},
)
