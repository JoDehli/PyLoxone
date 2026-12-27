"""
Loxone Sensors

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import json
import logging
import re
from functools import cached_property, partial
from typing import Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.components.sensor import (CONF_STATE_CLASS,
                                             DEVICE_CLASS_STATE_CLASSES,
                                             DEVICE_CLASS_UNITS, PLATFORM_SCHEMA,
                                             SensorDeviceClass, SensorEntity,
                                             SensorEntityDescription,
                                             SensorStateClass)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (CONF_DEVICE_CLASS, CONF_NAME,
                                 CONF_UNIT_OF_MEASUREMENT, CONF_VALUE_TEMPLATE,
                                 LIGHT_LUX, PERCENTAGE, STATE_UNKNOWN,
                                 UnitOfEnergy, UnitOfPower, UnitOfRatio,
                                 UnitOfSpeed, UnitOfTemperature, UnitOfVolume,
                                 UnitOfVolumeFlowRate, EntityCategory)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir, entity_registry as er
from homeassistant.helpers import entity_platform
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

from homeassistant.const import Platform
from .const import (CLIMATE_DEMAND_KEY, CLIMATE_EVENT, CONF_ACTIONID,
                    CONF_SENSOR_KEYWORDS, DOMAIN, EVENT, SENDDOMAIN,
                    THROTTLE_KEEP_ALIVE_TIME)
from .controls import SetupContext, build_control_entities
from .helpers import (clean_unit, get_datetime_from_loxone, get_device,
                      get_or_create_device, parse_sensor_keyword_rules,
                      temperature_unit_from_format)
from .miniserver import get_miniserver_from_hass
from custom_components.loxone import LoxoneEntity, miniserver

NEW_SENSOR = "sensors"

_LOGGER = logging.getLogger(__name__)

DEFAULT_NAME = "Loxone Sensor"

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_ACTIONID): cv.string,
        vol.Optional(CONF_NAME): cv.string,
        vol.Optional(CONF_UNIT_OF_MEASUREMENT): cv.string,
        vol.Optional(CONF_DEVICE_CLASS): cv.string,
        vol.Optional(CONF_STATE_CLASS): cv.string,
    }
)

# IRoomControllerV2 overrideReason (structure file spec: overrideEntries.reason).
OVERRIDE_REASONS = {
    0: "None",
    1: "Presence",
    2: "Window Open",
    3: "Comfort Override",
    4: "Eco Override",
    5: "Eco+ Override",
    6: "Prepare State Heat Up",
    7: "Prepare State Cool Down",
    8: "Overridden by source",
    9: "Cooling Forbidden",
    10: "Heating Forbidden",
    11: "Manual",
    12: "No Cooling Available",
    13: "No Heating Available",
    14: "Low request",
    15: "Pause timer",
    16: "Different mode",
    17: "Load shedding",
    18: "Locked",
    19: "Device offline",
    20: "Different mode than central",
}

class LoxoneEntityDescription(SensorEntityDescription, frozen_or_thawed=True):
    """
    Describes a Loxone sensor entity.

    Acts as a classification object: carries matching criteria (which Loxone
    units/keywords trigger this description) and the resulting classification
    (device_class, state_class). Presentation details (actual unit, precision)
    come from the Loxone format string via _attr_* in __init__.
    """

    loxone_format_strings: tuple[str, ...]
    category_keywords: tuple[str, ...] = ()
    name_keywords: tuple[str, ...] = ()


SENSOR_TYPES: tuple[LoxoneEntityDescription, ...] = (
    LoxoneEntityDescription(
        key="temperature",
        loxone_format_strings=(UnitOfTemperature.CELSIUS, UnitOfTemperature.FAHRENHEIT),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.TEMPERATURE,
    ),
    LoxoneEntityDescription(
        key="wind_speed",
        loxone_format_strings=(UnitOfSpeed.KILOMETERS_PER_HOUR,),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.WIND_SPEED,
    ),
    LoxoneEntityDescription(
        key="energy",
        loxone_format_strings=(
            UnitOfEnergy.KILO_WATT_HOUR,
            UnitOfEnergy.WATT_HOUR,
            UnitOfEnergy.MEGA_WATT_HOUR,
        ),
        state_class=SensorStateClass.TOTAL_INCREASING,
        device_class=SensorDeviceClass.ENERGY,
    ),
    LoxoneEntityDescription(
        key="power",
        loxone_format_strings=(UnitOfPower.WATT, UnitOfPower.KILO_WATT),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.POWER,
    ),
    LoxoneEntityDescription(
        key="volume_flow_rate",
        loxone_format_strings=(
            UnitOfVolumeFlowRate.LITERS_PER_HOUR,
            UnitOfVolumeFlowRate.LITERS_PER_MINUTE,
        ),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
    ),
    LoxoneEntityDescription(
        key="water",
        loxone_format_strings=(UnitOfVolume.LITERS,),
        state_class=SensorStateClass.TOTAL_INCREASING,
        device_class=SensorDeviceClass.WATER,
    ),
    LoxoneEntityDescription(
        key="illuminance",
        loxone_format_strings=(LIGHT_LUX, "Lx", "lx", "lux"),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.ILLUMINANCE,
    ),
    LoxoneEntityDescription(
        key="carbon_dioxide",
        loxone_format_strings=(UnitOfRatio.PARTS_PER_MILLION,),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.CO2,
    ),
    LoxoneEntityDescription(
        key="humidity",
        loxone_format_strings=(PERCENTAGE,),
        category_keywords=("vlhkost", "humidity", "feucht", "humidité"),
        name_keywords=("vlhkost", "humidity", "feucht", "humidité"),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.HUMIDITY,
    ),
    LoxoneEntityDescription(
        key="battery",
        loxone_format_strings=(PERCENTAGE,),
        name_keywords=("batt", "akku", "battery"),
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.BATTERY,
    ),
)

# Loxone spellings of a unit -> the unit Home Assistant accepts for its
# device class (the illuminance device class only takes "lx").
UNIT_ALIASES: dict[str, str] = {"Lx": LIGHT_LUX, "LX": LIGHT_LUX, "lux": LIGHT_LUX, "Lux": LIGHT_LUX}


def ha_unit(unit: str | None) -> str | None:
    """The unit as Home Assistant spells it (``Lx`` -> ``lx``)."""
    return UNIT_ALIASES.get(unit, unit) if unit else unit


UNAMBIGUOUS_UNITS: frozenset[str] = frozenset(
    u
    for desc in SENSOR_TYPES
    if not desc.category_keywords and not desc.name_keywords
    for u in desc.loxone_format_strings
)
"""Units that map to exactly one device class without needing keyword disambiguation."""

def _state_class_for(device_class: SensorDeviceClass) -> SensorStateClass | None:
    """Pick the state class HA allows for ``device_class``, measurement first."""
    allowed = DEVICE_CLASS_STATE_CLASSES.get(device_class)
    if allowed is None:
        return SensorStateClass.MEASUREMENT
    for state_class in (SensorStateClass.MEASUREMENT, SensorStateClass.TOTAL_INCREASING):
        if state_class in allowed:
            return state_class
    return None


def build_custom_descriptions(
    rules: list[tuple[str, str]],
) -> tuple[LoxoneEntityDescription, ...]:
    """Turn user keyword rules into sensor descriptions.

    A rule only matches sensors whose unit HA accepts for its device class
    (``humidity`` only for ``%``, ``pressure`` for hPa, bar, …), so a keyword
    hit on a sensor with an unfitting unit falls through to the built-in rules.
    """
    descriptions = []
    for keyword, device_class_str in rules:
        device_class = SensorDeviceClass(device_class_str)
        units = DEVICE_CLASS_UNITS.get(device_class)
        if not units:
            continue
        descriptions.append(
            LoxoneEntityDescription(
                key=f"custom_{device_class.value}",
                loxone_format_strings=tuple(units),
                category_keywords=(keyword,),
                name_keywords=(keyword,),
                device_class=device_class,
                state_class=_state_class_for(device_class),
            )
        )
    return tuple(descriptions)


def match_sensor_description(
    unit: str,
    name: str = "",
    category: str = "",
    custom: tuple[LoxoneEntityDescription, ...] = (),
) -> LoxoneEntityDescription | None:
    """
    Find the first matching sensor description for a Loxone sensor.

    User rules (``custom``) are checked first, so they win over the built-in
    ones. Unambiguous units (°C, kWh, ppm, …) match immediately.
    Ambiguous units (%) require a keyword hit in name or category.
    Returns None if no description matches.
    """
    name_lower = name.lower()
    cat_lower = category.lower()
    for desc in (*custom, *SENSOR_TYPES):
        if unit not in desc.loxone_format_strings:
            continue
        if not desc.category_keywords and not desc.name_keywords:
            return desc
        cat_match = any(kw in cat_lower for kw in desc.category_keywords)
        name_match = any(kw in name_lower for kw in desc.name_keywords)
        if cat_match or name_match:
            return desc
    return None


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
    if config:
        # Setup all Sensors in Yaml-File
        from .unique_id_migration import rename_yaml_sensor

        rename_yaml_sensor(hass, config.get("uuidAction", ""), config.get("name", ""))
        new_sensor = LoxoneCustomSensor(**config)
        async_add_devices([new_sensor], update_before_add=True)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)

    loxconfig = miniserver.lox_config.json
    if loxconfig is None:
        _LOGGER.error("No config json found")
        return

    entities: list[Any] = [LoxoneKeepAliveSensor(miniserver.serial, miniserver)]

    if "softwareVersion" in loxconfig:
        entities.append(LoxoneVersionSensor(miniserver.serial, loxconfig["softwareVersion"], miniserver))

    # #529: text memory flags and other text values with "Use" ticked in
    # Loxone Config arrive as InfoOnlyText (state "text", like TextInput).
    # #529 (TextState) and text memory flags (InfoOnlyText): see controls/basic.py.

    # Climate controller demand sensors: see controls/hvac.py.

    if "globalStates" in loxconfig:
        global_states = loxconfig.get("globalStates")
        entities.append(LoxoneNotificationsSensor(miniserver.serial, global_states.get("notifications", None), miniserver))

    messageCenter = loxconfig.get("messageCenter", {})
    for key in messageCenter.keys():
        sensor = messageCenter.get(key)
        entities.append(LoxoneMessageCenterSensor(miniserver, **sensor))
    # #524 WindowMonitor sensors: see controls/window_monitor.py.

    # LoadManager: power values and the number of locked loads (the
    # per-load flags live on the binary_sensor platform).


    @callback
    def async_add_sensors(_):
        async_add_entities(_, True)

    miniserver.listeners.append(
        async_dispatcher_connect(hass, miniserver.async_signal_new_device(NEW_SENSOR), async_add_sensors)
    )

    # Settings of the Miniserver itself (not a control).
    from .miniserver_config import miniserver_config_entities

    entities.extend(miniserver_config_entities(hass, config_entry, miniserver))

    entities.extend(
        build_control_entities(
            Platform.SENSOR,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )

    # #402: user keyword rules from the options ("feuchte=humidity").
    try:
        rules = parse_sensor_keyword_rules(config_entry.options.get(CONF_SENSOR_KEYWORDS))
    except ValueError as err:
        _LOGGER.warning("Ignoring invalid sensor keyword rule: %s", err)
        rules = []
    custom = build_custom_descriptions(rules)
    if custom:
        for entity in entities:
            if isinstance(entity, LoxoneSensor):
                entity.classify(custom)

    async_add_entities(entities, update_before_add=True)

    # The alarm clock entries (controls/alarm_clock.py).
    from .controls.alarm_clock import ACTIONS as ALARM_ACTIONS, async_handle_action

    try:
        platform = entity_platform.async_get_current_platform()
    except RuntimeError:  # called directly, not by a platform (tests)
        return
    for name, (schema, method) in ALARM_ACTIONS.items():
        platform.async_register_entity_service(
            name, schema, partial(async_handle_action, method=method, fields=[str(key) for key in schema])
        )
    # The loads of an energy manager (controls/energy_manager2.py).
    from .controls.energy_manager2 import ACTIONS as LOAD_ACTIONS, async_handle_action as handle_load_action

    for name, (schema, method) in LOAD_ACTIONS.items():
        platform.async_register_entity_service(
            name, schema, partial(handle_load_action, method=method, fields=[str(key) for key in schema])
        )


class LoxoneCustomSensor(LoxoneEntity, SensorEntity):
    def __init__(self, **kwargs):
        self._attr_name = kwargs.pop("name", None)
        self._attr_state_class = kwargs.pop("state_class", None)
        self._attr_device_class = kwargs.pop("device_class", None)
        self._attr_native_unit_of_measurement = kwargs.pop("unit_of_measurement", None)
        self._attr_native_value = None  # Initialize state
        # Must be after the kwargs.pop functions!
        super().__init__(**kwargs)

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return f"{self.uuidAction}-{self._attr_name}"

    async def event_handler(self, e):
        if self.uuidAction in e.data:
            data = e.data[self.uuidAction]
            if isinstance(data, (list, dict)):
                data = str(data)
                if len(data) >= 255:
                    self._attr_native_value = data[:255]
                else:
                    self._attr_native_value = data
            else:
                self._attr_native_value = data

            self.async_schedule_update_ha_state()

    @property
    def native_unit_of_measurement(self):
        """Return the unit of measurement of this entity, if any."""
        if self._attr_native_unit_of_measurement in ["None", "none", "-"]:
            return None
        return self._attr_native_unit_of_measurement

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {**self._attr_extra_state_attributes}


class LoxoneKeepAliveSensor(LoxoneEntity, SensorEntity):
    # Its message key ``keep_alive`` is no UUID of the structure file.
    _message_routing = False
    _attr_name = "Loxone Last Keep Alive Message"
    _attr_icon = "mdi:information-outline"
    _attr_unique_id = "loxone_keep_alive_sensor_uuid"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP  # tell HA this is a timestamp

    def __init__(self, miniserver_serial, miniserver: miniserver.MiniServer, **kwargs):
        super().__init__(**kwargs)
        self._miniserver_serial = miniserver_serial
        self._attr_native_value = None
        self._attr_device_info = miniserver.device_info

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return f"{self._miniserver_serial}-{self._attr_unique_id}"

    async def event_handler(self, e):
        if "keep_alive" in e.data and e.data["keep_alive"] == "received":
            now = dt_util.utcnow()
            # only update if at least 60 seconds passed since last update
            if self._attr_native_value is not None:
                time_since_last = (now - self._attr_native_value).total_seconds()
                if time_since_last < THROTTLE_KEEP_ALIVE_TIME:
                    # too soon, skip this update
                    return

            # update the timestamp
            self._attr_native_value = now
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {**self._attr_extra_state_attributes}


class LoxoneVersionSensor(LoxoneEntity, SensorEntity):
    _attr_should_poll = False
    _attr_name = "Loxone Software Version"
    _attr_icon = "mdi:information-outline"
    _attr_unique_id = "loxone_software_version_uuid"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, minisersver_serial, version_list, miniserver: miniserver.MiniServer, **kwargs):
        super().__init__(**kwargs)
        self._attr_device_info = miniserver.device_info
        self._miniserver_serial = minisersver_serial
        try:
            self._attr_native_value = ".".join([str(x) for x in version_list])
        except Exception:
            self._attr_native_value = STATE_UNKNOWN

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return f"{self._miniserver_serial}-{self._attr_unique_id}"

class LoxoneTextSensor(LoxoneEntity, SensorEntity):
    """Representation of a Text Sensor."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._state = STATE_UNKNOWN

    async def event_handler(self, e):
        text_uuid = self.states.get("text")
        if text_uuid and text_uuid in e.data:
            self._state = str(e.data[text_uuid])
            self.async_schedule_update_ha_state()

    # No device class: text has none in Home Assistant. The Loxone type
    # (InfoOnlyText, TextState, TextInput) was passed as one, which is not
    # a valid sensor device class; it stays in the ``device_type`` attribute.

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self._state

    async def async_set_value(self, value):
        """Set new value."""
        self.hass.bus.async_fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"{value}")
        )
        self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
        }


