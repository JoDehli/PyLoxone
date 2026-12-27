"""TouchDisplayController against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "td000000-0000-0000-ffff000000000001"
STATES = ["isDoNotDisturbActive", "isInNightMode", "isInEco", "useAutoBrightness", "manualBrightness",
          "brightnessGain", "restModeBrightnessDelta", "defaultSpeakerVolume", "backgroundColor",
          "restModeDisplayMode", "restModeActivateAfterSeconds", "isDisplayOn", "areInputsDisabled"]


async def test_settings_and_commands():
    control = make_control("TouchDisplayController", UUID, STATES, name="Touch Pure")
    switches = build(Platform.SWITCH, control)
    numbers = build(Platform.NUMBER, control)
    selects = build(Platform.SELECT, control)
    await push([*switches, *numbers, *selects], isDoNotDisturbActive=True, brightnessGain=-2, restModeDisplayMode=1)
    assert switches.by_key()["do-not-disturb"].is_on is True
    assert numbers.by_key()["brightness-gain"].native_value == -2
    assert selects[0].current_option == "Time"
    await switches.by_key()["night-mode"].async_turn_on()
    await numbers.by_key()["brightness-gain"].async_set_native_value(3)
    await selects[0].async_select_option("Humidity")
    assert switches.sent == ["setNightMode/1"]
    assert numbers.sent == ["setBrightnessGain/3"]
    assert selects.sent == ["setRestMode/4"]


def test_logic_driven_inputs_and_parameters_have_no_controls():
    control = make_control("TouchDisplayController", UUID, STATES,
                           details={"connectedInputs": 0b10, "connectedParameters": 0b10101})
    assert {"display", "auto-brightness"}.isdisjoint(build(Platform.SWITCH, control).by_key())
    assert set(build(Platform.NUMBER, control).by_key()) == {"brightness-gain", "rest-brightness", "rest-after"}
