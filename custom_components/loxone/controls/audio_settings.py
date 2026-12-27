"""The AudioZoneV2 switch "Loudness", on the Audioserver (PyLoxone-Audio, see audio.py).

On the zone's device, in the configuration section, when the zone has an
Audioserver with playback (audio.zone_audio): ``audio/{player}/loudness`` is
read when Home Assistant adds it, ``audio/{player}/loudness/{1|0}`` sets it
(Audioserver 18.1 or newer; unavailable while the Audioserver does not tell
it). Without an Audioserver with playback there is no Loudness switch.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from ..audio import AudioCommandError, zone_audio
from .base import ControlEntity, SetupContext

_LOGGER = logging.getLogger(__name__)


def zone_commands(control: dict, ctx: SetupContext) -> tuple[Any, int | None]:
    """The Audioserver commands of a zone and its player id, or (None, None)."""
    _metadata, commands = zone_audio(ctx.hass, ctx.config_entry, control)
    player = (control.get("details") or {}).get("playerid")
    if commands is None or isinstance(player, bool) or not isinstance(player, int) or player <= 0:
        return None, None
    return commands, player


class LoudnessSwitch(ControlEntity, SwitchEntity):
    """Loudness compensation of the zone, on the Audioserver."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict, commands: Any, player: int) -> None:
        super().__init__(control, key="loudness", suffix="Loudness", icon="mdi:equalizer")
        self._commands = commands
        self._player = player
        self._attr_is_on: bool | None = None

    @property
    def available(self) -> bool:
        return self._attr_is_on is not None and super().available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # In the background: an unreachable Audioserver must not hold up the setup.
        self.hass.async_create_background_task(self._async_load(), name=f"loxone loudness {self.entity_id}")

    async def _async_load(self) -> None:
        try:
            self._attr_is_on = await self._commands.async_loudness(self._player)
        except (AudioCommandError, ValueError, TimeoutError) as err:
            _LOGGER.debug("Loudness of %s unavailable: %s", self.entity_id, type(err).__name__)
            self._attr_is_on = None
        self.async_write_ha_state()

    async def _async_set(self, enabled: bool) -> None:
        try:
            await self._commands.async_set_loudness(self._player, enabled)
        except (AudioCommandError, ValueError, TimeoutError) as err:
            raise HomeAssistantError(f"The Audioserver did not confirm loudness {'on' if enabled else 'off'}") from err
        self._attr_is_on = enabled
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set(False)


def loudness_switches(control: dict, ctx: SetupContext) -> list:
    commands, player = zone_commands(control, ctx)
    return [LoudnessSwitch(control, commands, player)] if commands is not None else []

