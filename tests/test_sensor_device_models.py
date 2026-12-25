"""The devices of the simple sensor blocks have the Loxone type as model."""

import pytest
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities
from tests.device_info import field


@pytest.mark.parametrize(("control_type", "platform", "states"), [
    ("InfoOnlyAnalog", Platform.SENSOR, {"value": "v"}),
    ("InfoOnlyDigital", Platform.BINARY_SENSOR, {"active": "a"}),
    ("SmokeAlarm", Platform.BINARY_SENSOR, {"level": "l"}),
    ("PresenceDetector", Platform.BINARY_SENSOR, {"active": "a"}),
])
def test_device_model_is_the_loxone_type(control_type, platform, states):
    uuid = f"dm000000-0000-0000-ffff-{control_type.lower()}"
    control = {"name": control_type, "type": control_type, "uuidAction": uuid, "room": "", "cat": "",
               "details": {"format": "%.1f"}, "states": {k: f"{uuid}-{v}" for k, v in states.items()}}
    ctx = SetupContext(None, None, None, {"controls": {uuid: control}, "rooms": {}, "cats": {}}, None)
    (entity,) = build_control_entities(platform, ctx)
    assert field(entity.device_info, "model") == control_type
