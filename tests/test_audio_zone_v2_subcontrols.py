"""AudioZoneV2: the sub-entities next to the media player (structure file 17.3)."""

from homeassistant.const import EntityCategory, Platform

from tests.spec_helpers import build, make_control, push

UUID = "a2000000-0000-0000-ffff000000000001"
STATES = ["serverState", "playState", "clientState", "power", "volumeStep", "defaultVolume", "volume",
          "alarmVolume", "bellVolume", "buzzerVolume", "ttsVolume", "maxVolume", "presenceFrom", "presenceTo",
          "isLocked", "bluetooth"]


def _zone(states=STATES, **details):
    return make_control("AudioZoneV2", UUID, states, details=details, name="Parlour")


def test_sub_entities():
    names = lambda platform, control: {e.name for e in build(platform, control)}
    assert names(Platform.SENSOR, _zone()) == {
        "Parlour Play state", "Parlour Current volume",
        "Parlour Audioserver state", "Parlour Client state",
        "Parlour Presence simulation from", "Parlour Presence simulation to"}
    # The volume settings are numbers in the configuration section.
    settings = {"Parlour Default volume", "Parlour Maximum volume", "Parlour Alarm volume", "Parlour Bell volume",
                "Parlour Buzzer volume", "Parlour TTS volume"}
    assert names(Platform.NUMBER, _zone()) == {"Parlour Volume", *settings}
    assert {e.name for e in build(Platform.NUMBER, _zone()) if e.entity_category == EntityCategory.CONFIG} == settings
    # Without an Audioserver no Loudness switch.
    assert names(Platform.BINARY_SENSOR, _zone()) == {"Parlour Power", "Parlour Locked", "Parlour Audioserver online",
                                                      "Parlour Client online"}
    assert names(Platform.SWITCH, _zone()) == {"Parlour Bluetooth"}
    transport = {"Parlour Play", "Parlour Pause", "Parlour Next", "Parlour Previous", "Parlour Volume up",
                 "Parlour Volume down", "Parlour Next favourite"}
    assert names(Platform.BUTTON, _zone()) == {"Parlour Reset Bluetooth pairings", *transport}
    assert names(Platform.BUTTON, _zone(presence=7)) == {
        "Parlour Reset Bluetooth pairings", "Parlour Presence on", "Parlour Presence off", *transport}
    # Before 15.0 there is no Bluetooth state.
    old = _zone([s for s in STATES if s != "bluetooth"])
    assert names(Platform.SWITCH, old) == set() and names(Platform.BUTTON, old) == transport
    # The media player is still there.
    assert names(Platform.MEDIA_PLAYER, _zone()) == {"Parlour"}


async def test_values_and_commands():
    sensors = build(Platform.SENSOR, _zone())
    await push(sensors, serverState=-5)
    by_name = {e.name: e for e in sensors}
    assert by_name["Parlour Audioserver state"].native_value == "rebooting"

    numbers = build(Platform.NUMBER, _zone())
    await push(numbers, ttsVolume=30, maxVolume=80)
    by_name = {e.name: e for e in numbers}
    assert by_name["Parlour TTS volume"].native_value == 30
    assert by_name["Parlour Maximum volume"].native_value == 80
    for name in ("Default", "Maximum", "Alarm", "Bell", "Buzzer", "TTS"):
        await by_name[f"Parlour {name} volume"].async_set_native_value(25)
    # The AudioZone (V1) commands; the value stays the Miniserver's state.
    assert numbers.sent == ["defaultvolume/25", "maxvolume/25", "alarmvolume/25", "bellvolume/25",
                            "buzzervolume/25", "ttsvolume/25"]
    assert by_name["Parlour TTS volume"].native_value == 30

    binary = {e.name: e for e in build(Platform.BINARY_SENSOR, _zone())}
    await push(binary.values(), isLocked=1, power=1)
    assert binary["Parlour Locked"].is_on is False  # lock device class: off = locked
    assert binary["Parlour Power"].is_on is True

    switches = build(Platform.SWITCH, _zone())
    (bluetooth,) = switches
    await push(switches, bluetooth=0)
    assert bluetooth.is_on is False
    await bluetooth.async_turn_on()
    buttons = build(Platform.BUTTON, _zone(presence=4))
    for button in buttons:
        await button.async_press()
    assert switches.sent == ["bluetooth/1"]
    assert sorted(buttons.sent) == sorted(["presence/off", "presence/on", "resetbluetoothpairings", "play", "pause",
                                           "next", "prev", "volUp", "volDown", "roomfav/plus"])
