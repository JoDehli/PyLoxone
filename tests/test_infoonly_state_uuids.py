"""InfoOnlyAnalog follows its state "value", InfoOnlyDigital its state
"active" (structure file 17.3), also when that uuid is not uuidAction."""

from types import SimpleNamespace

from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities


def _build(platform, control_type, states):
    uuid = f"io000000-0000-0000-ffff-{control_type.lower()}"
    control = {"name": control_type, "type": control_type, "uuidAction": uuid, "room": "", "cat": "",
               "details": {"format": "%.1f"}, "states": states}
    ctx = SetupContext(None, None, None, {"controls": {uuid: control}, "rooms": {}, "cats": {}}, None)
    (entity,) = build_control_entities(platform, ctx)
    entity.async_schedule_update_ha_state = lambda *a, **k: None
    return entity, uuid


async def test_analog_follows_value_state():
    sensor, uuid = _build(Platform.SENSOR, "InfoOnlyAnalog", {"value": "state-value"})
    await sensor.event_handler(SimpleNamespace(data={uuid: 1.0}))
    assert sensor.native_value is None
    await sensor.event_handler(SimpleNamespace(data={"state-value": 21.5}))
    assert sensor.native_value == 21.5


async def test_analog_without_value_state_uses_uuid_action():
    sensor, uuid = _build(Platform.SENSOR, "InfoOnlyAnalog", {})
    await sensor.event_handler(SimpleNamespace(data={uuid: 3.0}))
    assert sensor.native_value == 3.0


async def test_digital_follows_active_state():
    sensor, uuid = _build(Platform.BINARY_SENSOR, "InfoOnlyDigital", {"active": "state-active"})
    await sensor.event_handler(SimpleNamespace(data={uuid: 1}))
    assert sensor.is_on is None
    await sensor.event_handler(SimpleNamespace(data={"state-active": 1}))
    assert sensor.is_on is True
