"""Alarm panels (Alarm) and audio zones (AudioZoneV2).

An Alarm also gets, on its device: sensors Next alarm level (``nextLevel``:
silent ... remote), Next level at (``nextLevelAt``, unix time), Next level
delay total (``nextLevelDelayTotal`` s) and Alarm started (``startTime``),
and the switch Motion detection (``disabledMove`` off = on; ``dismv/1``
enables, ``dismv/0`` disables the motion sensors).

The entity classes stay in alarm_control_panel.py and media_player.py; the
factories import them lazily.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import ControlDef, ControlEntity, SetupContext
from .smoke_alarm import NEXT_LEVELS, alarm_time
from .spec import SensorSpec, SwitchSpec, flag, mapped, spec_controls, unix_time


def _alarm(control: dict, ctx: SetupContext) -> list:
    from ..alarm_control_panel import LoxoneAlarm

    return [LoxoneAlarm(hass=ctx.hass, **control)]


def _audio_zone(control: dict, ctx: SetupContext) -> list:
    from ..media_player import LoxoneAudioZoneV2

    return [LoxoneAudioZoneV2(**{**control, "hass": ctx.hass})]


class ZoneDetailSensor(ControlEntity, SensorEntity):
    """A setting of the zone from the structure file (``details``); it has no state.

    It changes when Loxone Config changes it and the structure is read again.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, control: dict, key: str, name: str, value: Any, attributes: dict, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        self._attr_native_value = value
        self._detail_attributes = attributes

    def _extra_attributes(self) -> dict[str, Any]:
        return {**super()._extra_attributes(), **self._detail_attributes}


ALARM_SENSORS = (
    SensorSpec(key="next-level", state="nextLevel", name="Next alarm level", device_class=SensorDeviceClass.ENUM,
               options=tuple(NEXT_LEVELS.values()), value=mapped(NEXT_LEVELS), icon="mdi:stairs-up"),
    SensorSpec(key="next-level-at", state="nextLevelAt", name="Next level at", device_class=SensorDeviceClass.TIMESTAMP,
               value=unix_time),
    SensorSpec(key="next-level-delay-total", state="nextLevelDelayTotal", name="Next level delay total",
               device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS, category=EntityCategory.DIAGNOSTIC),
    SensorSpec(key="start-time", state="startTime", name="Alarm started", device_class=SensorDeviceClass.TIMESTAMP,
               value=alarm_time),
)
ALARM_SWITCHES = (
    SwitchSpec(key="motion", state="disabledMove", name="Motion detection", on="dismv/1", off="dismv/0",
               is_on=lambda v: None if flag(v) is None else not flag(v), icon="mdi:motion-sensor",
               category=EntityCategory.CONFIG),
)

CONTROLS = spec_controls(("Alarm",), sensors=ALARM_SENSORS, switches=ALARM_SWITCHES) + (
    ControlDef(types=("Alarm",), platform=Platform.ALARM_CONTROL_PANEL, factory=_alarm),
    ControlDef(types=("AudioZoneV2",), platform=Platform.MEDIA_PLAYER, factory=_audio_zone),
)
