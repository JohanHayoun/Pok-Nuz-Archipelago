"""Experimental same-stream association, managed launch only; not production.
The Lua side reports the emulator's primary target, not a proof of which
historical file was loaded. The launch contract and clean native witness are
still required. No file writes, no automatic provisioning, no AP transmission.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib, ipaddress, os, re
from .candidate_waiting import QueueError
from .candidate_shell_save_binding import path_for, stable_file, read_bound_save, layout_signature, bizsave
from .candidate_shell_observer import session, same

FIELDS={'type','valid','version','rom','save','auto','hash','pid'}

def require(v,msg):
    if not v:raise QueueError(msg)

def local_stream(conn):
    streams=conn.streams
    require(streams is not None and not streams[1].is_closing(),'no local connector')
    writer=streams[1]
    for key in ('peername','sockname'):
        a=writer.get_extra_info(key)
        require(isinstance(a,tuple) and len(a)>=2 and ipaddress.ip_address(a[0]).is_loopback,'nonlocal connector')
    return streams

@dataclass(frozen=True)
class Identity:
    rom: str
    save: str
    auto: str
    hash: str
    pid: int
    version: int=1
    def guard(self):return {'type':'NUZ_ASSOC_GUARD',**self.__dict__}


class FirstSavePending(QueueError):
    def __init__(self, identity):
        super().__init__('first native save pending')
        self.identity=identity

def parse(result, *, pending=False):
    require(type(result) is list and len(result)==1 and type(result[0]) is dict,'malformed association')
    v=result[0]
    require(set(v)==(FIELDS|{'state'} if pending else FIELDS) and v['type']=='NUZ_ASSOC_RESPONSE' and v['valid'] is (not pending) and type(v['version']) is int and v['version']==1 and (not pending or v['state']=='first_save_pending'),'association unavailable')
    require(type(v['pid']) is int and v['pid']>0 and type(v['hash']) is str and re.fullmatch('[0-9a-f]{40}',v['hash']),'invalid identity')
    for key in ('rom','save','auto'):
        require(type(v[key]) is str and '\x00' not in v[key] and Path(v[key]).is_absolute(),'invalid local path')
    r=path_for(v['rom']);s=Path(v['save']) if pending else path_for(v['save']);a=Path(v['auto'])
    require(s.parent.resolve(strict=True)==s.parent and s.parent.is_dir(),'noncanonical save directory')
    if pending and os.path.lexists(s):path_for(s)
    require(str(r)==v['rom'] and str(s)==v['save'] and a.parent.resolve(strict=True)==a.parent and str(a)==v['auto'],'noncanonical path')
    require(r!=s and s!=a and s.name.endswith('.SaveRAM') and not s.name.endswith('.AutoSaveRAM.SaveRAM') and a.name.endswith('.AutoSaveRAM.SaveRAM') and a.parent==s.parent and not os.path.lexists(a),'unsupported SaveRAM path')
    rom=stable_file(r,0x1000000);profile=layout_signature(rom)
    require(profile is not None and hashlib.sha1(rom).hexdigest()==v['hash'],'ROM identity mismatch')
    if pending:
        # Never authorize a write based on this response. Only a fresh profile may wait.
        require(not os.path.lexists(str(s)+'.nuz.sqlite'),'existing journal cannot await first save')
        checkpoint=Path(str(s)+'.nuz-committed')
        if os.path.lexists(s):
            raw=stable_file(s,131088)
            if raw!=b'\xff'*131088:
                read_bound_save(s,bizsave.MODE,profile) # publication may have just completed
                if os.path.lexists(checkpoint):require(stable_file(checkpoint,131088)==raw,'first checkpoint mismatch')
            else:require(not os.path.lexists(checkpoint),'blank primary with checkpoint')
        else:require(not os.path.lexists(checkpoint),'missing primary with checkpoint')
    else:read_bound_save(s,bizsave.MODE,profile)
    return Identity(v['rom'],v['save'],v['auto'],v['hash'],v['pid'])

class Association:
    def __init__(self,ctx,s,stream,identity):
        self.ctx=ctx;self.session=s;self.stream=stream;self.identity=identity;self.revoked=False
    def valid(self):
        if self.revoked:return False
        try:
            i=self.identity
            require(same(self.session,session(self.ctx)) and local_stream(self.session[2]) is self.stream,'session changed')
            require(self.ctx.rom_hash.lower()==i.hash,'context ROM changed')
            require(str(path_for(i.rom))==i.rom and str(path_for(i.save))==i.save and not os.path.lexists(i.auto),'local file changed')
        except (QueueError,OSError,ValueError,TypeError,AttributeError):self.revoked=True
        return not self.revoked
    def transport(self,bh):return AssociationTransport(bh,self)

async def discover(ctx,bh, *, allow_pending=False, expected=None):
    s=session(ctx);require(s is not None,'inactive AP session')
    con=s[2];stream=local_stream(con)
    result=await bh.send_requests(con,[{'type':'NUZ_ASSOC'}])
    require(same(s,session(ctx)) and local_stream(con) is stream,'session changed during discovery')
    if allow_pending and type(result) is list and len(result)==1 and type(result[0]) is dict and result[0].get('state')=='first_save_pending':
        identity=parse(result,pending=True)
        require(ctx.rom_hash.lower()==identity.hash and (expected is None or expected==identity),'pending local identity changed')
        raise FirstSavePending(identity)
    identity=parse(result)
    require(expected is None or expected==identity,'pending local identity changed')
    a=Association(ctx,s,stream,identity)
    require(a.valid(),'invalid association')
    # Prove the same connector recognizes the guard before the wrapper is used.
    result=await bh.send_requests(con,[identity.guard()])
    require(result==[{'type':'GUARD_RESPONSE','address':0,'value':True}] and a.valid(),'association guard unavailable')
    return a

class AssociationTransport:
    """Guard is in the SAME request batch, not a preceding separate query.
    Unlock/cleanup intentionally delegate to original official transport.
    Do not use for generic unmodified connectors or arbitrary external clients.
    """
    def __init__(self,bh,a):self.bh=bh;self.association=a
    async def send_requests(self,ctx,requests):
        a=self.association
        require(ctx is a.session[2] and a.valid(),'association lost before request')
        result=await self.bh.send_requests(ctx,[a.identity.guard(),*requests])
        if not (type(result) is list and len(result)==len(requests)+1 and result[0]=={'type':'GUARD_RESPONSE','address':0,'value':True} and a.valid()):
            a.revoked=True;raise QueueError('association guard refused; reconcile')
        return result[1:]
    async def first_commit(self,ctx):
        # Same guarded stream, explicit opt-in proof from the launcher bridge.
        result=await self.send_requests(ctx,[{'type':'NUZ_FIRST_SAVE'}])
        require(type(result) is list and len(result)==1 and type(result[0]) is dict and set(result[0])=={'type','value'} and result[0]['type']=='NUZ_FIRST_SAVE_RESPONSE' and type(result[0]['value']) is bool,'first-save proof unavailable')
        return result[0]['value']
    async def read(self,ctx,operations):
        from .candidate_strict_transport import strict_request
        result=await strict_request(self,ctx,(),operations,write=False)
        if result is None:raise self.bh.RequestFailedError('managed read refused')
        return result
    async def guarded_read(self,ctx,operations,guards):
        from .candidate_strict_transport import strict_request
        return await strict_request(self,ctx,guards,operations,write=False)
    async def write(self,*args,**kwargs):
        raise self.bh.RequestFailedError('managed direct write forbidden')
    async def guarded_write(self,*args,**kwargs):
        raise self.bh.RequestFailedError('managed direct write forbidden')
    def __getattr__(self,name):return getattr(self.bh,name)
