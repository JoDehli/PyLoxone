"""Actual client/consumer/crypto with independently decrypting in-memory I/O.
No replacement client/send routine. Fixtures own only socket boundary and clocks.
"""
import asyncio
import inspect
import json
import os
import time
from pathlib import Path
from base64 import b64decode
from contextlib import asynccontextmanager
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from websockets.protocol import State
import pyloxone_api.connection as mod
from pyloxone_api.connection import LoxoneConnection, MessageForQueue

_trace_number=0


async def spin(predicate, turns=100):
    for _ in range(turns):
        if predicate(): return
        await asyncio.sleep(0)
    assert predicate(), 'bounded scheduler condition not reached'


class Peer:
    def __init__(self, client):
        self.client=client
        self.protocol=SimpleNamespace(state=State.OPEN)
        self.salt=client._salt
        self.key=client._aes_key
        self.iv=client._iv
        self.attempts=[]; self.completed=[]; self.wire=[]
        self.plaintexts=[]
        self.release=asyncio.Event(); self.release.set()
        self.failure=None
    @property
    def state(self): return self.protocol.state
    async def send(self, wire):
        assert self.state == State.OPEN
        assert isinstance(wire,str)
        self.wire.append(wire)
        if wire.startswith('jdev/sys/enc/'):
            plain=unpad(AES.new(self.key,AES.MODE_CBC,self.iv).decrypt(b64decode(unquote(wire[len('jdev/sys/enc/'):]))),16).decode()
            assert plain.endswith('\x00')
            self.plaintexts.append(plain)
            parts=plain[:-1].split('/')
            if parts[0]=='nextSalt':
                assert parts[1]==self.salt, 'peer rejected old salt'
                self.salt=parts[2]; command='/'.join(parts[3:])
            else:
                assert parts[0]=='salt' and parts[1]==self.salt, 'peer rejected salt'
                command='/'.join(parts[2:])
        else: command=wire
        self.attempts.append(command)
        await self.release.wait()
        if self.failure is not None: raise self.failure
        self.completed.append(command)
    async def close(self): self.protocol.state=State.CLOSED


@asynccontextmanager
async def rig(consume=True):
    global _trace_number
    _trace_number+=1
    trace_number=_trace_number
    c=LoxoneConnection('synthetic.invalid','synthetic','not-a-credential')
    c._generate_salt()
    p=Peer(c); c.connection=p
    consumer=asyncio.create_task(c._process_message()) if consume else None
    try: yield c,p,consumer
    finally:
        p.release.set()
        c._shutdown_event.set()
        if consumer:
            consumer.cancel(); await asyncio.gather(consumer,return_exceptions=True)
        for t in list(c._tasks): t.cancel()
        if c._tasks: await asyncio.gather(*c._tasks,return_exceptions=True)
        assert all(t.done() for t in c._tasks)
        c._tasks.clear()
        c._discard_queued_messages('test teardown')
        await asyncio.wait_for(c._message_queue.join(),1)
        if c.connection is not None and c.connection is not p:
            await c.connection.close()
        await p.close()
        c.connection=None
        await asyncio.sleep(0)
        assert not c._guarded_sends
        if os.environ.get('GUARDED_RUN_OUTPUT'):
            Path(os.environ['GUARDED_RUN_OUTPUT'],f'peer-{trace_number:04d}.json').write_text(json.dumps({
                'test':os.environ.get('PYTEST_CURRENT_TEST'), 'boundary':'independent synthetic AES-CBC peer',
                'wire':p.wire,'independently_decrypted':p.plaintexts,
                'attempts':p.attempts,'completed':p.completed,'final_crypto':state(c),
                'pending_guarded':len(c._guarded_sends),'pending_tracked':len(c._tasks),
                'queue_size':c._message_queue.qsize(),'queue_unfinished':c._message_queue._unfinished_tasks,
                'peer_closed':p.state==State.CLOSED,'connection':None},indent=2)+'\n')


def state(c): return (c._salt,c._salt_used_count,c._salt_time_stamp)

def supported(c):
    assert 'is_current' in inspect.signature(c.send_websocket_command).parameters, 'supported guarded completion API missing'


async def refuse(c, value='rejected', guard=lambda: False):
    with pytest.raises(RuntimeError,match='not sent'):
        await asyncio.wait_for(c.send_websocket_command('device',value,is_current=guard),1)


