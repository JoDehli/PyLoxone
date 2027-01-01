# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""AlarmClock (structure file spec V17, p. 30).

The only entity is a sensor with the time of the next alarm; everything else
is an attribute. The commands are entity services, see ``ACTIONS`` (registered
in ``sensor.py``): ``snooze``, ``dismiss``, ``entryList/put/...``,
``setRingDuration/{s}``, ``setPrepDuration/{s}``, ``setSnoozeDuration/{s}``,
``setWakeAlarmSound/{id}``, ``setWakeAlarmVolume/{n}`` and
``setWakeAlarmSlopingOn/{0|1}``.

Follows the specification and what the Loxone app 17.3 sends, not checked on a
Miniserver yet.
Based on the work of janvrska in PR #559.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
from datetime import datetime, time, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from ..const import (SERVICE_ALARM_CLOCK_DISMISS,
                     SERVICE_ALARM_CLOCK_SET_ENTRY,
                     SERVICE_ALARM_CLOCK_SET_OPTIONS,
                     SERVICE_ALARM_CLOCK_SNOOZE, SUPPORT_ALARM_CLOCK)
from ..helpers import get_datetime_from_loxone
from ..irc_actions import StoreScheduleMixin
from .base import ControlDef, ControlEntity, SetupContext

_LOGGER = logging.getLogger(__name__)

# The remaining seconds arrive again and again. The end is only moved if it
# differs by more than this, so a late message does not count as a change.
_END_TOLERANCE = timedelta(seconds=3)

_FLAGS = {"isEnabled": "enabled", "isAlarmActive": "ringing", "confirmationNeeded": "confirmation_needed"}
_DURATIONS = {
    "ringDuration": "ring_duration",
    "prepareDuration": "prepare_duration",
    "snoozeDuration": "snooze_duration",
}
_COUNTDOWNS = {"ringingTime": "ringing_until", "snoozeTime": "snooze_until"}

# Option -> (state it belongs to, detail that is true if the logic sets it, command).
_OPTIONS: dict[str, tuple[str, str | None, str]] = {
    "ring_duration": ("ringDuration", None, "setRingDuration"),
    "prepare_duration": ("prepareDuration", None, "setPrepDuration"),
    "snooze_duration": ("snoozeDuration", "snoozeDurationConnected", "setSnoozeDuration"),
    "wake_sound": ("wakeAlarmSoundSettings", "wakeAlarmSoundConnected", "setWakeAlarmSound"),
    "wake_volume": ("wakeAlarmSoundSettings", "wakeAlarmVolumeConnected", "setWakeAlarmVolume"),
    "wake_volume_rising": ("wakeAlarmSoundSettings", "wakeAlarmSlopingConnected", "setWakeAlarmSlopingOn"),
}

# The characters the Loxone app allows in the name of an alarm.
_NAME = re.compile(
    r"""[ \w\u0400-\u04FF\u0600-\u06FF\u4e00-\u9eff\u00C4-\u02DF&':!@#$%^*_~";.\-\\+,()]+\Z""", re.ASCII
)


def _duration(minimum: int) -> vol.All:
    return vol.All(cv.time_period, vol.Range(min=timedelta(seconds=minimum)))


# name -> (schema, method of LoxoneAlarmClockSensor)
ACTIONS: dict[str, tuple[dict, str]] = {
    SERVICE_ALARM_CLOCK_SNOOZE: ({}, "async_snooze"),
    SERVICE_ALARM_CLOCK_DISMISS: ({}, "async_dismiss"),
    SERVICE_ALARM_CLOCK_SET_ENTRY: (
        {
            vol.Required("entry"): cv.string,
            vol.Optional("active"): cv.boolean,
            vol.Optional("time"): cv.time,
            vol.Optional("name"): vol.All(cv.string, vol.Match(_NAME, msg="has a character Loxone does not allow")),
            vol.Optional("modes"): vol.All(cv.ensure_list, [vol.Coerce(int)], vol.Length(min=1)),
            vol.Optional("daily"): cv.boolean,
        },
        "async_set_entry",
    ),
    SERVICE_ALARM_CLOCK_SET_OPTIONS: (
        {
            vol.Optional("ring_duration"): _duration(1),
            vol.Optional("prepare_duration"): _duration(0),
            vol.Optional("snooze_duration"): _duration(60),
            vol.Optional("wake_sound"): cv.string,
            vol.Optional("wake_volume"): vol.All(vol.Coerce(int), vol.Range(min=5, max=100)),  # as in the Loxone app
            vol.Optional("wake_volume_rising"): cv.boolean,
        },
        "async_set_options",
    ),
}


