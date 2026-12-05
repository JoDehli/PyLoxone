"""Central objects (structure file spec V17, "Central Objects", since 9.0).

CentralLightController has no states; ``details.controls`` lists the members
(``uuid``, ``id``) and a command sent to the central object applies to all of
them: ``on``, ``reset``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from . import SetupContext, register
from .base import ControlButton, ControlEntity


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


class _MembersMixin:
    members: list[str]

    def _extra_attributes(self) -> dict[str, Any]:
        return {"controls": self.members}


class CentralMembersSensor(_MembersMixin, ControlEntity, SensorEntity):
    """Number of member controls (for central objects without commands)."""

    _attr_icon = "mdi:format-list-bulleted"

    def __init__(self, control: dict, members: list[str]) -> None:
        super().__init__(control)
        self.members = members
        self._attr_native_value = len(members)


# Commands: (command, name suffix, icon).
_BUTTONS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "CentralLightController": (
        ("on", "On", "mdi:lightbulb-group"),
        ("reset", "Off", "mdi:lightbulb-group-off"),
    ),
}


@register(Platform.BUTTON, *_BUTTONS)
def _buttons(_ctx: SetupContext, control: dict) -> list:
    return [ControlButton(control, command, suffix, icon=icon) for command, suffix, icon in _BUTTONS[control["type"]]]


@register(Platform.SENSOR, "CentralLightController")
def _members(ctx: SetupContext, control: dict) -> list:
    # Button-only central objects get their member list on a sensor.
    return [CentralMembersSensor(control, member_names(ctx.loxconfig, control))]
