# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Actions of the Intelligent Room Controller V2 (``IRoomControllerV2``).

Each action sends the command the Loxone web interface sends for the same
step, so the caller (the Lovelace card, an automation, a voice bridge) does
not need to know Loxone's command syntax. The commands and their arguments
were checked against a Miniserver; see ``docs/``.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import math
from collections.abc import Callable
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.core import Event, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import EVENT, SENDDOMAIN
from .irc_schedule import DAYS_SCHEMA, MODES_SCHEMA, WEEKDAYS, modes_command, replace_days, same_entries, set_command

_LOGGER = logging.getLogger(__name__)

LOXONE_EPOCH = datetime(2009, 1, 1)  # naive, UTC based
# ``override/3/...``: the manual override timer ("fixed setpoint" of an automatic mode).
IRC_OVERRIDE_MANUAL_MODE_ID = 3

# ``override/{id}/...`` ids of the timed temperature modes (= activeMode).
TEMPERATURE_MODES = {"eco": 0, "comfort": 1, "building_protection": 2}

# Setting -> command. The argument is the new value; for the eco settings it
# is the offset from the comfort temperature, for all others the temperature.
TEMPERATURE_SETTINGS = {
    "comfort_heating": "setComfortTemperature",
    "comfort_cooling": "setComfortTemperatureCool",
    "eco_heating_offset": "setAbsentMinTemperature",
    "eco_cooling_offset": "setAbsentMaxTemperature",
    # Not in the structure file, but accepted by the Miniserver.
    "frost_protection": "setecoplusmintemperature",
    "heat_protection": "setecoplusmaxtemperature",
}
# The Miniserver does not accept (and Loxone disables) a smaller eco offset.
MIN_ECO_OFFSET = 0.5
MAX_STEP = 5.0
# How long the Miniserver may take to report a schedule it was sent.
SCHEDULE_TIMEOUT = 10

# Operating modes: 0-2 automatic (heat and cool / heat / cool), 3-5 the manual
# counterparts, -1 off.
OFF = -1
MANUAL_FROM = 3
# ``setOperatingMode/{n}`` of the modes the web interface offers: automatic heating
# and cooling, heating only, cooling only, off.
OPERATING_MODES = {"auto": 0, "heating": 1, "cooling": 2, "off": OFF}


def _until_seconds(until: datetime) -> int:
    """``until`` as the Miniserver wants it: seconds since 2009-01-01 UTC."""
    utc = dt_util.as_utc(until).replace(tzinfo=None)
    return int((utc - LOXONE_EPOCH).total_seconds())


def _future(until: datetime) -> datetime:
    if dt_util.as_utc(until) <= dt_util.utcnow():
        raise vol.Invalid("The end time must be in the future")
    return until


UNTIL = vol.All(cv.datetime, _future)

# name -> (schema, method of LoxoneRoomControllerV2)
ACTIONS: dict[str, tuple[dict, str]] = {
    "set_temperature_mode": (
        {
            vol.Required("mode"): vol.In(list(TEMPERATURE_MODES)),
            vol.Required("until"): UNTIL,
        },
        "set_temperature_mode",
    ),
    "set_override_end": ({vol.Required("until"): UNTIL}, "set_override_end"),
    "set_fixed_setpoint": (
        {
            vol.Required("temperature"): vol.Coerce(float),
            vol.Optional("until"): UNTIL,
        },
        "set_fixed_setpoint",
    ),
    "set_operating_mode": (
        {vol.Required("mode"): vol.In(list(OPERATING_MODES))},
        "set_operating_mode",
    ),
    "return_to_schedule": ({}, "return_to_schedule"),
    "step_temperature": (
        {
            vol.Required("step"): vol.All(
                vol.Coerce(float), vol.Range(min=-MAX_STEP, max=MAX_STEP)
            )
        },
        "step_temperature",
    ),
    "set_temperature_setting": (
        {
            vol.Required("setting"): vol.In(list(TEMPERATURE_SETTINGS)),
            vol.Required("value"): vol.Coerce(float),
        },
        "set_temperature_setting",
    ),
    "set_schedule": ({vol.Required("days"): DAYS_SCHEMA}, "async_set_schedule"),
    "set_schedule_modes": ({vol.Required("modes"): MODES_SCHEMA}, "async_set_schedule_modes"),
}


