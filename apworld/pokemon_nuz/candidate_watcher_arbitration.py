"""C28 experimental arbitration of ordinary AP/DeathLink writes with C27 FIFO.
Only a deliberately attached coordinator uses this module. No lease, path or
flush inference, no change to default clients. The AP watcher is serial; the
native guards also protect against frames between awaited requests.
"""
from dataclasses import dataclass
import sqlite3, struct, time, logging
from . import candidate_shell_observer as observer
from . import candidate_shell_save_binding as binding
from .candidate_waiting import QueueError
from .candidate_strict_transport import strict_request
BUS=observer.BUS
RAM=0x0201be00

@dataclass(frozen=True)
class Permit:
    coordinator: object
    session: tuple
    baseline: object
    guards: tuple


def current(coordinator,ctx,s):
    """Check the existing journal, never provision/advance it here.
    Dirty ordinary gameplay is allowed if the last certified anchor remains
    intact and there is no intent. A dirty pending transaction is NOT allowed.
    """
    try:
        b=coordinator.base
        if (b is None or coordinator.lock.locked() or coordinator.session is None
            or not observer.same(s,observer.session(ctx))
            or not observer.same(s,coordinator.session)
            or not coordinator.lease() or not coordinator.local_verified()):return False
        q=binding.queue_for(coordinator.db_path,b)
        with q._db() as c:
            q._meta(c)
            row=c.execute('SELECT metadata,raw,trainer,slot FROM local_binding WHERE id=1').fetchone()
            if row!=(b.metadata,b.raw,b.witness.trainer,b.witness.slot):return False
            if q._anchor(c)!=b.witness.checkpoint or q._intent(c) is not None or q.proof(c) is not None:return False
        return (observer.same(s,observer.session(ctx)) and coordinator.lease()
                and coordinator.local_verified() and not coordinator.lock.locked())
    except (QueueError,OSError,sqlite3.Error):return False

async def permit(client,ctx,bh,auth_addr):
    c=getattr(client,'_nuz_shell_coordinator',None);s=observer.session(ctx)
    if c is None or s is None or getattr(client,'game_version',None)!='leafgreen_rev1' or not current(c,ctx,s):return None
    baseline=c.base
    try:guards=((auth_addr,s[-1],'ROM'),*observer.guards_for_rom(baseline.rom),observer.HEAP)
    except QueueError:return None
    native=await strict_request(bh,s[2],guards,[(observer.ST,4,BUS),(RAM,4,BUS)],write=False)
    # ST=2 and RAM=3/7 are native terminal success markers, not permission
    # by themselves: only after the journal above no longer has an intent.
    if native is None or len(native)!=2 or struct.unpack('<I',native[0])[0] not in (0,2) or struct.unpack('<I',native[1])[0] not in (0,3,7):return None
    if not current(c,ctx,s) or getattr(client,'_nuz_shell_coordinator',None) is not c or c.base is not baseline:return None
    return Permit(c,s,baseline,guards+((observer.ST,native[0],BUS),(RAM,native[1],BUS)))

async def write(client,ctx,bh,p,operations,guards):
    """Native guards and writes in the SAME request, not a read-then-write.
    None/False are definitive no-write; ambiguous transport raises, as before.
    """
    def valid():
        return (p is not None and getattr(client,'_nuz_shell_coordinator',None) is p.coordinator
                and p.coordinator.base is p.baseline and current(p.coordinator,ctx,p.session))
    if not valid():return False
    result=await strict_request(bh,p.session[2],(*p.guards,*guards),operations,write=True)
    if result is True and not valid():
        # A write may already have occurred: do NOT report a definitive refusal
        # and blindly replay it when local ownership/session changed.
        raise bh.RequestFailedError('Nuz ordinary write: ownership/session changed after publication')
    return result

async def death_link(client,ctx,bh,auth_addr,guards,data,enabled):
    """Pilot-only DeathLink path. A native guard refusal does not consume an
    incoming event. Outbound send is latched during a definitive refused clear
    in the same session. Network/connector ambiguity remains a limitation.
    """
    if not enabled:return
    p=await permit(client,ctx,bh,auth_addr)
    if p is None:return
    if 'DeathLink' not in ctx.tags:
        # Do not consume a remote event arriving during registration.
        client.previous_death_link=ctx.last_death_link
        await ctx.update_death_link(True)
        if not current(p.coordinator,ctx,p.session):return
    saddr=data.ram_addresses['gArchipelagoDeathLinkSent'][client.game_version]
    raddr=data.ram_addresses['gArchipelagoDeathLinkReceived'][client.game_version]
    sb2=int.from_bytes(guards['SAVE BLOCK 2'][1],'little')
    g=(guards['SAVE BLOCK 1'],guards['SAVE BLOCK 2'])
    if not current(p.coordinator,ctx,p.session):return
    v=await strict_request(bh,p.session[2],(*p.guards,*g),[(saddr,1,BUS),(sb2+0xf2a,4,BUS)],write=False)
    if v is None or v[0] not in (b'\0',b'\1') or not int.from_bytes(v[1],'little'):return
    if not current(p.coordinator,ctx,p.session):return
    extra=(*g,(sb2+0xf2a,v[1],BUS))
    # Same legacy policy for echo suppression. Record before awaiting an
    # ambiguous write (never blindly replay a potentially delivered death).
    if client.previous_death_link!=ctx.last_death_link:
        old=client.previous_death_link;event=ctx.last_death_link
        if client.ignore_next_death_link:
            client.previous_death_link=event;client.ignore_next_death_link=False
        else:
            client.previous_death_link=event
            if not await write(client,ctx,bh,p,[(raddr,b'\1',BUS)],extra):
                client.previous_death_link=old
                return
    if not current(p.coordinator,ctx,p.session):return
    from .candidate_durable_deathlink import off
    await off(client,ctx,bh,p,current,int.from_bytes(v[0],'little'))
