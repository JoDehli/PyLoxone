"""AudioZoneV2 Loudness: a switch on the Audioserver over PyLoxone-Audio (audio.py).

The Audioserver is not contacted: the request of the library is replaced.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from custom_components.loxone.audio import AudioCommandError, AudioServerCommands, loudness_value, setup_audioservers
from custom_components.loxone.const import CONF_AUDIOSERVER_PLAYBACK, DOMAIN
from custom_components.loxone.controls.audio_settings import LoudnessSwitch, loudness_switches
from tests.test_audio_zone_v2_audioserver import CONTROL, ENTRY_ID, TWO, _coordinator, _entry


def _commands(reply=None):
    commands = AudioServerCommands("audioserver.local", lambda: ("ha", "t"))
    commands._async_request = AsyncMock(return_value=reply)
    return commands


@pytest.mark.parametrize(("reply", "value"), [
    (True, True), (0, False), ("on", True), ("0", False), ({"loudness": 1}, True),
    ([{"value": False}], False), ({"other": 1}, None), (None, None), ("maybe", None),
])
def test_loudness_value(reply, value):
    assert loudness_value(reply) is value


async def test_loudness_commands():
    commands = _commands({"loudness": True})
    assert await commands.async_loudness(3) is True
    commands._async_request.assert_awaited_with("audio/3/loudness", "loudness_result")
    await commands.async_set_loudness(3, False)
    # No named reply: the library waits for the Audioserver's echo of the command.
    commands._async_request.assert_awaited_with("audio/3/loudness/0", None)
    for bad in ((0, True), (True, True), ("x", True), (3, 1)):
        with pytest.raises(ValueError):
            await commands.async_set_loudness(*bad)


def _ctx(coordinator, **options):
    hass = SimpleNamespace(data={DOMAIN: {ENTRY_ID: coordinator}})
    return SimpleNamespace(hass=hass, config_entry=_entry(**options))


def test_only_with_audioserver_playback():
    coordinator = _coordinator()
    assert loudness_switches(CONTROL, _ctx(coordinator)) == []
    setup_audioservers(coordinator, _entry(), TWO)
    (switch,) = loudness_switches(CONTROL, _ctx(coordinator))
    assert switch.name == "Kitchen Loudness" and switch.unique_id == f"{CONTROL['uuidAction']}-loudness"
    assert switch.entity_category == EntityCategory.CONFIG
    assert switch._commands is coordinator.audio_servers["ms-1"][1]
    # Metadata only: no commands, no switch.
    metadata_only = _coordinator()
    setup_audioservers(metadata_only, _entry(**{CONF_AUDIOSERVER_PLAYBACK: False}), TWO)
    assert loudness_switches(CONTROL, _ctx(metadata_only)) == []


async def test_switch_reads_and_sets():
    commands = MagicMock(async_loudness=AsyncMock(return_value=True), async_set_loudness=AsyncMock())
    switch = LoudnessSwitch(CONTROL, commands, 3)
    switch.async_write_ha_state = MagicMock()
    assert switch.available is False  # not read yet
    await switch._async_load()
    assert switch.is_on is True
    await switch.async_turn_off()
    commands.async_set_loudness.assert_awaited_with(3, False)
    assert switch.is_on is False

    commands.async_set_loudness.side_effect = AudioCommandError("no")
    with pytest.raises(HomeAssistantError):
        await switch.async_turn_on()
    assert switch.is_on is False
    # An Audioserver older than 18.1 does not tell it: unavailable.
    commands.async_loudness.side_effect = AudioCommandError("no")
    await switch._async_load()
    assert switch.is_on is None
