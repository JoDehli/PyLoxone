# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Assign areas to floors, based on the room groups in Loxone (#643).

``roomGroups`` in the structure file is a list of groups with ``uuid`` and
``name``. A room, or a group inside another one, names its group in
``parentGroup``. Older firmware has neither.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import floor_registry as fr

_LOGGER = logging.getLogger(__name__)


def _rooms_with_groups(structure: dict) -> Iterator[tuple[str, list[str]]]:
    """Name of each room and of its groups, the closest group first."""
    room_groups = structure.get("roomGroups")
    groups = {
        group["uuid"]: group
        for group in (room_groups if isinstance(room_groups, list) else [])
        if isinstance(group, dict) and group.get("uuid")
    }
    for room in (structure.get("rooms") or {}).values():
        if not room.get("name"):
            continue
        names = []
        seen = set()
        parent = room.get("parentGroup")
        while parent in groups and parent not in seen:
            seen.add(parent)
            if name := groups[parent].get("name"):
                names.append(name)
            parent = groups[parent].get("parentGroup")
        yield room["name"], names


@callback
def assign_floors(hass: HomeAssistant, structures: Iterable[dict], *, overwrite: bool) -> None:
    """Put each area on the floor named like the room group of its room.

    Floors are never created and an assignment is never removed. An area whose
    rooms (of the same name) do not agree on a floor is left alone.
    """
    areas = ar.async_get(hass)
    floors = fr.async_get(hass)
    found: dict[str, set[str | None]] = {}
    for structure in structures:
        for room_name, group_names in _rooms_with_groups(structure):
            if (area := areas.async_get_area_by_name(room_name)) is None:
                continue
            matches = (floors.async_get_floor_by_name(name) for name in group_names)
            floor = next((match for match in matches if match), None)
            found.setdefault(area.id, set()).add(floor.floor_id if floor else None)

    for area_id, floor_ids in found.items():
        area = areas.async_get_area(area_id)
        if len(floor_ids) > 1:
            _LOGGER.info("Several rooms named '%s' are on different floors, skipping", area.name)
            continue
        (floor_id,) = floor_ids
        if floor_id is None or floor_id == area.floor_id:
            continue
        if area.floor_id is None or overwrite:
            areas.async_update(area_id, floor_id=floor_id)
