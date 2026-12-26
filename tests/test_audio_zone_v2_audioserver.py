"""AudioZoneV2 on PyLoxone-Audio: the Audioserver options and how the player uses them.

The Audioserver itself is not contacted: the library objects are built (they
do no I/O before ``async_start``) or replaced by fakes.
"""

from types import SimpleNamespace

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature as F
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.schema_config_entry_flow import SchemaFlowError
from pyloxone_audio.native import AudioServerCommands

from custom_components.loxone.audio import AudioMetadataCoordinator
from custom_components.loxone.config_flow import validate_loxone_setup
from custom_components.loxone.const import CONF_AUDIOSERVER_HOST, CONF_AUDIOSERVER_PLAYBACK, DOMAIN
from custom_components.loxone.media_player import LoxoneAudioZoneV2, _setup_audioserver, audio_zone_entity

ENTRY_ID = "entry-1"
CONTROL = {
    "name": "Kitchen",
    "uuidAction": "a2000000-0000-0000-ffff000000000002",
    "type": "AudioZoneV2",
    "room": "Kitchen",
    "cat": "",
    "details": {"playerid": 3},
    "states": {"playState": "s-playState", "volume": "s-volume"},
}


def _coordinator():
    api = SimpleNamespace(username="ha", get_token_dict=lambda: {"token": "t"})
    return SimpleNamespace(api=api, audio_diagnostics=None, audio_metadata=None, audio_commands=None)


def _entry(**options):
    return SimpleNamespace(entry_id=ENTRY_ID, options=options)


def _hass(coordinator):
    sent = []
    hass = SimpleNamespace(
        data={DOMAIN: {ENTRY_ID: coordinator}},
        bus=SimpleNamespace(async_fire=lambda domain, data: sent.append(data["value"])),
    )
    return hass, sent


def test_no_host_sets_up_nothing():
    coordinator = _coordinator()
    assert _setup_audioserver(coordinator, _entry()) is None
    assert coordinator.audio_metadata is None
    assert coordinator.audio_commands is None


def test_host_sets_up_metadata_and_playback_only_when_opted_in():
    coordinator = _coordinator()
    metadata = _setup_audioserver(coordinator, _entry(**{CONF_AUDIOSERVER_HOST: "192.168.1.20"}))
    assert isinstance(metadata, AudioMetadataCoordinator)
    assert coordinator.audio_metadata is metadata
    assert coordinator.audio_commands is None

    coordinator = _coordinator()
    _setup_audioserver(
        coordinator, _entry(**{CONF_AUDIOSERVER_HOST: "192.168.1.20", CONF_AUDIOSERVER_PLAYBACK: True})
    )
    assert isinstance(coordinator.audio_commands, AudioServerCommands)


def test_invalid_host_keeps_the_miniserver_controls():
    coordinator = _coordinator()
    assert _setup_audioserver(coordinator, _entry(**{CONF_AUDIOSERVER_HOST: "http://as:7091/x"})) is None
    assert coordinator.audio_metadata is None


def test_every_zone_is_the_pyloxone_audio_player():
    coordinator = _coordinator()
    hass, _ = _hass(coordinator)
    plain = audio_zone_entity(hass, _entry(), {**CONTROL, "hass": hass})
    assert type(plain) is LoxoneAudioZoneV2
    assert plain._audio_metadata is None
    assert plain._audio_player_id == 3

    _setup_audioserver(coordinator, _entry(**{CONF_AUDIOSERVER_HOST: "as.local", CONF_AUDIOSERVER_PLAYBACK: True}))
    zone = audio_zone_entity(hass, _entry(), {**CONTROL, "hass": hass})
    assert zone._audio_metadata is coordinator.audio_metadata
    assert zone._audio_commands is coordinator.audio_commands
    assert zone._audio_commands_enabled is True


def test_without_audioserver_the_features_are_the_miniserver_ones():
    hass, _ = _hass(_coordinator())
    zone = audio_zone_entity(hass, None, {**CONTROL, "hass": hass})
    features = zone.supported_features
    assert features & F.TURN_ON
    assert features & F.PLAY_MEDIA
    assert not features & (F.BROWSE_MEDIA | F.SEARCH_MEDIA | F.SEEK | F.SHUFFLE_SET | F.REPEAT_SET)


async def test_commands_go_to_the_miniserver_without_playback_option():
    hass, sent = _hass(_coordinator())
    zone = audio_zone_entity(hass, None, {**CONTROL, "hass": hass})
    zone.async_schedule_update_ha_state = lambda *a, **k: None
    await zone.async_media_play()
    await zone.async_media_pause()
    await zone.async_media_next_track()
    await zone.async_play_media("favorite", "2")
    await zone.async_play_media("tts", "Dinner is ready", announce=True)
    assert sent == ["play", "pause", "next", "playZoneFav/2", "tts/Dinner%20is%20ready"]


async def test_a_media_announcement_needs_the_audioserver():
    hass, sent = _hass(_coordinator())
    zone = audio_zone_entity(hass, None, {**CONTROL, "hass": hass})
    with pytest.raises(HomeAssistantError):
        await zone.async_play_media("music", "media-source://tts/x", announce=True)
    assert sent == []


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({CONF_AUDIOSERVER_HOST: "as:7091"}, "invalid_audioserver_host"),
        ({CONF_AUDIOSERVER_PLAYBACK: True}, "audioserver_playback_requires_host"),
    ],
)
async def test_options_are_validated(options, error):
    with pytest.raises(SchemaFlowError, match=error):
        await validate_loxone_setup(SimpleNamespace(), dict(options))


async def test_diagnostics_keep_the_structure_file(hass):
    from custom_components.loxone.diagnostics import async_get_config_entry_diagnostics

    structure = {"controls": {}}
    coordinator = SimpleNamespace(miniserver=SimpleNamespace(lox_config=SimpleNamespace(json=structure)),
                                  audio_diagnostics=None)
    hass.data[DOMAIN] = {ENTRY_ID: coordinator}
    result = await async_get_config_entry_diagnostics(hass, _entry())
    assert result == {"LoxAPP3.json": structure}
