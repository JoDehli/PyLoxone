"""Real HA setup driver, isolated sources and synthetic remote I/O only."""

import asyncio
import base64
import hashlib
import hmac
import importlib
import json
import os
import struct
import uuid
from time import monotonic_ns
from types import SimpleNamespace
from urllib.parse import unquote,urlsplit
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util.Padding import unpad
from websockets.protocol import State


def uid(number):
    text=str(uuid.UUID(int=number))
    return text[:23]+text[24:]


def fixture():
    controls={uid(1000+i):dict(uuidAction=uid(1000+i),name=f'Calibration switch {i:02}',
                    type='Switch',states={'active':uid(2000+i)},details={}) for i in range(32)}
    for player in (13,14):
        controls[uid(3000+player)]=dict(uuidAction=uid(3000+player),name=f'Invented audio {player}',
            type='AudioZoneV2',details={'playerid':player},states={'volume':uid(4000+player),'playState':uid(5000+player)})
    return {'controls':controls,'rooms':{},'cats':{},
            'msInfo':{'serialNr':'CALIBRATION-SYNTHETIC','msName':'Invented calibration peer','miniserverType':2}}


def envelope(command,value):
    return json.dumps({'LL':{'code':200,'control':command,'value':value}}).encode()


class MiniserverPeer:
    """In-memory external WS remote, real RSA/AES/HMAC and binary VALUE frames.

    Wire envelope and bootstrap come from pinned API0.4.1 tests/source; no
    production auth, queue, crypto, callback or service implementation patched.
    """
    def __init__(self,key,controls,delay_ms=0):
        self.key=key
        self.controls=controls
        self.delay_ms=delay_ms
        self.queue=asyncio.Queue()
        self.protocol=SimpleNamespace(state=State.OPEN)
        self.state=State.OPEN
        self.closed=False
        self.auth=0
        self.opens=0
        self.receipts=[]
        self.ready=asyncio.Event()
        self.aes=None
        self.iv=None
        self.close_code=None
        self.close_reason=''
        self.highwater=0
        self.on_receipt=None
        self.hold=False
        self.seen=asyncio.Event()
        self.release=asyncio.Event()

    def push(self,kind,body):
        self.queue.put_nowait(struct.pack('<BBBBI',3,kind,0,0,len(body)))
        if body:
            self.queue.put_nowait(body)
        self.highwater=max(self.highwater,self.queue.qsize())

    def value(self,index,value):
        self.push(2,uuid.UUID(hex=f'{2000+index:032x}').bytes_le+struct.pack('<d',value))

    def text(self,number,value):
        text=value.encode();body=uuid.UUID(int=number).bytes_le+bytes(16)+struct.pack('<I',len(text))+text
        self.push(3,body+bytes((-len(body))%4))

    async def connect(self,uri,**kwargs):
        parsed=urlsplit(uri)
        assert parsed.scheme=='ws' and parsed.hostname=='miniserver.example.invalid' and parsed.path=='/ws/rfc6455'
        self.opens+=1
        assert self.opens==1,'no silent reconnection in qualified calibration'
        return self

    async def send(self,message):
        assert not self.closed
        if self.delay_ms:
            await asyncio.sleep(self.delay_ms/1000)
        if message.startswith('jdev/sys/keyexchange/'):
            raw=PKCS1_v1_5.new(self.key).decrypt(base64.b64decode(message.split('/',3)[3]),b'invalid')
            key,iv=raw.decode().split(':')
            self.aes=bytes.fromhex(key);self.iv=bytes.fromhex(iv)
            self.push(0,envelope('jdev/sys/keyexchange','OK'))
            return
        if message.startswith('jdev/sys/enc/'):
            assert self.aes is not None
            clear=unpad(AES.new(self.aes,AES.MODE_CBC,self.iv).decrypt(base64.b64decode(unquote(message.split('/',3)[3]))),16).decode().rstrip('\0')
            if clear.startswith('salt/'):
                message=clear.split('/',2)[2]
            else:
                assert clear.startswith('nextSalt/')
                message=clear.split('/',3)[3]
        if message=='jdev/sys/getkey2/synthetic-user':
            self.push(0,envelope(message,{'key':'11'*20,'salt':'synthetic-salt','hashAlg':'SHA1'}))
        elif message.startswith('jdev/sys/getjwt/'):
            parts=message.split('/')
            assert parts[4]=='synthetic-user'
            inner=hashlib.sha1(b'synthetic-password:synthetic-salt').hexdigest().upper()
            expected=hmac.new(bytes.fromhex('11'*20),f'synthetic-user:{inner}'.encode(),hashlib.sha1).hexdigest()
            assert parts[3]==expected,'independent HMAC validation failed'
            self.auth+=1
            self.push(0,envelope(message,{'token':'synthetic-active-token','validUntil':900000000,'key':'11'*20}))
        elif message=='data/LoxAPP3.json':
            self.push(1,json.dumps(self.structure).encode())
        elif message=='jdev/sys/getkey':
            self.push(0,envelope(message,{'value':'11'*20,'salt':''}))
        elif message.startswith('authwithtoken/'):
            parts=message.split('/')
            expected=hmac.new(bytes.fromhex('11'*20),b'synthetic-active-token',hashlib.sha1).hexdigest()
            assert parts==['authwithtoken',expected,'synthetic-user'], 'independent token HMAC mismatch'
            self.auth+=1
            self.push(0,envelope(message,{}))
        elif message=='jdev/sps/enablebinstatusupdate':
            assert self.auth==1
            self.push(0,envelope(message,'1'))
            self.ready.set()
        elif message=='keepalive':
            self.push(6,b'')
        elif message.startswith('jdev/sps/io/'):
            assert self.ready.is_set()
            parts=message.split('/')
            assert parts[3] in self.controls and parts[4] in ('On','Off','next','prev')
            self.seen.set()
            if self.hold:await self.release.wait()
            row={'command':message,'receipt_ns':monotonic_ns()}
            self.receipts.append(row)
            if self.on_receipt is not None:self.on_receipt(row)
        else:
            raise AssertionError('unmodelled synthetic Miniserver command')

    def __aiter__(self):return self

    async def __anext__(self):
        msg=await self.queue.get()
        if msg is None:raise StopAsyncIteration
        return msg

    async def close(self,*args,**kwargs):
        if not self.closed:
            self.closed=True
            self.protocol.state=self.state=State.CLOSED
            self.close_code=1000
            self.queue.put_nowait(None)

    async def wait_closed(self):
        assert self.closed