def _number(value: Any) -> float | None:
    """A finite number, or None for anything that is not one."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _json_object(raw: Any) -> dict[str, Any]:
    """The JSON object in a text state; empty if it is not one."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    return raw if isinstance(raw, dict) else {}


def _parse_entries(raw: Any) -> dict[str, dict[str, Any]]:
    """Entry ID -> entry, with the names of the ``entries`` attribute."""
    entries = {}
    for entry_id, entry in _json_object(raw).items():
        if not isinstance(entry, dict):
            continue
        seconds = int(_number(entry.get("alarmTime")) or 0) % 86400
        parsed = {
            "id": str(entry_id),
            "name": str(entry.get("name", "")),
            "active": bool(entry.get("isActive")),
            "time": time(seconds // 3600, seconds // 60 % 60, seconds % 60).isoformat(),
        }
        # An entry of a Touch Nightlight rings once or daily, others by operating mode.
        if entry.get("nightLight"):
            parsed["daily"] = bool(entry.get("daily"))
        else:
            parsed["modes"] = sorted(int(mode) for mode in entry.get("modes") or [])
        entries[parsed["id"]] = parsed
    return entries


def put_command(entry: dict[str, Any]) -> str:
    """``entryList/put/...`` for an entry of the ``entries`` attribute.

    It replaces the whole entry, so all of it is sent. The Loxone app sends the
    name as it is, too, without URL encoding.
    """
    at = time.fromisoformat(entry["time"])
    seconds = at.hour * 3600 + at.minute * 60 + at.second
    last = int(entry["daily"]) if "daily" in entry else ",".join(str(mode) for mode in entry["modes"])
    return f"entryList/put/{entry['id']}/{entry['name']}/{seconds}/{int(entry['active'])}/{last}"


class LoxoneAlarmClockSensor(StoreScheduleMixin, ControlEntity, SensorEntity):
    """The next alarm, with the entries and settings as attributes."""

    _attr_translation_key = "alarm_clock"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_supported_features = SUPPORT_ALARM_CLOCK
    # Rarely change and can be long: no need to keep them with every state.
    _unrecorded_attributes = frozenset({"entries", "wake_sounds"})

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:alarm")
        self._states = control.get("states") or {}
        self._state_names = {uuid: name for name, uuid in self._states.items() if isinstance(uuid, str)}
        self._values: dict[str, float | None] = {}
        self._ends: dict[str, datetime | None] = {}
        # None until the Miniserver has sent them.
        self._entries: dict[str, dict[str, Any]] | None = None
        self._sound: dict[str, Any] = {}
        self._sounds = {
            str(sound["id"]): str(sound.get("name", sound["id"]))
            for sound in self.details.get("wakeAlarmSounds") or []
            if isinstance(sound, dict) and "id" in sound
        }
        self._attr_native_value = None

    async def event_handler(self, e) -> None:
        changed = False
        for uuid in self._state_names.keys() & e.data.keys():
            name, raw = self._state_names[uuid], e.data[uuid]
            if name == "entryList":
                self._entries = _parse_entries(raw)
                changed = True
            elif name == "wakeAlarmSoundSettings":
                self._sound = _json_object(raw)
                changed = True
            elif name in _COUNTDOWNS:
                changed |= self._update_end(name, _number(raw))
            elif name in _FLAGS or name in _DURATIONS or name in ("nextEntry", "nextEntryTime", "currentEntry"):
                self._values[name] = _number(raw)
                changed = True
        if not changed:
            return
        self._attr_native_value = self._next_alarm()
        if self._schedule_check is not None:
            self._schedule_check()
        self.async_schedule_update_ha_state()

    def _next_alarm(self) -> datetime | None:
        seconds = self._values.get("nextEntryTime")
        if not seconds or seconds < 0 or self._values.get("nextEntry") == -1:
            return None
        # Counted from 2009 in UTC, the Loxone app does the same.
        # ``alarmTime`` of an entry is the local time of day instead.
        return get_datetime_from_loxone(seconds * 1000)

    def _update_end(self, name: str, remaining: float | None) -> bool:
        """Turn remaining seconds into an end time; True if that changed it.

        The end stays the same during a countdown, so it does not write a new
        state every second.
        """
        end, before = None, self._ends.get(name)
        if remaining is not None and remaining > 0:
            end = dt_util.utcnow() + timedelta(seconds=remaining)
            if before and abs(end - before) <= _END_TOLERANCE:
                return False
        self._ends[name] = end
        return end != before

    def _entry_name(self, state: str) -> str | None:
        number = self._values.get(state)
        if number is None or number < 0:
            return None
        return (self._entries or {}).get(str(int(number)), {}).get("name")

    def _extra_attributes(self) -> dict[str, Any]:
        """Only what the control has: older Miniservers miss some states."""
        attributes: dict[str, Any] = {}
        for state, name in _FLAGS.items():
            if state in self._states:
                value = self._values.get(state)
                attributes[name] = None if value is None else bool(value)
        for state, name in _COUNTDOWNS.items():
            if state in self._states:
                end = self._ends.get(state)
                # While it snoozes, it does not ring.
                if state == "ringingTime" and (
                    not self._values.get("isAlarmActive") or self._ends.get("snoozeTime")
                ):
                    end = None
                attributes[name] = dt_util.as_local(end).isoformat(timespec="seconds") if end else None
        attributes["next_entry"] = self._entry_name("nextEntry")
        attributes["current_entry"] = self._entry_name("currentEntry")
        for state, name in _DURATIONS.items():
            if state in self._states:
                attributes[name] = self._values.get(state)
        if "wakeAlarmSoundSettings" in self._states:
            sound, rising = self._sound.get("sound"), self._sound.get("isSloping")
            attributes["wake_sound"] = None if sound is None else self._sounds.get(str(sound))
            attributes["wake_volume"] = self._sound.get("volume")
            attributes["wake_volume_rising"] = None if rising is None else bool(rising)
            attributes["wake_sounds"] = list(self._sounds.values())
        attributes["entries"] = None if self._entries is None else list(self._entries.values())
        return attributes

    async def async_snooze(self) -> None:
        self.send("snooze")

    async def async_dismiss(self) -> None:
        self.send("dismiss")

    async def async_set_entry(self, entry: str, **changes: Any) -> None:
        """Change an existing entry; what is not given stays as it is.

        Returns once the Miniserver reports the change, so the next one starts
        from it. One at a time: the command always carries the whole entry.
        """
        if not changes:
            raise ServiceValidationError("Nothing to change: give active, time, name, modes or daily")
        if self._schedule_lock is None:
            self._schedule_lock = asyncio.Lock()
        async with self._schedule_lock:
            # An unknown ID would create a new entry.
            before = (self._entries or {}).get(entry)
            if before is None:
                raise ServiceValidationError(f"{self.entity_id} has no entry with the ID {entry}")
            for key in ("modes", "daily"):
                if key in changes and key not in before:
                    raise ServiceValidationError(f"The entry {entry} of {self.entity_id} does not use {key}")
            wanted = {**before, **changes}
            if "/" in wanted["name"]:
                # It would end the argument, and the rest be read as time and state.
                raise ServiceValidationError(f"The entry {entry} has a slash in its name, rename it first")
            if "time" in changes:
                wanted["time"] = changes["time"].replace(microsecond=0).isoformat()
            if "modes" in changes:
                wanted["modes"] = sorted(set(changes["modes"]))
            if wanted == before:
                return
            await self._store_schedule(put_command(wanted), lambda: self._entries.get(entry) != before)
            stored = self._entries.get(entry)
            if stored != wanted:
                _LOGGER.error(
                    "%s: the Miniserver stored another entry than it was sent. Before: %s. Sent: %s. Stored: %s",
                    self.entity_id, before, wanted, stored,
                )
                raise HomeAssistantError("The Miniserver stored another entry than it was sent, see the log")

    async def async_set_options(self, **options: Any) -> None:
        """Change durations and wake sound. Checks everything before it sends."""
        if not options:
            raise ServiceValidationError("Nothing to change: give at least one option")
        commands = []
        for name, value in options.items():
            state, connected, command = _OPTIONS[name]
            if state not in self._states:
                raise ServiceValidationError(f"{self.entity_id} has no {name}")
            if connected and self.details.get(connected):
                raise ServiceValidationError(f"{name} of {self.entity_id} is set by the logic in Loxone Config")
            if isinstance(value, timedelta):
                value = int(value.total_seconds())
            elif name == "wake_sound":
                sound = next((key for key, label in self._sounds.items() if label == value), None)
                if sound is None:
                    raise ServiceValidationError(f"{self.entity_id} has no wake sound '{value}', see wake_sounds")
                value = sound
            commands.append(f"{command}/{int(value)}")
        for command in commands:
            self.send(command)


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneAlarmClockSensor(control)]


CONTROLS = (ControlDef(types=("AlarmClock",), platform=Platform.SENSOR, factory=_sensor),)
