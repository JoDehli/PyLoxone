# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Loxone Switches

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

from functools import cached_property
import json
import logging
from typing import Any

import voluptuous as vol
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNKNOWN, EntityCategory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.const import Platform
from . import LoxoneEntity
from .const import SENDDOMAIN
from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .helpers import (get_or_create_device)
from .miniserver import get_miniserver_from_hass
from .wallbox2 import LoxoneWallbox2Switch

_LOGGER = logging.getLogger(__name__)


async def _async_wallbox_action(entity: SwitchEntity, call: ServiceCall) -> None:
    if not isinstance(entity, LoxoneWallbox2Switch):
        raise ServiceValidationError(f"{entity.entity_id} is not a Loxone wallbox")
    if call.service == "set_wallbox_mode":
        await entity.async_set_mode(call.data["mode"])
    elif call.service == "set_wallbox_limit":
        await entity.async_set_limit(call.data["limit"])
    else:
        await entity.async_set_unplug_mode(call.data["mode"])


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Switch."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    entities.extend(
        build_control_entities(
            Platform.SWITCH,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)

    platform = entity_platform.async_get_current_platform()
    for action, schema in (
        ("set_wallbox_mode", {vol.Required("mode"): cv.string}),
        ("set_wallbox_limit", {vol.Required("limit"): vol.All(vol.Coerce(float), vol.Range(min=0))}),
        ("set_wallbox_unplug_mode", {vol.Required("mode"): cv.string}),
    ):
        platform.async_register_entity_service(action, schema, _async_wallbox_action)


