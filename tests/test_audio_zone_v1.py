"""AudioZone (V1, Music Server) against the structure file 17.3."""

from homeassistant.components.media_player import MediaPlayerState, RepeatMode
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "az000000-0000-0000-ffff000000000001"
STATES = ["serverState", "playState", "power", "volume", "volumeStep", "shuffle", "repeat", "songName", "artist",
          "album", "duration", "progress", "source", "sourceList"]
FAVS = ('{"getroomfavs_result": [{"id": 3, "items": [{"slot": 1, "name": "Led Zeppelin"}, '
        '{"slot": 8, "name": "Radio"}]}], "command": "audio/cfg/getroomfavs/3/0/10"}')


async def test_state_and_metadata():
    players = build(Platform.MEDIA_PLAYER, make_control("AudioZone", UUID, STATES, name="Kitchen"))
    (player,) = players
    assert player.state is None
    await push([player], serverState=2, playState=2, power=1, volume=35, shuffle=1, repeat=3, songName="Song",
               artist="Band", duration=200, progress=50, source=8, sourceList=FAVS)
    assert player.state == MediaPlayerState.PLAYING
    assert player.volume_level == 0.35
    assert player.shuffle is True
    assert player.repeat == RepeatMode.ONE
    assert player.media_title == "Song" and player.media_artist == "Band"
    assert player.source_list == ["Led Zeppelin", "Radio"]
    assert player.source == "Radio"
    await push([player], power=0)
    assert player.state == MediaPlayerState.OFF


async def test_commands():
    players = build(Platform.MEDIA_PLAYER, make_control("AudioZone", UUID, STATES))
    (player,) = players
    await push([player], shuffle=0, volumeStep=3, sourceList=FAVS)
    await player.async_media_play()
    await player.async_set_volume_level(0.5)
    await player.async_volume_down()
    await player.async_set_shuffle(True)
    await player.async_set_repeat(RepeatMode.ALL)
    await player.async_media_seek(42.4)
    await player.async_select_source("Led Zeppelin")
    await player.async_turn_off()
    assert players.sent == ["play", "volume/50", "volstep/-3", "shuffle", "repeat/1", "progress/42", "source/1",
                            "off"]
