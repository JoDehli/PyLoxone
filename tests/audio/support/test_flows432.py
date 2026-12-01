"""Actual registered HA calls, real authenticated peers and finite failure cases."""
import asyncio,json,os
from pathlib import Path
import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pyloxone_api.loxone_token import LoxoneToken
from test_port432 import host,enable_custom_integrations
from native_peer import uid

async def ready(host,hass,*,grouping=False):
    h=await host.setup(audio_host='audio.example.invalid',playback=True,grouping=grouping)
    h.peer.value(3013,2);h.peer.value(2013,30)
    if grouping:
        from homeassistant.core import callback
        received=asyncio.Event()
        @callback
        def receive(e):
            if uid(6001) in e.data:received.set()
        off=hass.bus.async_listen('loxone_event',receive)
        h.peer.text(6001,json.dumps({'audio_sync_event':[]}))
        async with asyncio.timeout(2):await received.wait()
        off()
    await host.sockets[-1].queue.put(json.dumps({'audio_event':[{'playerid':13,'eventype':0,'title':'Invented title','mode':'play','audiopath':'spotify:track:invented','sourceName':'Invented account','pbr':65535}]}))
    await hass.async_block_till_done()
    h.media=er.async_get(hass).async_get_entity_id('media_player','loxone',uid(3013))
    if grouping:
        group=h.coordinator.audio_grouping
        assert group is not None
        assert group.native.snapshot is not None, ('native grouping TEXT frame not observed', group.disabled,group.binding[1],group.binding[2])
        assert 13 in group.eligible(), (group.disabled,group.native.uncertain,group._volume_valid,group._play_feedback)
    assert hass.states.get(h.media).state=='playing'
    return h

async def call(hass,h,name):
    return await hass.services.async_call('media_player',name,{'entity_id':h.media},blocking=True)

def token(api,value):
    api._token=LoxoneToken(token=value,valid_until=900000000,hash_alg='SHA1')
    api._signal_token_changed()

async def test_ten_warm_registered_commands(host,hass):
    h=await ready(host,hass)
    for n in range(10):await call(hass,h,'media_pause' if n%2 else 'media_play')
    assert host.factory.counts()['opens']==1
    assert host.factory.counts()['auth']==1
    assert host.factory.counts()['commands']==10
    assert [r['command'] for r in host.factory.peers[0].commands]==['audio/13/'+('pause' if n%2 else 'play') for n in range(10)]
    assert h.peer.auth==h.peer.opens==1
    result={'sequence':[r['command'] for r in host.factory.peers[0].commands],'source':'Spotify','native_content':'invented Spotify track; exact room13/account','before_unload':host.factory.counts(),'native_auth':h.peer.auth,'native_opens':h.peer.opens,'performance_measurement':False}
    await h.close()
    assert host.factory.counts()['closed']==1
    result['after_unload']=host.factory.counts()
    Path(os.environ['PORT_OUTPUT'],'WARM.json').write_text(json.dumps(result,indent=2))

@pytest.mark.parametrize('direction',['media_next_track','media_previous_track'])
async def test_public_guard_waits_actual_send(host,hass,direction):
    h=await ready(host,hass);h.peer.hold=True
    t=asyncio.create_task(call(hass,h,direction))
    try:
        async with asyncio.timeout(3):await h.peer.seen.wait()
        assert not t.done(),'owning service must await socket.send, not enqueue'
        assert h.peer.receipts==[]
    finally:
        h.peer.release.set()
        await asyncio.wait_for(t,3)
    assert h.peer.receipts[-1]['command']=='jdev/sps/io/'+uid(3013)+'/'+('next' if direction=='media_next_track' else 'prev')
    await h.close()

