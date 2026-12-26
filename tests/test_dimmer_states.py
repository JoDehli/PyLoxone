"""Dimmer (structure file 17.3): position, min, max and step are visible; Position number."""

from types import SimpleNamespace

from homeassistant.const import EntityCategory, Platform

from custom_components.loxone.controls import SetupContext, build_control_entities
from tests.device_info import field
from tests.spec_helpers import build, loxconfig, make_control, push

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
    # The position state is a diagnostic sensor too.
    assert sensors["position-state"].native_value == 40
    assert sensors["position-state"].entity_category == EntityCategory.DIAGNOSTIC
    await position.async_set_native_value(65)
    assert numbers.sent == ["65"]


LC_UUID = "1c000000-0000-0000-ffff000000000001"
CIRCUIT = f"{LC_UUID}/AI1"
MASTER = f"{LC_UUID}/masterValue"


def _light_controller():
    circuit = {"name": "Dimmer AI1", "type": "Dimmer", "uuidAction": CIRCUIT,
               "states": {name: f"c-{name}" for name in ("position", "min", "max", "step")}}
    master = {"name": "Master", "type": "Dimmer", "uuidAction": MASTER,
              "states": {name: f"m-{name}" for name in ("position", "min", "max", "step")}}
    return make_control("LightControllerV2", LC_UUID, ["activeMoods", "moodList"], name="Kitchen",
                        details={"masterValue": MASTER}, subControls={CIRCUIT: circuit, MASTER: master})


def _build(platform, generate_subcontrols):
    entry = SimpleNamespace(options={"generate_lightcontroller_subcontrols": generate_subcontrols})
    entities = build_control_entities(platform, SetupContext(None, entry, None, loxconfig(_light_controller()), None))
    # The circuit's entities only (the controller has sensors of its own).
    entities = [e for e in entities if e.unique_id.startswith(f"{LC_UUID}/")]
    for entity in entities:
        entity.async_write_ha_state = lambda: None
    return entities


async def test_light_controller_circuit_gets_position_number_and_sensors():
    numbers = [n for n in _build(Platform.NUMBER, True) if n.unique_id.startswith(CIRCUIT)]
    sensors = [s for s in _build(Platform.SENSOR, True) if s.unique_id.startswith(CIRCUIT)]
    assert [n.unique_id for n in numbers] == [f"{CIRCUIT}-position"]
    assert {s.unique_id for s in sensors} == {f"{CIRCUIT}-{key}" for key in ("position-state", "min", "max", "step")}
    (position,) = numbers
    sent = []
    position.send = sent.append
    await position.async_set_native_value(30)
    assert sent == ["30"]
    # On the light's device, below the controller, named like the light.
    device = position.device_info
    assert field(device, "identifiers") == {("loxone", CIRCUIT)}
    assert field(device, "name") == "Kitchen-Dimmer AI1"
    assert field(device, "via_device") == ("loxone", LC_UUID)
    assert position.name == "Kitchen-Dimmer AI1 Position"
    assert all(e.entity_registry_enabled_default for e in (*numbers, *sensors))


def test_light_controller_circuit_entities_follow_the_subcontrol_option():
    entities = [e for e in (*_build(Platform.NUMBER, False), *_build(Platform.SENSOR, False))
                if e.unique_id.startswith(CIRCUIT)]
    assert entities and not any(e.entity_registry_enabled_default for e in entities)


async def test_master_brightness_gets_position_number_on_the_controller_device():
    # Enabled like the "Master brightness" light, also without the sub-control option.
    numbers = [n for n in _build(Platform.NUMBER, False) if n.unique_id.startswith(MASTER)]
    sensors = [s for s in _build(Platform.SENSOR, False) if s.unique_id.startswith(MASTER)]
    assert [n.unique_id for n in numbers] == [f"{MASTER}-position"]
    assert {s.unique_id for s in sensors} == {f"{MASTER}-{key}" for key in ("position-state", "min", "max", "step")}
    (position,) = numbers
    assert position.name == "Kitchen Master brightness Position"
    assert field(position.device_info, "identifiers") == {("loxone", LC_UUID)}
    assert all(e.entity_registry_enabled_default for e in (*numbers, *sensors))
    sent = []
    position.send = sent.append
    await position.async_set_native_value(80)
    assert sent == ["80"]

