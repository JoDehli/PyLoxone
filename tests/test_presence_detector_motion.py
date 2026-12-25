"""The PresenceDetector is a motion sensor (Detected / Clear, not Home /
Away); the presence input of a Ventilation stays presence."""

from types import SimpleNamespace

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities


def _ctx(control):
    return SetupContext(None, SimpleNamespace(options={}, data={}, entry_id="e"), SimpleNamespace(temp_unit=0),
                        {"controls": {control["uuidAction"]: control}, "rooms": {}, "cats": {}}, None)


def test_presence_detector_is_motion():
    control = {"name": "Hallway", "type": "PresenceDetector", "uuidAction": "pm000000-0000-0000-ffff000000000001",
               "room": "", "cat": "", "details": {}, "states": {"active": "s-active"}}
    (sensor,) = build_control_entities(Platform.BINARY_SENSOR, _ctx(control))
    assert sensor.device_class == BinarySensorDeviceClass.MOTION


def test_ventilation_presence_stays_presence():
    control = {"name": "Hall ventilation", "type": "Ventilation", "uuidAction": "pm000000-0000-0000-ffff000000000002",
               "room": "", "cat": "", "details": {"hasPresence": True, "hasIndoorHumidity": False,
                                                  "hasAirQuality": False},
               "states": {"presence": "s-presence", "speed": "s-speed", "mode": "s-mode"}}
    (sensor,) = build_control_entities(Platform.BINARY_SENSOR, _ctx(control))
    assert sensor.device_class == BinarySensorDeviceClass.PRESENCE
