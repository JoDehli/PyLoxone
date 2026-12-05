"""Real HA setup/options/unload and real frontend owner; no UI lifecycle stubs."""
import asyncio,base64,copy,hashlib,json,os
from pathlib import Path
import pytest
from homeassistant.components import frontend,websocket_api
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from test_audioserver_ha import audio_setup
from test_audio_grouping_ha import grouped_setup,row
from test_fixed_groups import fixed_structure,FIXED
from test_support546 import command,Connection


def delivery(hass,entries):
    from custom_components.loxone import audio_frontend as af
    owner=hass.data.get(af.DATA_OWNER)
    assert (set(owner.entries) if owner else set())==set(entries)
    if entries:
        url,file=af._asset()
        assert owner.url==url and owner.module_added
        assert list(hass.data[frontend.DATA_EXTRA_MODULE_URL].urls).count(url)==1
        assert url.endswith(hashlib.sha256(Path(file).read_bytes()).hexdigest()+'/group-control-card.js')
    elif owner:
        assert owner.url not in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
        assert not owner.module_added and owner.resources is None
    return owner

@pytest.mark.parametrize('host,enabled',[('',False),('',True),('audio.example.invalid',False),('audio.example.invalid',True)])
async def test_actual_initial_admission_and_native_off_paths(hass,audio_setup,host,enabled):
    from custom_components.loxone import audio_frontend as af
    from custom_components.loxone.const import EVENT
    from test_audioserver_ha import zone_entity_id
    entry=await audio_setup.setup(host=host,playback=enabled)
    qualified=bool(host and enabled);delivery(hass,[entry.entry_id] if qualified else [])
    co=hass.data['loxone'][entry.entry_id]
    assert (co.audio_commands is not None)==qualified
    assert len(audio_setup.opened)==bool(host)
    before=copy.deepcopy(dict(entry.options))
    hass.bus.async_fire(EVENT,{'volume-7':22,'play-7':2});await hass.async_block_till_done()
    assert hass.states.get(zone_entity_id(hass,7)) is not None
    if not qualified:
        # Existing native room volume remains available without enhanced playback.
        await hass.services.async_call('media_player','volume_set',{'entity_id':zone_entity_id(hass,7),'volume_level':.21},blocking=True)
        audio_setup.apis[-1].send_websocket_command.assert_awaited_once_with('synthetic-zone-7','volume/21')
    assert entry.options==before
    assert await hass.config_entries.async_unload(entry.entry_id)
    delivery(hass,[]);assert sorted(audio_setup.opened)==sorted(audio_setup.closed)

async def options(hass,entry,enabled):
    form=await hass.config_entries.options.async_init(entry.entry_id)
    result=await hass.config_entries.options.async_configure(form['flow_id'],{**{k:v for k,v in entry.options.items() if k!='password'},'audioserver_playback':enabled})
    assert result['type']=='create_entry';await hass.async_block_till_done()

async def test_cancelled_setup_after_actual_ui_acquisition_releases_owner(hass,audio_setup,monkeypatch):
    from custom_components.loxone import audio_frontend as af
    acquire=af.async_acquire
    acquired=[]
    async def cancelled(hass,entry):
        await acquire(hass,entry)
        acquired.append((entry,hass.data['loxone'][entry.entry_id]))
        delivery(hass,[entry.entry_id])
        raise asyncio.CancelledError
    monkeypatch.setattr(af,'async_acquire',cancelled)
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    entry=MockConfigEntry(domain='loxone',version=4,options={
        'host':'miniserver.example.invalid','port':80,'username':'synthetic-user',
        'password':'synthetic-password','audioserver_host':'audio.example.invalid',
        'audioserver_playback':True})
    entry.add_to_hass(hass)
    # HA's real ConfigEntry manager translates setup cancellation into False.
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(acquired)==1
    entry,co=acquired[0]
    delivery(hass,[])
    assert entry.entry_id not in hass.data.get('loxone',{})
    assert co.audio_commands is None and co.audio_grouping is None
    assert co._listening_task is None
    assert sorted(audio_setup.opened)==sorted(audio_setup.closed)

