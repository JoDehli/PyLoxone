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
from custom_components.loxone.const import CONF_AUDIOSERVER, CONF_AUDIOSERVER_HOST, CONF_AUDIOSERVER_PLAYBACK, DOMAIN
from custom_components.loxone.media_player import (
    LoxoneAudioZoneV2,
    _setup_audioservers,
    audio_zone_entity,
    audioserver_addresses,
    zone_server,
)

ENTRY_ID = "entry-1"
CONTROL = {
    "name": "Kitchen",
    "uuidAction": "a2000000-0000-0000-ffff000000000002",
    "type": "AudioZoneV2",
    "room": "Kitchen",
    "cat": "",
    "details": {"playerid": 3, "server": "ms-1"},
    "states": {"playState": "s-playState", "volume": "s-volume"},
}


SERVER_1 = "ms-1"
SERVER_2 = "ms-2"
ZERO = "00000000-0000-0000-0000000000000000"


def _structure(*servers):
    """mediaServer entries: (uuid, host[, extra])."""
    media = {}
    for uuid, host, *extra in servers:
        media[uuid] = {"type": 2, "host": host, "name": uuid, **(extra[0] if extra else {})}
    return {"mediaServer": media, "controls": {}}


ONE = _structure((SERVER_1, "192.168.1.20:7091"))
TWO = _structure((SERVER_1, "192.168.1.20:7091"), (SERVER_2, "speaker.local:7091"))


def _coordinator():
    api = SimpleNamespace(username="ha", get_token_dict=lambda: {"token": "t"})
    return SimpleNamespace(api=api, audio_diagnostics=None, audio_servers={})


def _entry(**options):
    return SimpleNamespace(entry_id=ENTRY_ID, options=options)


def _hass(coordinator):
    sent = []
    hass = SimpleNamespace(
        data={DOMAIN: {ENTRY_ID: coordinator}},
        bus=SimpleNamespace(async_fire=lambda domain, data: sent.append(data["value"])),
    )
    return hass, sent


def test_addresses_come_from_the_structure_file():
    structure = _structure(
        (SERVER_1, "192.168.1.20:7091"),
        (SERVER_2, "speaker.local:7091", {"localIP": "10.0.0.5"}),  # localIP wins
        ("other-port", "192.168.1.30:8080"),  # PyLoxone-Audio only knows 7091
        ("no-host", ""),
        ("not-audio", "192.168.1.40:7091", {"type": 1}),
    )
    assert audioserver_addresses(structure) == {SERVER_1: "192.168.1.20", SERVER_2: "10.0.0.5"}
    assert audioserver_addresses({}) == {}


def test_a_zone_uses_its_server_else_the_only_one():
    addresses = audioserver_addresses(TWO)
    assert zone_server({"details": {"server": SERVER_2}}, addresses) == SERVER_2
    assert zone_server({"details": {"server": ZERO}}, addresses) is None
    assert zone_server({"details": {"server": ZERO}}, audioserver_addresses(ONE)) == SERVER_1


def test_on_by_default_with_playback():
    coordinator = _coordinator()
    servers = _setup_audioservers(coordinator, _entry(), TWO)
    assert set(servers) == {SERVER_1, SERVER_2}
    for metadata, commands in servers.values():
        assert isinstance(metadata, AudioMetadataCoordinator)
        assert isinstance(commands, AudioServerCommands)
    assert coordinator.audio_servers is servers


def test_options_switch_it_off():
    coordinator = _coordinator()
    assert _setup_audioservers(coordinator, _entry(**{CONF_AUDIOSERVER: False}), TWO) == {}
    assert coordinator.audio_servers == {}
    servers = _setup_audioservers(_coordinator(), _entry(**{CONF_AUDIOSERVER_PLAYBACK: False}), ONE)
    assert servers[SERVER_1][1] is None


def test_the_address_option_replaces_the_structure_file():
    servers = _setup_audioservers(_coordinator(), _entry(**{CONF_AUDIOSERVER_HOST: "as.local"}), TWO)
    # One connection for every zone, also without servers in the structure file.
    assert servers[SERVER_1] is servers[SERVER_2]
    assert set(_setup_audioservers(_coordinator(), _entry(**{CONF_AUDIOSERVER_HOST: "as.local"}), {})) == {""}


def test_no_audioserver_in_the_structure_sets_up_nothing():
    assert _setup_audioservers(_coordinator(), _entry(), {"controls": {}}) == {}


def test_every_zone_is_the_pyloxone_audio_player():
    coordinator = _coordinator()
    hass, _ = _hass(coordinator)
    plain = audio_zone_entity(hass, _entry(), {**CONTROL, "hass": hass})
    assert type(plain) is LoxoneAudioZoneV2
    assert plain._audio_metadata is None
    assert plain._audio_player_id == 3

    _setup_audioservers(coordinator, _entry(), TWO)
    zone = audio_zone_entity(hass, _entry(), {**CONTROL, "hass": hass})
    assert zone._audio_metadata is coordinator.audio_servers[SERVER_1][0]
    assert zone._audio_commands is coordinator.audio_servers[SERVER_1][1]
    assert zone._audio_commands_enabled is True
    # A zone whose server is not known with two servers: Miniserver only.
    other = audio_zone_entity(hass, _entry(), {**CONTROL, "details": {"playerid": 4, "server": ZERO}, "hass": hass})
    assert other._audio_metadata is None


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
        ({CONF_AUDIOSERVER_HOST: "http://as/"}, "invalid_audioserver_host"),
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
