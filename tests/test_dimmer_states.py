"""Dimmer (structure file 17.3): position, min, max and step are visible; Position number."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "d1000000-0000-0000-ffff000000000001"
CONTROL = make_control("Dimmer", UUID, ["position", "min", "max", "step"], name="Desk")


async def test_light_attributes():
    built = build(Platform.LIGHT, {**CONTROL, "async_add_devices": None})
    (light,) = built
    light.async_schedule_update_ha_state = lambda *a, **k: None
    await push([light], min=10, max=90, step=5, position=40)
    attributes = light.extra_state_attributes
    assert (attributes["position"], attributes["min"], attributes["max"], attributes["step"]) == (40, 10, 90, 5)
    assert light.is_on is True


async def test_position_number_and_sensors():
    numbers = build(Platform.NUMBER, CONTROL)
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    position = numbers.by_key()["position"]
    await push([position, *sensors.values()], position=40, min=10, max=90, step=5)
    assert position.native_value == 40
    assert (sensors["min"].native_value, sensors["max"].native_value, sensors["step"].native_value) == (10, 90, 5)
    await position.async_set_native_value(65)
    assert numbers.sent == ["65"]

