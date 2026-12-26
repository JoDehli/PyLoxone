from functools import cached_property

from homeassistant.components.light import (ATTR_BRIGHTNESS, ColorMode,
                                            LightEntity)
from homeassistant.const import STATE_UNKNOWN

from ..const import SENDDOMAIN
from ..controls.base import ControlEntity
from ..helpers import (get_or_create_device, light_circuit_device, hass_to_lox, lox2hass_mapped,
                       lox_to_hass)


class LoxoneDimmer(ControlEntity, LightEntity):
    """Representation of a Loxone Dimmer."""

    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_available = False

    def __init__(self, control: dict):
        # The model is fixed: an EIB dimmer has always been a "Dimmer" device.
        super().__init__(control, model="Dimmer")
        self.states = control.get("states") or {}
        self._attr_is_on = STATE_UNKNOWN
        self._position = 0.0
        self._position_value = None
        self._step = 1
        self._min_uuid = self.states.get("min", None)
        self._max_uuid = self.states.get("max", None)
        self._position_uuid = self.states.get("position", None)
        self._step_uuid = self.states.get("step", None)
        self._min = STATE_UNKNOWN
        self._max = STATE_UNKNOWN
        self._async_add_devices = control["async_add_devices"]
        self._light_controller_id = control.get("lightcontroller_id", None)
        self._light_controller_name = control.get("lightcontroller_name", None)

        self._name = self._attr_name
        if self._light_controller_name:
            self._attr_name = f"{self._light_controller_name}-{self._attr_name}"

        if self._light_controller_id:
            self.type = "LightControllerV2"
            self._attr_entity_registry_enabled_default = control.get("enabled_default", True)
            self._attr_device_info = light_circuit_device(control, self.name, self.room)
        else:
            self.type = "Dimmer"
            self._attr_device_info = get_or_create_device(
                self.unique_id, self.name, self.type, self.room
            )

        state_attributes = {
            "device_type": self.type,
        }
        if self._light_controller_name:
            state_attributes.update({"light_controller": self._light_controller_name})

        self._attr_extra_state_attributes.update(state_attributes)
        # EIBDimmer changes self.type after this constructor, but the attribute
        # has always shown the type as it was here.
        self._device_type = self.type

    @property
    def extra_state_attributes(self) -> dict:
        attributes = {**super().extra_state_attributes, "device_type": self._device_type}
        for key, value in (("position", self._position_value), ("min", self._min), ("max", self._max),
                           ("step", self._step)):
            if value not in (None, STATE_UNKNOWN):
                attributes[key] = value
        return attributes

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._attr_unique_id

    async def async_turn_on(self, **kwargs) -> None:
        if ATTR_BRIGHTNESS in kwargs:
            self.hass.bus.async_fire(
                SENDDOMAIN,
                dict(
                    uuid=self.uuidAction,
                    value=round(hass_to_lox(kwargs[ATTR_BRIGHTNESS])),
                ),
            )
        else:
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="On"))
        self.async_schedule_update_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="Off"))
        self.async_schedule_update_ha_state()

    async def event_handler(self, e):
        request_update = False
        if self._min_uuid in e.data:
            self._min = e.data[self._min_uuid]
            request_update = True

        if self._max_uuid in e.data:
            self._max = e.data[self._max_uuid]
            request_update = True

        if self._step_uuid in e.data:
            self._step = e.data[self._step_uuid]
            request_update = True

        if self._position_uuid in e.data:
            self._position_value = e.data[self._position_uuid]
            if (
                self._min is not None
                and self._max is not None
                and self._min != STATE_UNKNOWN
                and self._max != STATE_UNKNOWN
            ):
                self._attr_brightness = lox2hass_mapped(
                    e.data[self._position_uuid], self._min, self._max
                )
            else:
                self._attr_brightness = lox_to_hass(e.data[self._position_uuid])
            request_update = True

        self._attr_is_on = (
            True if self._attr_brightness and self._attr_brightness > 0 else False
        )

        if request_update:
            if not self._attr_available:
                min_max_values_are_not_unknown = self._min != STATE_UNKNOWN and self._max != STATE_UNKNOWN
                if min_max_values_are_not_unknown or self._attr_is_on != STATE_UNKNOWN:
                    self._attr_available = True
            self.async_schedule_update_ha_state()

    @cached_property
    def icon(self):
        """Return the sensor icon."""
        return "mdi:brightness-6"


class EIBDimmer(LoxoneDimmer):
    def __init__(self, control: dict):
        super().__init__(control)
        if self._light_controller_id:
            self.type = "LightControllerV2"
            self._attr_entity_registry_enabled_default = control.get("enabled_default", True)
            self._attr_device_info = light_circuit_device(control, self.name, self.room)
        else:
            self.type = "EIBDimmer"
            self._attr_device_info = get_or_create_device(
                self.unique_id, self.name, self.type, self.room
            )

    @cached_property
    def icon(self):
        """Return the sensor icon."""
        return "mdi:brightness-4"
