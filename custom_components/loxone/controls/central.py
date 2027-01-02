# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Central objects (structure file spec V17, "Central Objects", since 9.0).

CentralLightController has no states. ``details.controls`` lists its members
(``uuid``, ``id``). The spec documents commands only in the form
``selectedcontrols/{ids}/{command}``, with the member ids separated by commas;
for CentralLightController ``{command}`` is ``on`` or ``reset``.

It is one light entity: on and off switch all members, and
the state is derived from the ``activeMoods`` of the member light controllers.
"""

from __future__ import annotations

import json
from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.const import Platform

from ..lights.lightcontroller import (OFF_MOOD_IDS, circuit_state_kinds,
                                      manual_mode_is_on, master_dimmer)
from .base import ControlDef, ControlEntity, SetupContext

CENTRAL_LIGHT_CONTROLLER = "CentralLightController"


def member_ids(control: dict) -> list[str]:
    """The ``id`` of each member, for the ``selectedcontrols`` command."""
    ids = []
    for member in (control.get("details") or {}).get("controls") or []:
        if isinstance(member, dict) and member.get("id") not in (None, ""):
            ids.append(str(member["id"]))
    return ids


class Member:
    """One member controller and what has been heard of it."""

    def __init__(self, loxconfig: dict, uuid: str | None) -> None:
        controls = loxconfig.get("controls", {})
        control = (controls.get(uuid) if isinstance(uuid, str) else None) or {}
        sub_controls = control.get("subControls") or {}
        self.uuid = uuid
        self.name = control.get("name", uuid)
        self.moods_uuid = (control.get("states") or {}).get("activeMoods")
        self.kinds = {}
        for key, sub in sub_controls.items():
            self.kinds.update(circuit_state_kinds(key, sub))
        master = master_dimmer(sub_controls) or {}
        self.master_uuid = (master.get("states") or {}).get("position")
        self.moods: list | None = None
        self.circuits: dict = {}
        self.master_position = None

    def receive(self, data: dict) -> None:
        if self.moods_uuid in data:
            try:
                moods = json.loads(data[self.moods_uuid])
                self.moods = list(moods)
            except (TypeError, ValueError):
                pass
        for state_uuid in self.kinds:
            if state_uuid in data:
                self.circuits[state_uuid] = data[state_uuid]
        if self.master_uuid in data:
            self.master_position = data[self.master_uuid]

    @property
    def lit(self) -> bool | None:
        """Like the member's own light entity, ``None`` before its moods are known."""
        if self.moods is None:
            return None
        if self.moods:
            return any(mood not in OFF_MOOD_IDS for mood in self.moods)
        return manual_mode_is_on(
            self.circuits, self.kinds, self.master_uuid, self.master_position
        )


def members(loxconfig: dict, control: dict) -> list[Member]:
    return [
        Member(loxconfig, member.get("uuid"))
        for member in (control.get("details") or {}).get("controls") or []
        if isinstance(member, dict)
    ]


class CentralLight(ControlEntity, LightEntity):
    """All lights of a central lighting block."""

    _attr_translation_key = "central_light"
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_icon = "mdi:lightbulb-group"

    def __init__(self, control: dict, member_list: list[Member], ids: list[str]) -> None:
        super().__init__(control)
        self.members = member_list
        self._selected = ",".join(ids)

    @property
    def is_on(self) -> bool | None:
        if any(member.lit for member in self.members):
            return True
        tracked = [m for m in self.members if m.moods_uuid]
        if tracked and all(m.lit is False for m in tracked):
            return False
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.send(f"selectedcontrols/{self._selected}/on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.send(f"selectedcontrols/{self._selected}/reset")

    async def event_handler(self, event) -> None:
        before = [member.lit for member in self.members]
        for member in self.members:
            member.receive(event.data)
        if before != [member.lit for member in self.members]:
            self.async_schedule_update_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        return {
            "members": [
                {"uuid": m.uuid, "name": m.name, "on": m.lit} for m in self.members
            ]
        }


def _central_light(control: dict, ctx: SetupContext) -> list[CentralLight]:
    ids = member_ids(control)
    if not ids:
        # Nothing to address: the spec has no command for "all members".
        return []
    return [CentralLight(control, members(ctx.loxconfig, control), ids)]


CONTROLS = (
    ControlDef(
        types=(CENTRAL_LIGHT_CONTROLLER,),
        platform=Platform.LIGHT,
        factory=_central_light,
    ),
)
