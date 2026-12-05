"""Config-fixed groups: invented structures through actual HA owning services."""
import asyncio
import pytest
from homeassistant.exceptions import HomeAssistantError
from custom_components.loxone.const import EVENT
from test_audio_grouping_ha import grouped_setup as grouped_setup, action, row
from test_audioserver_ha import audio_setup as audio_setup
from pyloxone_audio.native import AudioServerCommands

NATIVE_DISCOVERY = {name: getattr(AudioServerCommands, name) for name in (
    'async_service_accounts', 'async_radio_services', 'async_media_folder')}

FIXED = 'aaaaaaaa-bbbb-cccc-ddddeeeeeeeeeeee'


async def fixed_content_setup(hass, g, audio_setup, monkeypatch):
    import json
    from urllib.parse import unquote
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (1, 2), 'static'))
    current = {p: {'playerid': p, 'title': 'Invented music', 'mode': 'play', 'eventype': 0,
                   'audiopath': 'library:local:track:one', 'time': 10, 'duration': 200,
                   'pbr': 65535, 'plshuffle': False, 'plrepeat': 0} for p in (1, 2)}
    calls = []
    async def emit():
        await audio_setup.queues[0].put(json.dumps({'audio_event': list(current.values())}))
        await hass.async_block_till_done()
    async def request(command, key, *, is_current=lambda: True, on_send=None, **kwargs):
        assert is_current()
        if on_send:
            on_send()
        calls.append(command)
        if command == 'audio/cfg/getservices':
            return []
        if command == 'audio/cfg/getradios':
            return [{'cmd': 'world', 'name': 'TuneIn', 'root': '0'}]
        if command.startswith('audio/cfg/getservicefolder/'):
            return [{'start': 0, 'totalitems': 0, 'items': []}]
        if command.startswith('audio/cfg/getmediafolder/'):
            return [{'start': 0, 'totalitems': 1, 'items': [{'id': 'library:local:track:one', 'audiopath': 'library:local:track:one', 'name': 'Invented music', 'type': 2}]}]
        if '/library/play/' in command:
            assert co.audio_grouping._content_reservations.keys() == {1, 2}
            for p in (1, 2):
                current[p]['audiopath'] = unquote(command.split('/')[4])
            await audio_setup.queues[0].put(json.dumps({'audio_event': list(current.values())}))
            return True
        if '/shuffle/' in command:
            current[2]['plshuffle'] = True
            return {'shuffle': True}
        if command.endswith('/status'):
            return [current[int(command.split('/')[1])]]
        raise AssertionError(command)
    monkeypatch.setattr(co.audio_commands, '_async_request', request)
    for name, method in NATIVE_DISCOVERY.items():
        monkeypatch.setattr(co.audio_commands, name, method.__get__(co.audio_commands))
    await audio_setup.queues[0].put('LWSS V 17.2.2.0 | ~API:1.6~ | Session-Token: synthetic-session')
    entity = g.entities[ids[2]]
    await entity._async_refresh_native_sources()
    hass.bus.async_fire(EVENT, {'play-1': 2, 'play-2': 2})
    await emit()
    for p in (1, 2):
        current[p]['time'] += 1
    await emit()
    return entry, co, ids, entity, calls, current, emit


async def test_fixed_nonfirst_member_replays_own_qualified_content_once(hass, grouped_setup, audio_setup, monkeypatch):
    entry, co, ids, entity, calls, current, emit = await fixed_content_setup(hass, grouped_setup, audio_setup, monkeypatch)
    saved = hass.states.get(ids[2]).attributes.get('media_content_id')
    assert saved, 'Selected fixed member must expose its qualified native content'
    for p in (1, 2):
        current[p]['audiopath'] = 'airplay:invented'
    await emit()
    await hass.services.async_call('media_player', 'play_media', {'entity_id': ids[2], 'media_content_id': saved, 'media_content_type': 'music'}, blocking=True)
    assert [c for c in calls if '/library/play/' in c] == ['audio/2/library/play/library%3Alocal%3Atrack%3Aone']
    assert co.audio_grouping._content_reservations == {}
    assert set(co.audio_grouping.report_members(2)) == {1, 2}


