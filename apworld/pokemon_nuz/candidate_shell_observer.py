"""Read-only C24 preflight on the real watcher. No transaction authorization.
The server/session, code ABI, packet and native task must agree. Poll only
fixed small reads. Do not cache a positive result across a stream or frame.
"""
import base64,struct,hashlib,logging
from .candidate_strict_transport import strict_request
from .candidate_shell_rom_guards import LEGACY_HEAP, ZONE_HEAP, heap_guards
from .candidate_waiting_protocol import fnv
from .candidate_waiting import inspect_mon,QueueError
from .turnover_save_profile import ALPHA11,valid_pointer_triplet
BUS='System Bus'; ST=0x0201bf00; TASKS=0x03004fe0; MAIL=0x0203f714
COMMON_ROM_GUARDS=((0x1b8,struct.pack('<I',1314521089),'ROM'),(0xf17e00,b'\xff'*16,'ROM'),(0x7024c,bytes.fromhex('004b18471990f008'),'ROM'),(0x47986c,bytes(772),'ROM'))
ROM_GUARDS=COMMON_ROM_GUARDS+LEGACY_HEAP
def guards_for_rom(rom):
    from .candidate_autosave_c228 import field_guards
    try:field=field_guards(rom)
    except ValueError as exc:raise QueueError(str(exc)) from exc
    return tuple(g for g in COMMON_ROM_GUARDS if g[0]!=0x7024c)+field+heap_guards(rom)
HEAP=(0x03000a38,struct.pack('<II',0x02000000,0x1be00),BUS)

def session(ctx):
    try:
        bh=ctx.bizhawk_ctx; server=ctx.server; socket=server.socket; options=ctx.slot_data
        if socket.closed or bh.streams is None or bh.connection_status.name!='CONNECTED' or bh.streams[1].is_closing():return None
        if type(options) is not dict or type(options.get('nuzlocke_team_turnover')) is not int or options['nuzlocke_team_turnover']!=0:return None
        team,slot,seed=ctx.team,ctx.slot,ctx.server_seed_name
        if type(team) is not int or team<0 or type(slot) is not int or slot<1 or type(seed) is not str or not seed:return None
        a=base64.b64decode(ctx.auth,validate=True)
        if len(a)!=16 or base64.b64encode(a).decode()!=ctx.auth:return None
        return (server,socket,bh,bh.streams,options,team,slot,seed,a)
    except (AttributeError,ValueError,TypeError):return None

def same(a,b):return b is not None and all(a[i] is b[i] for i in range(5)) and a[5:]==b[5:]

async def inspect(ctx,bizhawk,auth_addr):
    s=session(ctx)
    if s is None:return ('inactive',None)
    common=COMMON_ROM_GUARDS
    if s[4].get('auto_save',0):
        from .candidate_autosave_c228 import slot_field_guards
        try:field=slot_field_guards(s[4]['auto_save'],ctx.server_locations)
        except (ValueError,TypeError,AttributeError):return ('unavailable',None)
        common=tuple(g for g in common if g[0]!=0x7024c)+field
    guards=[(auth_addr,s[-1],'ROM'),*common,*LEGACY_HEAP,HEAP]
    async def read(req,gs):
        if not same(s,session(ctx)):return None
        v=await strict_request(bizhawk,s[2],gs,req,write=False)
        return v if same(s,session(ctx)) else None
    r=await read([(ST,4,BUS)],guards)
    if r is None and same(s,session(ctx)):
        guards=[(auth_addr,s[-1],'ROM'),*common,*ZONE_HEAP,HEAP]
        r=await read([(ST,4,BUS)],guards)
    if r is None:return ('unavailable',None)
    if r[0]!=b'\x01\0\0\0':return ('idle',None)
    r=await read([(ST,140,BUS),(TASKS,640,BUS),(0x03004f58,12,BUS),(0x030052e0,4,BUS),(0x03003078,1,BUS),(MAIL,6,BUS),(0x0202403d,1,BUS)],guards+[(ST,b'\x01\0\0\0',BUS)])
    if r is None:return ('unavailable',None)
    p,tasks,ptr,gen,over,mail,count=r
    ready,magic,g,idx,slot,pid,ot=struct.unpack_from('<7I',p)
    pointers=struct.unpack('<III',ptr);n=count[0]
    if not(valid_pointer_triplet(*pointers,ALPHA11) and 1<=n<=6 and slot<n and ready==1 and magic==0x3153574e and g==int.from_bytes(gen,'little') and idx<=65535 and over==b'\0' and mail[4]==0 and int.from_bytes(p[128:132],'little')==fnv(p[4:128])):return ('invalid',None)
    if p[132:]!=bytes(8):return ('authorized-or-invalid',None)
    matches=[i for i in range(16) if tasks[40*i+4] and struct.unpack_from('<HH',tasks,40*i+10)==(301,302)]
    if len(matches)!=1 or struct.unpack_from('<HH',tasks,40*matches[0]+28)!=(slot,4):return ('invalid',None)
    try:
        info=inspect_mon(p[28:128])
        if info['species']!=303 or info['egg'] or info['held'] or p[32:36]!=struct.pack('<I',ot) or int.from_bytes(p[28:32],'little')==pid:return ('invalid',None)
    except QueueError:return ('invalid',None)
    t=matches[0]
    r=await read([(0x02024298+100*slot,100,BUS),(pointers[0]+0x3de8,2,BUS)],guards+[(ST,p,BUS),(TASKS+40*t,tasks[40*t:40*(t+1)],BUS),(0x03004f58,ptr,BUS),(0x030052e0,gen,BUS),(0x03003078,over,BUS),(MAIL,mail,BUS),(0x0202403d,count,BUS)])
    if r is None:return ('unavailable',None)
    try:
        if r[0][:8]!=struct.pack('<II',pid,ot) or inspect_mon(r[0])['species']!=302 or int.from_bytes(r[1],'little')!=idx:return ('invalid',None)
    except QueueError:return ('invalid',None)
    return ('pending-unbound',hashlib.sha256(p).hexdigest())

async def observe_watcher(client,ctx,bizhawk,auth_addr):
    if getattr(client,'game_version',None)!='leafgreen_rev1':return ('inactive',None)
    result=await inspect(ctx,bizhawk,auth_addr)
    old=getattr(client,'_nuz_shell_observed',None)
    client._nuz_shell_observed=result
    if result[0]=='pending-unbound' and old!=result:
        logging.getLogger('Client').warning('Nuz: deferred Shedinja detected; save ownership is not established. No authorization was sent.')
    return result
