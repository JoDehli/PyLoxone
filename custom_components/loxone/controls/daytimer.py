# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Daytimer (Schedule block, structure file spec V17).

Details: ``analog`` (analog or digital output), ``text.on`` / ``text.off``
(digital) and ``format`` (analog). States: ``modeList``, ``mode``,
``override`` (remaining seconds), ``value``, ``entriesAndDefaultValue``
(the schedule, see ``daytimer_schedule.py``), ``resetActive``,
``needsActivation``. Commands used: ``pulse``,
``startOverride/{value}/{seconds}``, ``stopOverride``, ``set/...``.

The only entity is a sensor with the current output value. The commands are
entity services, see ``ACTIONS`` (registered in ``sensor.py``).
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .. import daytimer_signal
from ..const import (DOMAIN, SERVICE_DAYTIMER_ACTIVATE,
                     SERVICE_DAYTIMER_SET_SCHEDULE,
                     SERVICE_DAYTIMER_START_OVERRIDE,
                     SERVICE_DAYTIMER_STOP_OVERRIDE, SUPPORT_DAYTIMER_OVERRIDE)
from ..daytimer_schedule import (DAYS_SCHEMA, MAX_VALUE, build_schedule,
                                 replace_days, same_entries, set_command)
from ..helpers import clean_unit
from ..irc_actions import StoreScheduleMixin
from ..irc_schedule import WEEKDAYS, all_modes, parse_mode_list
from .base import ControlDef, ControlEntity, SetupContext

_LOGGER = logging.getLogger(__name__)

# The remaining time of an override arrives every second. Its end is only moved
# if it differs by more than this, so a late message does not count as a change.
_OVERRIDE_TOLERANCE = timedelta(seconds=3)

# name -> (schema, method of LoxoneDaytimerSensor). The range keeps out NaN and infinity.
ACTIONS: dict[str, tuple[Any, str]] = {
    SERVICE_DAYTIMER_START_OVERRIDE: (
        {
            vol.Required("value"): vol.All(vol.Coerce(float), vol.Range(min=-MAX_VALUE, max=MAX_VALUE)),
            vol.Required("duration"): vol.All(cv.time_period, vol.Range(min=timedelta(seconds=1))),
        },
        "async_start_override",
    ),
    SERVICE_DAYTIMER_STOP_OVERRIDE: ({}, "async_stop_override"),
    SERVICE_DAYTIMER_ACTIVATE: ({}, "async_activate"),
    SERVICE_DAYTIMER_SET_SCHEDULE: ({vol.Required("days"): DAYS_SCHEMA}, "async_set_schedule"),
}