async def test_fixed_mode_targets_selected_member_not_first(hass, grouped_setup, audio_setup, monkeypatch):
    entry, co, ids, entity, calls, current, emit = await fixed_content_setup(hass, grouped_setup, audio_setup, monkeypatch)
    await hass.services.async_call('media_player', 'shuffle_set', {'entity_id': ids[2], 'shuffle': True}, blocking=True)
    assert [c for c in calls if '/shuffle/' in c] == ['audio/2/shuffle/enable']


def fixed_structure(g):
    for p in (1, 2):
        g.source['controls'][action(p)]['details']['playerGroup'] = FIXED
    g.source['controls'][FIXED] = {
        'type': 'AudioPlayerGroup', 'uuidAction': FIXED, 'name': 'Config music rooms',
        'details': {'controls': [{'uuid': action(p)} for p in (1, 2)]},
    }


async def test_fixed_structure_refresh_requires_fresh_frame_then_recovers(hass, grouped_setup):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (1, 2), 'static'))
    old = co.audio_grouping.control_descriptor(1)['revision']
    co.api.structure_file['controls'][FIXED]['name'] = 'Renamed Config rooms'
    co.audio_grouping.observe({})
    assert co.audio_grouping.native.snapshot is None
    assert co.audio_grouping.control_descriptor(1) is None
    await g.feed(entry, row('opaque-static', (1, 2), 'static'))
    new = co.audio_grouping.control_descriptor(1)
    assert new is not None, 'Ordinary Config metadata refresh must recover without integration reload'
    assert new['label'] == 'Renamed Config rooms' and new['revision'] != old


async def test_fixed_sibling_content_aba_irrevocably_revokes_reservation(hass, grouped_setup, audio_setup, monkeypatch):
    entry, co, ids, entity, calls, current, emit = await fixed_content_setup(hass, grouped_setup, audio_setup, monkeypatch)
    generation, owner = await entity._async_begin_source_action()
    try:
        guard = entity._source_context_guard
        assert guard() and set(co.audio_grouping._content_reservations) == {1, 2}
        current[1]['audiopath'] = 'airplay:foreign'
        await emit()
        current[1]['audiopath'] = 'library:local:track:one'
        await emit()
        assert not guard(), 'A sibling source change must permanently retire the old shared-content intent'
    finally:
        entity._finish_source_action(owner)
    assert co.audio_grouping._content_reservations == {}


@pytest.mark.parametrize('player', [1, 2, 5])
async def test_fixed_room_pause_is_exact_room_with_outside_positive(hass, grouped_setup, monkeypatch, player):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (2, 1), 'static'), row('outside-dynamic', (3, 4)))
    sends = []

    async def execute(p, command, *, is_current, **kwargs):
        assert is_current()
        sends.append((p, command))

    monkeypatch.setattr(co.audio_commands, 'async_execute', execute)
    await hass.services.async_call('media_player', 'media_pause', {'entity_id': ids[player]}, blocking=True)
    assert sends == [(player, 'pause')]
    assert co.audio_grouping.independent(1) is False
    assert set(co.audio_grouping.report_members(1)) == {1, 2}


async def test_fixed_explicit_group_pause_is_one_complete_participant_send(hass, grouped_setup, monkeypatch):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (2, 1), 'static'))
    sends = []
    async def request(command, key, *, is_current, on_send, **kwargs):
        assert is_current()
        on_send()
        sends.append((command, key))
        return {'players': [{'playerid': p, 'mode': 'pause'} for p in (2, 1)]}
    monkeypatch.setattr(co.audio_commands, '_async_request', request)
    await hass.services.async_call('loxone', 'audio_transport', {'entity_id': ids[1], 'action': 'pause', 'scope': 'group'}, blocking=True)
    assert sends == [('audio/grouped/pause/2,1', 'grouped_pause_result')]


