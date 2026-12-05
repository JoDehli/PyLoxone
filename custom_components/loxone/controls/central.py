"""Central objects (structure file spec V17, "Central Objects", since 9.0).

CentralLightController has no states. ``details.controls`` lists its members
(``uuid``, ``id``), and a command sent to the central object applies to all of
them: ``on`` and ``reset``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from .base import CommandSpec, ControlButton, ControlDef, ControlEntity, SetupContext

CENTRAL_LIGHT_CONTROLLER = "CentralLightController"

_BUTTON_COMMANDS = (
    CommandSpec(key="on", name="On", command="on", icon="mdi:lightbulb-group"),
    CommandSpec(key="reset", name="Off", command="reset", icon="mdi:lightbulb-group-off"),
)


def member_names(loxconfig: dict, control: dict) -> list[str]:
    """Names of the member controls (uuid when not in the structure file)."""
    controls = loxconfig.get("controls", {})
    names = []
    for member in (control.get("details") or {}).get("controls") or []:
        if not isinstance(member, dict):
            continue
        uuid = member.get("uuid")
        found = controls.get(uuid) if isinstance(uuid, str) else None
        names.append(found.get("name") if found else uuid)
    return names


class CentralMembersSensor(ControlEntity, SensorEntity):
    """Number of member controls, with their names as an attribute."""

    _attr_icon = "mdi:format-list-bulleted"

    def __init__(self, control: dict, members: list[str]) -> None:
        super().__init__(control)
        self.members = members
        self._attr_native_value = len(members)

    def _extra_attributes(self) -> dict[str, Any]:
        return {"controls": self.members}


def _buttons(control: dict, ctx: SetupContext) -> list[ControlButton]:
    return [
        ControlButton(control, spec.command, spec.name, key=f"cmd-{spec.key}", icon=spec.icon)
        for spec in _BUTTON_COMMANDS
    ]


def _members(control: dict, ctx: SetupContext) -> list[CentralMembersSensor]:
    return [CentralMembersSensor(control, member_names(ctx.loxconfig, control))]


CONTROLS = (
    ControlDef(
        types=(CENTRAL_LIGHT_CONTROLLER,),
        platform=Platform.BUTTON,
        commands=_BUTTON_COMMANDS,
        factory=_buttons,
    ),
    ControlDef(
        types=(CENTRAL_LIGHT_CONTROLLER,),
        platform=Platform.SENSOR,
        factory=_members,
    ),
)
