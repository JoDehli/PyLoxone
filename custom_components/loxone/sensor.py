# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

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
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_platform, issue_registry as ir, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

from homeassistant.const import Platform
from .const import (CLIMATE_DEMAND_KEY, CLIMATE_EVENT, CONF_ACTIONID,
                    CONF_SENSOR_KEYWORDS, DOMAIN, EVENT, SENDDOMAIN,
                    SUPPORT_ALARM_CLOCK, SUPPORT_DAYTIMER_OVERRIDE, SUPPORT_HOURCOUNTER,
                    SUPPORT_SPOT_PRICE,
                    THROTTLE_KEEP_ALIVE_TIME)
from .climate_controller import (ACTIONS as CLIMATE_CONTROLLER_ACTIONS,
                                 ClimateControllerMixin, async_handle_action)
from .controls import SetupContext, build_control_entities
from .controls.alarm_clock import ACTIONS as ALARM_CLOCK_ACTIONS
from .controls.base import ControlEntity
from .controls.daytimer import ACTIONS as DAYTIMER_ACTIONS
from .controls.hourcounter import ACTIONS as HOURCOUNTER_ACTIONS
from .controls.spot_price_optimizer import ACTIONS as SPOT_PRICE_ACTIONS
from .helpers import (clean_unit, get_datetime_from_loxone, get_device,
                      get_or_create_device, parse_loxone_state_code,
                      parse_sensor_keyword_rules, temperature_unit_from_format)