# Home Assistant rejects a state longer than 255 characters.
TEXT_STATE_MAX_LENGTH = 255


def text_state_icon_and_color(raw: Any) -> dict[str, str]:
    """Parse a TextState ``iconAndColor`` payload (#529).

    Spec (Structure File, TextState): a text state holding JSON such as
    ``{"icon": "Icons/xxxx.svg", "color": "#45864A"}``, since 13.1. Older
    firmware has no such state; anything that is not a JSON object with
    string values yields ``{}`` instead of an exception.
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    if not isinstance(raw, dict):
        return {}
    parsed = {}
    for key in ("icon", "color"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            parsed[key] = value.strip()
    return parsed


class LoxoneTextStateSensor(LoxoneTextSensor):
    """The "Status" block (``TextState``, #529): a read-only text sensor.

    The text arrives as a text event on ``textAndIcon``. A text longer
    than Home Assistant's 255-character state limit is cut, with the full
    text in the ``text`` attribute. The block's icon and colour
    (``iconAndColor``) become the ``loxone_icon`` and ``color``
    attributes; the icon is a Loxone SVG path, not an ``mdi:`` name, so
    it is kept out of the ``icon`` attribute the frontend renders.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.type = "TextState"
        states = self.states if isinstance(getattr(self, "states", None), dict) else {}
        self._state_uuid = states.get("textAndIcon") or self.uuidAction
        self._icon_color_uuid = states.get("iconAndColor")
        self._icon_and_color: dict[str, str] = {}
        self._attr_device_info = get_or_create_device(
            self.unique_id, self.name, self.type, kwargs.get("room", "")
        )

    async def event_handler(self, e):
        request_update = False
        if self._icon_color_uuid and self._icon_color_uuid in e.data:
            self._icon_and_color = text_state_icon_and_color(
                e.data[self._icon_color_uuid]
            )
            request_update = True
        if self._state_uuid in e.data:
            self._state = str(e.data[self._state_uuid])
            request_update = True
        if request_update:
            self.async_schedule_update_ha_state()

    @property
    def native_value(self):
        """Return the text, cut to Home Assistant's state length limit."""
        text = self._state
        if isinstance(text, str) and len(text) > TEXT_STATE_MAX_LENGTH:
            return text[: TEXT_STATE_MAX_LENGTH - 1] + "…"
        return text

    async def async_set_value(self, value):
        """The Status block is an output; it takes no value."""
        _LOGGER.warning("Ignoring write to read-only TextState '%s'", self.name)

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        attributes = {
            **super().extra_state_attributes,
            "state_uuid": self._state_uuid,
        }
        if "icon" in self._icon_and_color:
            attributes["loxone_icon"] = self._icon_and_color["icon"]
        if "color" in self._icon_and_color:
            attributes["color"] = self._icon_and_color["color"]
        if isinstance(self._state, str) and len(self._state) > TEXT_STATE_MAX_LENGTH:
            attributes["text"] = self._state
        return attributes


class LoxoneSensor(LoxoneEntity, SensorEntity):
    """Representation of a Loxone Sensor."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # #614: a control may come without a "details" block (or without
        # "format"); fall back to an empty format instead of failing the
        # whole sensor platform.
        lox_format = (kwargs.get("details") or {}).get("format") or ""
        self._format = self._get_format(lox_format)
        self._attr_should_poll = False
        self._attr_native_unit_of_measurement = ha_unit(clean_unit(lox_format)) or None
        if self._attr_native_unit_of_measurement == "°":
            # A bare degree sign (%.1f°) is a temperature in the unit set on
            # the Miniserver (msInfo.tempUnit), like the room controllers.
            self._attr_native_unit_of_measurement = temperature_unit_from_format(
                lox_format, kwargs.get("ms_temp_unit")
            )
        self._parent_id = kwargs.get("parent_id")
        # Structure file, InfoOnlyAnalog: the value is the state "value".
        # Usually the same uuid as uuidAction; sub-sensors (Meter, Ventilation)
        # have no states and are addressed by their state uuid as uuidAction.
        self._value_uuid = (kwargs.get("states") or {}).get("value") or self.uuidAction

        precision = self._parse_digits_after_decimal(lox_format)
        if precision:
            self._attr_suggested_display_precision = precision

        # Device class is detected automatically from unit/category/name.
        # Users can add keyword rules in the options (see ``classify``), or
        # override a single entity with HA's customize in configuration.yaml:
        #   homeassistant:
        #     customize:
        #       sensor.my_sensor:
        #         device_class: battery
        self._category = kwargs.get("cat", "")
        self.classify()

        _uuid = self.unique_id
        if self._parent_id:
            _uuid = self._parent_id

        self.type = "Sensor analog"
        # The device model is the Loxone type (InfoOnlyAnalog) when the
        # factory gives it; sub-sensors share their parent's device.
        self._attr_device_info = get_or_create_device(
            _uuid, self.name, kwargs.get("model") or self.type, self.room
        )

    def classify(self, custom: tuple[LoxoneEntityDescription, ...] = ()) -> None:
        """Set device and state class from unit, name and category.

        ``custom`` holds the user keyword rules from the options; they are
        checked before the built-in rules. Must run before the entity is added.
        """
        desc = match_sensor_description(
            unit=self._attr_native_unit_of_measurement,
            name=self.name,
            category=self._category,
            custom=custom,
        )
        if desc:
            self.entity_description = desc
            # An explicit _attr_state_class would shadow the description's.
            if "_attr_state_class" in self.__dict__:
                del self._attr_state_class
        else:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    def _parse_digits_after_decimal(self, format_string):
        """Parse digits after the decimal point from the format string."""
        pattern = r"\.(\d+)"
        match = re.search(pattern, format_string)
        if match:
            digits = int(match.group(1))
            return digits
        return None

    @property
    def available(self) -> bool:
        """Return entity availability."""
        return self.state is not None and self._connection_available()

    def _get_lox_rounded_value(self, value):
        try:
            return float(self._format % float(value))
        except ValueError:
            return value

    async def event_handler(self, e):
        uuid = getattr(self, "_value_uuid", self.uuidAction)
        if uuid in e.data:
            self._attr_native_value = e.data[uuid]
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type + "_sensor",
        }


ENERGY_UNITS = frozenset(
    {UnitOfEnergy.WATT_HOUR, UnitOfEnergy.KILO_WATT_HOUR, UnitOfEnergy.MEGA_WATT_HOUR}
)
VOLUME_UNITS = frozenset({UnitOfVolume.LITERS, UnitOfVolume.CUBIC_METERS})


class LoxoneMeterSensor(LoxoneSensor, SensorEntity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        device_info = kwargs.get("device_info")
        if device_info:
            self._attr_device_info = device_info
        if kwargs.get("enabled_default") is False:
            self._attr_entity_registry_enabled_default = False
        if kwargs.get("storage"):
            # Structure file, Meter: "storage" is the current fill level of a
            # storage meter (a battery, a tank). It goes up and down, so it is
            # a measurement and never a total (an energy "total_increasing"
            # would read every discharge as a meter reset).
            unit = self._attr_native_unit_of_measurement
            self._attr_state_class = SensorStateClass.MEASUREMENT
            if unit in ENERGY_UNITS:
                self._attr_device_class = SensorDeviceClass.ENERGY_STORAGE
            elif unit in VOLUME_UNITS:
                self._attr_device_class = SensorDeviceClass.VOLUME_STORAGE
            else:
                self._attr_device_class = None

    @staticmethod
    def create_device_info_from_sensor(sensor) -> DeviceInfo:
        # The device model is the structure file's type (not "Bidirectional
        # Meter"); the kind of meter stays in ``details.type``.
        model = sensor.get("type") or "Meter"
        return DeviceInfo(
            identifiers={(DOMAIN, sensor["uuidAction"])},
            name=sensor["name"],
            manufacturer="Loxone",
            model=model,
        )

class LoxoneMeterChargeSensor(LoxoneMeterSensor):
    """Fill level of a storage meter in percent: ``storage`` / ``storageMax``.

    Structure file, Meter: ``storageMax`` "equals 100% filled storage". For
    an energy storage (a battery) this is the state of charge.
    """

    def __init__(self, *, storage_max: float, **kwargs):
        super().__init__(**kwargs)
        energy = self._attr_native_unit_of_measurement in ENERGY_UNITS
        self._storage_max = storage_max
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_device_class = SensorDeviceClass.BATTERY if energy else None
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_suggested_display_precision = 0
        self._attr_icon = None if energy else "mdi:gauge"
        if not energy and self._attr_name.endswith(" State of charge"):
            self._attr_name = self._attr_name.removesuffix(" State of charge") + " Fill level"

    @property
    def unique_id(self) -> str:
        return f"{self.uuidAction}-charge"

    async def event_handler(self, e):
        if self.uuidAction in e.data:
            try:
                level = float(e.data[self.uuidAction]) / self._storage_max * 100
            except (TypeError, ValueError):
                return
            self._attr_native_value = round(max(0.0, min(level, 100.0)), 1)
            self.async_schedule_update_ha_state()


class LoxoneRoomControllerTemperatureSensor(SensorEntity):
    """Sensor for IRoomControllerV2 comfort temperature states."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        name: str,
        uuid: str,
        device_info: DeviceInfo,
        parent_uuid: str,
        format_str: str | None = None,
        ms_temp_unit: int | None = None,
    ):
        self._format = format_str
        self._ms_temp_unit = ms_temp_unit
        self._attr_name = name
        self._uuid = uuid
        self._attr_unique_id = uuid
        self._attr_device_info = device_info
        self._attr_native_value = None
        self._parent_uuid = parent_uuid

    async def async_added_to_hass(self):
        """Subscribe to Loxone events."""
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT, self.event_handler)
        )

    @property
    def native_unit_of_measurement(self) -> str:
        """Same unit as the room controller: the Miniserver sends its own unit."""
        return temperature_unit_from_format(
            self._format, self._ms_temp_unit, self.hass
        )

    async def event_handler(self, e):
        if self._uuid in e.data:
            self._attr_native_value = e.data[self._uuid]
            self.async_schedule_update_ha_state()

