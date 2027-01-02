# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Loxone Ventilation controls as fan entities."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

from . import LoxoneEntity
from .const import SENDDOMAIN
from homeassistant.const import Platform

from .controls import SetupContext, build_control_entities
from .helpers import get_or_create_device
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)

DEFAULT_FAN_SPEED_HOME = 30
DEFAULT_FAN_SPEED_AWAY = 10
DEFAULT_FAN_SPEED_BOOST = 100

# Extra preset: ends a manual timer. Not one of the modes of the block.
PRESET_AUTO = "Auto"
VENTILATION_AUTO_COMMAND = "setTimer/0"

VENTILATION_SET_TIMER_INTERVAL = 3600

# Values of ``ventReason``. 1 to 3 are named as in the Loxone app; the structure
# file calls 1 "increased ventilation" and 2 and 3 "reserved".
VENTILATION_REASONS = {
    0: "basic",
    1: "humidity",
    2: "temperature",
    3: "air_quality",
    4: "stopped",
    5: "window_open",
    6: "turbo",
    7: "manual",
    8: "exhaust",
    9: "fall_asleep",
    10: "frost_protection",
}
# The Loxone app does not let the user start a timer in these cases.
REASONS_WITHOUT_TIMER = ("stopped", "frost_protection")


def _state_uuid(states: dict, name: str) -> str | None:
    """Un-guarded ``states[name]`` indexing crashes the whole platform when a
    structure file omits an attribute; return ``None`` instead."""
    return states.get(name)


def fan_speed_percentage(speed: object) -> int | None:
    """Clamp the raw Loxone ``speed`` value to an int in 0..100.

    The Miniserver reports a plain float with no contractual bounds.
    Non-numeric or NaN values map to ``None`` (an HA *unknown* speed)
    rather than to some arbitrary percentage.
    """
    if speed is None:
        return None
    try:
        value = int(round(float(speed)))
    except (TypeError, ValueError):
        return None
    return max(0, min(100, value))


def ventilation_modes(details: dict) -> dict[str, int]:
    """Names and ids of the modes the block offers (``details.modes``)."""
    modes: dict[str, int] = {}
    for mode in details.get("modes") or []:
        if not isinstance(mode, dict):
            continue
        name, mode_id = mode.get("name"), ventilation_mode_id(mode.get("id"))
        if name and mode_id is not None:
            modes.setdefault(str(name), mode_id)
    return modes


def ventilation_set_timer_command(interval: int, percentage: int, mode: int) -> str:
    """Command value that starts a manual timer with a speed and a mode id."""
    return f"setTimer/{interval}/{percentage}/{mode}/-1"


def ventilation_mode_id(mode: object) -> int | None:
    """The mode id as an integer, or ``None`` if there is no usable value."""
    try:
        return int(mode)
    except (TypeError, ValueError, OverflowError):
        return None


