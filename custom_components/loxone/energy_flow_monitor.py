# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Loxone Energy Flow Monitor

One read-only sensor for the ``EFM`` control (Loxone structure file 17.0,
section "EnergyFlowMonitor", pp. 63-66). Its state is the grid power
(``Gpwr``): positive while power is drawn from the grid, negative while it is
exported.

Everything else is an attribute, for the energy flow card of PyLoxone UI:

* ``grid_power``, ``production_power`` (``Ppwr``) and ``storage_power``
  (``Spwr``, positive while the storage is discharged), in ``power_unit``.
  ``grid_power`` repeats the state, because Home Assistant converts the state
  when the user picks another unit, but not the attributes.
* ``price_import`` (``Pri``), ``price_export`` (``Pre``) and ``co2_factor``
  (``CO2``), per kWh
* ``nodes``: the tree of meters and groups. Only root nodes have a live
  value; ``actualEfmState`` names its state. The structure file says it is the
  name of the state, Miniservers send the uuid of the state, so both work.

The values of nodes inside a group and the totals per day, week, month and
year have to be requested from the Miniserver and are not part of this sensor.
"""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.sensor import (SensorDeviceClass, SensorEntity,
                                             SensorStateClass)
from homeassistant.const import UnitOfPower

from .controls.base import ControlEntity
from .helpers import clean_unit

# state key -> attribute
VALUES = {
    "Gpwr": "grid_power",
    "Ppwr": "production_power",
    "Spwr": "storage_power",
    "Pri": "price_import",
    "Pre": "price_export",
    "CO2": "co2_factor",
}
GRID_STATE = "Gpwr"


def _number(value: Any) -> float | None:
    """Return a finite float, or None for a value that cannot be read."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


class LoxoneEnergyFlowMonitor(ControlEntity, SensorEntity):
    """Grid power, with the rest of the energy flow as attributes."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:transmission-tower"
    # They change every few seconds and are only needed live.
    _unrecorded_attributes = frozenset({*VALUES.values(), "nodes"})

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        self._states: dict[str, str] = control.get("states") or {}
        # state uuid -> last value, for the states shown here
        self._values: dict[str, float | None] = {}
        for key in VALUES:
            if uuid := self._states.get(key):
                self._values[uuid] = None
        self._nodes = self._parse_nodes(self.details.get("nodes"), root=True)

        unit = clean_unit(self.details.get("actualFormat") or "") or UnitOfPower.KILO_WATT
        self._attr_native_unit_of_measurement = unit
        if unit in set(UnitOfPower):
            self._attr_device_class = SensorDeviceClass.POWER

    def _parse_nodes(self, nodes: Any, *, root: bool = False) -> list[dict[str, Any]]:
        """Return the node tree; ``state`` is the uuid of a root node's value."""
        parsed = []
        for node in nodes or []:
            if not isinstance(node, dict):
                continue
            state = node.get("actualEfmState") if root else None
            state = self._states.get(state, state)
            if state:
                self._values[state] = None
            parsed.append(
                {
                    "uuid": node.get("uuid"),
                    "title": node.get("title") or "",
                    "type": node.get("nodeType"),
                    "icon": node.get("icon") or None,
                    "control_uuid": node.get("ctrlUuid"),
                    "state": state,
                    "show_rest": bool(node.get("rest")),
                    "rest_name": node.get("restName") or None,
                    "nodes": self._parse_nodes(node.get("nodes")),
                }
            )
        return parsed

    def _node_attributes(self, nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return the nodes with their live value instead of its state uuid."""
        return [
            {
                **{key: value for key, value in node.items() if key != "state"},
                "value": self._values.get(node["state"]),
                "nodes": self._node_attributes(node["nodes"]),
            }
            for node in nodes
        ]

    async def event_handler(self, e) -> None:
        """Take over the pushed values, and write the state once per message."""
        changed = False
        for uuid in self._values.keys() & e.data.keys():
            value = _number(e.data[uuid])
            if value != self._values[uuid]:
                self._values[uuid] = value
                changed = True
        if changed:
            self.async_write_ha_state()

    @property
    def native_value(self) -> float | None:
        return self._values.get(self._states.get(GRID_STATE))

    def _extra_attributes(self) -> dict[str, Any]:
        return {
            **{name: self._values.get(self._states.get(key)) for key, name in VALUES.items()},
            "power_unit": self._attr_native_unit_of_measurement,
            "show_rest": bool(self.details.get("rest")),
            "rest_name": self.details.get("restName") or None,
            "nodes": self._node_attributes(self._nodes),
        }
