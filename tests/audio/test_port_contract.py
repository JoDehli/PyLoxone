"""Frozen owning API contract on genuine0.6.1; I/O is invented only."""
import asyncio
import inspect
from types import SimpleNamespace
import pytest
from websockets.protocol import State
from pyloxone_api.connection import LoxoneConnection
from test_guarded import Peer, spin

async def test_guarded_contract_completes_only_after_real_encrypted_send():
    c=LoxoneConnection('synthetic.invalid','synthetic','not-a-credential')
    c._generate_salt(); peer=Peer(c); c.connection=peer
    consumer=asyncio.create_task(c._process_message())
    task=None
    try:
        assert 'is_current' in inspect.signature(c.send_websocket_command).parameters, 'missing guarded actual-send contract'
        peer.release.clear()
        task=asyncio.create_task(c.send_websocket_command('invented-device','On',is_current=lambda:True))
        await spin(lambda:len(peer.attempts)==1)
        assert peer.plaintexts and not task.done() and peer.completed==[]
        peer.release.set()
        assert await asyncio.wait_for(task,1) is None
        assert peer.completed==['jdev/sps/io/invented-device/On']
    finally:
        peer.release.set()
        if task is not None:
            task.cancel(); await asyncio.gather(task,return_exceptions=True)
        await c.close()
        consumer.cancel(); await asyncio.gather(consumer,return_exceptions=True)
        assert not c._tasks and c._message_queue.empty()