def ventilation_timer_end(until: object) -> str | None:
    """``overwriteUntil`` (Unix time) in local time, ``None`` without a timer."""
    try:
        seconds = float(until)
        if seconds <= 0:
            return None
        return dt_util.as_local(dt_util.utc_from_timestamp(seconds)).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_devices: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """
    For now, we do nothing. Function is only to get rid of the error message of missing async_setup_platform
    """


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
            Platform.FAN,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)

    entity_platform.async_get_current_platform().async_register_entity_service(
        "start_ventilation_timer",
        {
            # An interval of 0 would stop the timer.
            vol.Required("duration"): vol.All(cv.time_period, vol.Range(min=timedelta(seconds=1))),
            vol.Optional("percentage"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
            vol.Optional("preset_mode"): cv.string,
        },
        "async_start_timer",
    )


class LoxoneVentilation(LoxoneEntity, FanEntity):
    """Representation of a ventilation Loxone device."""

    # Loxone reports a 0..100 percentage; keep the legacy speed-count contract sane.
    _attr_speed_count = 100

    def __init__(self, **kwargs) -> None:
        """Initialize the fan."""
        super().__init__(**kwargs)

        self._device_class = None
        self._state = STATE_UNKNOWN
        self._format = self._get_format(kwargs.get("details", {}).get("format", ""))
        self._attr_available = True

        self._stateAttribUuids = kwargs["states"]
        self._stateAttribValues = {}
        self._details = kwargs["details"]
        self._modes = ventilation_modes(self._details)

        self.type = "Fan"
        self._attr_device_info = get_or_create_device(self.unique_id, self.name, self.type, self.room)

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        attributes = {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
        }
        # Only what the control has, ``None`` until the first value arrives.
        if _state_uuid(self._stateAttribUuids, "ventReason"):
            attributes["ventilation_reason"] = self._reason
        if _state_uuid(self._stateAttribUuids, "overwriteUntil"):
            attributes["timer_until"] = ventilation_timer_end(self.get_state_value("overwriteUntil"))
        if _state_uuid(self._stateAttribUuids, "stoppedBy"):
            attributes["stopped_by"] = self.get_state_value("stoppedBy") or None
        return attributes

    @property
    def _reason(self) -> str | None:
        """Why the ventilation runs as it does, ``None`` if it is not known."""
        return VENTILATION_REASONS.get(ventilation_mode_id(self.get_state_value("ventReason")))

    @property
    def supported_features(self):
        """Flag supported features."""
        return (
            FanEntityFeature.PRESET_MODE
            | FanEntityFeature.SET_SPEED
            | FanEntityFeature.TURN_ON
            | FanEntityFeature.TURN_OFF
        )

    async def event_handler(self, event):
        update = False

        for key in set(self._stateAttribUuids.values()) & event.data.keys():
            self._stateAttribValues[key] = event.data[key]
            update = True

        if update:
            self.schedule_update_ha_state()

    @property
    def icon(self):
        """Return the fan icon."""
        return "mdi:fan"

    @property
    def device_class(self):
        """Return the class of this device, from component DEVICE_CLASSES."""
        if not hasattr(self, "_device_class"):
            return None
        else:
            return self._device_class

    @property
    def is_on(self) -> bool:
        """Return if device is on."""
        if self.percentage:
            return self.percentage > 0
        else:
            return False

    @property
    def preset_modes(self) -> list[str]:
        """Return the modes of the block, plus the return to automatic."""
        return list(dict.fromkeys([*self._modes, PRESET_AUTO]))

    @property
    def preset_mode(self) -> str | None:
        """Return the name of the current mode."""
        current = ventilation_mode_id(self.get_state_value("mode"))
        return next((name for name, mode_id in self._modes.items() if mode_id == current), None)

    @property
    def percentage(self) -> int | None:
        """Return the current speed percentage (int, 0..100)."""
        return fan_speed_percentage(self.get_state_value("speed"))

    @device_class.setter
    def device_class(self, device_class):
        if not hasattr(self, "_device_class"):
            self._device_class = device_class
        else:
            self._device_class = device_class

    def get_state_value(self, name: str):
        """Return the last value for *name*, or ``None`` if the control does
        not have that state or no value has arrived yet."""
        uuid = _state_uuid(self._stateAttribUuids, name)
        if uuid is None:
            return None
        if uuid in self._stateAttribValues:
            return self._stateAttribValues[uuid]
        return None

    def _start_timer(
        self, percentage: int, mode: int | None = None, interval: int = VENTILATION_SET_TIMER_INTERVAL
    ) -> None:
        """Set speed and mode, by default for an hour; without a mode keep the current one."""
        if mode is None:
            mode = ventilation_mode_id(self.get_state_value("mode"))
        if mode is None:
            # The command needs a mode, and guessing one would turn a plain
            # speed change into a mode change.
            _LOGGER.warning("Ventilation mode of %s not known yet; cannot send speed change", self.name)
            return
        clamped = max(0, min(100, int(percentage)))
        self.hass.bus.fire(
            SENDDOMAIN,
            dict(
                uuid=self.uuidAction,
                value=ventilation_set_timer_command(interval, clamped, mode),
            ),
        )

    def set_preset_mode(self, preset_mode: str, percentage: int | None = None) -> None:
        """Set the mode, with the given or else the current speed."""
        if preset_mode in self._modes:
            if percentage is None:
                percentage = self.percentage or DEFAULT_FAN_SPEED_HOME
            self._start_timer(percentage, self._modes[preset_mode])
        elif preset_mode != PRESET_AUTO:
            _LOGGER.warning("Setting unsupported ventilation mode %r", preset_mode)
        elif percentage is None:
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=VENTILATION_AUTO_COMMAND))
        else:
            self._start_timer(percentage)

    async def async_start_timer(
        self, duration: timedelta, percentage: int | None = None, preset_mode: str | None = None
    ) -> None:
        """Set speed and mode for the given time; what is not given stays as it is."""
        if self._reason in REASONS_WITHOUT_TIMER:
            raise ServiceValidationError(
                f"{self.entity_id} cannot start a timer now, the ventilation is off: {self._reason}"
            )
        if preset_mode is None:
            mode = ventilation_mode_id(self.get_state_value("mode"))
            if mode is None:
                raise ServiceValidationError(f"The mode of {self.entity_id} is not known yet, give a preset_mode")
        elif preset_mode in self._modes:
            mode = self._modes[preset_mode]
        else:
            raise ServiceValidationError(
                f"{preset_mode} is not a mode of {self.entity_id}, it has: {', '.join(self._modes)}"
            )
        if percentage is None:
            # As for a preset: a stopped fan starts with the normal speed.
            percentage = self.percentage or DEFAULT_FAN_SPEED_HOME
        self._start_timer(percentage, mode, int(duration.total_seconds()))

    def set_percentage(self, percentage: int) -> None:
        """Set the speed percentage of the fan."""
        self._start_timer(percentage)

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn the fan on."""
        if preset_mode:
            self.set_preset_mode(preset_mode, percentage)
            return
        if percentage is None and self.percentage == 0:
            # Use the normal speed timer and keep the current mode.
            percentage = DEFAULT_FAN_SPEED_HOME
        if percentage:
            self.set_percentage(percentage)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the fan off."""
        if self.is_on:
            self.set_percentage(0)
