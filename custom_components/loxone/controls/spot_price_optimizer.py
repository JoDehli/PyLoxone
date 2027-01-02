# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""SpotPriceOptimizer (structure file spec V17, p. 123).

The only entity is a sensor with the current price; everything else is in the
attributes. ``start`` and ``cancel`` are entity services, see ``ACTIONS``
(registered in ``sensor.py``). The prices to come are only sent on request, by
the action ``loxone.get_price_forecast`` (``async_get_price_forecast``).

The specification does not have the state ``currentPriceCategory``; its values
are those of the Loxone app 17.3. As in the app, a cycle runs while
``cycleFrom`` and ``cycleUntil`` are set; ``active`` only tells whether the
output is on now.

Follows the specification and the Loxone app, not checked on a Miniserver yet.
Based on the work of cabeljunky in PR #636.
"""

from __future__ import annotations

import math
import re
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from ..const import SERVICE_CANCEL_PRICE_CYCLE, SERVICE_START_PRICE_CYCLE, SUPPORT_SPOT_PRICE
from ..helpers import LOXONE_EPOCH, clean_unit
from .base import ControlDef, ControlEntity, SetupContext

TYPE = "SpotPriceOptimizer"

HOURS = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False))

# name -> (schema, method of LoxoneSpotPriceSensor)
ACTIONS: dict[str, tuple[dict, str]] = {
    SERVICE_START_PRICE_CYCLE: (
        {vol.Optional("demand"): HOURS, vol.Optional("period"): HOURS},
        "async_start_cycle",
    ),
    SERVICE_CANCEL_PRICE_CYCLE: ({}, "async_cancel_cycle"),
}

_PRICE_LEVELS = {1: "very_low", 2: "low", 3: "high", 4: "very_high"}
# state -> attribute
_NUMBERS = {
    "demand": "demand",
    "period": "period",
    "minRuntime": "minimum_runtime",
    "manualMax": "maximum_price",
    # Only for noticing new prices: the specification does not tell its unit.
    "forecastsTimestamp": "forecast_timestamp",
}
_TIMES = {"cycleFrom": "cycle_from", "cycleUntil": "cycle_until"}
# detail -> attribute
_DETAILS = {
    "demandByLogic": "demand_by_logic",
    "periodByLogic": "period_by_logic",
    "minRuntimeByLogic": "minimum_runtime_by_logic",
    "hasAutomation": "has_automation",
}


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _unit(details: dict) -> str | None:
    return clean_unit(details.get("format") or "") or None


class LoxoneSpotPriceSensor(ControlEntity, SensorEntity):
    """The current price, with the automation as attributes."""

    _attr_translation_key = "spot_price_optimizer"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_supported_features = SUPPORT_SPOT_PRICE

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:cash-clock")
        self._attr_native_unit_of_measurement = _unit(self.details)
        if decimals := re.search(r"%\.(\d)f", self.details.get("format") or ""):
            self._attr_suggested_display_precision = int(decimals.group(1))
        self._states = control.get("states") or {}
        self._state_names = {
            self._states[name]: name
            for name in ("current", "active", "currentPriceCategory", *_NUMBERS, *_TIMES)
            if self._states.get(name)
        }
        self._values: dict[str, float] = {}

    @property
    def native_value(self) -> float | None:
        return self._values.get("current")

    async def event_handler(self, e) -> None:
        received = {
            self._state_names[uuid]: value
            for uuid in self._state_names.keys() & e.data.keys()
            if (value := _number(e.data[uuid])) is not None
        }
        if received:
            self._values.update(received)
            self.async_schedule_update_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        values = self._values
        attributes: dict[str, Any] = {}
        if "active" in self._states:
            attributes["active"] = bool(values["active"]) if "active" in values else None
        if "currentPriceCategory" in self._states:
            attributes["price_level"] = _PRICE_LEVELS.get(values.get("currentPriceCategory"))
        if _TIMES.keys() <= self._states.keys():
            known = _TIMES.keys() <= values.keys()
            attributes["cycle_running"] = all(values[name] > 0 for name in _TIMES) if known else None
        for state, name in _TIMES.items():
            if state in self._states:
                # 0 while no cycle runs.
                seconds = values.get(state) or 0
                attributes[name] = (
                    dt_util.as_local(LOXONE_EPOCH + timedelta(seconds=seconds)).isoformat() if seconds > 0 else None
                )
        for state, name in _NUMBERS.items():
            if state in self._states:
                attributes[name] = values.get(state)
        for detail, name in _DETAILS.items():
            if detail in self.details:
                attributes[name] = bool(self.details[detail])
        return attributes

    def _hours(self, name: str, given: float | None) -> float:
        """The given hours, or those that are set in Loxone."""
        by_logic = self.details.get(f"{name}ByLogic")
        if by_logic and given is not None:
            raise ServiceValidationError(f"The {name} of {self.entity_id} is set by the logic in Loxone Config")
        hours = self._values.get(name) if given is None else given
        if by_logic and not hours:
            raise ServiceValidationError(f"The {name} of {self.entity_id} is not known yet")
        if not hours or hours < 0:
            raise ServiceValidationError(f"{self.entity_id} has no {name} set in Loxone, give one in hours")
        return hours

    async def async_start_cycle(self, demand: float | None = None, period: float | None = None) -> None:
        """Turn the output on in the cheapest ``demand`` hours of the next ``period`` hours."""
        # The Loxone app does not offer the automation without an output either.
        if self.details.get("hasAutomation") is False:
            raise ServiceValidationError(
                f"Nothing is connected to the output O of {self.entity_id} in Loxone Config, so there is nothing to start"
            )
        period = self._hours("period", period)
        if self.details.get("demandByLogic") and demand is None:
            demand = 0  # as the specification says
        else:
            demand = self._hours("demand", demand)
        if demand >= period:
            raise ServiceValidationError(f"The demand ({demand:g} h) must be less than the period ({period:g} h)")
        self.send(f"start/{demand:g}/{period:g}")

    async def async_cancel_cycle(self) -> None:
        """Stop the running cycle."""
        self.send("cancel")


def _price(entry: Any) -> dict[str, Any]:
    """One entry of a reply; ``s`` and ``e`` are Unix timestamps."""
    try:
        start, end = (dt_util.as_local(dt_util.utc_from_timestamp(float(entry[key]))).isoformat() for key in "se")
        price = float(entry["v"])
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as err:
        raise HomeAssistantError("The Miniserver sent no usable prices") from err
    return {"start": start, "end": end, "price": price, "planned": bool(entry.get("planned"))}


async def async_get_price_forecast(
    api: Any, control: dict, demand: float | None = None, period: float | None = None
) -> dict[str, Any]:
    """Ask the Miniserver for the prices to come.

    With ``demand`` and ``period`` only for the cheapest ones, which needs
    Loxone Config 16.1.11.5.
    """
    if control.get("type") != TYPE:
        raise ServiceValidationError("This is not a spot price optimizer")
    if (demand is None) != (period is None):
        raise ServiceValidationError("Give both 'demand' and 'period', or none of them")
    command = "getForecasts"
    if demand is not None:
        if demand >= period:
            raise ServiceValidationError(f"The demand ({demand:g} h) must be less than the period ({period:g} h)")
        command = f"getCheapestForecasts/{demand:g}/{period:g}"
    reply = await api.http_command(control["uuidAction"], command)
    if reply == "":
        reply = []
    if not isinstance(reply, list):
        raise HomeAssistantError("The Miniserver sent no usable prices")
    return {
        "unit": _unit(control.get("details") or {}),
        "prices": sorted((_price(entry) for entry in reply), key=lambda entry: dt_util.parse_datetime(entry["start"])),
    }


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneSpotPriceSensor(control)]


CONTROLS = (ControlDef(types=(TYPE,), platform=Platform.SENSOR, factory=_sensor),)
