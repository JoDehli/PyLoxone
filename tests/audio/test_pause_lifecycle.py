"""No-op must not bypass the existing grouping lifecycle or reservation."""
import pytest
from homeassistant.exceptions import HomeAssistantError
from test_audioserver_ha import audio_setup as audio_setup
from test_audio_grouping_ha import grouped_setup as grouped_setup
from test_pause_all import prepared

@pytest.mark.parametrize('condition',['native-closed','group-busy'])
async def test_quiet_group_must_not_skip_lifecycle_admission(hass,grouped_setup,audio_setup,monkeypatch,condition):
    entry,co,ids,current,emit=await prepared(hass,grouped_setup,audio_setup,monkeypatch)
    native=co.audio_grouping.native
    if condition=='native-closed':native._closed=True
    else:native._scope=frozenset({1,2})
    calls=[]
    async def reject(target,action,reserve,**kwargs):
        from pyloxone_audio.native import AudioCommandError
        calls.append((target,action))
        raise AudioCommandError('synthetic busy or closing owner')
    monkeypatch.setattr(native,'async_transport',reject)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call('media_player','media_pause',{'entity_id':ids[1]},blocking=True)
    assert calls==[(1,'pause')]
