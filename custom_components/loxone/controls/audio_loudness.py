"""The loudness of an AudioZoneV2, over the Audioserver connection (audioserver.py).

Switch "Loudness" on the zone's device: ``audio/{player}/loudness`` reads it
when the connection comes up, ``audio/{player}/loudness/1|0`` sets it
(Audioserver 18.1 or newer, community documentation). It is unavailable
while the Audioserver is not connected or does not know loudness.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from ..audioserver import CONNECTION, AudioServer, AudioServerError, loudness
from .base import ControlEntity

_LOGGER = logging.getLogger(__name__)


class LoudnessSwitch(ControlEntity, SwitchEntity):
    """Loudness compensation of the zone."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict, server: AudioServer, player: int) -> None:
        super().__init__(control, key="loudness", suffix="Loudness", icon="mdi:equalizer")
        self._server = server
        self._player = player
        self._attr_is_on = None

    @property
    def available(self) -> bool:
        return self._server.connected and self._attr_is_on is not None and super().available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._server.add_listener(None, self._connection_changed))
        if self._server.connected:
            self.hass.async_create_task(self._load())

    def _connection_changed(self, kind: str) -> None:
        if kind != CONNECTION:
            return
        if self._server.connected:
            self.hass.async_create_task(self._load())
        else:
            self.async_write_ha_state()

    async def _load(self) -> None:
        try:
            self._attr_is_on = loudness(await self._server.request(f"audio/{self._player}/loudness"))
        except AudioServerError as err:
            _LOGGER.debug("Loudness of zone %s: %s", self._player, err)
            self._attr_is_on = None
        self.async_write_ha_state()

    async def _set(self, on: bool) -> None:
        try:
            await self._server.send(f"audio/{self._player}/loudness/{1 if on else 0}")
        except AudioServerError as err:
            raise HomeAssistantError(str(err)) from err
        self._attr_is_on = on
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