@pytest.mark.parametrize('change',['ABA','reset','persist-failure'])
async def test_queued_host_skip_revoked(host,hass,monkeypatch,change):
    h=await ready(host,hass,grouping=True);api=h.coordinator.api
    assert h.coordinator.audio_grouping is not None
    old=api._token
    h.peer.hold=True
    await h.value(0,0);await hass.async_block_till_done()
    await hass.services.async_call('switch','turn_on',{'entity_id':h.entity_ids[0]},blocking=True)
    async with asyncio.timeout(3):await h.peer.seen.wait()
    task=asyncio.create_task(call(hass,h,'media_next_track'))
    try:
        for _ in range(8):await asyncio.sleep(0)
        assert not task.done()
        if change=='persist-failure':
            original=hass.config_entries.async_update_entry
            def fail(entry,**kw):
                if entry is h.entry and 'data' in kw:raise RuntimeError('invented persistence failure')
                return original(entry,**kw)
            monkeypatch.setattr(hass.config_entries,'async_update_entry',fail)
        if change=='reset':api.reset_token()
        else:token(api,'invented-token-B')
        api._token=old;api._signal_token_changed()
    finally:
        h.peer.release.set()
    with pytest.raises((HomeAssistantError,RuntimeError)):
        await asyncio.wait_for(task,3)
    assert not any(r['command'].endswith('/next') for r in h.peer.receipts)
    h.peer.hold=False
    sent=asyncio.Event();h.peer.on_receipt=lambda r:sent.set()
    await hass.services.async_call('switch','turn_off',{'entity_id':h.entity_ids[0]},blocking=True)
    async with asyncio.timeout(3):await sent.wait()
    assert h.peer.receipts[-1]['command'].endswith('/Off')
    await h.close()

@pytest.mark.parametrize('owner,method',[('audio_grouping','async_close'),('audio_commands','async_close'),('audio_metadata','async_stop'),('audio_diagnostics','async_close'),('api','close'),('listener','unsubscribe')])
async def test_actual_unload_cleanup_independent(host,hass,monkeypatch,owner,method):
    h=await ready(host,hass,grouping=True)
    await h.coordinator.audio_commands.async_execute(13,'pause')
    co=h.coordinator;native=co.api;events=[]
    for name,meth in [('audio_grouping','async_close'),('audio_commands','async_close'),('audio_metadata','async_stop'),('audio_diagnostics','async_close'),('api','close')]:
        obj=getattr(co,name);original=getattr(obj,meth)
        async def close(*args,_name=name,_original=original,**kwargs):
            events.append(_name);await _original(*args,**kwargs)
            if owner==_name:raise RuntimeError('invented cleanup failure')
        monkeypatch.setattr(obj,meth,close)
    def bad():
        events.append('listener')
        if owner=='listener':raise RuntimeError('invented unsubscribe failure')
    co.listeners.insert(0,bad)
    await h.close()
    assert co._listening_task is None
    assert native.get_token_dict()['token']
    assert all(getattr(co,n) is None for n in ('audio_commands','audio_grouping','audio_metadata','audio_diagnostics'))
    assert events.index('audio_commands')<events.index('audio_metadata')<events.index('api')
    assert events.index('audio_grouping')<events.index('audio_metadata')
    assert h.peer.closed and all(p.closed for p in host.factory.peers) and all(s.closed for s in host.sockets)

async def test_command_observer_failure_persist_and_group_still_run(host,hass,monkeypatch):
    h=await ready(host,hass,grouping=True);co=h.coordinator;guard=co.audio_commands.authentication_guard();old=co.api._token
    events=[];observe=co.audio_grouping.native.observe_current
    def bad():events.append('command');raise RuntimeError('invented observer failure')
    def group():events.append('group');observe()
    monkeypatch.setattr(co.audio_commands,'observe_authentication',bad)
    monkeypatch.setattr(co.audio_grouping.native,'observe_current',group)
    token(co.api,'invented-token-B')
    co.api._token=old;co.api._signal_token_changed()
    assert events==['command','group','command','group']
    assert h.entry.data['token']==old.token
    assert not guard(),'failed observer cannot revive old authority after ABA'
    await h.close()
