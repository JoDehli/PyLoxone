# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Sequential, the Sequential Controller (structure file spec V17, p. 119).

A select with the sequences of ``details.sequences`` and "off". The state
``activeSequence`` is the id of the running sequence, 0 is none; the command
``triggerSequence/{id}`` starts one, with 0 it stops the running one.

Based on the work of janvrska in PR #565.
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError

from .base import ControlDef, ControlEntity, SetupContext

# Home Assistant shows the translation of this option, see translations/*.json.
OFF = "off"


def _sequence_ids(details: dict) -> dict[str, int]:
    """Option -> sequence id. Options must be unique, names in Loxone need not be."""
    ids = {OFF: 0}
    for sequence in details.get("sequences") or []:
        number = int(sequence["id"])
        name = option = str(sequence.get("name") or number)
        if option in ids:
            option = f"{name} ({number})"
        ids[option] = number
    return ids


class LoxoneSequentialSelect(ControlEntity, SelectEntity):
    """The running sequence."""

    _attr_translation_key = "sequential"

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:playlist-play")
        self._ids = _sequence_ids(self.details)
        self._options = {number: option for option, number in self._ids.items()}
        self._attr_options = list(self._ids)
        self._attr_current_option = None
        self._active_uuid = (control.get("states") or {}).get("activeSequence")

    async def event_handler(self, e) -> None:
        if self._active_uuid not in e.data:
            return
        try:
            number = int(float(e.data[self._active_uuid]))
        except (TypeError, ValueError, OverflowError):
            return
        self._attr_current_option = self._options.get(number)
        self.async_schedule_update_ha_state()

    async def async_select_option(self, option: str) -> None:
        if self._control_locked:
            raise HomeAssistantError(f"{self.entity_id} is locked in Loxone and ignores selections")
        self.send(f"triggerSequence/{self._ids[option]}")


def _select(control: dict, ctx: SetupContext) -> list:
    return [LoxoneSequentialSelect(control)]


CONTROLS = (ControlDef(types=("Sequential",), platform=Platform.SELECT, factory=_select),)