class StoreScheduleMixin:
    """Stores a schedule; the host class provides ``hass`` and ``uuidAction``
    and calls ``_schedule_check`` when the Miniserver reports a new schedule."""

    _schedule_lock: asyncio.Lock | None = None
    _schedule_check: Callable[[], None] | None = None

    async def _store_schedule(self, command: str, stored: Callable[[], bool]) -> None:
        """Send a command and wait until the reported schedule is ``stored``."""
        done = asyncio.get_running_loop().create_future()

        def _check() -> None:
            if not done.done() and stored():
                done.set_result(None)

        @callback
        def _refused(event: Event) -> None:
            """The reply to the command, which has a code."""
            control = str(event.data.get("control", ""))
            code = event.data.get("Code", 200)
            name = command.split("/")[0]
            if code != 200 and f"/{self.uuidAction}/{name}/" in control and not done.done():
                done.set_exception(
                    HomeAssistantError(
                        f"The Miniserver refused the new schedule (code {code}). The Loxone "
                        "user may lack the right to change operating times"
                    )
                )

        self._schedule_check = _check
        stop_listening = self.hass.bus.async_listen(EVENT, _refused)
        try:
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=command))
            async with asyncio.timeout(SCHEDULE_TIMEOUT):
                await done
        except TimeoutError as err:
            raise HomeAssistantError(
                "The Miniserver did not confirm the new schedule. The Loxone "
                "user may lack the right to change operating times"
            ) from err
        finally:
            stop_listening()
            self._schedule_check = None


