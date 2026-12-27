"""Every device that reports whether it is online has a diagnostic "Online" sensor."""

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import EntityCategory, Platform

from tests.spec_helpers import build, make_control, push

UUID = "on000000-0000-0000-ffff000000000001"


# (type, state, details, key, {value: is_on})
CASES = [
    ("Jalousie", "deviceState", {"animation": 0}, "online", {0: None, 1: False, 2: True}),
    ("SteakThermo", "deviceState", {}, "online", {0: True, 1: False, 2: False, 3: True, 4: None}),
    ("AlarmClock", "deviceState", {"hasNightLight": True}, "nightlight-online", {0: None, 1: False, 2: True}),
    ("AudioZone", "serverState", {}, "server-online", {-2: False, -1: None, 0: False, 1: False, 2: True}),
    ("AudioZone", "clientState", {"clientType": 1}, "client-online", {0: False, 2: True}),
    ("AudioZoneV2", "serverState", {}, "server-online", {-5: False, 2: True}),
    ("AudioZoneV2", "clientState", {}, "client-online", {-4: False, 2: True}),
    ("CarCharger", "status", {}, "online", {0: False, 1: False, 2: True}),
    ("PoolController", "error", {}, "online", {0: True, 2: True, 3: False}),
    ("Fronius", "online", {}, "online", {0: True, 1: False}),
    ("NfcCodeTouch", "deviceState", {}, "online", {0: True, 1: False}),
]


@pytest.mark.parametrize(("control_type", "state", "details", "key", "values"), CASES)
async def test_online_is_a_diagnostic_connectivity_sensor(control_type, state, details, key, values):
    control = make_control(control_type, UUID, [state], details=details, name="Device")
    sensor = build(Platform.BINARY_SENSOR, control).by_key()[key]
    assert sensor.device_class == BinarySensorDeviceClass.CONNECTIVITY
    assert sensor.entity_category == EntityCategory.DIAGNOSTIC
    for value, expected in values.items():
        await push([sensor], **{state: value})
        assert sensor.is_on is expected, (value, sensor.is_on)


def test_nightlight_online_only_with_a_nightlight():
    control = make_control("AlarmClock", UUID, ["deviceState"], details={}, name="Device")
    assert "nightlight-online" not in build(Platform.BINARY_SENSOR, control).by_key()
