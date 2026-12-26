"""AudioZone (V1): the sub-entities next to the media player (structure file 17.3)."""

import pytest
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "az000000-0000-0000-ffff000000000002"
STATES = ["serverState", "playState", "clientState", "power", "volume", "maxVolume", "volumeStep", "shuffle",
          "enableAirPlay", "enableSpotifyConnect", "alarmVolume", "bellVolume", "buzzerVolume", "ttsVolume",
          "defaultVolume", "equalizerSettings", "mastervolume"]


def _zone(**details):
    return make_control("AudioZone", UUID, STATES, details=details, name="Kitchen")


def test_sub_entities():
    names = lambda platform, **d: {e.name for e in build(platform, _zone(**d))}
    assert names(Platform.SENSOR) == {"Kitchen Music Server state", "Kitchen Maximum volume",
                                      "Kitchen Equalizer settings"}
    assert "Kitchen Client state" in names(Platform.SENSOR, clientType=1)  # UPnP clients only
    assert names(Platform.BINARY_SENSOR) == {"Kitchen Power", "Kitchen Music Server online"}
    assert "Kitchen Client online" in names(Platform.BINARY_SENSOR, clientType=1)  # UPnP clients only
    assert names(Platform.SWITCH) == {"Kitchen AirPlay", "Kitchen Spotify Connect"}
    assert names(Platform.NUMBER) == {"Kitchen Default volume", "Kitchen Alarm volume", "Kitchen Bell volume",
                                      "Kitchen Buzzer volume", "Kitchen TTS volume", "Kitchen Group volume"}
    assert names(Platform.BUTTON) == {"Kitchen Wake Music Server", "Kitchen Music Server standby"}


async def test_values_and_commands():
    sensors = build(Platform.SENSOR, _zone())
    await push(sensors, serverState=-2, maxVolume=80)
    by_name = {e.name: e for e in sensors}
    assert by_name["Kitchen Music Server state"].native_value == "not_reachable"
    assert by_name["Kitchen Maximum volume"].native_value == 80

    switches = build(Platform.SWITCH, _zone())
    await push(switches, enableAirPlay=1, enableSpotifyConnect=0)
    airplay, spotify = sorted(switches, key=lambda e: e.name)
    assert airplay.is_on is True and spotify.is_on is False
    await airplay.async_turn_off()
    await spotify.async_turn_on()

    numbers = build(Platform.NUMBER, _zone())
    tts = next(e for e in numbers if e.name == "Kitchen TTS volume")
    await tts.async_set_native_value(40)

    buttons = build(Platform.BUTTON, _zone())
    for button in buttons:
        await button.async_press()
    assert switches.sent == ["enableairplay/0", "enablespotifyconnect/1"]
    assert numbers.sent == ["ttsvolume/40"]
    assert sorted(buttons.sent) == ["svpower/off", "svpower/on"]


def test_old_zone_without_the_newer_states():
    """States added with Miniserver 10.3: without them, no entity for them."""
    control = make_control("AudioZone", UUID, ["serverState", "playState", "power", "volume"], name="Kitchen")
    assert build(Platform.SWITCH, control) == []
    assert build(Platform.NUMBER, control) == []
