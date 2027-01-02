# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""StatusMonitor (structure file spec V17, p. 125).

One sensor with the most important status that an input has now. Name and
priority of a status come from Loxone Config; 0 is the most important one.

``numState{id}`` (``numDef`` for id 10) is the number of inputs with a status.
``inputStates`` has the status id of every input, in the order of
``details.inputs``; 255 is a status monitor as input that is not configured.
Like the Loxone app, a status without a name is not shown.

Based on the work of janvrska in PR #565.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from ..helpers import get_room_name_from_room_uuid
from .base import ControlDef, ControlEntity, SetupContext

_DEFAULT_ID = 10  # of inputs without a matching status
_UNCONFIGURED_ID = 255


def _integer(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return None


class LoxoneStatusMonitorSensor(ControlEntity, SensorEntity):
    """The most important status, with the counts and all inputs as attributes."""

    _attr_translation_key = "status_monitor"
    _unrecorded_attributes = frozenset({"inputs"})

    def __init__(self, control: dict, loxconfig: dict) -> None:
        super().__init__(control, icon="mdi:list-status")
        statuses = [s for s in (self.details.get("status") or {}).values() if s.get("name")]
        statuses.sort(key=lambda status: (status.get("prio", 0), status["id"]))
        # id -> name, the most important one first.
        self._names: dict[int, str] = {status["id"]: status["name"] for status in statuses}
        self._inputs = [
            {
                "name": item.get("name"),
                "room": get_room_name_from_room_uuid(loxconfig, item.get("room")) or None,
                "install_place": item.get("installPlace") or None,
            }
            for item in self.details.get("inputs") or []
        ]
        states = control.get("states") or {}
        self._inputs_uuid = states.get("inputStates")
        self._count_ids = {
            uuid: _DEFAULT_ID if name == "numDef" else int(name.removeprefix("numState"))
            for name, uuid in states.items()
            if name == "numDef" or name.startswith("numState")
        }
        self._counts: dict[int, int] = {}
        self._input_ids: list[int | None] = []

    async def event_handler(self, e) -> None:
        changed = False
        for uuid in self._count_ids.keys() & e.data.keys():
            if (count := _integer(e.data[uuid])) is not None:
                self._counts[self._count_ids[uuid]] = count
                changed = True
        if self._inputs_uuid in e.data and isinstance(e.data[self._inputs_uuid], str):
            self._input_ids = [_integer(part) for part in e.data[self._inputs_uuid].split(",")]
            changed = True
        if changed:
            self.async_schedule_update_ha_state()

    @property
    def _active(self) -> list[tuple[str, int]]:
        """Name and count of every status that an input has now."""
        return [(name, self._counts[number]) for number, name in self._names.items() if self._counts.get(number)]

    @property
    def native_value(self) -> str | None:
        return self._active[0][0] if self._active else None

    def _status(self, index: int) -> str | None:
        number = self._input_ids[index] if index < len(self._input_ids) else None
        return "unconfigured" if number == _UNCONFIGURED_ID else self._names.get(number)

    def _extra_attributes(self) -> dict[str, Any]:
        counts: dict[str, int | None] = {}
        for number, name in self._names.items():
            count = self._counts.get(number)
            # Two statuses can have the same name.
            counts[name] = count if counts.get(name) is None else counts[name] + (count or 0)
        return {
            "summary": ", ".join(f"{count} {name}" for name, count in self._active) if self._counts else None,
            "counts": counts,
            # With a status of its own, these inputs are in ``counts``.
            "undefined_count": 0 if _DEFAULT_ID in self._names else self._counts.get(_DEFAULT_ID),
            "inputs": [{**item, "status": self._status(index)} for index, item in enumerate(self._inputs)],
        }


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneStatusMonitorSensor(control, ctx.loxconfig)]


CONTROLS = (ControlDef(types=("StatusMonitor",), platform=Platform.SENSOR, factory=_sensor),)
