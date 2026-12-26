"""Every entity of the test structure uses values Home Assistant accepts:
a device class of its own domain, a unit that fits the sensor or number
device class, and a state class that is possible for it (Home Assistant's
DEVICE_CLASS_UNITS and DEVICE_CLASS_STATE_CLASSES)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.button import ButtonDeviceClass
from homeassistant.components.cover import CoverDeviceClass
from homeassistant.components.media_player import MediaPlayerDeviceClass
from homeassistant.components.number import NumberDeviceClass
from homeassistant.components.number.const import DEVICE_CLASS_UNITS as NUMBER_UNITS
from homeassistant.components.sensor import (DEVICE_CLASS_STATE_CLASSES, DEVICE_CLASS_UNITS, SensorDeviceClass,
                                             SensorStateClass)
from homeassistant.components.switch import SwitchDeviceClass

SNAPSHOTS = Path(__file__).parent / "snapshots"
DEVICE_CLASSES = {
    "binary_sensor": BinarySensorDeviceClass,
    "button": ButtonDeviceClass,
    "cover": CoverDeviceClass,
    "media_player": MediaPlayerDeviceClass,
    "number": NumberDeviceClass,
    "sensor": SensorDeviceClass,
    "switch": SwitchDeviceClass,
}
# Entity domains without device classes in Home Assistant.
NO_DEVICE_CLASS = {"alarm_control_panel", "climate", "fan", "light", "lock", "remote", "scene", "select", "text",
                   "update", "valve", "water_heater", "event", "siren", "vacuum", "lawn_mower", "camera", "image",
                   "date", "time", "datetime"}

ENTRIES = [
    entry
    for name in ("controls_baseline.json", "controls_baseline_subcontrols.json")
    for entry in json.loads((SNAPSHOTS / name).read_text())
]


def _id(entry):
    return entry["entity_id"]


@pytest.mark.parametrize("entry", ENTRIES, ids=_id)
def test_entity_values_are_valid_in_home_assistant(entry):
    domain = entry["domain"]
    attributes = entry.get("attributes") or {}
    device_class = attributes.get("device_class")
    unit = attributes.get("unit_of_measurement")
    state_class = attributes.get("state_class")
    if device_class is not None:
        assert domain not in NO_DEVICE_CLASS, f"{domain} has no device classes, got {device_class!r}"
        assert domain in DEVICE_CLASSES, f"unchecked domain {domain}"
        device_class = DEVICE_CLASSES[domain](device_class)  # raises for a value Home Assistant does not know
    if domain == "sensor" and device_class is not None:
        units = DEVICE_CLASS_UNITS.get(device_class)
        if units is not None:
            assert unit in units, f"unit {unit!r} not valid for {device_class}"
        classes = DEVICE_CLASS_STATE_CLASSES.get(device_class)
        if state_class is not None and classes is not None:
            assert SensorStateClass(state_class) in classes, f"state class {state_class} impossible for {device_class}"
    if domain == "number" and device_class is not None:
        units = NUMBER_UNITS.get(device_class)
        if units is not None:
            assert unit in units, f"unit {unit!r} not valid for {device_class}"
