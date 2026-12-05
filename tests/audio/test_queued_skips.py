"""Real registered HA controls + unchanged public API + independent AES peer.

The return acknowledges queue admission only. It cannot withdraw queued skips.
No test facade, private queue edit, send replacement or fabricated completion.
"""
import asyncio
import json
import os
from pathlib import Path

import pytest
from homeassistant.exceptions import HomeAssistantError
from test_port432 import host, enable_custom_integrations
from test_flows432 import ready, call
from native_peer import uid


@pytest.fixture(autouse=True)
def firmware_boundary(offline_firmware_check):
    """Use upstream's synthetic update-check boundary; no live firmware query."""


async def spin(predicate):
    for _ in range(200):
        if predicate():
            return
        await asyncio.sleep(0)
    assert predicate(), 'bounded scheduler condition not reached'


async def feed(host, coordinator, source_name):
    observed = asyncio.Event()
    remove = coordinator.audio_metadata.async_add_listener(13, observed.set)
    try:
        await host.sockets[-1].queue.put(json.dumps({'audio_event': [{
            'playerid': 13, 'eventype': 0, 'title': 'Invented title', 'mode': 'play',
            'audiopath': 'spotify:track:invented', 'sourceName': source_name, 'pbr': 65535,
        }]}))
        await asyncio.wait_for(observed.wait(), 2)
    finally:
        remove()


@pytest.mark.parametrize('enabled', [False, True])
async def test_real_released_api_setup_admission(host, hass, enabled):
    h = await host.setup(audio_host='audio.example.invalid', playback=enabled)
    co = h.coordinator
    assert co.audio_metadata is not None
    assert (co.audio_commands is not None) is enabled
    if enabled:
        assert co.audio_commands.reuse_session
    await h.value(0, 0)
    await hass.async_block_till_done()
    sent = asyncio.Event()
    h.peer.on_receipt = lambda row: sent.set()
    await hass.services.async_call('switch', 'turn_on', {'entity_id': h.entity_ids[0]}, blocking=True)
    await asyncio.wait_for(sent.wait(), 2)
    assert h.peer.receipts[-1]['command'].endswith('/On')


@pytest.mark.parametrize('direction', ['media_next_track', 'media_previous_track'])
@pytest.mark.parametrize('scenario', ['stable', 'source_change', 'ABA', 'cancel', 'timeout'])
async def test_registered_skip_ordinary_queue(host, hass, direction, scenario):
    h = await ready(host, hass)
    co, api = h.coordinator, h.coordinator.api
    assert co.audio_commands is not None, 'released API must admit enhanced commands'
    await api._salt_lock.acquire()
    caller = asyncio.create_task(call(hass, h, direction))
    try:
        await spin(lambda: api._salt_lock._waiters and any(not w.done() for w in api._salt_lock._waiters))
        await asyncio.wait_for(asyncio.shield(caller), 2)
        assert caller.done() and not h.peer.receipts, 'queue return is NOT socket completion'
        if scenario in ('source_change', 'ABA'):
            await feed(host, co, 'Invented changed account')
            if scenario == 'ABA':
                await feed(host, co, 'Invented account')
        elif scenario == 'cancel':
            assert caller.cancel() is False, 'completed HA caller cannot retract admission'
        elif scenario == 'timeout':
            assert await asyncio.wait_for(caller, 0) is None, 'accepted call already returned'
        api._salt_lock.release()
        await spin(lambda: len(h.peer.receipts) == 1)
        assert h.peer.receipts[0]['command'] == 'jdev/sps/io/' + uid(3013) + '/' + ('next' if direction == 'media_next_track' else 'prev')
        entity = co.audio_grouping.entities[13] if co.audio_grouping is not None else None
        if entity is not None:
            assert not entity._transport_tasks and not entity._discovery_tasks
        Path(os.environ['PORT_OUTPUT'], 'QUEUE-' + direction + '-' + scenario + '.json').write_text(json.dumps({
            'direction': direction, 'scenario': scenario, 'host_return': 'queue accepted',
            'real_salt_wait': True, 'completion_before_host_return': False,
            'peer_commands': [r['command'] for r in h.peer.receipts],
            'device_execution_proven': False, 'retries': 0,
        }, indent=2))
    finally:
        if api._salt_lock.locked():
            api._salt_lock.release()
        caller.cancel()
        await asyncio.gather(caller, return_exceptions=True)


async def test_pre_submit_guard_and_stock_diagnostics_no_fake_completion(host, hass, monkeypatch):
    h = await ready(host, hass)
    co = h.coordinator
    collector = co.audio_diagnostics
    assert collector is not None
    # The optional extension is absent in the selected public API. Do not emit
    # source-A send timestamps when no supported send notification exists.
    monkeypatch.setattr(collector, 'prepare_miniserver', lambda command: {'route': command, 'request_id': 'synthetic'})
    assert collector.prepare_send_observer(uid(3013), 'next') is None
    with pytest.raises(RuntimeError):
        await co.async_send_command(uid(3013), 'next', is_current=lambda: False)
    assert not h.peer.receipts
    # Diagnostics faults cannot suppress an otherwise valid queue admission.
    monkeypatch.setattr(type(collector), 'enabled', property(lambda self: True))
    def broken(*args):
        raise RuntimeError('synthetic optional diagnostics failure')
    monkeypatch.setattr(collector, 'prepare_send_observer', broken)
    assert await co.async_send_command(uid(3013), 'next', is_current=lambda: True) is None
    await spin(lambda: len(h.peer.receipts) == 1)
    assert h.peer.receipts[0]['command'].endswith('/next')


@pytest.mark.parametrize('direction', ['media_next_track', 'media_previous_track'])
@pytest.mark.parametrize('reason', ['direction', 'radio', 'unavailable', 'authentication', 'wrong_room'])
async def test_registered_pre_submit_refusals(host, hass, direction, reason):
    h = await ready(host, hass)
    co = h.coordinator
    if reason in ('direction', 'radio'):
        observed = asyncio.Event()
        off = co.audio_metadata.async_add_listener(13, observed.set)
        try:
            await host.sockets[-1].queue.put(json.dumps({'audio_event': [{
                'playerid': 13, 'eventype': 0, 'title': 'Invented title', 'mode': 'pause',
                'audiopath': 'tunein:station:invented' if reason == 'radio' else 'spotify:track:invented',
                'sourceName': 'Invented account',
                'pbr': 512 if direction == 'media_next_track' else 1024,
            }]}))
            await asyncio.wait_for(observed.wait(), 2)
        finally:
            off()
    elif reason == 'unavailable':
        co.connection_available = False
    elif reason == 'authentication':
        co.revoke_audio_authentication()
    else:
        from homeassistant.helpers import entity_registry as er
        h.media = er.async_get(hass).async_get_entity_id('media_player', 'loxone', uid(3014))
    if reason == 'unavailable':
        # HA's registered service deliberately ignores unavailable targets;
        # its caller may return normally but MUST NOT submit a command.
        assert await call(hass, h, direction) is None
    else:
        with pytest.raises((HomeAssistantError, RuntimeError)):
            await call(hass, h, direction)
    await asyncio.sleep(0)
    assert not h.peer.receipts


@pytest.mark.parametrize('direction', ['media_next_track', 'media_previous_track'])
@pytest.mark.parametrize('cancelled', [False, True])
async def test_cancelled_or_timeout_before_submission_never_sends(host, hass, direction, cancelled):
    h = await ready(host, hass)
    task = asyncio.create_task(call(hass, h, direction))
    if cancelled:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(task, 0)
    await asyncio.sleep(0)
    assert not h.peer.receipts
