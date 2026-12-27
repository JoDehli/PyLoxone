"""Irrigation against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ii000000-0000-0000-ffff000000000001"
STATES = ["rainActive", "expectedPrecipitation", "maxExpectedPrecipitation", "currentZone", "zones", "rainTime"]
CONTROL = make_control("Irrigation", UUID, STATES, name="Garden irrigation")


async def test_running_and_rain():
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push(list(binary.values()), currentZone=-1, rainActive=1)
    assert binary[""].is_on is False
    assert binary["rain"].is_on is True
    await push(list(binary.values()), currentZone=2)
    assert binary[""].is_on is True


async def test_zone_select_takes_names_from_the_zones_state():
    selects = build(Platform.SELECT, CONTROL)
    (select,) = selects
    assert select.options[0] == "Off" and select.options[1] == "Zone 1" and select.options[-1] == "All zones"
    await push([select], currentZone=1, zones='[{"id": 0, "name": "Lawn", "duration": 600}, {"id": 1, "name": "Beds"}]')
    assert select.current_option == "Beds"
    assert select.options[1:3] == ["Lawn", "Beds"]
    assert select.extra_state_attributes["zones"][0]["duration"] == 600
    await select.async_select_option("Lawn")
    await select.async_select_option("Off")
    await select.async_select_option("All zones")
    assert selects.sent == ["select/1", "select/0", "select/9"]


async def test_buttons():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["start", "startForce", "stop"]