from .issues import MESSAGE_CENTER_ISSUE_KEY, message_center_issue_ids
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
# 21-28 are not in the spec yet; they follow the OverrideReason enum of the
# Loxone web interface. The names are the states; their texts are in
# translations/*.json.
OVERRIDE_REASONS = {
    0: "none",
    1: "presence",
    2: "window_open",
    3: "comfort_override",
    4: "eco_override",
    5: "eco_plus_override",
    6: "prepare_heat_up",
    7: "prepare_cool_down",
    8: "overridden_by_source",
    9: "cooling_forbidden",
    10: "heating_forbidden",
    11: "manual",
    12: "no_cooling_available",
    13: "no_heating_available",
    14: "low_request",
    15: "pause_timer",
    16: "different_mode",
    17: "load_shedding",
    18: "locked",
    19: "device_offline",
    20: "different_mode_than_central",
    21: "air_device_inactive",
    22: "mode_differs_from_ac_central",
    23: "mode_differs_from_ac_unit",
    24: "heating_outdoor_temperature_limit",
    25: "cooling_outdoor_temperature_limit",
    26: "heating_mode_disabled",
    27: "cooling_mode_disabled",
    28: "ac_silent_mode",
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
    for state_class in (
        SensorStateClass.MEASUREMENT,
        SensorStateClass.TOTAL_INCREASING,
        SensorStateClass.MEASUREMENT_ANGLE,
    ):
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


def _wildcard(text: str) -> str:
    """Regular expression for ``text``, where only ``*`` is special."""
    return ".*".join(re.escape(part) for part in re.split(r"\*+", text))


def _keyword_in(keyword: str, text: str) -> bool:
    """Whether ``keyword`` is anywhere in ``text``."""
    if "*" not in keyword:
        return keyword in text
    return re.search(_wildcard(keyword), text) is not None


def _room_rule_matches(rule: str, room: str, name: str, category: str) -> bool:
    """Whether ``room/keyword`` applies; the room must be the whole room name.

    Every slash is tried, as a room or a sensor can have one in its name.
    """
    parts = rule.split("/")
    for i in range(1, len(parts)):
        keyword = "/".join(parts[i:]).strip()
        if re.fullmatch(_wildcard("/".join(parts[:i]).strip()), room) and (
            _keyword_in(keyword, name) or _keyword_in(keyword, category)
        ):
            return True
    return False


def match_sensor_description(
    unit: str,
    name: str = "",
    category: str = "",
    room: str = "",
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
    room_lower = room.strip().lower()
    for desc in (*custom, *SENSOR_TYPES):
        if unit not in desc.loxone_format_strings:
            continue
        if not desc.category_keywords and not desc.name_keywords:
            return desc
        cat_match = any(_keyword_in(kw, cat_lower) for kw in desc.category_keywords)
        name_match = any(_keyword_in(kw, name_lower) for kw in desc.name_keywords)
        if cat_match or name_match:
            return desc
        if any(_room_rule_matches(kw, room_lower, name_lower, cat_lower) for kw in desc.name_keywords):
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

    platform = entity_platform.async_get_current_platform()
    for name, (schema, method) in CLIMATE_CONTROLLER_ACTIONS.items():
        platform.async_register_entity_service(
            name, schema, partial(async_handle_action, method=method)
        )
    # Only Daytimer sensors have the feature, so other sensors are left out.
    for name, (schema, method) in DAYTIMER_ACTIONS.items():
        platform.async_register_entity_service(name, schema, method, [SUPPORT_DAYTIMER_OVERRIDE])
    # The same for alarm clocks.
    for name, (schema, method) in ALARM_CLOCK_ACTIONS.items():
        platform.async_register_entity_service(name, schema, method, [SUPPORT_ALARM_CLOCK])
    # And for maintenance counters.
    for name, (schema, method) in HOURCOUNTER_ACTIONS.items():
        platform.async_register_entity_service(name, schema, method, [SUPPORT_HOURCOUNTER])
    # And for spot price optimizers.
    for name, (schema, method) in SPOT_PRICE_ACTIONS.items():
        platform.async_register_entity_service(name, schema, method, [SUPPORT_SPOT_PRICE])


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

    _attr_translation_key = "text"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._state = STATE_UNKNOWN

    async def event_handler(self, e):
        text_uuid = self.states.get("text")
        if text_uuid and text_uuid in e.data:
            self._state = str(e.data[text_uuid])
            self.async_schedule_update_ha_state()

    # No device class: Home Assistant has none for text. The Loxone type is
    # in the ``device_type`` attribute.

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
        self._attr_native_unit_of_measurement = clean_unit(lox_format) or None
        self._parent_id = kwargs.get("parent_id")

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
        self._attr_device_info = get_or_create_device(
            _uuid, self.name, self.type, self.room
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
            room=self.room or "",
            custom=custom,
        )
        if desc:
            self.entity_description = desc
            if desc.device_class == SensorDeviceClass.ILLUMINANCE:
                # Loxone also writes "Lx" or "lux"; Home Assistant only takes "lx".
                self._attr_native_unit_of_measurement = LIGHT_LUX
            self._attr_state_class = desc.state_class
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
        if self.uuidAction in e.data:
            self._attr_native_value = e.data[self.uuidAction]
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type + "_sensor",
        }


class LoxoneMeterSensor(LoxoneSensor, SensorEntity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        device_info = kwargs.get("device_info")
        if device_info:
            self._attr_device_info = device_info

    @staticmethod
    def create_device_info_from_sensor(sensor) -> DeviceInfo:
        try:
            # For legacy Meter
            model = sensor["details"]["type"].capitalize() + " Meter"
        except (KeyError, TypeError):
            model = "Meter"
        return DeviceInfo(
            identifiers={(DOMAIN, sensor["uuidAction"])},
            name=sensor["name"],
            manufacturer="Loxone",
            model=model,
        )

class LoxoneRoomControllerTemperatureSensor(LoxoneEntity, SensorEntity):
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
        self.uuidAction = uuid
        self._attr_unique_id = uuid
        self._attr_device_info = device_info
        self._attr_native_value = None
        self._parent_uuid = parent_uuid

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

class LoxoneRoomControllerOverrideSensor(LoxoneEntity, SensorEntity):
    """Sensor for IRoomControllerV2 override reason."""

    _attr_translation_key = "override_reason"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, name: str, uuid: str, device_info: DeviceInfo, parent_uuid: str):
        self._attr_name = name
        self._uuid = uuid
        self.uuidAction = uuid
        self._attr_unique_id = uuid
        self._attr_device_info = device_info
        self._attr_native_value = OVERRIDE_REASONS[0]
        self._attr_options = list(OVERRIDE_REASONS.values())
        self._parent_uuid = parent_uuid

    async def event_handler(self, e):
        if self._uuid in e.data:
            # No clamping: reasons above 14 used to be reported as 14.
            reason_code = int(e.data[self._uuid])
            self._attr_native_value = OVERRIDE_REASONS.get(reason_code, f"unknown_{reason_code}")
            if self._attr_native_value not in self._attr_options:
                self._attr_options.append(self._attr_native_value)
            self.async_schedule_update_ha_state()

# Structure File V17.0, p. 51, ClimateControllerUS currentStatus.
# The documented bit numbers are one-based; unknown bits stay in the raw code.
_HVAC_STATUS_FLAGS = (
    "heating_stage_1",
    "heating_stage_2",
    "emergency_heating",
    "cooling_stage_1",
    "cooling_stage_2",
    "switching_to_cooling",
    "switching_to_heating",
    "reversing_valve_delay",
    "fan_overrun_delay",
    "minimum_off_time_delay",
    "heating_outdoor_temperature_limit",
    "cooling_outdoor_temperature_limit",
    "insufficient_cooling_demand",
    "insufficient_heating_demand",
)


def _hvac_status_flags(status: int) -> list[str]:
    """Decode known set bits; the raw code remains independently available."""
    return [
        flag for bit, flag in enumerate(_HVAC_STATUS_FLAGS) if status & (1 << bit)
    ]


class LoxoneClimateController(ClimateControllerMixin, LoxoneEntity, SensorEntity):
    """Climate controller sensor that fires demand events for IRoomControllerV2.

    Reads the control list from the ClimateController's state and fires
    CLIMATE_EVENT for each linked room controller with the current demand
    (1 = heating, -1 = cooling, 0 = idle).
    """

    _attr_translation_key = "climate_controller"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["heating", "cooling", "idle"]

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
        self._last_demand: dict[str, int] = self.hass.data.setdefault(
            CLIMATE_DEMAND_KEY, {}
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
            if (
                key == self._stateAttribUuids.get("controls")
                and isinstance(raw, str)
                and raw.startswith("[")
            ):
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
        """Return summary state; the room counts are attributes."""
        if self._heat_demand > 0:
            return "heating"
        if self._cool_demand > 0:
            return "cooling"
        return "idle"

    @property
    def extra_state_attributes(self):
        """Return linked-room counts and native HVAC diagnostics."""
        attrs = {
            **self._attr_extra_state_attributes,
            **self._controller_attributes(),
            "heat_demand": self._heat_demand,
            "cool_demand": self._cool_demand,
            "device_type": self.type,
        }
        for state_name, attribute_name in (
            ("stage", "stage"),
            ("currentStatus", "current_status"),
        ):
            state_uuid = self._stateAttribUuids.get(state_name)
            value = parse_loxone_state_code(self._stateAttribValues.get(state_uuid))
            if value is not None:
                attrs[attribute_name] = value
        status = attrs.get("current_status")
        if status is not None and status >= 0:
            attrs["current_status_flags"] = _hvac_status_flags(status)
        return attrs

class LoxoneHVACPercentageSensor(ControlEntity, SensorEntity):
    """An optional diagnostic sensor for a native HVAC percentage."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        control: dict,
        state_uuid: str,
        *,
        key: str,
        label: str,
        state_class: SensorStateClass | None,
    ) -> None:
        """Follow one native state while sharing the parent HVAC device."""
        super().__init__(control, key=key, suffix=label)
        self._state_uuid = state_uuid
        self._attr_state_class = state_class

    async def event_handler(self, event: Event) -> None:
        """Store a valid percentage when the Miniserver pushes its state."""
        value = event.data.get(self._state_uuid)
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 0 <= value <= 100  # noqa: PLR2004
            and value != self.native_value
        ):
            self._attr_native_value = value
            self.async_write_ha_state()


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
    _attr_translation_key = "message_center"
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

        # Only issues of this Miniserver's message center: the integration's own
        # repair issues (see issues.py) and those of other Miniservers are not
        # in the entry list and must stay. Issues stored by older versions have
        # no owner; their Miniserver creates them again if they are active.
        cleared = message_center_issue_ids(
            self.hass, self.platform.config_entry.entry_id, include_unowned=True
        ).difference(issue_ids)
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
            "devices": [],
            "config_entry_id": self.platform.config_entry.entry_id,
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
            translation_key=MESSAGE_CENTER_ISSUE_KEY,
            translation_placeholders=translation_placeholders,
            learn_more_url=help_link,
            data=data,
        )
