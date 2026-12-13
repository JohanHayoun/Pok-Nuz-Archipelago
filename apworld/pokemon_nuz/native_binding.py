"""C155 experimental outbound witness, read-only. Not an active client.
Caller owns the actual cooperative profile for the whole scope. The frame
nonce is minted by the caller and checked by the connector; it is never
re-authorized across unlock, timeout, restart or reconnect. SaveRAM establishes
trainer/generation provenance, not a durable identity for a volatile death bit.
"""
from contextlib import asynccontextmanager
from pathlib import Path
from dataclasses import dataclass
import hashlib, struct, uuid, os, re
from .candidate_receipt_gate import session, same, stream_of
from .candidate_local_association import parse, Identity, FIELDS
from .candidate_shell_save_binding import stable_file, read_bound_save, path_for, bizsave
from .turnover_save_profile import layout_signature, valid_pointer_triplet, ALPHA11, ZONE61
from .turnover_load_witness import select_strict
from .candidate_tracker_heartbeat import ROM_CHECKSUM, ROM_MODE, ROM_POOL, RUNTIME, HEAP
from .candidate_shell_observer import guards_for_rom
from .candidate_strict_transport import strict_request
from .candidate_waiting import QueueError
BUS='System Bus'; AUTH=0x40e944; PTR=0x03004f58; LOAD=0x030052f0; GEN=0x030052e0; RECV=0x0203f71c; SENT=RECV+1
sha=lambda x:hashlib.sha256(x).hexdigest()
def require(ok,msg):
    if not ok:raise QueueError(msg)

def parse_association(result,mode):
    if mode==0:return parse(result)
    require(mode==1 and type(result) is list and len(result)==1 and type(result[0]) is dict,'malformed ON association')
    v=result[0]
    require(set(v)==FIELDS and v['type']=='NUZ_ASSOC_RESPONSE' and v['valid'] is True and type(v['version']) is int and v['version']==1,'association unavailable')
    require(type(v['pid']) is int and v['pid']>0 and type(v['hash']) is str and re.fullmatch('[0-9a-f]{40}',v['hash']),'invalid identity')
    for key in ('rom','save','auto'):
        require(type(v[key]) is str and '\0' not in v[key] and Path(v[key]).is_absolute(),'invalid local path')
    r=path_for(v['rom']);s=path_for(v['save']);a=Path(v['auto'])
    require(str(r)==v['rom'] and str(s)==v['save'] and a.parent.resolve(strict=True)==a.parent and str(a)==v['auto'],'noncanonical path')
    require(r!=s and s!=a and s.name.endswith('.SaveRAM') and not s.name.endswith('.AutoSaveRAM.SaveRAM') and a.name.endswith('.AutoSaveRAM.SaveRAM') and a.parent==s.parent and not os.path.lexists(a),'unsupported SaveRAM path')
    rom=stable_file(r,0x2000000);p=layout_signature(rom[:0x1000000])
    require(p in (ALPHA11,ZONE61) and hashlib.sha1(rom).hexdigest()==v['hash'] and rom[ROM_MODE[0]:ROM_MODE[0]+16]==ROM_MODE[1],'ON ROM identity mismatch')
    read_bound_save(s,bizsave.MODE,p)
    return Identity(v['rom'],v['save'],v['auto'],v['hash'],v['pid'])

class FrameTransport:
    def __init__(self,bh,ctx,s,stream,identity,lease):
        self.bh=bh;self.ctx=ctx;self.s=s;self.stream=stream;self.identity=identity;self.lease=lease;self.token=uuid.uuid4().hex;self.frame=None;self.active=False;self.begin_attempted=False
    def live(self):
        try:return bool(self.lease() and same(self.s,session(self.ctx)) and stream_of(self.s) is self.stream and self.s[1].open and not self.s[1].closed and not os.path.lexists(self.identity.auto))
        except (OSError,ValueError,TypeError,AttributeError):return False
    async def begin(self):
        require(self.live(),'lost owner/session before lock')
        self.begin_attempted=True
        res=await self.bh.send_requests(self.s[2],[self.identity.guard(),{'type':'NUZ_FRAME_BEGIN','token':self.token}])
        require(self.live() and type(res) is list and len(res)==2 and res[0]=={'type':'GUARD_RESPONSE','address':0,'value':True},'association refused')
        a=res[1];require(type(a) is dict and set(a)=={'type','valid','token','frame'} and a['type']=='NUZ_FRAME_RESPONSE' and a['valid'] is True and a['token']==self.token and type(a['frame']) is int and a['frame']>=0,'frame lock refused')
        self.frame=a['frame'];self.active=True
    async def send_requests(self,con,req):
        require(self.active and self.live() and con is self.s[2],'frame/owner/session lost')
        gs=[self.identity.guard(),{'type':'NUZ_FRAME_GUARD','token':self.token,'frame':self.frame}]
        res=await self.bh.send_requests(con,[*gs,*req]);good={'type':'GUARD_RESPONSE','address':0,'value':True}
        if not (self.live() and type(res) is list and len(res)==len(req)+2 and res[:2]==[good,good]):
            self.active=False;raise QueueError('frame or association expired')
        return res[2:]
    def __getattr__(self,k):return getattr(self.bh,k)
    async def close(self):
        self.active=False
        # Never unlock a replacement stream. If the owner was lost, cleanup
        # still unlocks the original connector, which performs no native write.
        if stream_of(self.s) is self.stream and self.begin_attempted and self.frame is None:
            self.bh.disconnect(self.s[2]);return
        if stream_of(self.s) is self.stream and self.frame is not None:
            try:
                res=await self.bh.send_requests(self.s[2],[{'type':'UNLOCK'}]);require(res==[{'type':'UNLOCKED'}],'unlock refused')
            except BaseException:
                if stream_of(self.s) is self.stream:self.bh.disconnect(self.s[2])
                raise

