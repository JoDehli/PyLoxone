"""Temporary-session teardown must retire its admitted queue before re-use."""
import asyncio
import pytest
from pyloxone_api.connection import LoxoneConnection
from test_guarded import Peer, spin

async def test_quiet_teardown_settles_old_guard_without_final_close():
    c=LoxoneConnection('synthetic.invalid','synthetic','not-a-credential')
    c._generate_salt(); p=Peer(c); c.connection=p
    task=asyncio.create_task(c.send_websocket_command('old','On',is_current=lambda:True))
    try:
        await spin(lambda:c._message_queue.qsize()==1)
        generation=c._send_generation
        await c._end_session_quietly()
        for _ in range(5): await asyncio.sleep(0)
        assert task.done(), 'temporary teardown left old guarded admission alive'
        with pytest.raises(RuntimeError,match='not sent'): await task
        assert c._send_generation>generation
        assert c._message_queue.empty() and c._message_queue._unfinished_tasks==0
        assert p.attempts==[] and c.connection is None
        assert not c._closed and not c._shutdown_event.is_set()
    finally:
        task.cancel(); await asyncio.gather(task,return_exceptions=True)
        c._discard_queued_messages('fixture cleanup'); await c.close()

async def test_quiet_teardown_discards_ordinary_queued_commands():
    c=LoxoneConnection('synthetic.invalid','synthetic','not-a-credential')
    c._generate_salt(); p=Peer(c); c.connection=p
    try:
        await c.send_websocket_command('old','Off')
        await c._end_session_quietly()
        assert c._message_queue.empty(), 'old ordinary command can escape into replacement session'
        assert c._message_queue._unfinished_tasks==0 and p.attempts==[]
    finally:
        c._discard_queued_messages('fixture cleanup'); await c.close()
