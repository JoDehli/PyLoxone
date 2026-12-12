"""Token-store callbacks are synchronous and precede the supported HA write."""
import inspect
from types import SimpleNamespace
import pytest
from custom_components.loxone.coordinator import _ConfigEntryTokenStore
from test_reset_roundtrip import setup

@pytest.mark.parametrize('reset',[False,True])
def test_token_change_observer_runs_before_persistence(reset):
    hass,entry,_=setup(); events=[]
    assert 'before_save' in inspect.signature(_ConfigEntryTokenStore).parameters, 'new upstream lost pre-save authority fence'
    update=hass.config_entries.async_update_entry
    def persist(*a,**kw):
        events.append('persist'); update(*a,**kw)
    hass.config_entries.async_update_entry=persist
    store=_ConfigEntryTokenStore(hass,entry,lambda:events.append('revoke'))
    store.save(None if reset else {'token':'next-invented','valid_until':9999999999,'hash_alg':'SHA256'})
    assert events==['revoke','persist']
    assert entry.data['token']==('' if reset else 'next-invented')
    if not reset: assert 'password' not in entry.options