class RoomControllerActionsMixin(StoreScheduleMixin):
    """The actions; the host class provides ``hass``, ``uuidAction``,
    ``operating_mode``, ``get_state_value`` and the temperature limits."""

    def _send_command(self, value: str) -> None:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))

    def _operating_number(self) -> int:
        return self.operating_mode.value[0]

    def _require_automatic(self, what: str) -> None:
        """Timed modes need a schedule to return to, so an automatic mode."""
        if not 0 <= self._operating_number() < MANUAL_FROM:
            raise ServiceValidationError(
                f"{self.entity_id} is not in an automatic operating mode; "
                f"{what} needs a schedule to return to"
            )

    def _check_temperature(self, temperature: float) -> None:
        if not self.min_temp <= temperature <= self.max_temp:
            raise ServiceValidationError(
                f"Temperature {temperature} is outside {self.min_temp}-{self.max_temp}"
            )

    def set_temperature_mode(self, mode: str, until: datetime) -> None:
        """Comfort, eco or building protection until ``until``.

        ``override/{id}/{until}/NaN``: the last argument is the temperature
        of a fixed setpoint, which these modes do not have (the web
        interface sends NaN, too).
        """
        self._require_automatic("a temperature mode")
        self._send_command(
            f"override/{TEMPERATURE_MODES[mode]}/{_until_seconds(until)}/NaN"
        )
        self.schedule_update_ha_state()

    def set_override_end(self, until: datetime) -> None:
        """New end for the running override: the same override, started again."""
        if self._override_until_local() is None:
            raise ServiceValidationError(
                f"{self.entity_id} has no running override with an end time"
            )
        active = int(self.get_state_value("activeMode"))
        if active >= 256:
            # A fixed setpoint carries its temperature in the id.
            temperature = f"{(active // 256) / 10:.6f}"
        elif active == IRC_OVERRIDE_MANUAL_MODE_ID:
            # NOT CHECKED on a Miniserver: keep the temperature it holds.
            target = self.get_state_value("tempTarget")
            if target is None:
                raise ServiceValidationError("The temperature of the override is unknown")
            temperature = f"{target:.6f}"
        else:
            temperature = "NaN"
        self._send_command(f"override/{active}/{_until_seconds(until)}/{temperature}")
        self.schedule_update_ha_state()

    def set_fixed_setpoint(self, temperature: float, until: datetime | None = None) -> None:
        """Fixed target temperature until ``until``, or unlimited without it."""
        self._check_temperature(temperature)
        operating = self._operating_number()
        if operating == OFF:
            raise ServiceValidationError(f"{self.entity_id} is off")
        if until is None:
            # Unlimited is not an override but the manual operating mode.
            if operating < MANUAL_FROM:
                self._send_command(f"setOperatingMode/{operating % 3 + MANUAL_FROM}")
            self._send_command(f"setManualTemperature/{temperature:.6f}")
        else:
            self._require_automatic("a fixed setpoint with an end time")
            heat = operating not in (2, 5)
            cool = operating not in (1, 4)
            code = (
                math.floor(temperature * 10 + 0.5) * 256
                + 16
                + (32 if heat else 0)
                + (64 if cool else 0)
            )
            self._send_command(
                f"override/{code}/{_until_seconds(until)}/{temperature:.6f}"
            )
        self.schedule_update_ha_state()

    def set_operating_mode(self, mode: str) -> None:
        """Automatic heating and cooling, heating, cooling or off."""
        self._send_command(f"setOperatingMode/{OPERATING_MODES[mode]}")
        self.schedule_update_ha_state()

    def return_to_schedule(self) -> None:
        """Back to the schedule: ends the override, or leaves the manual mode."""
        if self._operating_number() >= MANUAL_FROM:
            self._send_command("setOperatingMode/0")
        else:
            self._send_command("stopOverride")
        self.schedule_update_ha_state()

    def step_temperature(self, step: float) -> None:
        """Raise or lower the target temperature by ``step``, as -/+ in the app."""
        if step == 0:
            raise ServiceValidationError("The step must not be 0")
        if self._operating_number() == OFF:
            raise ServiceValidationError(f"{self.entity_id} is off")
        direction = "increase" if step > 0 else "decrease"
        self._send_command(f"{direction}temperature/{abs(step):.6f}")
        self.schedule_update_ha_state()

    def set_temperature_setting(self, setting: str, value: float) -> None:
        """One of the six stored temperatures of the room controller."""
        if setting.startswith("eco") and value < MIN_ECO_OFFSET:
            raise ServiceValidationError(
                f"The eco offset must be at least {MIN_ECO_OFFSET}"
            )
        self._send_command(f"{TEMPERATURE_SETTINGS[setting]}/{value:.6f}")
        self.schedule_update_ha_state()

    async def async_set_schedule(self, days: list[dict[str, Any]]) -> None:
        """Replace the schedule of the operating modes in ``days``.

        A mode the room does not use yet is added to it first.

        Returns once the Miniserver reports the new schedule, so the next
        change starts from it. One at a time: each command carries the
        whole schedule.
        """
        if self._schedule_lock is None:
            self._schedule_lock = asyncio.Lock()
        async with self._schedule_lock:
            if self._schedule is None:
                raise ServiceValidationError(f"{self.entity_id} has no schedule")
            table = self._schedule_table()
            modes = [mode["id"] for mode in self._schedule["modes"]]
            other = {mode["id"] for mode in self._schedule["other_modes"]} if modes else set()
            known = {*modes, *(entry["mode"] for entry in table["entries"])}
            for day in days:
                if day["mode"] not in known | other:
                    raise ServiceValidationError(
                        f"{self.entity_id} has no operating mode {day['mode']}"
                    )
                for entry in day["entries"]:
                    if "temperature" in entry:
                        self._check_temperature(entry["temperature"])
            added = [day["mode"] for day in days if day["mode"] not in known]
            if added:
                # First, so with the highest priority, as Loxone's own app does.
                await self._store_schedule(
                    modes_command([*added, *modes]),
                    lambda: {mode["id"] for mode in self._schedule["modes"]}.issuperset(added),
                )
                table = self._schedule_table()
            entries = replace_days(table, days)
            if same_entries(entries, table["entries"]):
                return
            # Not by the old one once more, e.g. after a reconnect.
            await self._store_schedule(
                set_command(entries),
                lambda: not same_entries(self._schedule_table()["entries"], table["entries"]),
            )
            stored = self._schedule_table()
            if not same_entries(entries, stored["entries"]):
                _LOGGER.error(
                    "%s: the Miniserver stored another schedule than it was sent. "
                    "Before: %s. Sent: %s. Stored: %s",
                    self.entity_id, table["entries"], entries, stored["entries"],
                )
                raise HomeAssistantError(
                    "The Miniserver stored another schedule than it was sent, see the log"
                )

    async def async_set_schedule_modes(self, modes: list[int]) -> None:
        """Set the operating modes beside the weekdays, highest priority first.

        A mode that is left out goes, with its entries.
        """
        if self._schedule_lock is None:
            self._schedule_lock = asyncio.Lock()
        async with self._schedule_lock:
            if self._schedule is None or not self._schedule["modes"]:
                raise ServiceValidationError(f"{self.entity_id} has no schedule")
            table = self._schedule_table()
            before = [mode["id"] for mode in self._schedule["modes"]]
            known = {*before, *(mode["id"] for mode in self._schedule["other_modes"])}
            known |= {entry["mode"] for entry in table["entries"]}
            for mode in modes:
                if mode not in known:
                    raise ServiceValidationError(f"{self.entity_id} has no operating mode {mode}")
            after = [*modes, *(mode for mode in before if mode in WEEKDAYS)]
            if after != before:
                await self._store_schedule(
                    modes_command(after),
                    lambda: [mode["id"] for mode in self._schedule["modes"]] == after,
                )
                table = self._schedule_table()
            entries = [e for e in table["entries"] if e["mode"] in modes or e["mode"] in WEEKDAYS]
            if len(entries) != len(table["entries"]):
                await self._store_schedule(
                    set_command(entries),
                    lambda: same_entries(self._schedule_table()["entries"], entries),
                )

    def _schedule_table(self) -> dict[str, Any]:
        """The entries as the Miniserver sent them."""
        return self._schedule_values[self._schedule_states["entriesAndDefaultValue"]]


async def async_handle_action(entity: Any, call, method: str, fields: list[str]) -> None:
    """Entity service handler. Registered for the whole climate platform, so
    other climate entities get a clear error instead of a missing method."""
    if not isinstance(entity, RoomControllerActionsMixin):
        raise ServiceValidationError(
            f"{entity.entity_id} is not a Loxone Intelligent Room Controller V2"
        )
    result = getattr(entity, method)(
        **{name: call.data[name] for name in fields if name in call.data}
    )
    if inspect.isawaitable(result):
        await result
