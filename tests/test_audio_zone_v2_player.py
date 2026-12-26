"""AudioZoneV2 as a media player (structure file 17.3), like other speakers."""

from types import SimpleNamespace

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature as F
from homeassistant.components.media_player import MediaPlayerState
from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone.media_player import LoxoneAudioZoneV2, audio_zone_play_media_command

UUID = "a2000000-0000-0000-ffff000000000002"
STATES = {name: f"s-{name}" for name in ("playState", "power", "volume", "volumeStep")}


def _zone(**details):
    sent = []
    # ``data``: the player checks the Spotify fences of PyLoxone-Audio there.
    hass = SimpleNamespace(data={}, bus=SimpleNamespace(async_fire=lambda domain, data: sent.append(data["value"])))
    zone = LoxoneAudioZoneV2(name="Kitchen", uuidAction=UUID, type="AudioZoneV2", room="Kitchen", cat="",
                             details=details, states=STATES, hass=hass)
    zone.async_schedule_update_ha_state = lambda *a, **k: None
    return zone, sent


async def _push(zone, **values):
    await zone.event_handler(SimpleNamespace(data={f"s-{k}": v for k, v in values.items()}))


async def test_controls_stay_while_the_play_state_is_unknown():
    zone, _ = _zone()
    # Before any value and with playState -1 (unknown): idle, not off.
    assert zone.state == MediaPlayerState.IDLE
    await _push(zone, playState=-1, power=1)
    assert zone.state == MediaPlayerState.IDLE
    await _push(zone, playState=2)
    assert zone.state == MediaPlayerState.PLAYING
    await _push(zone, playState=0, power=0)
    assert zone.state == MediaPlayerState.OFF


async def test_features_and_commands():
    zone, sent = _zone()
    features = zone.supported_features
    for feature in (F.PLAY, F.PAUSE, F.STOP, F.NEXT_TRACK, F.PREVIOUS_TRACK, F.VOLUME_SET, F.VOLUME_STEP,
                    F.TURN_ON, F.PLAY_MEDIA):
        assert features & feature, feature
    await _push(zone, volume=40, volumeStep=5)
    assert zone.volume_level == 0.4
    assert zone.volume_step == 0.05
    await zone.async_turn_on()
    await zone.async_media_pause()
    await zone.async_media_next_track()
    await zone.async_media_previous_track()
    await zone.async_set_volume_level(0.3)
    await zone.async_volume_up()
    await zone.async_play_media("favorite", "3")
    await zone.async_play_media("tts", "Dinner is ready")
    await zone.async_play_media("tts", "Door", extra={"volume": 60})
    assert sent == ["play", "pause", "next", "prev", "volume/30", "volUp", "playZoneFav/3",
                    "tts/Dinner%20is%20ready", "tts/Door/60"]


def test_external_volume_pulses_only_step():
    zone, _ = _zone(volumeModes=4)
    assert not zone.supported_features & F.VOLUME_SET
    assert zone.supported_features & F.VOLUME_STEP


def test_group_attributes():
    zone, _ = _zone(groupName="Downstairs", groupObjects=[{"uuid": "a"}, {"uuid": "b"}], validOutputs=True,
                    playerGroup="g-1")
    attributes = zone.extra_state_attributes
    assert attributes["group_name"] == "Downstairs"
    assert attributes["group_member_uuids"] == ["a", "b"]
    assert attributes["player_group"] == "g-1"
    assert attributes["valid_outputs"] is True


def test_play_media_commands():
    assert audio_zone_play_media_command("music", "Hello", announce=True) == "tts/Hello"
    with pytest.raises(ServiceValidationError):
        audio_zone_play_media_command("favorite", "Jazz")
    with pytest.raises(ServiceValidationError):
        audio_zone_play_media_command("tts", "Hi", volume=120)
    with pytest.raises(ServiceValidationError):
        audio_zone_play_media_command("music", "media-source://radio")


def test_disabled_features():
    zone, _ = _zone(disableFeature=0b10011)
    assert zone.extra_state_attributes["disabled_features"] == ["spotify", "airplay", "equalizer"]
    assert "disabled_features" not in _zone()[0].extra_state_attributes


async def test_controls_on_the_device():
    from homeassistant.const import Platform

    from tests.spec_helpers import build, make_control, push

    control = make_control("AudioZoneV2", UUID, ["playState", "volume"], name="Kitchen")
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["play", "pause", "next", "prev", "volUp", "volDown", "roomfav/plus"]
    numbers = build(Platform.NUMBER, control)
    (volume,) = numbers
    await push([volume], volume=35)
    assert volume.native_value == 35
    await volume.async_set_native_value(50)
    assert numbers.sent == ["volume/50"]
    pulses = make_control("AudioZoneV2", UUID, ["volume"], details={"volumeModes": 4}, name="Kitchen")
    assert build(Platform.NUMBER, pulses) == []
