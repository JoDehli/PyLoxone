# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Central objects (structure file spec V17, "Central Objects", since 9.0).

CentralLightController has no states. ``details.controls`` lists its members
(``uuid``, ``id``). The spec documents commands only in the form
``selectedcontrols/{ids}/{command}``, with the member ids separated by commas;
for CentralLightController ``{command}`` is ``on`` or ``reset``.

It is one light entity: on and off switch all members, and
the state is derived from the ``activeMoods`` of the member light controllers.

CentralJalousie, CentralWindow and CentralGate work the same way. Each is one
cover entity that opens, closes and stops all members; its position is the
average of theirs.

CentralAlarm is one alarm panel, see ``LoxoneCentralAlarm``.
"""

from __future__ import annotations

import json
from typing import Any

from homeassistant.components.cover import (CoverDeviceClass, CoverEntity,
                                            CoverEntityFeature)
from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.const import Platform

from ..const import SUPPORT_QUICK_SHADE, SUPPORT_SUN_AUTOMATION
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


class CoverMember:
    """One member blind, window or gate and what has been heard of it."""

    def __init__(self, loxconfig: dict, uuid: str | None) -> None:
        control = (loxconfig.get("controls", {}).get(uuid) if isinstance(uuid, str) else None) or {}
        states = control.get("states") or {}
        self.uuid = uuid
        self.name = control.get("name", uuid)
        self.is_automatic = bool((control.get("details") or {}).get("isAutomatic"))
        self.position_uuid = states.get("position")
        # A blind is closed at 1, a window or gate at 0.
        self._inverted = control.get("type") == "Jalousie"
        # State -> its value while opening and while closing.
        self._directions = {
            states[name]: values
            for name, values in (
                ("up", (1, None)),
                ("down", (None, 1)),
                ("direction", (1, -1)),
                ("active", (1, -1)),
            )
            if states.get(name)
        }
        self._moving: dict[str, Any] = {}
        # As in Home Assistant: 0 is closed, 100 is open.
        self.position: float | None = None

    def receive(self, data: dict) -> None:
        if self.position_uuid in data:
            try:
                position = float(data[self.position_uuid]) * 100
                self.position = 100 - position if self._inverted else position
            except (TypeError, ValueError):
                pass
        for state_uuid in self._directions:
            if state_uuid in data:
                self._moving[state_uuid] = data[state_uuid]

    @property
    def is_opening(self) -> bool:
        return any(value == self._directions[uuid][0] for uuid, value in self._moving.items())

    @property
    def is_closing(self) -> bool:
        return any(value == self._directions[uuid][1] for uuid, value in self._moving.items())


class CentralCover(ControlEntity, CoverEntity):
    """All blinds, windows or gates of a central object."""

    _attr_translation_key = "central_cover"
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP

    def __init__(
        self,
        control: dict,
        member_list: list[CoverMember],
        ids: list[str],
        device_class: CoverDeviceClass,
        open_command: str,
        close_command: str,
    ) -> None:
        super().__init__(control)
        self.members = member_list
        self._selected = ",".join(ids)
        self._attr_device_class = device_class
        self._open_command = open_command
        self._close_command = close_command

    @property
    def current_cover_position(self) -> int | None:
        """The average, 0 and 100 only if all members are closed or open.

        Home Assistant blocks the button for a direction at the end position.
        """
        positions = [m.position for m in self.members if m.position_uuid]
        if not positions or None in positions:
            return None
        average = sum(positions) / len(positions)
        return round(average) if average in (0, 100) else min(99, max(1, round(average)))

    @property
    def is_closed(self) -> bool | None:
        """Closed if all members are, open if any member is."""
        positions = [m.position for m in self.members if m.position_uuid]
        if any(positions):
            return False
        return None if not positions or None in positions else True

    @property
    def is_opening(self) -> bool:
        return any(member.is_opening for member in self.members)

    @property
    def is_closing(self) -> bool:
        return any(member.is_closing for member in self.members)

    def send_to_members(self, command: str) -> None:
        self.send(f"selectedcontrols/{self._selected}/{command}")

    async def async_open_cover(self, **kwargs: Any) -> None:
        self.send_to_members(self._open_command)

    async def async_close_cover(self, **kwargs: Any) -> None:
        self.send_to_members(self._close_command)

    async def async_stop_cover(self, **kwargs: Any) -> None:
        self.send_to_members("stop")

    def _member_states(self) -> list[tuple]:
        return [(m.position, m.is_opening, m.is_closing) for m in self.members]

    async def event_handler(self, event) -> None:
        before = self._member_states()
        for member in self.members:
            member.receive(event.data)
        if before != self._member_states():
            self.async_schedule_update_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        return {
            "members": [
                {
                    "uuid": m.uuid,
                    "name": m.name,
                    "position": None if m.position is None else round(m.position),
                }
                for m in self.members
            ]
        }


class CentralBlinds(CentralCover):
    """Central object for blinds, with the actions that a single blind has."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._attr_supported_features |= SUPPORT_QUICK_SHADE
        if any(member.is_automatic for member in self.members):
            self._attr_supported_features |= SUPPORT_SUN_AUTOMATION

    async def quick_shade(self, **kwargs: Any) -> None:
        self.send_to_members("shade")

    async def enable_sun_automation(self, **kwargs: Any) -> None:
        self.send_to_members("auto")

    async def disable_sun_automation(self, **kwargs: Any) -> None:
        self.send_to_members("NoAuto")


# Control type -> class, device class, command to open and to close.
CENTRAL_COVERS = {
    "CentralJalousie": (CentralBlinds, CoverDeviceClass.BLIND, "FullUp", "FullDown"),
    "CentralWindow": (CentralCover, CoverDeviceClass.WINDOW, "fullopen", "fullclose"),
    "CentralGate": (CentralCover, CoverDeviceClass.GATE, "open", "close"),
}


def _central_cover(control: dict, ctx: SetupContext) -> list[CentralCover]:
    ids = member_ids(control)
    if not ids:
        return []
    member_list = [
        CoverMember(ctx.loxconfig, member.get("uuid"))
        for member in control["details"]["controls"]
        if isinstance(member, dict)
    ]
    cls, *arguments = CENTRAL_COVERS[control["type"]]
    return [cls(control, member_list, ids, *arguments)]


def _central_alarm(control: dict, ctx: SetupContext) -> list:
    from ..alarm_control_panel import AlarmMember, LoxoneCentralAlarm

    ids = member_ids(control)
    if not ids:
        return []
    member_list = [
        AlarmMember(ctx.loxconfig, member.get("uuid"))
        for member in control["details"]["controls"]
        if isinstance(member, dict)
    ]
    return [LoxoneCentralAlarm(control, member_list, ids)]


CONTROLS = (
    ControlDef(types=("CentralAlarm",), platform=Platform.ALARM_CONTROL_PANEL, factory=_central_alarm),
    ControlDef(types=tuple(CENTRAL_COVERS), platform=Platform.COVER, factory=_central_cover),
    ControlDef(
        types=(CENTRAL_LIGHT_CONTROLLER,),
        platform=Platform.LIGHT,
        factory=_central_light,
    ),
)
