"""Actual HA migrate/setup -> real API stored-token selection -> synthetic peer."""
import copy
import json
import os
from pathlib import Path
import pytest
from test_port432 import enable_custom_integrations
from native_peer_migration import setup_host
from pyloxone_api.token_store import make_binding

@pytest.mark.parametrize('kind',['unbound','bound','absent'])
async def test_migration_preserves_login_until_identity_bound_token_is_usable(hass,enable_custom_integrations,monkeypatch,aioclient_mock,kind):
    import pyloxone_api.connection as connection
    token={'token':'synthetic-active-token','valid_until':900000000,'hash_alg':'SHA1'}
    binding=make_binding('miniserver.example.invalid',80,'synthetic-user')
    initial={} if kind=='absent' else dict(token)
    if kind=='bound':initial['binding']=binding
    migrations=[];consumed=[]
    update=hass.config_entries.async_update_entry
    def observe_update(entry,**changes):
        if entry.version==4 and changes.get('version')==5:
            migrations.append({'password_retained':'password' in changes['options'],'initial_data_unchanged':dict(entry.data)==initial})
        return update(entry,**changes)
    monkeypatch.setattr(hass.config_entries,'async_update_entry',observe_update)
    original=connection.token_from_store
    def observe_consumer(data,current_binding):
        value=original(data,current_binding)
        consumed.append({'had_initial_token':bool(data and data.get('token')),'had_binding':bool(data and data.get('binding')),
                         'qualified':value is not None,'same_binding':current_binding==binding})
        return value
    monkeypatch.setattr(connection,'token_from_store',observe_consumer)
    context=None
    try:
        context=await setup_host(hass,monkeypatch,aioclient_mock,stored_data=copy.deepcopy(initial))
        assert migrations==[{'password_retained':kind!='bound','initial_data_unchanged':True}]
        assert consumed,'real API store consumer must execute'
        assert consumed[0]['qualified']==(kind=='bound')
        assert consumed[0]['had_binding']==(kind=='bound')
        assert all(row['same_binding'] for row in consumed)
        assert context.entry.version==5 and 'password' not in context.entry.options
        assert context.entry.data['binding']==binding
        assert context.peer.auth==context.peer.opens==1
        assert context.coordinator.api.get_token_dict()['token']=='synthetic-active-token'
        (Path(os.environ['PORT_OUTPUT'])/f'MIGRATION-{kind}.json').write_text(json.dumps({'kind':kind,'migrations':migrations,'consumer':consumed,'final_entry_version':context.entry.version,'native_auth':context.peer.auth,'native_opens':context.peer.opens},indent=2))
    finally:
        if context is not None:await context.close()
    assert context.peer.closed
    assert context.coordinator.api._message_queue.empty()