class LoxoneTimedSwitch(ControlEntity, SwitchEntity):
    """Representation of a loxone switch"""

    _attr_translation_key = "timed_switch"
    _attr_available = False
    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_assumed_state: None = None

    def __init__(self, control: dict):
        # The device model has always been "TimeSwitch", not the control type.
        super().__init__(control, model="TimeSwitch")
        self.states = control.get("states") or {}
        self._attr_state = STATE_UNKNOWN
        self._attr_is_on = None
        self._icon = None
        self._delay_remain = 0.0
        self._delay_time_total = 0.0

        if "deactivationDelay" in self.states:
            self._deactivation_delay = self.states["deactivationDelay"]
        else:
            self._deactivation_delay = ""

        if "deactivationDelayTotal" in self.states:
            self._deactivation_delay_total = self.states["deactivationDelayTotal"]
        else:
            self._deactivation_delay_total = ""

        self.type = "TimeSwitch"

    @property
    def should_poll(self):
        """No polling needed for a demo switch."""
        return False

    @property
    def icon(self):
        """Return the icon to use for device if any."""
        return self._icon

    def turn_on(self, **kwargs):
        """Turn the switch on and start its countdown.

        Structure File: "pulse" starts the countdown when the switch is off and
        restarts it on a stairwell light switch, but turns a running comfort
        switch off. "on" would keep the switch on permanently.
        """
        if self._attr_is_on is True and not self.details.get("isStairwayLs", False):
            return
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
        self._attr_is_on = True
        self.schedule_update_ha_state()

    def turn_off(self, **kwargs):
        """Turn the device off."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="off"))
        self._attr_is_on = False
        self.schedule_update_ha_state()

    async def event_handler(self, e):
        """Handle timed-switch events and update state attributes."""
        data = e.data
        should_update = False

        if self._deactivation_delay in data:
            # Preserve original comparison to 0.0
            self._attr_is_on = False if data[self._deactivation_delay] == 0.0 else True
            self._delay_remain = int(data[self._deactivation_delay])
            self._attr_available = True
            should_update = True

        if self._deactivation_delay_total in data:
            self._delay_time_total = int(data[self._deactivation_delay_total])
            should_update = True

        if should_update:
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        state_dict = {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
        }

        if self._attr_is_on == False:
            state_dict.update({"delay_time_total": str(self._delay_time_total)})

        else:
            state_dict.update(
                {
                    "delay": str(self._delay_remain),
                    "delay_time_total": str(self._delay_time_total),
                }
            )
        return state_dict


class LoxoneSwitch(ControlEntity, SwitchEntity):
    """Representation of a loxone switch"""

    _attr_available = False
    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_assumed_state: None = None

    def __init__(self, control: dict, *, model: str = "Switch"):
        super().__init__(control, model=model)
        self.states = control.get("states") or {}
        self._attr_state = STATE_UNKNOWN
        self._attr_is_on = None

        """Initialize the Loxone switch."""
        self._icon = None
        self._assumed = False

        self.type = "Switch"

    @property
    def should_poll(self):
        """No polling needed for a demo switch."""
        return False

    @property
    def icon(self):
        """Return the icon to use for device if any."""
        return self._icon

    def turn_on(self, **kwargs):
        """Turn the switch on."""
        if not self._attr_is_on:
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="On"))
            self._attr_is_on = True
            self.schedule_update_ha_state()

    def turn_off(self, **kwargs):
        """Turn the device off."""
        if self._attr_is_on is None or self._attr_is_on:
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="Off"))
            self._attr_is_on = False
            self.schedule_update_ha_state()

    async def event_handler(self, event):
        active_uuid = self.states.get("active")
        if self.uuidAction in event.data or (active_uuid and active_uuid in event.data):
            if not self._attr_available:
                self.async_schedule_update_ha_state()
            if active_uuid and active_uuid in event.data:
                self._attr_is_on = event.data[active_uuid]

            if not self._attr_available:
                self._attr_available = True
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        return {
            **self._attr_extra_state_attributes,
            "uuid": self.uuidAction,
            "state_uuid": self.states.get("active", None),
            "room": self.room,
            "category": self.cat,
            "device_type": self.type,
            "platform": "loxone",
        }


class LoxoneIntercomSubControl(LoxoneSwitch):
    def __init__(self, control: dict):
        super().__init__(control)

        self.type = "IntercomSubControl"

    def turn_on(self, **kwargs):
        """Turn the switch on."""
        if not self._attr_is_on:
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="on"))
            self._attr_is_on = True
            self.schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        return {
            **self._attr_extra_state_attributes,
            "uuid": self.uuidAction,
            "state_uuid": self.states.get("active"),
            "room": self.room,
            "category": self.cat,
            "device_type": self.type,
            "platform": "loxone",
        }


class LoxoneRoomControllerOverride(LoxoneEntity, SwitchEntity):
    """Switch to trigger/stop comfort override on IRoomControllerV2."""

    _attr_available = True
    _attr_is_on = False
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._override_uuid = self.states.get("overrideEntries")
        self._base_name = self.name  # Original IRC name before modification
        self._attr_name = f"{self.name} Comfort Override"
        self.type = "RoomControllerOverride"

        # Use uuidAction (not unique_id) so this groups with the climate entity
        self._attr_device_info = get_or_create_device(
            self.uuidAction, self._base_name, "RoomControllerV2", self.room
        )

    @cached_property
    def unique_id(self) -> str:
        """Return unique ID based on override state UUID."""
        return f"{self.uuidAction}-override"

    def turn_on(self, **kwargs):
        """Trigger comfort override (mode 1)."""
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value="override/1")
        )
        self._attr_is_on = True
        self.schedule_update_ha_state()

    def turn_off(self, **kwargs):
        """Stop the active override."""
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value="stopOverride")
        )
        self._attr_is_on = False
        self.schedule_update_ha_state()

    async def event_handler(self, e):
        if self._override_uuid and self._override_uuid in e.data:
            raw = e.data[self._override_uuid]
            try:
                entries = json.loads(raw) if isinstance(raw, str) else raw
                self._attr_is_on = isinstance(entries, list) and len(entries) > 0
            except (json.JSONDecodeError, TypeError):
                self._attr_is_on = False
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            "uuid": self.uuidAction,
            "room": self.room,
            "device_type": self.type,
            "platform": "loxone",
        }


class LoxoneLightPresenceSwitch(LoxoneSwitch):
    """Representation of a light controller presence detection switch."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict):
        self._presence_id = control["states"]["presence"]
        super().__init__(control, model="LightControllerV2")
        self.name = f"{self.name} Presence Detection"

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._presence_id

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction + "/presence", value="on"))
        self.async_schedule_update_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction + "/presence", value="off"))
        self.async_schedule_update_ha_state()

    async def event_handler(self, event):
        request_update = False
        if self._presence_id in event.data:
            active = event.data[self._presence_id]
            new_state = True if int(active) & 2 else False
            if new_state != self._attr_is_on:
                self._attr_is_on = new_state
                request_update = True
            if not self._attr_available:
                self._attr_available = True

        if request_update:
            self.async_schedule_update_ha_state()