async def test_options_enable_disable_upgrade_and_two_entries(hass,audio_setup):
    from custom_components.loxone.audio_frontend import _asset
    first=await audio_setup.setup(playback=False)
    delivery(hass,[])
    await options(hass,first,True);owner=delivery(hass,[first.entry_id]);url=owner.url
    resources=hass.data[LOVELACE_DATA].resources
    saved=copy.deepcopy(resources.data)
    second=await audio_setup.setup(playback=True,title='Synthetic independent entry')
    delivery(hass,[first.entry_id,second.entry_id])
    assert await hass.config_entries.async_reload(first.entry_id)
    await hass.async_block_till_done()
    assert first.version==5
    assert delivery(hass,[first.entry_id,second.entry_id]) is owner
    await options(hass,first,False)
    delivery(hass,[second.entry_id]);assert hass.data['loxone'][first.entry_id].audio_commands is None
    assert await hass.config_entries.async_unload(second.entry_id)
    delivery(hass,[])
    assert resources.data==saved and owner.url==url
    assert await hass.config_entries.async_reload(first.entry_id)
    await hass.async_block_till_done();delivery(hass,[])
    assert resources.data==saved

async def test_current_about_export_and_true_backend_inventory_pair(hass,grouped_setup,audio_setup):
    from custom_components.loxone.const import EVENT
    from custom_components.loxone import audio_support as support
    g=grouped_setup;fixed_structure(g)
    entry,co,ids=await g.setup()
    await g.feed(entry,row('opaque-static',(1,2),'static'))
    hass.bus.async_fire(EVENT,{'volume-1':20,'volume-2':40,'play-1':2,'play-2':2})
    await hass.async_block_till_done();delivery(hass,[entry.entry_id])
    collector=co.audio_diagnostics
    assert collector.enabled is False
    record=dict(schema=1,stage='operation_finished',sequence=1,utc='2026-11-22T12:00:00+00:00',monotonic=10.0,room='room-'+'a'*20,operation='media_play',elapsed_ms=0,outcome='error')
    collector.journal.clock=lambda:1795350000
    await collector._run_disk(collector.journal.maintain,[record])
    owner=type('Owner',(),{'entry':entry})()
    status=(await command(hass,owner))['result'];download=(await command(hass,owner,'download'))['result']
    v=status['versions']
    assert v['host']=='0.13.0' and v['api_code']==v['api_package']=='0.6.1'
    assert v['audio_code']==v['audio_package']=='0.2.1'
    from homeassistant.const import __version__ as ha_version
    assert v['home_assistant']==ha_version and v['expected_ui']=='b3ed68a8f5f5fe3ca616031c96a6aa7d7f9019491b5a421780b8d88a2c0e7340'
    assert status['coverage']['record_count']==1 and collector.enabled is False
    def snapshot(scenario):
        states={s.entity_id:{**s.as_dict(),'attributes':dict(s.attributes)} for s in hass.states.async_all('media_player')}
        for s in states.values():s['attributes'].pop('entity_picture',None)
        registry={s:dict(platform=er.async_get(hass).async_get(s).platform,config_entry_id=er.async_get(hass).async_get(s).config_entry_id) for s in states}
        return dict(scenario=scenario,target=ids[1],states=states,registry=registry)
    before=snapshot('initial')
    old=co.audio_grouping.presentation.display()
    # Real registry event changes the backend authority, not a fabricated UI field.
    er.async_get(hass).async_update_entity(ids[1],disabled_by=er.RegistryEntryDisabler.USER)
    await hass.async_block_till_done()
    co.audio_grouping.notify();await hass.async_block_till_done()
    after=snapshot('backend-after-registry-change')
    new=co.audio_grouping.presentation.display()
    assert old['entry_id']==new['entry_id'] and old['inventory_revision']!=new['inventory_revision']
    # Replay an actual stale browser contract against the registered current backend.
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call('loxone','audio_preset_edit',dict(entry_id=entry.entry_id,action='create',owner=old['owner'],inventory_revision=old['inventory_revision'],preset_id='a'*32,name='Synthetic stale draft',players=[r['identity'] for r in old['rooms'][2:4]]),blocking=True)
    assert co.audio_grouping.presentation.data['presets']=={}
    await hass.services.async_call('loxone','audio_preset_edit',dict(entry_id=entry.entry_id,action='create',owner=new['owner'],inventory_revision=new['inventory_revision'],preset_id='b'*32,name='Synthetic current draft',players=[r['identity'] for r in new['rooms'][2:4]]),blocking=True)
    assert set(co.audio_grouping.presentation.data['presets'])=={'b'*32}
    out=Path(os.environ['PORT_OUTPUT'])
    (out/'SUPPORT.json').write_text(json.dumps(dict(status=status,download=download),indent=2))
    (out/'BROWSER-STATES.json').write_text(json.dumps(dict(snapshots=[before,after]),indent=2))
    assert not co.audio_grouping.native._scope and collector.enabled is False
