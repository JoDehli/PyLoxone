"""Sebastian's all-room pause through real HA services; synthetic I/O only."""
import asyncio
import json
import pytest
from homeassistant.helpers import entity_registry as er
from custom_components.loxone.const import EVENT
from test_audioserver_ha import audio_setup as audio_setup
from test_audio_grouping_ha import grouped_setup as grouped_setup, action, row, structure

async def prepared(hass, grouped_setup, audio_setup, monkeypatch, *, mode='pause', active_group=False):
    g=grouped_setup
    g.source.update(structure(14))
    entry,co,_=await g.setup()
    ids={p:er.async_get(hass).async_get_entity_id('media_player','loxone',action(p)) for p in range(1,15)}
    assert all(ids.values())
    await g.feed(entry,row('synthetic-group',(1,2)))
    current={p:{'playerid':p,'title':'Synthetic track','mode':'play' if active_group and p in (1,2) else mode,
                'power':'on','eventype':0,'audiopath':'library:local:track:one','time':10,'duration':200,'pbr':65535}
             for p in ids}
    await audio_setup.queues[0].put('LWSS V 17.2.2.0 | ~API:1.6~ | Session-Token: synthetic-session')
    async def emit():
        await audio_setup.queues[0].put(json.dumps({'audio_event':list(current.values())}))
        await hass.async_block_till_done()
    hass.bus.async_fire(EVENT,{f'play-{p}':2 if current[p]['mode']=='play' else 1 for p in ids})
    await emit(); await emit()
    return entry,co,ids,current,emit

@pytest.mark.parametrize('mode',['pause','stop'])
async def test_pause_already_quiet_rooms_and_group_is_noop(hass,grouped_setup,audio_setup,monkeypatch,mode):
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch,mode=mode)
    calls=[]
    async def request(command,key,**kwargs):
        calls.append(command)
        if kwargs.get('on_send'):kwargs['on_send']()
        if '/grouped/' in command:return {'players':[{'playerid':p,'mode':'pause'} for p in (1,2)]}
        return True
    monkeypatch.setattr(co.audio_commands,'_async_request',request)
    await hass.services.async_call('media_player','media_pause',{'entity_id':list(ids.values())},blocking=True)
    assert calls==[], 'Fresh confirmed quiet players must not generate redundant pause traffic'

async def test_all_fourteen_pause_with_group_does_not_expire_in_redundant_queue(hass,grouped_setup,audio_setup,monkeypatch):
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch,active_group=True)
    calls=[]; serial=asyncio.Lock()
    co.audio_grouping.native.timeout=2
    async def request(command,key,*,is_current=lambda:True,on_send=None,**kwargs):
        async with serial:
            assert is_current()
            if on_send:on_send()
            calls.append(command)
            await asyncio.sleep(.2)
            if '/grouped/' in command:
                for p in (1,2):current[p]['mode']='pause'
                # Do not wait for all HA service tasks from their own request.
                await audio_setup.queues[0].put(json.dumps({'audio_event':list(current.values())}))
                return {'players':[{'playerid':p,'mode':'pause'} for p in (1,2)]}
            return True
    monkeypatch.setattr(co.audio_commands,'_async_request',request)
    await hass.services.async_call('media_player','media_pause',{'entity_id':list(ids.values())},blocking=True)
    assert calls and all(c=='audio/grouped/pause/1,2' for c in calls)
    assert len(calls)<=2
    assert not co.audio_grouping.native._tasks
    assert not co.audio_grouping.native._scope
    assert all(not e._transport_tasks and e._source_task is None for e in grouped_setup.entities.values())

@pytest.mark.parametrize('player', [1, 3])
@pytest.mark.parametrize('condition', ['playing', 'stale', 'missing', 'event-active', 'event-unknown', 'wrong-player', 'closed'])
async def test_unqualified_pause_cannot_become_false_noop(hass,grouped_setup,audio_setup,monkeypatch,player,condition):
    from dataclasses import replace
    from datetime import timedelta
    from pyloxone_audio.native import AudioCommandError
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch)
    entity=grouped_setup.entities[ids[player]]
    metadata=entity._audio_metadata
    original=metadata.get
    observed=original(player)
    assert observed is not None
    changes={'playing':{'native_mode':'play'},'stale':{'received_at':observed.received_at-timedelta(seconds=31)},
             'event-active':{'event_active':True,'event_idle':False},'event-unknown':{'event_active':None,'event_idle':False},
             'wrong-player':{'player_id':99}}
    changed=None if condition=='missing' else replace(observed,**changes.get(condition,{}))
    monkeypatch.setattr(metadata,'get',lambda p:changed if p==player else original(p))
    if condition=='closed':co.audio_commands._closed=True
    calls=[]
    async def rejected(command,key,**kwargs):
        calls.append(command)
        raise AudioCommandError('synthetic negative acknowledgement')
    monkeypatch.setattr(co.audio_commands,'_async_request',rejected)
    from homeassistant.exceptions import HomeAssistantError
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call('media_player','media_pause',{'entity_id':ids[player]},blocking=True)
    assert all('/pause' in c for c in calls)

async def test_group_noop_requires_every_member_quiet(hass,grouped_setup,audio_setup,monkeypatch):
    from pyloxone_audio.native import AudioCommandError
    from homeassistant.exceptions import HomeAssistantError
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch)
    current[2]['mode']='play'
    await emit()
    calls=[]
    async def rejected(command,key,**kwargs):
        calls.append(command)
        raise AudioCommandError('synthetic negative acknowledgement')
    monkeypatch.setattr(co.audio_commands,'_async_request',rejected)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call('media_player','media_pause',{'entity_id':ids[1]},blocking=True)
    assert calls==['audio/grouped/pause/1,2']

async def test_all_playing_rooms_still_receive_pause_not_false_success(hass,grouped_setup,audio_setup,monkeypatch):
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch,mode='play',active_group=True)
    calls=[]
    async def request(command,key,*,is_current=lambda:True,on_send=None,**kwargs):
        assert is_current()
        if on_send:on_send()
        calls.append(command)
        await asyncio.sleep(0)
        if command=='audio/grouped/pause/1,2':
            return {'players':[{'playerid':p,'mode':'pause'} for p in (1,2)]}
        return True
    monkeypatch.setattr(co.audio_commands,'_async_request',request)
    await hass.services.async_call('media_player','media_pause',{'entity_id':list(ids.values())},blocking=True)
    assert set(calls)=={'audio/grouped/pause/1,2',*(f'audio/{p}/pause' for p in range(3,15))}
    assert len(calls)==14


