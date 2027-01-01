# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Values and actions of the heating/cooling source controllers.

Loxone Config has two blocks, "HVAC Controller" (``details.ctype`` 510) and
"Heating and Cooling Controller" (487, formerly "Climate Controller"). A current
Miniserver reports both as ``ClimateControllerUS``, with the same states and
commands. The mode numbers were recorded in the Loxone web interface on 17.3:
0 off, 1 automatic, 2 heating, 3 cooling. The parameter of the second block is
documented as -1 to 2 in Loxone Config; that numbering is not used here. It
reports -1 until a mode is set for the first time, and refuses it as a command.
"""

from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.core import Event, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import EVENT, SENDDOMAIN
from .helpers import parse_loxone_state_code
from .irc_actions import LOXONE_EPOCH, UNTIL, _until_seconds

# Named as in ``loxone.set_operating_mode`` of the room controller.
MODES = {"off": 0, "auto": 1, "heating": 2, "cooling": 3}
_MODE_NAMES = {number: name for name, number in MODES.items()}

_OUTDOOR_TEMPERATURE_MODES = {
    0: "not_used",
    1: "average_past_48h",
    2: "expected_average_48h",
    3: "current",
}
_SERVICE_MODES = {0: "off", 1: "standby", 2: "heating", 3: "cooling", 4: "fan"}

NO_TEMPERATURE = -1000
# How long the Miniserver may take to answer a command.
REPLY_TIMEOUT = 10

# Values that logic in Loxone Config controls. The bits of the two limits follow
# the structure file specification; the Loxone web interface has them swapped.
_INPUT_MODE = 1 << 0
_PARAMETER_BITS = {
    "threshold": 1 << 1,
    "minimum_outdoor_temperature_cooling": 1 << 5,
    "maximum_outdoor_temperature_heating": 1 << 6,
}

ATTR_MINIMUM_COOLING = "minimum_cooling"
ATTR_MAXIMUM_HEATING = "maximum_heating"
# Field -> (state, attribute, command)
_LIMITS = {
    ATTR_MINIMUM_COOLING: (
        "minimumTempCooling", "minimum_outdoor_temperature_cooling", "setMinimumTempCooling",
    ),
    ATTR_MAXIMUM_HEATING: (
        "maximumTempHeating", "maximum_outdoor_temperature_heating", "setMaximumTempHeating",
    ),
}
# Wide enough for a Miniserver in Fahrenheit; keeps out NaN and infinity.
_TEMPERATURE = vol.All(vol.Coerce(float), vol.Range(min=-60, max=150))

# name -> (schema, method of ClimateControllerMixin)
ACTIONS: dict[str, tuple[Any, str]] = {
    "set_climate_controller_mode": (
        cv.make_entity_service_schema({vol.Required("mode"): vol.In(list(MODES))}),
        "set_controller_mode",
    ),
    "start_climate_controller_mode_timer": (
        cv.make_entity_service_schema(
            {
                vol.Required("mode"): vol.In(list(MODES)),
                vol.Required("until"): UNTIL,
                vol.Required("mode_after"): vol.In(list(MODES)),
            }
        ),
        "start_mode_timer",
    ),
    "stop_climate_controller_mode_timer": (
        cv.make_entity_service_schema({vol.Required("mode_after"): vol.In(list(MODES))}),
        "stop_mode_timer",
    ),
    "set_outdoor_temperature_limits": (
        vol.All(
            cv.make_entity_service_schema({vol.Optional(field): _TEMPERATURE for field in _LIMITS}),
            cv.has_at_least_one_key(*_LIMITS),
        ),
        "set_outdoor_temperature_limits",
    ),
}
_FIELDS = ("mode", "until", "mode_after", *_LIMITS)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def _timer(value: Any) -> str | None:
    """End of a timer (seconds since 2009 UTC, -1 without an end, 0 not running)."""
    seconds = _number(value)
    if seconds == -1:
        return "unlimited"
    if seconds is None or seconds <= 0:
        return None
    return (LOXONE_EPOCH + timedelta(seconds=seconds)).replace(tzinfo=dt_util.UTC).isoformat()


class ClimateControllerMixin:
    """The host class provides ``hass``, ``uuidAction``, ``_stateAttribUuids``
    and ``_stateAttribValues``."""

    details: dict[str, Any] = {}
    # uuidAction -> name of the room controllers in the structure file.
    room_controller_names: dict[str, str] = {}

    def _value(self, state: str) -> Any:
        return self._stateAttribValues.get(self._stateAttribUuids.get(state))

    def _controlled_by_logic(self) -> list[str]:
        """Attributes that Loxone logic sets, so a command cannot."""
        found = []
        if (parse_loxone_state_code(self.details.get("connectedInputs")) or 0) & _INPUT_MODE:
            found.append("operating_mode")
        parameters = parse_loxone_state_code(self.details.get("connectedParameters")) or 0
        found.extend(name for name, bit in _PARAMETER_BITS.items() if parameters & bit)
        return found

    def _room_controllers(self) -> list[dict[str, Any]] | None:
        rooms = self._value("controls")
        if isinstance(rooms, str):
            try:
                rooms = json.loads(rooms)
            except ValueError:
                return None
        if not isinstance(rooms, list):
            return None
        return [
            {
                "uuid": room["uuid"],
                "name": self.room_controller_names.get(room["uuid"]),
                "demand": room.get("demand", 0),
            }
            for room in rooms
            if isinstance(room, dict) and "uuid" in room
        ]

    def _controller_attributes(self) -> dict[str, Any]:
        """What the Miniserver reported so far; nothing is made up."""
        attrs: dict[str, Any] = {}
        mode = parse_loxone_state_code(self._value("mode"))
        if mode is not None:
            attrs["mode"] = mode
            attrs["operating_mode"] = _MODE_NAMES.get(mode)

        for name, state in (
            ("outdoor_temperature", "actualOutdoorTemp"),
            *((attribute, state) for state, attribute, _ in _LIMITS.values()),
            ("protection_temperature", "protectionTemp"),
        ):
            value = _number(self._value(state))
            if value is not None and value != NO_TEMPERATURE:
                attrs[name] = value

        # Also separate sensors, but those are disabled by default.
        for name, state in (
            ("heat_demand_percent", "demandHeat"),
            ("cool_demand_percent", "demandCool"),
            ("threshold", "threshold"),
        ):
            value = _number(self._value(state))
            if value is not None and 0 <= value <= 100:
                attrs[name] = value

        for name, state, texts in (
            ("outdoor_temperature_mode", "outdoorTempMode", _OUTDOOR_TEMPERATURE_MODES),
            ("service_mode", "serviceMode", _SERVICE_MODES),
        ):
            code = parse_loxone_state_code(self._value(state))
            if code is not None:
                attrs[name] = texts.get(code, f"unknown_{code}")

        for name, state in (("fan", "fan"), ("emergency_heating", "emergencyOverride")):
            value = _number(self._value(state))
            if value is not None:
                attrs[name] = value != 0

        for name, state in (
            ("mode_timer_until", "modeTimerUntil"),
            ("fan_timer_until", "fanTimerUntil"),
            ("emergency_heating_timer_until", "emergencyTimerUntil"),
        ):
            if (until := _timer(self._value(state))) is not None:
                attrs[name] = until

        if (rooms := self._room_controllers()) is not None:
            attrs["room_controllers"] = rooms

        for name, detail in (
            ("capabilities", "capabilities"),
            ("connected_inputs", "connectedInputs"),
            ("connected_parameters", "connectedParameters"),
        ):
            if detail in self.details:
                attrs[name] = self.details[detail]
        if "mode" in self._stateAttribUuids:
            attrs["controlled_by_logic"] = self._controlled_by_logic()
        return attrs

    def _require(self, state: str, attribute: str) -> None:
        if state not in self._stateAttribUuids:
            raise ServiceValidationError(f"{self.entity_id} does not report {attribute}")
        if attribute in self._controlled_by_logic():
            raise ServiceValidationError(
                f"{attribute} of {self.entity_id} is set by logic in Loxone Config"
            )

    def _require_mode_timer(self) -> None:
        self._require("modeTimerUntil", "mode_timer_until")
        self._require("mode", "operating_mode")

    async def _send_command(self, value: str) -> None:
        """Send a command and wait for the answer, as the Miniserver may refuse it."""
        reply: asyncio.Future[Any] = asyncio.get_running_loop().create_future()

        @callback
        def _answered(event: Event) -> None:
            control = str(event.data.get("control", ""))
            if control.endswith(f"/{self.uuidAction}/{value}") and not reply.done():
                reply.set_result(event.data.get("Code"))

        stop_listening = self.hass.bus.async_listen(EVENT, _answered)
        try:
            self.hass.bus.async_fire(SENDDOMAIN, {"uuid": self.uuidAction, "value": value})
            async with asyncio.timeout(REPLY_TIMEOUT):
                code = await reply
        except TimeoutError as err:
            raise HomeAssistantError(f"The Miniserver did not answer {value}") from err
        finally:
            stop_listening()
        if str(code) != "200":
            raise HomeAssistantError(f"The Miniserver refused {value} (code {code})")

    async def set_controller_mode(self, mode: str) -> None:
        """Off, automatic, heating only or cooling only."""
        self._require("mode", "operating_mode")
        await self._send_command(f"setMode/{MODES[mode]}")

    async def start_mode_timer(self, mode: str, until: datetime, mode_after: str) -> None:
        """``mode`` until the given time, then ``mode_after``."""
        self._require_mode_timer()
        await self._send_command(
            f"startmodetimer/{MODES[mode]}/{_until_seconds(until)}/{MODES[mode_after]}"
        )

    async def stop_mode_timer(self, mode_after: str) -> None:
        """End a running timer now and change to ``mode_after``."""
        self._require_mode_timer()
        # An end of 0 stops the timer, but the Miniserver ignores the modes sent with
        # it: the Heating and Cooling Controller changes to the one given at the
        # start, the HVAC Controller keeps its mode. So set the mode afterwards.
        number = MODES[mode_after]
        await self._send_command(f"startmodetimer/{number}/0/{number}")
        await self._send_command(f"setMode/{number}")

    async def set_outdoor_temperature_limits(self, **limits: float) -> None:
        """Outdoor temperatures below which not to cool, above which not to heat."""
        # All checks first: either every limit is sent or none.
        for field in limits:
            state, attribute, _ = _LIMITS[field]
            self._require(state, attribute)
        protection = _number(self._value("protectionTemp"))
        cooling = limits.get(ATTR_MINIMUM_COOLING)
        if protection is not None and cooling is not None and cooling < protection:
            raise ServiceValidationError(
                f"The outdoor temperature limit for cooling of {self.entity_id} must be "
                f"at least the protection temperature {protection}"
            )
        for field, value in limits.items():
            await self._send_command(f"{_LIMITS[field][2]}/{value:.6f}")


async def async_handle_action(entity: Any, call: Any, method: str) -> None:
    """Entity service handler. Registered for the whole sensor platform, so
    other sensors get a clear error instead of a missing method.

    Only if they were named, though: a device or area as the target also
    includes the percentage sensors of the same controller.
    """
    if not isinstance(entity, ClimateControllerMixin):
        if entity.entity_id not in (call.data.get("entity_id") or ()):
            return
        raise ServiceValidationError(
            f"{entity.entity_id} is not a Loxone heating and cooling or HVAC controller"
        )
    await getattr(entity, method)(
        **{name: call.data[name] for name in _FIELDS if name in call.data}
    )