@pytest.mark.parametrize('kind',['false','nonbool','raising','async','async_result','noncallable'])
async def test_guard_invalid(kind):
    async def async_guard(): return True
    def raising(): raise ValueError('synthetic predicate failure')
    guards={'false':lambda:False,'nonbool':lambda:1,'raising':raising,
            'async':async_guard,'async_result':lambda:async_guard(),'noncallable':True}
    async with rig() as (c,p,_):
        before=state(c)
        await refuse(c,guard=guards[kind])
        assert p.attempts==[] and state(c)==before
        assert await c.send_websocket_command('stable','On',is_current=lambda:True) is None
        assert p.completed==['jdev/sps/io/stable/On']


async def test_guard_false_queued():
    async with rig(False) as (c,p,_):
        current=True; before=state(c)
        t=asyncio.create_task(c.send_websocket_command('device','late',is_current=lambda:current))
        try:
            await spin(lambda:c._message_queue.qsize()==1)
            current=False
            consumer=asyncio.create_task(c._process_message())
            try:
                with pytest.raises(RuntimeError,match='not sent'): await asyncio.wait_for(t,1)
                assert p.attempts==[] and state(c)==before
            finally:
                consumer.cancel(); await asyncio.gather(consumer,return_exceptions=True)
        finally:
            t.cancel(); await asyncio.gather(t,return_exceptions=True)


async def test_guarded_completion():
    async with rig() as (c,p,_):
        supported(c)
        p.release.clear()
        t=asyncio.create_task(c.send_websocket_command('device','On',is_current=lambda: True))
        try:
            await spin(lambda: len(p.attempts)==1)
            assert not t.done(), 'enqueue/task creation is not socket completion'
            assert p.completed==[]
            p.release.set()
            assert await asyncio.wait_for(t,1) is None
            assert p.completed==['jdev/sps/io/device/On']
        finally:
            t.cancel(); await asyncio.gather(t,return_exceptions=True)


async def test_legacy_enqueue():
    async with rig(False) as (c,p,_):
        assert await c.send_websocket_command('old',None) is None
        assert p.attempts==[] and c._message_queue.qsize()==1
        item=c._message_queue.get_nowait(); c._message_queue.task_done()
        assert item.command=='jdev/sps/io/old/None' and item.flag is True
        assert MessageForQueue('compat',True).command=='compat'
        for invalid in ('',None,4):
            with pytest.raises(ValueError): await c.send_websocket_command(invalid,'x')
        for _ in range(c._message_queue.maxsize): c._message_queue.put_nowait(MessageForQueue('x',False))
        with pytest.raises(RuntimeError,match='Message queue is full'): await c.send_websocket_command('full','x')
    async with rig() as (c,p,_):
        await c.send_websocket_command('old','Off')
        await spin(lambda: len(p.completed)==1)
        assert p.completed==['jdev/sps/io/old/Off']


async def test_guard_after_acquisition():
    async with rig() as (c,p,_):
        current=True; before=state(c)
        await c._salt_lock.acquire()
        t=asyncio.create_task(c.send_websocket_command('device','late',is_current=lambda:current))
        try:
            await spin(lambda:len(c._tasks)>0)
            for _ in range(4): await asyncio.sleep(0)
            current=False
            c._salt_lock.release()
            with pytest.raises(RuntimeError,match='not sent'): await asyncio.wait_for(t,1)
            assert p.attempts==[] and state(c)==before
        finally:
            if c._salt_lock.locked(): c._salt_lock.release()
            t.cancel(); await asyncio.gather(t,return_exceptions=True)


@pytest.mark.parametrize('expire',[False,True])
async def test_guard_during_crypto(monkeypatch,expire):
    async with rig() as (c,p,_):
        current=True; loop=asyncio.get_running_loop(); clock=loop.time; offset=0
        monkeypatch.setattr(loop,'time',lambda:clock()+offset)
        c._salt_used_count=mod.SALT_MAX_USE_COUNT
        before=state(c); real_pad=mod.Padding.pad; crypto_calls=[]
        def pad(*args,**kwargs):
            nonlocal current,offset
            result=real_pad(*args,**kwargs)
            crypto_calls.append(True)
            if expire: offset=16
            else: current=False
            return result
        monkeypatch.setattr(mod.Padding,'pad',pad)
        with pytest.raises(TimeoutError if expire else RuntimeError):
            await c.send_websocket_command('device','obsolete',is_current=lambda:current)
        assert crypto_calls==[True], 'must actually prepare real encryption'
        assert p.attempts==[] and state(c)==before, 'proven zero send must not rotate salt/count/timestamp'
        monkeypatch.setattr(mod.Padding,'pad',real_pad)
        assert await c.send_websocket_command('stable','On',is_current=lambda:True) is None
        assert p.completed==['jdev/sps/io/stable/On']
