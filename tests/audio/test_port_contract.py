"""Released API queue acceptance is deliberately not socket-send completion."""
import asyncio
import pytest
from pyloxone_api.connection import LoxoneConnection
from test_guarded import Peer, spin


async def test_released_enqueue_returns_before_real_encrypted_send():
    c = LoxoneConnection('synthetic.invalid', 'synthetic', 'not-a-credential')
    c._generate_salt()
    peer = Peer(c)
    c.connection = peer
    consumer = asyncio.create_task(c._process_message())
    try:
        peer.release.clear()
        assert await c.send_websocket_command('invented-device', 'On') is None
        await spin(lambda: len(peer.attempts) == 1)
        assert peer.plaintexts and peer.completed == []
        peer.release.set()
        await spin(lambda: len(peer.completed) == 1)
        assert peer.completed == ['jdev/sps/io/invented-device/On']
    finally:
        peer.release.set()
        await c.close()
        consumer.cancel()
        await asyncio.gather(consumer, return_exceptions=True)
        assert consumer.done() and not c.is_connected


async def test_released_queue_rejection_is_not_safe_send_retry():
    c = LoxoneConnection('synthetic.invalid', 'synthetic', 'not-a-credential')
    try:
        for invalid in ('', None, 4):
            with pytest.raises(ValueError):
                await c.send_websocket_command(invalid, 'next')
        # Saturate through the released public method, not private queue edits.
        # The exact selected API0.6.1 bounds admission at1000 entries.
        for _ in range(1000):
            assert await c.send_websocket_command('invented-device', 'On') is None
        with pytest.raises(RuntimeError, match='Message queue is full'):
            await c.send_websocket_command('invented-device', 'next')
    finally:
        await c.close()


async def test_late_send_error_remains_api_owned_without_replay(caplog):
    c = LoxoneConnection('synthetic.invalid', 'synthetic', 'not-a-credential')
    c._generate_salt()
    peer = Peer(c)
    peer.failure = OSError('synthetic late send failure')
    c.connection = peer
    consumer = asyncio.create_task(c._process_message())
    try:
        # Return is already settled before the real encrypted send can fail.
        assert await c.send_websocket_command('invented-device', 'next') is None
        await spin(lambda: len(peer.attempts) == 1)
        for _ in range(10):
            await asyncio.sleep(0)
        assert peer.attempts == ['jdev/sps/io/invented-device/next']
        assert peer.completed == []
    finally:
        await c.close()
        consumer.cancel()
        await asyncio.gather(consumer, return_exceptions=True)
    # Stock API reports retained task failures when it prunes them (here close),
    # not through the already-returned admission call or an absent observer.
    assert any(r.levelname == 'WARNING' and 'synthetic late send failure' in r.getMessage() for r in caplog.records)