def _number(value: Any) -> float | None:
    """A finite number, or None for anything that is not one."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


class LoxoneDaytimerSensor(StoreScheduleMixin, ControlEntity, SensorEntity):
    """The daytimer's output value with mode and override as attributes."""

    _attr_translation_key = "daytimer"
    _attr_supported_features = SUPPORT_DAYTIMER_OVERRIDE
    # Rarely changes and can be long: no need to keep it with every state.
    _unrecorded_attributes = frozenset({"schedule"})

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:calendar-clock")
        self._state_names = {uuid: name for name, uuid in (control.get("states") or {}).items()}
        self._values: dict[str, float | None] = {}
        self._modes: dict[int, str] = {}
        self._override_until: datetime | None = None
        # The table with the entries as the Miniserver sent it, and the attribute.
        self._table: dict[str, Any] | None = None
        self._schedule: dict[str, Any] | None = None
        self._mode_list: Any = None
        self._every_mode: list[dict[str, Any]] = []
        self.analog = bool(self.details.get("analog"))
        self._attr_native_value = None
        if self.analog:
            number_format = self.details.get("format") or ""
            self._attr_native_unit_of_measurement = clean_unit(number_format) or None
            if decimals := re.search(r"%\.(\d)f", number_format):
                self._attr_suggested_display_precision = int(decimals[1])
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["off", "on"]

    async def async_added_to_hass(self) -> None:
        """Follow the schedule; it does not arrive on the event bus."""
        await super().async_added_to_hass()
        entry = self.registry_entry
        if entry is None or not entry.config_entry_id:
            return
        self.async_on_remove(
            async_dispatcher_connect(self.hass, daytimer_signal(entry.config_entry_id), self._handle_daytimers)
        )
        coordinator = self.hass.data.get(DOMAIN, {}).get(entry.config_entry_id)
        if coordinator is not None:
            self._every_mode = all_modes(coordinator.miniserver.lox_config.json)
            self._take_table(coordinator.daytimers)

    def _take_table(self, daytimers: dict[str, dict]) -> bool:
        """Take over the schedule if it is in ``daytimers``; True if it changed."""
        table = daytimers.get((self.control.get("states") or {}).get("entriesAndDefaultValue"))
        if table is None:
            return False
        self._table = table
        changed = self._update_schedule()
        if self._schedule_check is not None:
            self._schedule_check()
        return changed

    def _update_schedule(self) -> bool:
        schedule = build_schedule(
            self._table, self._mode_list, self._values.get("mode"), self._every_mode, analog=self.analog
        )
        changed = schedule != self._schedule
        self._schedule = schedule
        return changed

    @callback
    def _handle_daytimers(self, daytimers: dict[str, dict]) -> None:
        """A new schedule from the Miniserver."""
        if self._take_table(daytimers):
            self.async_write_ha_state()

    async def event_handler(self, e) -> None:
        changed = False
        for uuid in self._state_names.keys() & e.data.keys():
            name, raw = self._state_names[uuid], e.data[uuid]
            if name == "modeList":
                self._mode_list = raw
                self._modes = {mode["id"]: mode["name"] for mode in parse_mode_list(raw)}
                changed = True
            elif name == "override":
                changed |= self._update_override(_number(raw))
            elif name in ("value", "mode", "resetActive", "needsActivation"):
                self._values[name] = _number(raw)
                changed = True
        if changed:
            self._update_schedule()
            value = self._values.get("value")
            if self.analog or value is None:
                self._attr_native_value = value
            else:
                self._attr_native_value = "on" if value else "off"
            self.async_schedule_update_ha_state()

    def _update_override(self, remaining: float | None) -> bool:
        """Turn the remaining seconds into an end time; True if that changed it.

        The Miniserver counts down every second. The end stays the same, so a
        running override does not write a new state each time.
        """
        first = "override" not in self._values
        self._values["override"] = remaining
        until = None
        if remaining is not None and remaining > 0:
            until = dt_util.utcnow() + timedelta(seconds=remaining)
            if self._override_until and abs(until - self._override_until) <= _OVERRIDE_TOLERANCE:
                return first
        changed = first or until != self._override_until
        self._override_until = until
        return changed

    def _flag(self, name: str) -> bool | None:
        value = self._values.get(name)
        return None if value is None else bool(value)

    def _mode_name(self, mode_id: int | None) -> str | None:
        """The block's own name for a mode, else the Miniserver's."""
        if mode_id in self._modes:
            return self._modes[mode_id]
        return next((mode["name"] for mode in self._every_mode if mode["id"] == mode_id), None)

    def _extra_attributes(self) -> dict[str, Any]:
        mode = self._values.get("mode")
        mode_id = None if mode is None else int(mode)
        attributes: dict[str, Any] = {
            "analog": self.analog,
            "mode_id": mode_id,
            "mode": self._mode_name(mode_id),
            "override_active": self._flag("override"),
            "override_until": (
                dt_util.as_local(self._override_until).isoformat(timespec="seconds") if self._override_until else None
            ),
            "reset_active": self._flag("resetActive"),
            "needs_activation": self._flag("needsActivation"),
        }
        if self._schedule is not None:
            attributes["schedule"] = self._schedule
        if not self.analog:
            text = self.details.get("text") or {}
            attributes["text_on"], attributes["text_off"] = text.get("on"), text.get("off")
            value = self._values.get("value")
            if value is not None:
                attributes["value_text"] = text.get("on" if value else "off")
        return attributes

    async def async_start_override(self, value: float, duration: timedelta) -> None:
        """Override the output with ``value`` for ``duration``."""
        if not self.analog and value not in (0, 1):
            raise ServiceValidationError(f"{self.entity_id} is digital, the value must be 0 or 1")
        number = f"{value:.10g}"
        self.send(f"startOverride/{number}/{int(duration.total_seconds())}")

    async def async_stop_override(self) -> None:
        self.send("stopOverride")

    async def async_activate(self) -> None:
        """Confirm an entry that needs activation, its value applies after that."""
        if "needsActivation" not in self._state_names.values():
            raise ServiceValidationError(f"{self.entity_id} has no entries that need activation")
        self.send("pulse")

    async def async_set_schedule(self, days: list[dict[str, Any]]) -> None:
        """Replace the entries of the operating modes in ``days``.

        Returns once the Miniserver reports the new schedule, so the next
        change starts from it. One at a time: each command carries all entries.
        """
        for entry in (entry for day in days for entry in day["entries"]):
            if self.analog != ("value" in entry):
                raise ServiceValidationError(
                    f"{self.entity_id} is analog, each entry needs a value"
                    if self.analog
                    else f"{self.entity_id} is digital, its entries have no value"
                )
        if self._schedule_lock is None:
            self._schedule_lock = asyncio.Lock()
        async with self._schedule_lock:
            if self._schedule is None:
                raise ServiceValidationError(f"{self.entity_id} has no schedule")
            before = self._table["entries"]
            # The weekdays always work, also while they have no entries.
            known = {*WEEKDAYS, *self._modes, *(entry["mode"] for entry in before)}
            for day in days:
                if day["mode"] not in known:
                    raise ServiceValidationError(f"{self.entity_id} does not use the operating mode {day['mode']}")
            entries = replace_days(self._table, days)
            if same_entries(entries, before, analog=self.analog):
                return
            # Not by the old one once more, e.g. after a reconnect.
            await self._store_schedule(
                set_command(entries, analog=self.analog),
                lambda: not same_entries(self._table["entries"], before, analog=self.analog),
            )
            stored = self._table["entries"]
            if not same_entries(entries, stored, analog=self.analog):
                _LOGGER.error(
                    "%s: the Miniserver stored another schedule than it was sent. Before: %s. Sent: %s. Stored: %s",
                    self.entity_id, before, entries, stored,
                )
                raise HomeAssistantError("The Miniserver stored another schedule than it was sent, see the log")


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneDaytimerSensor(control)] if (control.get("states") or {}).get("value") else []


CONTROLS = (ControlDef(types=("Daytimer",), platform=Platform.SENSOR, factory=_sensor),)
