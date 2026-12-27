"""LightController (V1) and ColorPicker (V1) against the structure file 17.3."""

from homeassistant.components.light import ColorMode
from homeassistant.const import Platform

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls.light_controller_v1 import parse_scenes
from tests.spec_helpers import build, make_control, push
from tests.device_info import field

UUID = "ll000000-0000-0000-ffff000000000001"
PICKER = f"{UUID}/picker"


def _controller(picker_type="Rgb"):
    sub = {"name": "Stripe", "type": "ColorPicker", "uuidAction": PICKER, "details": {"pickerType": picker_type},
           "states": {"color": "s-color", "favorites": "s-favorites"}}
    return make_control("LightController", UUID, ["activeScene", "sceneList"], name="Hall light",
                        subControls={PICKER: sub})


def test_parse_scenes():
    assert parse_scenes('1="Szene1",2="Read \\"me\\"",7="Szene7"') == {1: "Szene1", 2: 'Read "me"', 7: "Szene7"}


async def test_controller_scenes_as_effects():
    lights = build(Platform.LIGHT, _controller())
    controller = next(light for light in lights if light.unique_id == UUID)
    await push([controller], activeScene=2, sceneList='1="Evening",2="Reading"')
    assert controller.is_on is True
    assert controller.effect == "Reading"
    assert controller.effect_list == ["Evening", "Reading"]
    await controller.async_turn_on(effect="Evening")
    await controller.async_turn_on()
    await controller.async_turn_off()
    await push([controller], activeScene=0)
    assert controller.is_on is False
    assert lights.sent == ["1", "on", "off"]


async def test_color_picker_is_a_light_on_its_own_device():
    lights = build(Platform.LIGHT, _controller())
    picker = next(light for light in lights if light.unique_id == PICKER)
    assert field(picker.device_info, "model") == "ColorPicker"
    assert field(picker.device_info, "via_device") == (DOMAIN, UUID)
    assert picker.name == "Hall light Stripe"
    await push([picker], color="hsv(120,50,40)")
    assert picker.hs_color == (120, 50)
    assert picker.brightness == 102
    await picker.async_turn_on(hs_color=(10, 20), brightness=255)
    await picker.async_turn_off()
    assert lights.sent == ["hsv(10,20,100)", "off"]


async def test_lumitech_picker():
    lights = build(Platform.LIGHT, _controller("Lumitech"))
    picker = next(light for light in lights if light.unique_id == PICKER)
    assert ColorMode.COLOR_TEMP in picker.supported_color_modes
    await push([picker], color="lumitech(80,4000)")
    assert picker.color_mode == ColorMode.COLOR_TEMP
    assert picker.color_temp_kelvin == 4000
    await picker.async_turn_on(color_temp_kelvin=9000, brightness=128)
    assert lights.sent == ["lumitech(50,6500)"]
