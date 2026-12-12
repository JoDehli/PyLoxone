"""Functional port cases through actual HA lifecycle and registered services."""
import asyncio
import json
from types import SimpleNamespace
import pytest
from homeassistant.helpers import entity_registry as er
from pyloxone_audio import native
from native_peer import setup_host, uid

class MetadataSocket:
    def __init__(self): self.queue=asyncio.Queue();self.closed=False
    async def __aenter__(self):return self
    async def __aexit__(self,*args):self.closed=True
    def __aiter__(self):return self
    async def __anext__(self):
        v=await self.queue.get()
        if v is None:raise StopAsyncIteration
        return v

@pytest.fixture
async def host(hass,enable_custom_integrations,monkeypatch,aioclient_mock):
    sockets=[];entries=[]
    from audio_peer import AudioFactory
    from Crypto.PublicKey import RSA
    factory=AudioFactory(RSA.generate(2048))
    def metadata_connect(uri,**kwargs):
        assert uri=='ws://audio.example.invalid:7091/'
        if kwargs.get('close_timeout')==2:
            return factory(uri,**kwargs)
        sock=MetadataSocket();sockets.append(sock);return sock
    monkeypatch.setattr(native,'connect',metadata_connect)
    async def setup(**kwargs):
        h=await setup_host(hass,monkeypatch,aioclient_mock,**kwargs);entries.append(h);return h
    yield SimpleNamespace(setup=setup,sockets=sockets,factory=factory)
    for h in entries:
        if h.entry.entry_id in hass.data.get('loxone',{}):await h.close()
    await hass.async_block_till_done()

@pytest.fixture
def enable_custom_integrations(hass):
    import custom_components,os
    from homeassistant import loader
    old=list(custom_components.__path__);custom_components.__path__=[os.environ['PORT_HOST']+'/custom_components'];hass.data.pop(loader.DATA_CUSTOM_COMPONENTS,None)
    yield
    custom_components.__path__=old

async def test_metadata_only_actual_host(host,hass):
    h=await host.setup(audio_host='audio.example.invalid')
    co=h.coordinator
    assert getattr(co,'audio_metadata',None) is not None,'configured metadata owner missing'
    assert co.audio_commands is None
    assert len(host.sockets)==1
    hass.bus.async_fire('loxone_event',{uid(5013):2})
    await host.sockets[0].queue.put(json.dumps({'audio_event':[{'playerid':13,'title':'Invented title','mode':'play','audiopath':'spotify:track:invented','sourceName':'Invented account','eventype':0}]}))
    await hass.async_block_till_done()
    entity=er.async_get(hass).async_get_entity_id('media_player','loxone',uid(3013))
    assert hass.states.get(entity).attributes['media_title']=='Invented title'
    await h.value(0,0)
    await hass.async_block_till_done()
    sent=asyncio.Event();h.peer.on_receipt=lambda row:sent.set()
    await hass.services.async_call('switch','turn_on',{'entity_id':h.entity_ids[0]},blocking=True)
    async with asyncio.timeout(2):await sent.wait()
    await hass.async_block_till_done()
    assert h.peer.receipts[-1]['command'].endswith('/On')
    await h.close()
    assert host.sockets[0].closed

@pytest.mark.parametrize('reset',[False,True],ids=['save-token','save-None'])
async def test_live_token_save_revokes_before_persistence(host,hass,monkeypatch,reset):
    h=await host.setup(audio_host='audio.example.invalid',playback=True)
    api=h.coordinator.api;commands=h.coordinator.audio_commands
    assert commands is not None and commands.reuse_session is True
    guard=commands.authentication_guard()
    assert guard()
    calls=[]
    observe=commands.observe_authentication
    def observed():
        calls.append('observe');observe()
    monkeypatch.setattr(commands,'observe_authentication',observed)
    original=hass.config_entries.async_update_entry
    def update(entry,**kwargs):
        if entry is h.entry and 'data' in kwargs:
            assert calls==['observe'],'revocation observation must precede persistence'
            calls.append('persist')
            assert not guard(),'revocation must precede persistence'
        return original(entry,**kwargs)
    monkeypatch.setattr(hass.config_entries,'async_update_entry',update)
    if reset:api.reset_token()
    else:
        from pyloxone_api.loxone_token import LoxoneToken
        api._token=LoxoneToken(token='invented-replacement',valid_until=900000000,hash_alg='SHA1')
        api._signal_token_changed()
    assert calls==['observe','persist']
    assert not guard()
    if reset:
        assert h.entry.data['token']==''
        assert h.entry.data['binding']=={'url':'miniserver.example.invalid','port':80,'user':'synthetic-user'}
        assert 'unsecure_password' not in h.entry.data
    await h.close()
