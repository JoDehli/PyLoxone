# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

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
from .const import CONF_SENSOR_KEYWORDS, OPENING_CONTACT_DEVICE_CLASSES
from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .helpers import (get_or_create_device, keyword_in, parse_sensor_keyword_rules,
                      room_keyword_matches)
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)
NEW_SENSOR = "binairy_sensors"
DEFAULT_NAME = "Loxone Binary Sensor"

LOXONE_DEVICE_CLASS_MAP: dict[str, BinarySensorDeviceClass] = {
    "presence": BinarySensorDeviceClass.PRESENCE,
    "smoke": BinarySensorDeviceClass.SMOKE,
}


# InfoOnlyDigital uses the same keyword matching as analog sensors. Require
# word boundaries for contacts and use wildcards for German compound names.
OPENING_CONTACT_KEYWORDS = {
    BinarySensorDeviceClass.GARAGE_DOOR: ("garage door", "garage doors"),
    BinarySensorDeviceClass.OPENING: ("gate contact", "opening contact"),
    BinarySensorDeviceClass.DOOR: (
        "door", "doors", "dveře", "dvere", "porte", "portes",
        "*tür", "*tuer", "*türkontakt", "*tuerkontakt",
    ),
    BinarySensorDeviceClass.WINDOW: (
        "window", "windows", "okno", "okna", "fenêtre", "fenetre", "fenêtres", "fenetres",
        "*fenster", "*fensterkontakt",
    ),
}

CLOSED_LABELS = frozenset(
    {"closed", "zu", "geschlossen", "fermé", "ferme", "fermée", "fermee", "zavřeno", "zavreno"}
)
OPEN_LABELS = frozenset(
    {"open", "auf", "offen", "geöffnet", "geoeffnet", "ouvert", "ouverte", "otevřeno", "otevreno"}
)


def match_opening_contact(
    name: str,
    category: str,
    room: str,
    custom: tuple[tuple[str, BinarySensorDeviceClass], ...],
    *,
    infer: bool,
) -> BinarySensorDeviceClass | None:
    """Apply custom rules first, then infer a class from the name or category."""
    name, category, room = name.lower(), category.lower(), room.strip().lower()
    for keyword, device_class in custom:
        if (
            keyword_in(keyword, name)
            or keyword_in(keyword, category)
            or room_keyword_matches(keyword, room, name, category)
        ):
            return device_class

    if not infer:
        return None

    for text in (name, category):
        normalized_text = text.replace("_", " ")
        for device_class, keywords in OPENING_CONTACT_KEYWORDS.items():
            if any(keyword_in(keyword, normalized_text, whole_words=True) for keyword in keywords):
                return device_class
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
    try:
        rules = parse_sensor_keyword_rules(config_entry.options.get(CONF_SENSOR_KEYWORDS))
    except ValueError as err:
        _LOGGER.warning("Ignoring invalid sensor keyword rule: %s", err)
        rules = []
    custom = tuple(
        (keyword, BinarySensorDeviceClass(device_class))
        for keyword, device_class in rules
        if device_class in OPENING_CONTACT_DEVICE_CLASSES
    )
    if custom:
        for entity in entities:
            if isinstance(entity, LoxoneDigitalSensor) and entity.type == "digital":
                entity.classify_opening_contact(custom)

    async_add_entities(entities)


class LoxoneDigitalSensor(ControlEntity, BinarySensorEntity):
    """Representation of a binary Loxone device."""

    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_available = False

    def __init__(self, control: dict):
        super().__init__(control)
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
                self._state_uuid = self.uuidAction
        else:
            self._state_uuid = self.uuidAction

        self._state = STATE_UNKNOWN
        self._format = self._get_format(self.details.get("format", ""))
        self._parent_id = control.get("parent_id", None)
        self._on_state = STATE_ON
        self._off_state = STATE_OFF
        self._attr_available = True
        self._attr_device_class = LOXONE_DEVICE_CLASS_MAP.get(self.type)
        self._inverted = False
        if self.type == "digital":
            self.classify_opening_contact()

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

    def classify_opening_contact(
        self, custom: tuple[tuple[str, BinarySensorDeviceClass], ...] = ()
    ) -> None:
        """Classify a generic digital input before registering it with HA."""
        # Loxone's labels define what 1 and 0 mean for this input. Require
        # a complementary pair before inferring an opening device class.
        text = self.details.get("text")
        on_label = text.get("on") if isinstance(text, dict) else None
        off_label = text.get("off") if isinstance(text, dict) else None
        on = on_label.strip().casefold() if isinstance(on_label, str) else ""
        off = off_label.strip().casefold() if isinstance(off_label, str) else ""
        on_means_closed = on in CLOSED_LABELS and off in OPEN_LABELS
        on_means_open = on in OPEN_LABELS and off in CLOSED_LABELS

        self._attr_device_class = match_opening_contact(
            self.name or "", self.cat or "", self.room or "", custom,
            infer=on_means_closed or on_means_open,
        )
        self._inverted = self._attr_device_class in OPENING_CONTACT_DEVICE_CLASSES and on_means_closed

    async def event_handler(self, e):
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
            if self._inverted:
                on = not on
            self._state = self._on_state if on else self._off_state
            if not self._attr_available:
                self._attr_available = True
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