class LoxoneRoomControllerOverrideSensor(SensorEntity):
    """Sensor for IRoomControllerV2 override reason."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, name: str, uuid: str, device_info: DeviceInfo, parent_uuid: str):
        self._attr_name = name
        self._uuid = uuid
        self._attr_unique_id = uuid
        self._attr_device_info = device_info
        # Unknown until the Miniserver sends the reason ("None" is reason 0).
        self._attr_native_value = None
        self._attr_options = list(OVERRIDE_REASONS.values())
        self._parent_uuid = parent_uuid

    async def async_added_to_hass(self):
        """Subscribe to Loxone events."""
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT, self.event_handler)
        )

    async def event_handler(self, e):
        if self._uuid in e.data:
            # No clamping: reasons above 14 used to be reported as 14.
            reason_code = int(e.data[self._uuid])
            self._attr_native_value = OVERRIDE_REASONS.get(reason_code, f"Unknown ({reason_code})")
            if self._attr_native_value.startswith("Unknown") and self._attr_native_value not in self._attr_options:
                self._attr_options.append(self._attr_native_value)
            self.async_schedule_update_ha_state()

class LoxoneClimateController(LoxoneEntity, SensorEntity):
    """Climate controller sensor that fires demand events for IRoomControllerV2.

    Reads the control list from the ClimateController's state and fires
    CLIMATE_EVENT for each linked room controller with the current demand
    (1 = heating, -1 = cooling, 0 = idle).
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.hass = kwargs["hass"]
        self._stateAttribUuids = kwargs.get("states", {})
        self._stateAttribValues = {}
        self._heat_demand = 0
        self._cool_demand = 0
        # Last demand fired per room controller. The Miniserver resends the
        # whole control list every second or so, mostly unchanged. Shared via
        # hass.data so room controllers added later can read the current value.
        self._last_demand: dict[str, int] = (
            self.hass.data.setdefault(CLIMATE_DEMAND_KEY, {}) if self.hass is not None else {}
        )
        self.type = "ClimateController"

        self._attr_device_info = get_or_create_device(
            self.unique_id, self.name, self.type, self.room
        )

    async def event_handler(self, e):
        update = False

        for key in set(self._stateAttribUuids.values()) & e.data.keys():
            raw = e.data[key]
            # Parse JSON control lists from the Miniserver
            if isinstance(raw, str) and raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    self._stateAttribValues[key] = parsed
                    # Fire demand events for each control in the list
                    heat_count = 0
                    cool_count = 0
                    for control in parsed:
                        demand = control.get("demand", 0)
                        if demand == 1:
                            heat_count += 1
                        elif demand == -1:
                            cool_count += 1
                        # Only fire when a room's demand changes: every
                        # event is written to the recorder's events table.
                        uuid = control["uuid"]
                        if self._last_demand.get(uuid) != demand:
                            self._last_demand[uuid] = demand
                            self.hass.bus.async_fire(
                                CLIMATE_EVENT,
                                {"uuid": uuid, "value": demand},
                            )
                    self._heat_demand = heat_count
                    self._cool_demand = cool_count
                except (json.JSONDecodeError, TypeError, KeyError) as err:
                    _LOGGER.debug("ClimateController JSON parse error: %s", err)
            else:
                self._stateAttribValues[key] = raw
            update = True

        if update:
            self.schedule_update_ha_state()

    @property
    def native_value(self):
        """Return summary state."""
        if self._heat_demand > 0:
            return f"Heating ({self._heat_demand})"
        if self._cool_demand > 0:
            return f"Cooling ({self._cool_demand})"
        return "Idle"

    @property
    def extra_state_attributes(self):
        """Return detailed demand attributes."""
        return {
            **self._attr_extra_state_attributes,
            "heat_demand": self._heat_demand,
            "cool_demand": self._cool_demand,
            "device_type": self.type,
        }

