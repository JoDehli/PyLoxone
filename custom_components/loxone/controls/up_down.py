# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""UpDownDigital and LeftRightDigital (structure file spec V17, p. 134).

Virtual inputs with two buttons and no states. Both types take the same
commands: "Up" is also the right button, "Down" also the left one. A press
sends a pulse, as a short tap in the Loxone app does.

The analog types are numbers, see ``basic.py``. Based on the work of janvrska
in PR #565.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import Platform

from .. import LoxoneEntity
from .base import ControlDef, ControlEntity, SetupContext

# type -> (direction, command); the direction is also the key of the unique ID.
_BUTTONS = {
    "UpDownDigital": (("up", "PulseUp"), ("down", "PulseDown")),
    "LeftRightDigital": (("right", "PulseUp"), ("left", "PulseDown")),
}


class LoxoneDirectionButton(ControlEntity, ButtonEntity):
    """One of the two buttons, named after its direction."""

    _attr_has_entity_name = True

    def __init__(self, control: dict, direction: str, command: str) -> None:
        super().__init__(control, key=direction, icon=f"mdi:arrow-{direction}-bold")
        # The name of the control is the name of the device here. Without one of
        # its own, Home Assistant gives the button the translated name.
        del self._attr_name
        self._attr_translation_key = f"button_{direction}"
        self._command = command

    @property
    def name(self) -> str | None:
        # ``LoxoneEntity.name`` only knows a name from the structure file.
        return super(LoxoneEntity, self).name

    async def async_press(self) -> None:
        self.send(self._command)


def _buttons(control: dict, ctx: SetupContext) -> list:
    return [LoxoneDirectionButton(control, *button) for button in _BUTTONS[control["type"]]]


CONTROLS = (ControlDef(types=tuple(_BUTTONS), platform=Platform.BUTTON, factory=_buttons),)
