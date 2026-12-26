"""Support for Loxone binary sensors."""

from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (BinarySensorDeviceClass,
                                                    BinarySensorEntity)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (CONF_VALUE_TEMPLATE,
                                 STATE_OFF, STATE_ON, STATE_UNKNOWN)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.const import Platform
from . import LoxoneEntity
from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .helpers import (get_or_create_device)
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)
NEW_SENSOR = "binairy_sensors"
DEFAULT_NAME = "Loxone Binary Sensor"

LOXONE_DEVICE_CLASS_MAP: dict[str, BinarySensorDeviceClass] = {
    # Presence inputs (Ventilation, ...). The PresenceDetector block asks for
    # "motion" itself (see controls/basic.py).
    "presence": BinarySensorDeviceClass.PRESENCE,
    "smoke": BinarySensorDeviceClass.SMOKE,
}


# Structure file, SmokeAlarm ("Fire/water alarm"), details availableAlarms:
# bitmask of what the block monitors.
SMOKE_ALARM_CLASSES: dict[int, BinarySensorDeviceClass] = {
    0x01: BinarySensorDeviceClass.SMOKE,
    0x02: BinarySensorDeviceClass.MOISTURE,
    0x04: BinarySensorDeviceClass.HEAT,
    0x08: BinarySensorDeviceClass.SAFETY,  # arc fault (electrical wiring)
}


def smoke_alarm_device_class(details: object) -> BinarySensorDeviceClass:
    """Device class of a SmokeAlarm from ``availableAlarms``.

    One kind of alarm: smoke, moisture (water), heat (temperature) or
    safety (arc fault). Several kinds: safety. Without the detail: smoke.
    """
    try:
        available = int((details or {}).get("availableAlarms") or 0) if isinstance(details, dict) else 0
    except (TypeError, ValueError):
        available = 0
    kinds = [device_class for bit, device_class in SMOKE_ALARM_CLASSES.items() if available & bit]
    if not kinds:
        return BinarySensorDeviceClass.SMOKE
    return kinds[0] if len(kinds) == 1 else BinarySensorDeviceClass.SAFETY


# Structure file, SmokeAlarm: state "level" (0 none, 1 pre-alarm, 2 main
# alarm) and the bitmask "alarmCause".
SMOKE_ALARM_LEVELS = {0: "none", 1: "pre_alarm", 2: "main_alarm"}
SMOKE_ALARM_CAUSES = ((0x01, "smoke"), (0x02, "water"), (0x04, "temperature"), (0x08, "arc_fault"))


def smoke_alarm_causes(value: object) -> list[str] | None:
    """The causes in an ``alarmCause`` bitmask, ``None`` for a non-number."""
    try:
        bits = int(float(value))
    except (TypeError, ValueError):
        return None
    return [name for bit, name in SMOKE_ALARM_CAUSES if bits & bit]