class LoxoneNotificationsSensor(LoxoneEntity, SensorEntity):
    _attr_should_poll = False
    _attr_name = "Loxone Notifications"
    _attr_icon = "mdi:information-outline"
    _attr_unique_id = "loxone_notifications"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, minisersver_serial, notifications_uuid, miniserver: miniserver.MiniServer, **kwargs):
        super().__init__(**kwargs)
        self._attr_device_info = miniserver.device_info
        self._miniserver_serial = minisersver_serial
        self.uuidAction = notifications_uuid
        self._state = STATE_UNKNOWN

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return f"{self._miniserver_serial}-{self._attr_unique_id}"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self._state

    async def event_handler(self, e):
        if self.uuidAction in e.data:
            self._state = e.data[self.uuidAction]
            _LOGGER.info(f"notification {e.data[self.uuidAction]}")
            self.async_schedule_update_ha_state()

class LoxoneMessageCenterSensor(LoxoneEntity, SensorEntity):
    # Its handler also reads the keys ``control`` and ``value``, which are
    # no UUIDs of the structure file.
    _message_routing = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, miniserver: miniserver.MiniServer, **kwargs):
        self._attr_state_class = kwargs.pop("state_class", None)
        self._attr_device_class = kwargs.pop("device_class", None)
        self._attr_name = kwargs.pop("name", None)
        self._attr_native_value = None  # Initialize state
        # Must be after the kwargs.pop functions!
        super().__init__(**kwargs)
        self._attr_device_info = miniserver.device_info
        self._last_update = None
        self._changed_uuid = self.states.get("changed")
        self._status = {}

    @cached_property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self.uuidAction

    async def event_handler(self, e):
        if self.uuidAction in e.data:
            data = e.data[self.uuidAction]
            self._active_entries = data

            self.async_schedule_update_ha_state()
        if self._changed_uuid in e.data:
            changed = get_datetime_from_loxone(e.data[self._changed_uuid])
            if self._last_update is None or changed > self._last_update:
                self.hass.async_create_task(
                    self.update_entries(),
                    f"Update message center entries {self.entity_id}"
                )
        control = e.data.get("control", None)
        if control and self.uuidAction in control and "getEntries" in control:
            self.hass.async_create_task(
                self.process_entries(e.data.get("value")),
                f"Process message center entries {self.entity_id}"
            )

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "status": self._status
        }

    async def update_entries(self):
        await self.hass.services.async_call(DOMAIN, "event_websocket_command", {
            "uuid": self.uuidAction,
            "value": "getEntries/2"
        })

    async def process_entries(self, value):
        max_severity = 0
        status = {}
        value = json.loads(value)
        entries = value.get("entries")
        self._last_update = dt_util.utcnow()
        issue_ids = []
        for entry in entries:
            if entry.get("isHistoric", False):
                await self.clear_history_entry(entry)
            else:
                severity = entry.get("severity", 0)
                if severity not in status:
                    status[severity] = 0
                status[severity] += 1
                if severity > max_severity:
                    max_severity = severity
                issue_ids.append(entry.get("entryUuid"))
                await self.process_active_entry(entry)

        self._status = status
        self._attr_native_value = max_severity
        self.schedule_update_ha_state()

        cleared = set(id for domain, id in ir.async_get(self.hass).issues if domain == "loxone" and id not in issue_ids)
        for id in cleared:
            _LOGGER.warning(f"issue registry has id {id} which is no longer an issue and was never deleted removing")
            ir.async_delete_issue(
                self.hass,
                DOMAIN,
                id,
            )

    async def clear_history_entry(self, entry):
        entry_id = entry.get("entryUuid")
        ir.async_delete_issue(
            self.hass,
            DOMAIN,
            entry_id,
        )

    async def process_active_entry(self, entry):
        entry_id = entry.get("entryUuid")
        affected_uuids = entry.get("affectedUuids", None)
        source_uuid = entry.get("sourceUuid", None)
        message = entry.get("desc")
        message = message.replace("<br><br>Further details can be found under the following link.", "\n")
        help_link = entry.get("helpLink", None)
        title = entry.get("title")
        event_id = entry.get("eventId")
        name = entry.get("affectedName", "Unknown")
        severity = entry.get("severity", 0)
        severity_str = "Critical" if severity > 3 else "Error" if severity > 2 else "Warning" if severity > 1 else "Info"
        timestamps = entry.get("timestamps")
        timestamp = dt_util.utc_from_timestamp(timestamps[0])
        message += f"\n\nOccured at: {timestamp}"
        _LOGGER.info(f"Message Center Status {timestamp} {severity_str} {event_id} {title} {name}")
        issue_severity = ir.IssueSeverity.WARNING
        if severity > 3:
            issue_severity = ir.IssueSeverity.CRITICAL
        elif severity > 2:
            issue_severity = ir.IssueSeverity.ERROR

        entities = er.async_get(self.hass).entities.get_entries_for_config_entry_id(self.platform.config_entry.entry_id) if self.platform.config_entry else None
        translation_placeholders = {
            "name": name,
            "message_name": name,
            "title": title,
            "description": message,
        }
        data = {
            "entry": entry,
            "devices": []
        }
        for affected in affected_uuids:
            device = get_device(affected, {})
            if device and entities:
                data["devices"].append(device)
                entity = next(filter(lambda c: c.unique_id == affected, entities), None)
                if entity:
                    device_name = entity.name if entity.name else entity.original_name
                    translation_placeholders["entity_id"] = entity.entity_id
                    translation_placeholders["description"] += f"\n[{device_name}](/?more-info-entity-id={entity.entity_id})"
                    if source_uuid == affected:
                        translation_placeholders["name"] = device_name
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            entry_id,
            is_fixable=False,
            is_persistent=True,
            severity=issue_severity,
            translation_key="loxone_device_status",
            translation_placeholders=translation_placeholders,
            learn_more_url=help_link,
            data=data,
        )