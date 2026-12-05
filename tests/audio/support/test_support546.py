"""Real HA registered support command and real bounded journal, synthetic only."""
import asyncio, base64, io, json, zipfile
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homeassistant.components import websocket_api
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

class Connection:
    def __init__(self,admin=True):self.user=SimpleNamespace(is_admin=admin);self.messages=[];self.done=asyncio.Event()
    def send_result(self,id,result):self.messages.append({'id':id,'success':True,'result':result});self.done.set()
    def send_error(self,id,code,message):self.messages.append({'id':id,'success':False,'error':{'code':code,'message':message}});self.done.set()
    def async_handle_exception(self,msg,error):self.messages.append({'id':msg['id'],'exception':type(error).__name__});self.done.set()

@pytest.fixture
async def owner(hass):
    from custom_components.loxone.audio_diagnostics import EntryAudioDiagnostics
    from custom_components.loxone import audio_support as support
    await __import__('homeassistant.setup',fromlist=['async_setup_component']).async_setup_component(hass,'websocket_api',{})
    await support.async_setup(hass)
    entry=MockConfigEntry(domain='loxone',entry_id='synthetic-entry-a',options={'audioserver_host':'synthetic.invalid'});entry.add_to_hass(hass)
    collector=EntryAudioDiagnostics(hass,entry,{'controls':{}})
    co=SimpleNamespace(audio_diagnostics=collector)
    hass.data.setdefault('loxone',{})[entry.entry_id]=co
    registry=er.async_get(hass)
    entity=registry.async_get_or_create('switch','loxone',entry.entry_id+'_audio_diagnostics',config_entry=entry,suggested_object_id='synthetic_audio_diagnostics')
    await collector.async_start()
    yield SimpleNamespace(entry=entry,collector=collector,co=co,support=support,switch=entity.entity_id)
    if not collector.closed:await collector.async_close()
    hass.data.get('loxone',{}).pop(entry.entry_id,None)

async def command(hass,owner,action='status',entry_id=None,admin=True):
    conn=Connection(admin)
    handler,schema=hass.data[websocket_api.DOMAIN]['loxone/audio_support']
    msg=schema({'id':1,'type':'loxone/audio_support','entry_id':entry_id or owner.entry.entry_id,'action':action})
    handler(hass,conn,msg)
    await asyncio.wait_for(conn.done.wait(),5)
    await hass.async_block_till_done()
    return conn.messages[-1]

async def test_status_no_capture_and_empty(owner,hass):
    before=owner.collector.enabled
    result=(await command(hass,owner))['result']
    assert result['available'] is True
    assert result['coverage']['record_count']==0 and result['coverage']['complete_24h'] is False
    assert result['coverage']['enabled'] is False and owner.collector.enabled is before
    assert result['diagnostics_entity']==owner.switch and 'versions' in result
    assert 'synthetic-entry' not in json.dumps(result['versions'])

async def test_off_retained_download_exact_archive(owner,hass):
    row=dict(schema=1,stage='operation_finished',sequence=1,utc='2026-11-22T12:00:00+00:00',monotonic=10.0,room='room-'+'a'*20,operation='media_play',elapsed_ms=0,outcome='error')
    # Existing exporter revalidates actual persisted input, no raw/private records.
    owner.collector.journal.clock=lambda:1795350000
    await owner.collector._run_disk(owner.collector.journal.maintain,[row])
    message=await command(hass,owner,'download');assert message['success'],message
    result=message['result'];assert result['filename']=='pyloxone-audio-diagnostics.zip'
    raw=base64.b64decode(result['zip_base64'],validate=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.namelist()==['diagnostics.json','versions.json','README.txt']
        assert not archive.comment
        for member in archive.infolist():assert member.comment==b'' and member.extra==b'' and member.date_time==(1980,1,1,0,0,0)
        data=json.loads(archive.read('diagnostics.json'));assert data['record_count']==1 and data['enabled'] is False
        assert data['events'][0]['room']=='ref-1' and data['events'][0]['elapsed_ms']==0
        assert b'room-aaaaaaaa' not in b''.join(archive.read(n) for n in archive.namelist())
    assert owner.collector.enabled is False

@pytest.mark.parametrize('admin',[False,None])
async def test_admin_denial(owner,hass,admin):
    conn=Connection(False);conn.user=None if admin is None else conn.user
    handler,schema=hass.data[websocket_api.DOMAIN]['loxone/audio_support']
    with pytest.raises(Unauthorized):handler(hass,conn,{'id':1,'entry_id':owner.entry.entry_id,'action':'download'})
    assert conn.messages==[]

async def test_exact_entry_isolation_and_failure(owner,hass):
    absent=await command(hass,owner,entry_id='synthetic-entry-b')
    assert absent['success'] is False and absent['error']['code']=='unavailable'
    owner.collector.async_export=AsyncMock(side_effect=OSError('SECRET alice:password@[fd00::1234] 192.0.2.3'))
    failed=await command(hass,owner,'download');assert not failed['success']
    assert 'SECRET' not in json.dumps(failed) and 'password' not in json.dumps(failed)

async def test_unload_during_export_rejects_late_callback(owner,hass):
    entered=asyncio.Event();release=asyncio.Event();conn=Connection()
    async def wait():entered.set();await release.wait();return {'events':[],'enabled':False}
    owner.collector.async_export=wait
    handler,_=hass.data[websocket_api.DOMAIN]['loxone/audio_support']
    handler(hass,conn,{'id':1,'entry_id':owner.entry.entry_id,'action':'download'})
    await asyncio.wait_for(entered.wait(),2)
    hass.data['loxone'].pop(owner.entry.entry_id);release.set();await asyncio.wait_for(conn.done.wait(),5);await hass.async_block_till_done()
    assert not conn.messages[-1]['success'] and 'zip_base64' not in str(conn.messages)

async def test_snapshot_not_fresh_disk_metadata(owner,hass,monkeypatch):
    first=(await command(hass,owner))['result']['versions']
    import importlib.metadata
    monkeypatch.setattr(importlib.metadata,'version',lambda name:'999.999.999')
    second=(await command(hass,owner))['result']['versions'];assert first==second
    assert first['audio_package']=='0.2.1' and first['audio_code']=='0.2.1'
    from homeassistant.const import __version__ as ha_version
    assert first['api_code']=='0.6.1' and first['home_assistant']==ha_version