async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_devices: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Sensor from yaml"""
    value_template = config.get(CONF_VALUE_TEMPLATE)
    if value_template is not None:
        value_template.hass = hass

    # Devices from yaml
    if config != {}:
        # Here setup all Sensors in Yaml-File
        new_sensor = LoxoneCustomBinarySensor(**config)
        async_add_devices([new_sensor])
        return True
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    # #524 WindowMonitor contact sensors: see controls/window_monitor.py.

    @callback
    def async_add_binary_sensors(_):
        async_add_entities(_, True)

    miniserver.listeners.append(
        async_dispatcher_connect(
            hass,
            miniserver.async_signal_new_device("sensors"),
            async_add_binary_sensors,
        )
    )
    entities.extend(
        build_control_entities(
            Platform.BINARY_SENSOR,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    # Heating and cooling period of the Miniserver (not a control).
    from .heating_period import heating_period_entities

    entities.extend(heating_period_entities(hass, config_entry, miniserver))
    async_add_entities(entities)


class LoxoneDigitalSensor(ControlEntity, BinarySensorEntity):
    """Representation of a binary Loxone device."""

    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_available = False

    def __init__(self, control: dict):
        # ``model``: the Loxone type for the device when ``type`` is the
        # internal kind ("presence", "smoke", "digital").
        super().__init__(control, model=control.get("model"))
        self._attr_state = STATE_UNKNOWN
        self._attr_is_on = None
        self._from_loxone_config = False

        # The ventilation factory passes a dict that is not a structure control
        # (no states). Decide from the dict, before self.states is set.
        from_structure = all(key in control for key in ("type", "room", "cat", "states"))
        self.states = control.get("states") or {}

        if from_structure:
            self._from_loxone_config = True
            if self.type == "smoke":
                # PS-04: read the smoke *level* (any level > 0 is a smoke
                # event). `areAlarmSignalsOff` is a different signal: it
                # tells whether the alarm signals (beeper) are muted. Falls
                # back to the echoed uuidAction when `level` is absent, so
                # the platform cannot abort on a missing key.
                self._state_uuid = self.states.get("level") or self.uuidAction
            elif self.type == "presence":
                self._state_uuid = self.states.get("active")
            elif "active" in self.states:
                # Structure file, InfoOnlyDigital: the value is the state
                # "active" (usually the same uuid as uuidAction).
                self._state_uuid = self.states["active"] or self.uuidAction
        else:
            self._state_uuid = self.uuidAction

        self._state = STATE_UNKNOWN
        self._format = self._get_format(self.details.get("format", ""))
        self._parent_id = control.get("parent_id", None)
        self._on_state = STATE_ON
        self._off_state = STATE_OFF
        self._attr_available = True
        try:
            # Asked for by the factory (the PresenceDetector is a motion sensor).
            requested = BinarySensorDeviceClass(control.get("device_class"))
        except ValueError:
            requested = None
        if requested is not None:
            self._attr_device_class = requested
        elif self.type == "smoke":
            self._attr_device_class = smoke_alarm_device_class(self.details)
        elif self.type in LOXONE_DEVICE_CLASS_MAP:
            self._attr_device_class = LOXONE_DEVICE_CLASS_MAP[self.type]
        else:
            self._attr_device_class = None

        device_uuid = self._parent_id or self.unique_id

        if self._from_loxone_config:
            self._attr_device_info = get_or_create_device(
                device_uuid, self.name, self.type, self.room
            )
        else:
            self._attr_device_info = get_or_create_device(
                device_uuid, self.name, self.type, ""
            )

        if self._from_loxone_config:
            self._attr_extra_state_attributes.update(
                {
                    "state_uuid": self._state_uuid,
                    "device_type": self.type,
                }
            )
        else:
            self._attr_extra_state_attributes.update(
                {
                    "device_type": self._attr_device_class,
                }
            )

    async def event_handler(self, e):
        if self.type == "smoke":
            self._update_smoke_attributes(e.data)
        if self._state_uuid in e.data:
            value = e.data[self._state_uuid]
            # A smoke *level* (and any sibling state) above zero is an
            # alarm: a non-1.0 value such as a fractional or a level of 2
            # used to read as "off".
            if isinstance(value, bool):
                on = value
            elif isinstance(value, (int, float)):
                on = value > 0
            elif isinstance(value, str) and value.strip() != "":
                on = value.strip().lower() != "off"
            else:
                on = False
            self._state = self._on_state if on else self._off_state
            if not self._attr_available:
                self._attr_available = True
            self.async_schedule_update_ha_state()

    def _update_smoke_attributes(self, data) -> None:
        """``alarm_level`` (none / pre_alarm / main_alarm) and ``alarm_causes``
        of a SmokeAlarm. The sensor is on from the pre-alarm on, as before;
        the level tells the two apart."""
        changed = False
        level_uuid = self.states.get("level")
        if level_uuid and level_uuid in data:
            try:
                level = SMOKE_ALARM_LEVELS.get(int(float(data[level_uuid])))
            except (TypeError, ValueError):
                level = None
            self._attr_extra_state_attributes["alarm_level"] = level
            changed = True
        cause_uuid = self.states.get("alarmCause")
        if cause_uuid and cause_uuid in data:
            self._attr_extra_state_attributes["alarm_causes"] = smoke_alarm_causes(data[cause_uuid])
            changed = True
        if changed and self._state_uuid not in data:
            self.async_schedule_update_ha_state()

    @property
    def is_on(self) -> bool | None:
        """Return true if sensor is on."""
        # STATE_UNKNOWN until the first event: no value to report yet, so
        # neither on nor off. The final BinarySensorEntity.state derives
        # on/off from this and stays None while we return None.
        if self._state == STATE_UNKNOWN:
            return None
        return self._state == self._on_state


class LoxoneCustomBinarySensor(LoxoneEntity, BinarySensorEntity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._name = kwargs["name"]
        self._state = STATE_UNKNOWN
        self._on_state = STATE_ON
        self._off_state = STATE_OFF

        if "uuidAction" in kwargs:
            self.uuidAction = kwargs["uuidAction"]
        else:
            self.uuidAction = ""

    def _update_smoke_attributes(self, data) -> None:
        """``alarm_level`` (none / pre_alarm / main_alarm) and ``alarm_causes``
        of a SmokeAlarm. The sensor is on from the pre-alarm on, as before;
        the level tells the two apart."""
        changed = False
        level_uuid = self.states.get("level")
        if level_uuid and level_uuid in data:
            try:
                level = SMOKE_ALARM_LEVELS.get(int(float(data[level_uuid])))
            except (TypeError, ValueError):
                level = None
            self._attr_extra_state_attributes["alarm_level"] = level
            changed = True
        cause_uuid = self.states.get("alarmCause")
        if cause_uuid and cause_uuid in data:
            self._attr_extra_state_attributes["alarm_causes"] = smoke_alarm_causes(data[cause_uuid])
            changed = True
        if changed and self._state_uuid not in data:
            self.async_schedule_update_ha_state()

    @property
    def is_on(self) -> bool | None:
        """Return true if sensor is on."""
        # STATE_UNKNOWN until the first event: no value to report yet, so
        # neither on nor off. The final BinarySensorEntity.state derives
        # on/off from this and stays None while we return None.
        if self._state == STATE_UNKNOWN:
            return None
        return self._state == self._on_state

    async def event_handler(self, e):
        if self.uuidAction in e.data:
            data = e.data[self.uuidAction]
            if data == 1.0:
                self._state = self._on_state
            else:
                self._state = self._off_state
            self.async_schedule_update_ha_state()

    @property
    def name(self):
        """Return the name of the sensor."""
        return self._name
