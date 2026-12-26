"""Wallbox Gen. 1 (CarCharger), structure file 17.3 "CarCharger".

States: ``status`` (0 offline, 1 initializing, 2 online), ``charging``,
``connected``, ``chargingFinished``, ``power`` (kW), ``energySession`` (kWh),
``limitMode``, ``currentLimit``, ``minLimit``, ``maxLimit`` (kW),
``chargeDuration`` (s). Commands: ``charge/on``, ``charge/off``,
``limitMode/{0 max limit|1 manual|2 automatic}``, ``limit/{kW}`` (between
``minLimit`` and ``maxLimit``).

The charging limit number follows ``minLimit``/``maxLimit``. Details
``chargerType`` (-1 none, 0 KEBA, 1 BMW) and ``limitAllowed`` are attributes
of the status sensor; without ``limitAllowed`` the limit mode Automatic is
not offered (the Miniserver uses the maximum limit instead).
``showLoadManagement`` is a diagnostic binary sensor ("Loadmanagement with
Miniserver" enabled on a BMW wallbox; always on otherwise). BMW profiles:
a select "Profile" (``currentProfile``, ``profile/{n}``, names from the
``|``-separated ``profiles`` state).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfEnergy, UnitOfPower, UnitOfTime

from .base import ControlEntity, SetupContext
from .spec import (
    BinarySpec,
    online,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    SpecNumber,
    SwitchSpec,
    integer,
    mapped,
    number,
    spec_controls,
)

STATUS = {0: "offline", 1: "initializing", 2: "online"}
LIMIT_MODES = {0: "Maximum", 1: "Manual", 2: "Automatic"}

LIMIT = NumberSpec(key="limit", state="currentLimit", name="Charging limit", command="limit/{value}",
                   min=0, max=22, step=0.1, unit=UnitOfPower.KILO_WATT, device_class=NumberDeviceClass.POWER,
                   mode=NumberMode.BOX, icon="mdi:speedometer")


class ChargingLimit(SpecNumber):
    """The charging limit; its range follows ``minLimit`` and ``maxLimit``."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, LIMIT)
        states = control.get("states") or {}
        self._range_uuids = {states.get("minLimit"): "min", states.get("maxLimit"): "max"}
        self._range_uuids.pop(None, None)

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, bound in self._range_uuids.items():
            if uuid in e.data and (value := number(e.data[uuid])) is not None:
                setattr(self, f"_attr_native_{bound}_value", value)
                changed = True
        if changed and not (self._state_uuid and self._state_uuid in e.data):
            self.async_write_ha_state()
        await super().event_handler(e)


CHARGER_TYPES = {-1: "none", 0: "keba", 1: "bmw"}


def limit_modes(control: dict) -> dict[int, str]:
    """Without the limit input (``limitAllowed`` false) Automatic falls back to
    the maximum limit, so it is not offered."""
    if (control.get("details") or {}).get("limitAllowed") is False:
        return {k: v for k, v in LIMIT_MODES.items() if k != 2}
    return dict(LIMIT_MODES)


def _status_attributes(value: Any, control: dict) -> dict:
    details = control.get("details") or {}
    charger = integer(details.get("chargerType"))
    return {"charger_type": CHARGER_TYPES.get(charger) if charger is not None else None,
            "limit_allowed": details.get("limitAllowed")}


def profile_names(value: Any) -> list[str]:
    """``profiles``: the BMW profile names, separated by ``|``."""
    if not isinstance(value, str):
        return []
    return [name.strip() for name in value.split("|")]


class ChargingProfile(ControlEntity, SelectEntity):
    """The BMW profile (``currentProfile``, ``profile/{n}``); names from ``profiles``."""

    _attr_icon = "mdi:account-switch"

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="profile", suffix="Profile")
        states = control.get("states") or {}
        self._current_uuid = states.get("currentProfile")
        self._names_uuid = states.get("profiles")
        self._names: list[str] = []
        self._current: int | None = None
        self._attr_options = self._options()
        self._attr_current_option = None

    def _options(self) -> list[str]:
        count = max(2, len(self._names))  # the spec gives profiles 0 and 1
        return [(self._names[i] if i < len(self._names) and self._names[i] else f"Profile {i + 1}")
                for i in range(count)]

    async def event_handler(self, e) -> None:
        changed = False
        if self._names_uuid and self._names_uuid in e.data:
            self._names = profile_names(e.data[self._names_uuid])
            self._attr_options = self._options()
            changed = True
        if self._current_uuid and self._current_uuid in e.data:
            self._current = integer(e.data[self._current_uuid])
            changed = True
        if changed:
            options = self._attr_options
            self._attr_current_option = (options[self._current]
                                         if self._current is not None and 0 <= self._current < len(options) else None)
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        self.send(f"profile/{self._attr_options.index(option)}")


def _profile(control: dict, ctx: SetupContext) -> list[Any]:
    details = control.get("details") or {}
    if not (control.get("states") or {}).get("currentProfile"):
        return []
    if integer(details.get("chargerType")) not in (None, 1):  # BMW only
        return []
    return [ChargingProfile(control)]


def _limit(control: dict, ctx: SetupContext) -> list[Any]:
    if not (control.get("states") or {}).get("currentLimit"):
        return []
    return [ChargingLimit(control)]


CONTROLS = spec_controls(
    ("CarCharger",),
    sensors=(
        SensorSpec(key="", state="status", name="", device_class=SensorDeviceClass.ENUM,
                   options=tuple(STATUS.values()), value=mapped(STATUS), icon="mdi:ev-station",
                   attributes=_status_attributes),
        SensorSpec(key="power", state="power", name="Power", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="energy-session", state="energySession", name="Session energy",
                   device_class=SensorDeviceClass.ENERGY, unit=UnitOfEnergy.KILO_WATT_HOUR,
                   state_class=SensorStateClass.TOTAL),
        SensorSpec(key="charge-duration", state="chargeDuration", name="Charging time",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="min-limit", state="minLimit", name="Minimum limit", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="max-limit", state="maxLimit", name="Maximum limit", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        # status: 0 offline, 1 initializing, 2 online.
        online("status", (2,)),
        BinarySpec(key="connected", state="connected", name="Connected", device_class=BinarySensorDeviceClass.PLUG),
        BinarySpec(key="charging", state="charging", name="Charging",
                   device_class=BinarySensorDeviceClass.BATTERY_CHARGING),
        BinarySpec(key="finished", state="chargingFinished", name="Charging finished", icon="mdi:battery-check"),
        BinarySpec(key="load-management", state="showLoadManagement", name="Load management",
                   icon="mdi:transmission-tower", category=EntityCategory.DIAGNOSTIC),
    ),
    switches=(
        SwitchSpec(key="charge", state="charging", name="Charge", on="charge/on", off="charge/off",
                   icon="mdi:ev-plug-type2"),
    ),
    selects=(
        SelectSpec(key="limit-mode", state="limitMode", name="Limit mode", command="limitMode/{value}",
                   options_fn=limit_modes, icon="mdi:tune"),
    ),
    extra={Platform.NUMBER: _limit, Platform.SELECT: _profile},
)