async def setup_host(hass, monkeypatch, aioclient_mock, *, audio_host='', playback=False, grouping=False, stored_data=None):
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from homeassistant.helpers import entity_registry as er
    from custom_components import loxone
    connection=importlib.import_module('pyloxone_api.connection')
    key=RSA.generate(2048)
    structure=fixture()
    if grouping:
        structure['mediaServer']={uid(6000):{'uuidAction':uid(6000),'type':2,'states':{'grouping':uid(6001)}}}
        for p in (13,14):structure['controls'][uid(3000+p)]['details']['server']=uid(6000)
    controls=[uid(1000+i) for i in range(32)]
    peer=MiniserverPeer(key,list(structure['controls']))
    bootstrap=MiniserverPeer(key,list(structure['controls']))
    peer.structure=bootstrap.structure=structure
    sessions=[]
    async def connect(uri,**kwargs):
        selected=bootstrap if not sessions else peer
        sessions.append(selected)
        return await selected.connect(uri,**kwargs)
    monkeypatch.setattr(connection.wslib,'connect',connect)
    origin='http://miniserver.example.invalid'
    aioclient_mock.get(origin+'/jdev/cfg/apiKey',content=envelope('dev/cfg/apiKey',json.dumps({'version':'16.1.0','snr':'CALIBRATION-SYNTHETIC','local':True})))
    aioclient_mock.get(origin+'/jdev/cfg/api',content=envelope('jdev/cfg/api',{'hasEventSlots':True}))
    aioclient_mock.get(origin+'/data/LoxAPP3.json',json=structure)
    cert=key.publickey().export_key().decode()
    aioclient_mock.get(origin+'/jdev/sys/getPublicKey',content=envelope('jdev/sys/getPublicKey',cert))
    entry=MockConfigEntry(domain='loxone',title='Synthetic calibration',unique_id='calibration-entry',version=4,
        data=dict(stored_data or {}), options={'host':'miniserver.example.invalid','port':80,'username':'synthetic-user',
                 'password':'synthetic-password','generate_scenes':False,'audioserver_host':audio_host,'audioserver_playback':playback})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id),'real config entry setup refused'
    await hass.async_block_till_done()
    coordinator=hass.data['loxone'][entry.entry_id]
    assert len(sessions)==2 and bootstrap.closed and not peer.closed
    assert 'password' not in entry.options
    async with asyncio.timeout(5):await peer.ready.wait()
    assert bootstrap.auth==1 and peer.auth==1
    await hass.async_block_till_done()
    entity_ids=[er.async_get(hass).async_get_entity_id('switch','loxone',x) for x in controls]
    assert all(entity_ids),'real switch registry incomplete'
    async def value(index,number):
        peer.value(index,number)
        await asyncio.sleep(0)
    async def close():
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    return SimpleNamespace(entry=entry,peer=peer,coordinator=coordinator,controls=controls,entity_ids=entity_ids,value=value,close=close)
