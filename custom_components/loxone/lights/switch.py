# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

from functools import cached_property
from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.const import STATE_UNKNOWN

from ..const import SENDDOMAIN
from ..controls.base import ControlEntity
from ..helpers import get_or_create_device


class LoxoneLightSwitch(ControlEntity, LightEntity):
    """Representation of a light switch."""

    _attr_translation_key = "light_circuit"
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_available = False

    def __init__(self, control: dict):
        super().__init__(control, model="Light")
        self.states = control.get("states") or {}
        self._attr_state = STATE_UNKNOWN
        self._attr_is_on = None
        self._async_add_devices = control["async_add_devices"]
        self._light_controller_id = control.get("lightcontroller_id", None)
        self._light_controller_name = control.get("lightcontroller_name", None)

        self._name = self._attr_name
        if self._light_controller_name:
            self._attr_name = f"{self._light_controller_name}-{self._attr_name}"

        if self._light_controller_id:
            self.type = "LightControllerV2"
            self._attr_entity_registry_enabled_default = control.get("enabled_default", True)
            self._attr_device_info = get_or_create_device(
                self._light_controller_id, self.name, self.type, self.room
            )
        else:
            self.type = "Light"
            self._attr_device_info = get_or_create_device(
                self.unique_id, self.name, self.type, self.room
            )

        state_attributes = {
            "device_type": self.type,
        }
        if self._light_controller_name:
            state_attributes.update({"light_controller": self._light_controller_name})

        self._attr_extra_state_attributes.update(state_attributes)

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._attr_unique_id

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="on"))
        self.async_schedule_update_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="off"))
        self.async_schedule_update_ha_state()

    async def event_handler(self, event):
        request_update = False
        if "active" in self.states:
            if self.states["active"] in event.data:
                active = event.data[self.states["active"]]
                new_state = True if active == 1.0 else False
                if new_state != self._attr_is_on:
                    self._attr_is_on = new_state
                    request_update = True

        if request_update:
            if not self._attr_available:
                self._attr_available = True
            self.async_schedule_update_ha_state()
