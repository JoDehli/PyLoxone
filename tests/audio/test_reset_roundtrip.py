"""Actual host store -> actual API reset -> replacement client binding reader."""
from types import SimpleNamespace
import pytest
from custom_components.loxone.coordinator import _ConfigEntryTokenStore
from pyloxone_api.connection import LoxoneConnection

UUID='098802e1-02b4-603c-ffffeee000d80cfd'
PIN='sha256:'+'ab'*32
class Entries:
    def __init__(self): self.writes=[]
    def async_update_entry(self,entry,**changes):
        self.writes.append(changes)
        for k,v in changes.items(): setattr(entry,k,v)
def setup():
    entry=SimpleNamespace(entry_id='invented-entry',options={'host':'synthetic.invalid','port':8080,'username':'synthetic','password':'not-a-credential'},data={'token':'invented-token','valid_until':9999999999,'hash_alg':'SHA256','unsecure_password':False,'client_uuid':UUID,'public_key_pin':PIN,'binding':{'url':'synthetic.invalid:8080','port':8080,'user':'synthetic'}})
    hass=SimpleNamespace(config_entries=Entries(),data={})
    store=_ConfigEntryTokenStore(hass,entry)
    return hass,entry,store

def test_api_reset_retains_identity_pin_for_matching_replacement_client():
    hass,entry,store=setup()
    original=LoxoneConnection('synthetic.invalid','synthetic','',port=8080,token_store=store)
    assert original.public_key_pin==PIN and original.client_uuid==UUID
    original.reset_token()
    replacement=LoxoneConnection('synthetic.invalid','synthetic','',port=8080,token_store=store)
    assert replacement.public_key_pin==PIN, 'reset erased binding needed to enforce existing server pin'
    assert replacement.client_uuid==UUID
    assert entry.data['token']=='' and entry.data['hash_alg']=='' and entry.data['valid_until']==''
    assert 'unsecure_password' not in entry.data
    assert len(hass.config_entries.writes)==1

@pytest.mark.parametrize('host,user,port',[('changed.invalid','synthetic',8080),('synthetic.invalid','changed-user',8080),('synthetic.invalid','synthetic',8081)])
def test_changed_identity_does_not_reuse_pin_or_client_uuid(host,user,port):
    _,_,store=setup()
    original=LoxoneConnection('synthetic.invalid','synthetic','',port=8080,token_store=store)
    original.reset_token()
    replacement=LoxoneConnection(host,user,'',port=port,token_store=store)
    assert replacement.public_key_pin is None
    assert replacement.client_uuid!=UUID
