"""Digital up/down and left/right virtual inputs, as two on/off switches.

Structure file spec V17, "UpDownLeftRight digital": the control has no states,
so the Miniserver sends nothing back. The two directions therefore keep their
state here. Turning one direction on switches the other one off in HA, as the
Miniserver does for its own output.

Command mapping per the spec: ``UpOn``/``UpOff`` drive the up/right output,
``DownOn``/``DownOff`` the down/left output. The analog variants are numbers
and are built in number.py.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext

# control type -> ((key, name, on command, off command), (key, ...))
_SIDES = {
    "UpDownDigital": (
        ("up", "Up", "UpOn", "UpOff"),
        ("down", "Down", "DownOn", "DownOff"),
    ),
    "LeftRightDigital": (
        ("right", "Right", "UpOn", "UpOff"),
        ("left", "Left", "DownOn", "DownOff"),
    ),
}

_OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}


class DirectionState:
    """On/off state of both directions of one control, shared by its switches."""

    def __init__(self) -> None:
        self.on: dict[str, bool] = {}
        self.switches: dict[str, DirectionSwitch] = {}

    def set_on(self, key: str) -> None:
        self.on[_OPPOSITE[key]] = False
        self.on[key] = True
        self._write()

    def set_off(self, key: str) -> None:
        self.on[key] = False
        self._write()

    def _write(self) -> None:
        for switch in self.switches.values():
            if switch.hass is not None:
                switch.async_write_ha_state()


class DirectionSwitch(ControlEntity, SwitchEntity):
    """One direction of an up/down or left/right digital input."""

    # No states to follow (the spec gives UpDownDigital / LeftRightDigital
    # none): the switches keep the last command, so nothing to route.
    _message_routing = False

    def __init__(self, control: dict, state: DirectionState, key: str, name: str, on_cmd: str, off_cmd: str) -> None:
        super().__init__(control, key=key, suffix=name)
        self._state = state
        self._key = key
        self._on_cmd = on_cmd
        self._off_cmd = off_cmd
        state.switches[key] = self

    @property
    def is_on(self) -> bool:
        return self._state.on.get(self._key, False)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._state.set_on(self._key)
        self.send(self._on_cmd)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._state.set_off(self._key)
        self.send(self._off_cmd)


def _digital(control: dict, ctx: SetupContext) -> list[DirectionSwitch]:
    state = DirectionState()
    return [
        DirectionSwitch(control, state, key, name, on_cmd, off_cmd)
        for key, name, on_cmd, off_cmd in _SIDES[control["type"]]
    ]


CONTROLS = (
    ControlDef(
        types=tuple(_SIDES),
        platform=Platform.SWITCH,
        factory=_digital,
    ),
)
