"""WallDisplayController against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "wd000000-0000-0000-ffff000000000001"
STATES = ["isDoNotDisturbActive", "isInNightMode", "isInEco", "areInputsDisabled", "manualBrightness",
          "screensaverBrightness", "defaultSpeakerVolume", "alarmVolume", "bellVolume", "lightMode", "headerStyle",
          "useAutoBrightness", "backgroundImage", "ambientMode", "ambientModeReactivation", "screensaver"]


async def test_settings_and_commands():
    control = make_control("WallDisplayController", UUID, STATES, details={"deviceUUID": "dev-1"}, name="Hall display")
    switches = build(Platform.SWITCH, control)
    numbers = build(Platform.NUMBER, control)
    buttons = build(Platform.BUTTON, control)
    await push([*switches, *numbers], isInEco=1, bellVolume=20)
    assert switches.by_key()["eco"].is_on is True
    assert numbers.by_key()["bell-volume"].native_value == 20
    await switches.by_key()["light-mode"].async_turn_off()
    await numbers.by_key()["brightness"].async_set_native_value(60)
    await buttons[0].async_press()
    assert switches.sent == ["lightmode/0"]
    assert numbers.sent == ["screenbrightness/60"]
    assert buttons.sent == ["navigateToEntryPoint"]


def test_no_device_no_controls_and_wired_settings_skipped():
    no_device = make_control("WallDisplayController", UUID, STATES)
    assert build(Platform.SWITCH, no_device) == [] and build(Platform.BUTTON, no_device) == []
    assert "background" in build(Platform.SENSOR, no_device).by_key()
    wired = make_control("WallDisplayController", UUID, STATES,
                         details={"deviceUUID": "dev-1", "connectedInputs": 1 << 3, "connectedParameters": 1 << 2})
    assert "night-mode" not in build(Platform.SWITCH, wired).by_key()
    assert "volume" not in build(Platform.NUMBER, wired).by_key()