async def test_fixed_room_volume_does_not_send_to_sibling(hass, grouped_setup):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (2, 1), 'static'))
    hass.bus.async_fire(EVENT, {'volume-1': 20, 'volume-2': 60})
    await hass.async_block_till_done()
    sends = []
    from custom_components.loxone.const import SENDDOMAIN
    from homeassistant.core import callback
    @callback
    def receive(event):
        sends.append(dict(event.data))
        hass.bus.async_fire(EVENT, {'volume-1': 35})
    remove = hass.bus.async_listen(SENDDOMAIN, receive)
    try:
        await hass.services.async_call('media_player', 'volume_set', {'entity_id': ids[1], 'volume_level': .35}, blocking=True)
    finally:
        remove()
    assert sends == [{'uuid': action(1), 'value': 'volume/35'}]
    assert g.entities[ids[2]]._room_volume_percent == 60


@pytest.mark.parametrize('percent,returned', [(50, {1: 25, 2: 75}), (0, {1: 0, 2: 0}), (100, {1: 50, 2: 100})])
async def test_fixed_volume_uses_proportional_targets_and_fresh_feedback(hass, grouped_setup, monkeypatch, percent, returned):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (2, 1), 'static'))
    hass.bus.async_fire(EVENT, {'volume-1': 20, 'volume-2': 60})
    await hass.async_block_till_done()
    sends = []
    async def request(command, key, *, is_current, on_send, **kwargs):
        assert is_current()
        on_send()
        sends.append((command, key))
        p = int(command.split('/')[1])
        hass.bus.async_fire(EVENT, {f'volume-{p}': returned[p]})
        await g.callbacks[entry.entry_id]['callback']({__import__('test_audio_grouping_ha').STATE: __import__('test_audio_grouping_ha').payload({**row('opaque-static', (2, 1), 'static'), 'mastervolume': max(returned.values())})})
        return True
    monkeypatch.setattr(co.audio_commands, '_async_request', request)
    await hass.services.async_call('loxone', 'audio_group_volume', {'entity_id': ids[1], 'volume_percent': percent}, blocking=True)
    assert sends == [(f'audio/{p}/volume/{returned[p]}', 'volume_result') for p in (2, 1)]
    assert {p: g.entities[ids[p]]._room_volume_percent for p in returned} == returned
    assert co.audio_grouping.volume_level(1) == ((2 * sum(returned.values()) + len(returned)) // (2 * len(returned))) / 100


async def test_fixed_descriptor_locked_config_identity_not_runtime_leader(hass, grouped_setup):
    g = grouped_setup
    fixed_structure(g)
    entry, co, ids = await g.setup()
    await g.feed(entry, row('opaque-static', (2, 1), 'static'))
    descriptor = co.audio_grouping.control_descriptor(1)
    assert descriptor is not None
    assert descriptor['kind'] == 'static'
    assert descriptor['membership_locked'] is True
    assert descriptor['fixed_id'] == FIXED
    assert descriptor['label'] == 'Config music rooms'
    assert set(descriptor['members']) == {ids[1], ids[2]}
    assert ids[1] not in descriptor['candidates']
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call('media_player', 'unjoin', {'entity_id': ids[1]}, blocking=True)


async def test_export_fixed_owning_browser_states(hass, grouped_setup, audio_setup, monkeypatch):
    import json
    import os
    from pathlib import Path
    g = grouped_setup
    entry, co, ids, entity, calls, current, emit = await fixed_content_setup(hass, g, audio_setup, monkeypatch)
    await g.feed(entry, {**row('opaque-static', (1, 2), 'static'), 'mastervolume': 60}, row('outside-dynamic', (3, 4)))
    hass.bus.async_fire(EVENT, {**{f'volume-{p}': 20 + p * 10 for p in ids}, **{f'play-{p}': 2 for p in ids}})
    await hass.async_block_till_done()
    assert co.audio_grouping.control_descriptor(2)['membership_locked']
    if path := os.environ.get('FIXED_BROWSER_EXPORT'):
        Path(path).write_text(json.dumps({'snapshots': [{'scenario': 'initial', 'target': ids[2], 'states': {id: hass.states.get(id).as_dict() for id in ids.values()}}]}, default=str, indent=2))