@dataclass(frozen=True)
class NativeWitness:
    transport:FrameTransport
    rom:bytes
    save:bytes
    profile:object
    guards:tuple
    _identity:tuple
    _record:tuple
    @property
    def identity(self):return dict(self._identity)
    @property
    def record(self):return dict(self._record)
    async def check(self):
        t=self.transport
        if not t.active or not t.live():return False
        try:
            if stable_file(t.identity.rom,len(self.rom))!=self.rom or read_bound_save(t.identity.save,bizsave.MODE,self.profile)!=self.save:return False
            r=await strict_request(t,t.s[2],self.guards,[(SENT,1,BUS)],write=False)
            expected=next(v[1][1:] for v in self.guards if v[0]==RECV and v[2]==BUS)
            return (r==[expected] and t.active and t.live() and stable_file(t.identity.rom,len(self.rom))==self.rom and read_bound_save(t.identity.save,bizsave.MODE,self.profile)==self.save and t.live())
        except (QueueError,OSError,ValueError,t.bh.RequestFailedError):return False

@asynccontextmanager
async def capture(ctx,bh,lease,expected_sent=1):
    require(type(expected_sent) is int and expected_sent in (0,1),'invalid expected flag')
    s=session(ctx);stream=stream_of(s) if s else None
    require(s is not None and stream is not None and lease(),'owner/session unavailable')
    ident=parse_association(await bh.send_requests(s[2],[{'type':'NUZ_ASSOC'}]),s[8])
    require(same(s,session(ctx)) and stream_of(s) is stream and lease(),'association changed')
    rom=stable_file(ident.rom,0x2000000 if s[8]==1 else 0x1000000);p=layout_signature(rom[:0x1000000]);require(p in (ALPHA11,ZONE61),'unsupported ROM layout')
    require(rom[AUTH:AUTH+16]==s[7] and hashlib.sha1(rom).hexdigest()==ident.hash,'foreign ROM')
    raw=read_bound_save(ident.save,bizsave.MODE,p);selected=select_strict(raw,profile=p);require(selected is not None,'invalid SaveRAM')
    slot,gen,sec=selected;trainer=sec[0][:14]
    t=FrameTransport(bh,ctx,s,stream,ident,lease)
    try:
        await t.begin()
        res=await t.send_requests(s[2],[{'type':'HASH'}]);require(res==[{'type':'HASH_RESPONSE','value':ident.hash.upper()}] or res==[{'type':'HASH_RESPONSE','value':ident.hash}],'loaded ROM changed')
        base=((AUTH,s[7],'ROM'),)
        if s[8]==1:
            require(s[10]==1 and rom[ROM_MODE[0]:ROM_MODE[0]+16]==ROM_MODE[1],'ON ABI mismatch')
            base+= (ROM_CHECKSUM,ROM_MODE,ROM_POOL,RUNTIME,HEAP)
        else:
            require(rom[ROM_MODE[0]:ROM_MODE[0]+16]==bytes([255])*16,'OFF mode mismatch')
            base+=(*guards_for_rom(rom),HEAP)
        fields=((PTR,12,BUS),(LOAD,2,BUS),(GEN,4,BUS),(RECV,2,BUS))
        values=await strict_request(t,s[2],base,fields,write=False);require(values is not None,'native ABI refused')
        ptr=struct.unpack('<III',values[0]);require(valid_pointer_triplet(*ptr,p),'invalid native pointers')
        require(values[1]==b'\1\0' and int.from_bytes(values[2],'little')==gen,'native generation mismatch')
        require(values[3]==bytes((0,expected_sent)),'not an unambiguous outbound pending flag')
        exact=base+tuple((a,v,d) for (a,_,d),v in zip(fields,values))
        v=await strict_request(t,s[2],exact,[(ptr[1],14,BUS),(ptr[1]+0xf2a,4,BUS)],write=False)
        require(v is not None and v[0]==trainer and v[1]!=bytes(4),'native trainer/key mismatch')
        exact+=((ptr[1],v[0],BUS),(ptr[1]+0xf2a,v[1],BUS))
        identity={'team':s[4],'slot':s[5],'seed':s[6],'auth':s[7].hex(),'trainer':sha(trainer)}
        record={'rom_sha':sha(rom),'save_sha':sha(raw),'generation':gen,'save_slot':slot,'mode':s[8],'frame':t.frame,'scope':t.token,'pid':ident.pid,'rom_path':ident.rom,'save_path':ident.save,'pointers':values[0].hex(),'key':v[1].hex()}
        w=NativeWitness(t,rom,raw,p,exact,tuple(sorted(identity.items())),tuple(sorted(record.items())))
        require(await w.check(),'final witness refused');yield w
    finally:await t.close()
