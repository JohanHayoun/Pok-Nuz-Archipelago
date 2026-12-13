"""Experimental explicit opt-in managed watcher (local extended Lua required).
Default beta unaffected. Never fall back to legacy writes in a managed process.
No automatic rebinding to different paths, ROM or AP identity.
"""
import logging,os,struct,time
from .candidate_shell_save_binding import stable_file,layout_signature,valid_pointer_triplet
from .candidate_strict_transport import strict_request
from .turnover_save_profile import ALPHA11,ZONE61,SB1,SB2,PC
from pathlib import Path
from . import candidate_local_association as association
from . import candidate_shell_observer as observer
from .candidate_waiting import QueueError

log=logging.getLogger('Client')

def selected(client):
    if getattr(client,'_nuz_managed_started',False):return True
    if os.environ.get('NUZ_MANAGED_PILOT')!='1':return False
    client._nuz_managed_started=True
    return True

def binding_identity(a):
    i=a.identity;s=a.session
    return (i.rom,i.save,i.auto,i.hash,*s[5:])

BOOT_TIMEOUT=90.0


def readiness(profile, ptr, load, over, packet, heap, *, first_commit=False):
    """No authorization. Only known partial initialization can wait."""
    if profile not in (ALPHA11,ZONE61):raise QueueError('unsupported boot layout')
    if len(ptr)!=12 or len(load)!=2 or len(over)!=1 or len(packet)!=4 or len(heap)!=8:
        raise QueueError('invalid boot read geometry')
    pointers=struct.unpack('<III',ptr)
    offsets={v-b for v,b in zip(pointers,(SB1,SB2,PC)) if v}
    if len(offsets)>1 or not offsets.issubset(profile.offsets):
        raise QueueError('invalid native pointer components')
    if heap not in (bytes(8),observer.HEAP[1]):raise QueueError('invalid native heap')
    if not valid_pointer_triplet(*pointers,profile) or heap!=observer.HEAP[1]:
        return False
    if load!=b'\x01\0' and not (load==bytes(2) and first_commit is True and over==b'\x01'):return False
    return over==b'\x01' or packet==b'\x01\0\0\0'


async def ready(a,bh,auth_addr):
    if not a.valid():raise QueueError('boot association lost')
    rom=stable_file(a.identity.rom,0x1000000);profile=layout_signature(rom)
    if rom[auth_addr:auth_addr+16]!=a.session[-1]:raise QueueError('foreign ROM auth')
    gs=[(auth_addr,a.session[-1],'ROM'),*observer.guards_for_rom(rom)]
    reads=[(0x03004f58,12,observer.BUS),(0x030052f0,2,observer.BUS),(0x03003078,1,observer.BUS),(observer.ST,4,observer.BUS),(observer.HEAP[0],8,observer.BUS)]
    r=await strict_request(a.transport(bh),a.session[2],gs,reads,write=False)
    if r is None or not a.valid():raise QueueError('boot ROM or association guard refused')
    first_commit=False
    if r[1]==bytes(2) and r[2]==b'\x01':
        first_commit=await a.transport(bh).first_commit(a.session[2])
    return readiness(profile,*r,first_commit=first_commit)


async def run(client,ctx,bh,auth_addr,life,body):
    s=observer.session(ctx)
    a=getattr(client,'_nuz_managed_association',None)
    if life.state in ('active','requested'):
        if a is None or not a.valid():
            await life.retire('managed association lost')
        else:
            try:await life.run(ctx,client._nuz_association_transport,auth_addr,body)
            except bh.RequestFailedError:await life.retire('managed transport failed')
            return
    pending=getattr(client,'_nuz_managed_boot',None)
    if pending is not None and not observer.same(pending[0],s):
        client._nuz_managed_boot=None;pending=None
    if s is None:return
    prior=getattr(client,'_nuz_managed_attempt',None)
    first_wait=getattr(client,'_nuz_first_save_wait',None)
    if first_wait is not None:
        if not observer.same(first_wait[0],s):
            client._nuz_first_save_wait=None
            client._nuz_managed_attempt=s
            await life.retire('first-save session changed')
            log.warning('Nuz first-save session changed; restart managed client')
            return
        if time.monotonic()<first_wait[2]:return
    if pending is None and first_wait is None and prior is not None and observer.same(prior,s):return
    try:
        if pending is None:
            client._nuz_managed_attempt=s
            a=await association.discover(ctx,bh,allow_pending=getattr(client,'_nuz_managed_binding',None) is None,expected=first_wait[1] if first_wait else None)
            client._nuz_first_save_wait=None
            key=binding_identity(a)
            first=getattr(client,'_nuz_managed_binding',None)
            if first is not None and first!=key:raise QueueError('different local binding requires a new managed process')
            db=Path(a.identity.save+'.nuz.sqlite')
            if first is not None and not db.is_file():raise QueueError('existing journal missing')
            create=first is None and not os.path.lexists(db)
            client._nuz_managed_binding=key
            pending=(s,a,time.monotonic()+BOOT_TIMEOUT,create)
            client._nuz_managed_boot=pending
        _,a,deadline,create=pending
        if time.monotonic()>=deadline:raise QueueError('native boot readiness timeout')
        if not await ready(a,bh,auth_addr):
            if not getattr(a,'boot_wait_logged',False):
                a.boot_wait_logged=True;log.info('Nuz managed pilot waiting for native boot readiness')
            return
        client._nuz_managed_boot=None
        client._nuz_managed_association=a
        client._nuz_association_transport=a.transport(bh)
        life.request(ctx,a.identity.rom,a.identity.save,a.valid,create=create)
        await life.run(ctx,client._nuz_association_transport,auth_addr,body)
        if life.state=='active':log.info('Nuz managed pilot active (guarded connector)')
    except association.FirstSavePending as e:
        # A first native save may take arbitrarily long (manual-only mode).
        # Pin the complete local identity, throttle read-only discovery, no legacy body.
        client._nuz_first_save_wait=(s,e.identity,time.monotonic()+1.0)
        if first_wait is None:log.info('Nuz managed pilot waiting for first native save')
        return
    except (QueueError,OSError,ValueError,TypeError,bh.RequestFailedError) as e:
        client._nuz_first_save_wait=None
        client._nuz_managed_boot=None
        await life.retire('managed activation refused')
        log.warning('Nuz managed association refused: %s (%s)',type(e).__name__,e)
