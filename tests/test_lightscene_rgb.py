"""LightsceneRGB against the structure file 17.3."""

from homeassistant.const import Platform

from custom_components.loxone.controls.light_scene_parsing import parse_hsv, scene_names
from tests.spec_helpers import build, make_control, push

UUID = "ll000000-0000-0000-ffff000000000002"


def test_parsing():
    assert scene_names(["Red", "Blue"]) == {1: "Red", 2: "Blue"}
    assert scene_names({"3": "Party", "x": "bad"}) == {3: "Party"}
    assert scene_names({}) == {}
    assert parse_hsv("hsv(10, 50, 100)") == (10, 50, 100)
    assert parse_hsv("rgb(1,2,3)") is None


async def test_scenes_and_colour():
    control = make_control("LightsceneRGB", UUID, ["activeScene", "color"], details={"sceneList": ["Red", "Blue"]},
                           name="Cinema")
    lights = build(Platform.LIGHT, control)
    (light,) = lights
    await push([light], activeScene=2, color="hsv(240,100,80)")
    assert light.is_on is True
    assert light.effect == "Blue"
    assert light.extra_state_attributes["hs_color"] == [240, 100]
    await light.async_turn_on(effect="Red")
    await light.async_turn_on()
    await light.async_turn_off()
    await push([light], activeScene=0)
    assert light.is_on is False
    assert lights.sent == ["1", "on", "off"]
