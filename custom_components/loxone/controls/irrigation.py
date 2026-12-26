"""Irrigation, structure file 17.3 "Irrigation".

States: ``rainActive``, ``expectedPrecipitation``, ``maxExpectedPrecipitation``
(parameter), ``currentZone`` (-1 off, 0 = zone 1, ..., 8 = all active),
``zones`` (JSON: ``id``, ``name``, ``duration`` in s, ``setByLogic``),
``rainTime`` (seconds of rain in the last 24 h).

Commands used: ``start`` (only when it has not rained enough),
``startForce``, ``stop``, ``select/{n}`` (n = zone id + 1; 0 deactivates
all, 9 activates all), ``setDuration/{zone id}={s}``: the numbers "Zone 1
duration" ... "Zone 8 duration", unavailable until the zone is in ``zones``
and while the logic sets it (``setByLogic``); the zone's name is the
attribute ``zone_name``. ``setDurations`` (several at once) is the same as
one ``setDuration`` per zone and not used.

The zones are only known from the ``zones`` state, so the select starts with
"Zone 1" ... "Zone 8" and takes the zone names once the state arrives.
Its Tracker sub-control is built by the Tracker definition.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import MultiStateEntity, SetupContext
from .spec import (BinarySpec, ButtonSpec, SelectSpec, SensorSpec, SpecSelect, integer, json_value, number,
                   spec_controls)

OFF, ALL = "Off", "All zones"
ZONES = 8


def zones(value: Any) -> list[dict]:
    decoded = json_value(value)
    return [z for z in decoded if isinstance(z, dict) and integer(z.get("id")) is not None] if isinstance(
        decoded, list) else []


def _labels(found: list[dict]) -> dict[int, str]:
    """``currentZone`` value -> option label."""
    labels = {-1: OFF, **{i: f"Zone {i + 1}" for i in range(ZONES)}, ZONES: ALL}
    for zone in found:
        zone_id = integer(zone["id"])
        if 0 <= zone_id < ZONES and zone.get("name"):
            labels[zone_id] = str(zone["name"])
    return labels


class ZoneSelect(SpecSelect):
    """The running zone; selecting a zone runs it until stopped."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, SelectSpec(key="zone", state="currentZone", name="Zone", command="select/{value}",
                                             options=_labels([]), icon="mdi:sprinkler-variant"))
        self._zones_uuid = (control.get("states") or {}).get("zones")
        self._zones: list[dict] = []

    async def event_handler(self, e) -> None:
        if self._zones_uuid and self._zones_uuid in e.data:
            self._zones = zones(e.data[self._zones_uuid])
            self._ids = _labels(self._zones)
            self._attr_options = list(self._ids.values())
            if self._raw is not None:
                self._update(self._raw)
            if not (self._state_uuid and self._state_uuid in e.data):
                self.async_write_ha_state()
        await super().event_handler(e)

    async def async_select_option(self, option: str) -> None:
        for zone_id, label in self._ids.items():
            if label == option:
                # select/0 deactivates all, select/9 activates all, select/n runs zone n-1
                self.send(f"select/{zone_id + 1}")
                return
        raise ValueError(f"Unknown zone {option!r}")

    def _extra_attributes(self) -> dict[str, Any]:
        return {**super()._extra_attributes(), "zones": self._zones}


class ZoneDuration(MultiStateEntity, NumberEntity):
    """How long one zone runs: ``zones[id].duration``, ``setDuration/{id}={seconds}``."""

    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_native_min_value = 0
    _attr_native_max_value = 86400
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict, zone_id: int) -> None:
        super().__init__(control, key=f"zone-{zone_id + 1}-duration", name=f"Zone {zone_id + 1} duration",
                         icon="mdi:timer-cog-outline", uses=("zones",))
        self._zone_id = zone_id

    @property
    def _zone(self) -> dict | None:
        return next((z for z in zones(self._values.get("zones")) if integer(z["id"]) == self._zone_id), None)

    @property
    def available(self) -> bool:
        zone = self._zone
        return zone is not None and not zone.get("setByLogic") and super().available

    @property
    def native_value(self) -> float | None:
        zone = self._zone
        return None if zone is None else number(zone.get("duration"))

    def _extra_attributes(self) -> dict[str, Any]:
        zone = self._zone or {}
        return {"zone_name": zone.get("name"), "set_by_logic": bool(zone.get("setByLogic"))}

    async def async_set_native_value(self, value: float) -> None:
        self.send(f"setDuration/{self._zone_id}={int(value)}")


def _durations(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("zones"):
        return []
    return [ZoneDuration(control, zone_id) for zone_id in range(ZONES)]


def _select(control: dict, ctx: SetupContext) -> list:
    return [ZoneSelect(control)] if (control.get("states") or {}).get("currentZone") else []


CONTROLS = spec_controls(
    ("Irrigation",),
    sensors=(
        SensorSpec(key="expected-precipitation", state="expectedPrecipitation", name="Expected precipitation",
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:weather-rainy"),
        SensorSpec(key="max-expected-precipitation", state="maxExpectedPrecipitation",
                   name="Maximum expected precipitation", icon="mdi:weather-pouring"),
        SensorSpec(key="rain-time", state="rainTime", name="Rain in the last 24 h",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
    ),
    binary_sensors=(
        BinarySpec(key="", state="currentZone", name="", device_class=BinarySensorDeviceClass.RUNNING,
                   is_on=lambda v: None if integer(v) is None else integer(v) != -1, icon="mdi:sprinkler"),
        BinarySpec(key="rain", state="rainActive", name="Rain", device_class=BinarySensorDeviceClass.MOISTURE),
    ),
    buttons=(
        ButtonSpec(key="start", command="start", name="Start", icon="mdi:play"),
        ButtonSpec(key="start-force", command="startForce", name="Start (ignore rain)", icon="mdi:play-circle"),
        ButtonSpec(key="stop", command="stop", name="Stop", icon="mdi:stop"),
    ),
    extra={Platform.SELECT: _select, Platform.NUMBER: _durations},
)
