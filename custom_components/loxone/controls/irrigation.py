"""Irrigation, structure file 17.3 "Irrigation".

States: ``rainActive``, ``expectedPrecipitation``, ``maxExpectedPrecipitation``
(parameter), ``currentZone`` (-1 off, 0 = zone 1, ..., 8 = all active),
``zones`` (JSON: ``id``, ``name``, ``duration`` in s, ``setByLogic``),
``rainTime`` (seconds of rain in the last 24 h).

Commands used: ``start`` (only when it has not rained enough),
``startForce``, ``stop``, ``select/{n}`` (n = zone id + 1; 0 deactivates
all, 9 activates all). Zone durations (``setDuration``, ``setDurations``) are
not exposed; they are listed in the ``zones`` attribute of the zone select.

The zones are only known from the ``zones`` state, so the select starts with
"Zone 1" ... "Zone 8" and takes the zone names once the state arrives.
Its Tracker sub-control is built by the Tracker definition.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform, UnitOfTime

from .base import SetupContext
from .spec import BinarySpec, ButtonSpec, SelectSpec, SensorSpec, SpecSelect, integer, json_value, spec_controls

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
    extra={Platform.SELECT: _select},
)
