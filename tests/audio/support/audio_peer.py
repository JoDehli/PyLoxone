"""Isolated synthetic peer boundary, never household endpoints."""

import asyncio
import base64
import json
from time import monotonic_ns
from urllib.parse import unquote
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util.Padding import unpad


class AudioPeer:
    """Invented in-memory remote; independently decrypts real source handshake.

    Adapted from frozen A tests/adapter/test_audioserver_playback.py; exact
    command-bearing replies are deliberate to exercise healthy warm reuse.
    """
    def __init__(self, key, *, delay_ms=0, token='synthetic-active-token'):
        self.key=key
        self.delay_ms=delay_ms
        self.token=token
        self.queue=asyncio.Queue()
        self.queue.put_nowait('Session-Token: synthetic-audio-session')
        self.auth=0
        self.commands=[]
        self.closed=False
        self.hold=False
        self.foreign=False
        self.reply=True
        self.reject_auth=False
        self.seen=asyncio.Event()
        self.release=asyncio.Event()

    async def __aenter__(self):
        return self

    async def __aexit__(self,*args):
        await self.close()

    async def close(self):
        if not self.closed:
            self.closed=True
            self.queue.put_nowait(None)

    async def recv(self):
        message=await self.queue.get()
        if message is None:
            raise OSError('synthetic peer closed')
        return message

    async def send(self,message):
        if self.closed:
            raise OSError('synthetic peer closed')
        if self.delay_ms:
            await asyncio.sleep(self.delay_ms/1000)
        if message=='audio/cfg/getkey/full':
            payload={'getkey_result':[{'pubkey':self.key.publickey().export_key().decode()}]}
        elif message.startswith('secure/authenticate/'):
            _,_,user,envelope,ciphertext=message.split('/')
            assert unquote(user)=='synthetic-user'
            decoded=PKCS1_v1_5.new(self.key).decrypt(base64.b64decode(unquote(envelope)),b'invalid')
            key,iv,session=decoded.decode().split(':')
            assert session=='synthetic-audio-session'
            plaintext=unpad(AES.new(bytes.fromhex(key),AES.MODE_CBC,bytes.fromhex(iv)).decrypt(base64.b64decode(unquote(ciphertext))),AES.block_size)
            assert plaintext==self.token.encode(), 'synthetic token mismatch'
            self.auth+=1
            payload={'authenticate_result': 'authentication failed' if self.reject_auth else 'authentication successful'}
        else:
            assert self.auth==1
            parts=message.split('/')
            route='/'.join(parts[:3])
            reads={
                'audio/cfg/getinputs':('getinputs_result',[]),
                'audio/cfg/getservices':('getservices_result',[]),
                'audio/cfg/getradios':('getradios_result',[]),
                'audio/cfg/globalsearch':('globalsearch_result',{}),
                'audio/cfg/getroomfavs':('getroomfavs_result',[{'id':int(parts[3]) if route=='audio/cfg/getroomfavs' else 0,'start':0,'totalitems':0,'items':[]}]),
                'audio/cfg/getmediafolder':('getmediafolder_result',[{'start':0,'totalitems':0,'items':[]}]),
                'audio/cfg/getservicefolder':('getservicefolder_result',[{'start':0,'totalitems':0,'items':[]}]),
            }
            if route in reads:
                name,value=reads[route];self.queue.put_nowait(json.dumps({'command':message,name:value}));return
            if len(parts)==3 and parts[2]=='recent':
                self.queue.put_nowait(json.dumps({'command':message,'recent_result':{'items':[],'ts':0}}));return
            if len(parts)==3 and parts[2]=='status':
                self.queue.put_nowait(json.dumps({'command':message,'status_result':[{'playerid':int(parts[1]),'eventype':0,'mode':'play','audiopath':'spotify:track:invented','sourceName':'Invented account','pbr':65535}]}));return
            assert message in ('audio/13/play','audio/13/pause')
            self.commands.append({'command':message,'receipt_ns':monotonic_ns()})
            self.seen.set()
            if self.hold:
                await self.release.wait()
            if self.foreign:
                self.queue.put_nowait(json.dumps({'command':'audio/999/play','play_result':True}))
            if not self.reply:
                return
            payload={'command':message,message.rsplit('/',1)[1]+'_result':True}
        self.queue.put_nowait(json.dumps(payload))


class AudioFactory:
    def __init__(self,key,delay_ms=0):
        self.key=key
        self.delay_ms=delay_ms
        self.peers=[]
        self.settings={}

    def __call__(self,uri,**kwargs):
        assert uri=='ws://audio.example.invalid:7091/'
        assert kwargs['subprotocols']==['remotecontrol']
        peer=AudioPeer(self.key,delay_ms=self.delay_ms)
        for name,value in self.settings.items():setattr(peer,name,value)
        self.peers.append(peer)
        return peer

    def counts(self):
        return {'auth':sum(p.auth for p in self.peers),'opens':len(self.peers),
                'commands':sum(len(p.commands) for p in self.peers),
                'closed':sum(p.closed for p in self.peers)}


async def audio_once(monkeypatch, reuse=True, delay_ms=0):
    from pyloxone_audio import native
    factory=AudioFactory(RSA.generate(2048),delay_ms)
    monkeypatch.setattr(native,'connect',factory)
    owner=native.AudioServerCommands('audio.example.invalid',lambda:('synthetic-user','synthetic-active-token'),timeout=2)
    owner.reuse_session=reuse
    try:
        await owner.async_execute(13,'play')
    finally:
        await owner.async_close()
    return {**factory.counts(),'result':True}
