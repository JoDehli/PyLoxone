"""Central objects other than the light controller, structure file 17.3
"Central Objects" (since Miniserver 9.0).

They have no states. ``details.controls`` lists the members (``uuid``,
``id``); every command is ``selectedcontrols/{ids}/{command}`` with the
member ids separated by commas. Each command becomes a button that acts on
all members:

* CentralAlarm: ``on``, ``off``, ``quit``, ``delayedon``
* CentralAudioZone: ``play``, ``pause``, ``volup``, ``voldown``
* CentralGate: ``open``, ``close``, ``stop``
* CentralJalousie: ``FullUp``, ``FullDown``, ``shade``, ``auto``, ``NoAuto``, ``stop``
* CentralWindow: ``fullopen``, ``fullclose``, ``slightlyOpen``, ``stop``

CentralWindow's ``moveToPosition``, ``open/[on/off]``, ``close/[on/off]``,
``toggle`` and ``protection`` are not exposed. CentralPresence has no
documented command and gets no entities. CentralLightController is in
central.py. The buttons name the members (attribute ``members``); the
members' devices are put below the central object's device after setup
(``central_members.py``).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.const import Platform

from .base import ControlDef, SetupContext
from .central import member_ids
from .spec import ButtonSpec, SpecButton

COMMANDS: dict[str, tuple[tuple[str, str, str], ...]] = {
    # type: (command, name, icon)
    "CentralAlarm": (
        ("on", "Arm", "mdi:shield-lock"),
        ("delayedon", "Arm delayed", "mdi:shield-lock-outline"),
        ("off", "Disarm", "mdi:shield-off"),
        ("quit", "Acknowledge", "mdi:alarm-off"),
    ),
    "CentralAudioZone": (
        ("play", "Play", "mdi:play"),
        ("pause", "Pause", "mdi:pause"),
        ("volup", "Volume up", "mdi:volume-plus"),
        ("voldown", "Volume down", "mdi:volume-minus"),
    ),
    "CentralGate": (
        ("open", "Open", "mdi:gate-open"),
        ("close", "Close", "mdi:gate"),
        ("stop", "Stop", "mdi:stop"),
    ),
    "CentralJalousie": (
        ("FullUp", "Up", "mdi:arrow-up"),
        ("FullDown", "Down", "mdi:arrow-down"),
        ("shade", "Shade", "mdi:blinds"),
        ("auto", "Automatic on", "mdi:sun-clock"),
        ("NoAuto", "Automatic off", "mdi:sun-clock-outline"),
        ("stop", "Stop", "mdi:stop"),
    ),
    "CentralWindow": (
        ("fullopen", "Open", "mdi:window-open"),
        ("fullclose", "Close", "mdi:window-closed"),
        ("slightlyOpen", "Tilt", "mdi:window-open-variant"),
        ("stop", "Stop", "mdi:stop"),
    ),
}


class CentralButton(SpecButton):
    """A command for all members; the attribute ``members`` names them."""

    def __init__(self, control: dict, spec: ButtonSpec, names: list[str]) -> None:
        super().__init__(control, spec)
        self._members = names

    def _extra_attributes(self) -> dict[str, Any]:
        return {**super()._extra_attributes(), "members": self._members}


def _buttons(control: dict, ctx: SetupContext) -> list[ButtonEntity]:
    from ..central_members import member_names

    ids = member_ids(control)
    if not ids:
        return []
    prefix = f"selectedcontrols/{','.join(ids)}"
    names = member_names(ctx.loxconfig, control)
    return [
        CentralButton(control, ButtonSpec(key=command.lower(), command=f"{prefix}/{command}", name=name, icon=icon),
                      names)
        for command, name, icon in COMMANDS.get(control.get("type", ""), ())
    ]


CONTROLS = (ControlDef(types=tuple(COMMANDS), platform=Platform.BUTTON, factory=_buttons),)
