"""C157 experimental outbound hook. Not a production recovery policy.
Caller has already processed inbound events. The old APworld is not replaced.
C166: automatically abandon unresolved historical outbound intentions, never replay them. No deletion/repair or downgrade support.
"""
from pathlib import Path
import logging,os,stat,time,sqlite3
from .native_binding import capture,QueueError
from .bound_intents import Intents,IntentError,canonical
from .bind_intention import BoundIntent
from .dispatch_bound import Dispatcher,clear_bound,step
from .pinned_transport import TransportRefused,TransportUncertain
from .candidate_receipt_owner import claim,OwnerUnavailable
from .candidate_shell_save_binding import path_for
from .native_binding import RECV,BUS
from .candidate_receipt_gate import session

log=logging.getLogger('Nuz')

def paths(save):
    p=path_for(save)
    return p.with_name(p.name+'.nuz-deathlink-v3.marker'),p.with_name(p.name+'.nuz-deathlink-v3.sqlite')

def _regular(p):
    return path_for(p)==p

def marker_bytes(w):
    return canonical({'version':3,'profile':BoundIntent.profile_id(w),'identity':w.identity})+b'\n'

def open_journal(w):
    marker,db=paths(w.record['save_path']);payload=marker_bytes(w)
    # Any partial provisioning stays blocked: create marker first, then DB.
    # Presence of either file forbids recreating its missing counterpart.
    if not os.path.lexists(marker) and not os.path.lexists(db):
        fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0),0o600)
        with os.fdopen(fd,'wb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
        # The marker is persistent across process restarts. On POSIX, sync its directory too.
        if os.name=='posix':
            fd=os.open(marker.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
            try:os.fsync(fd)
            finally:os.close(fd)
        j=Intents.provision(db,BoundIntent.profile_id(w),w.identity)
    else:
        if not (os.path.lexists(marker) and os.path.lexists(db) and _regular(marker) and _regular(db)):
            raise IntentError('missing or unsafe durable journal; do not recreate')
        if marker.read_bytes()!=payload:raise IntentError('durable profile marker mismatch')
        j=Intents(db,BoundIntent.profile_id(w),w.identity)
    j.inspect() # refuse corruption before any packet
    return j

def report(client,status,detail=''):
    if getattr(client,'_nuz_durable_dl_status',None)!=status:
        client._nuz_durable_dl_status=status
        if status in ('history_closed_no_flag','current_flag_discarded'):log.warning('Nuz durable DeathLink: automatically abandoned unresolved transmission (%s); a death may not have been delivered. No replay. Preserve journal.',status)
        elif status=='local_complete':log.info('Nuz durable DeathLink: local send and native clear complete (not a remote ACK)')
        elif status!='incoming_pending':log.warning('Nuz durable DeathLink: %s. Outbound suspended for this attempt; preserve SaveRAM, marker and journal; do not downgrade. %s',status,detail)
    return status

def history_probe(save):
    # Cheap scheduling hint ONLY; never authorizes a transition. A full capture,
    # marker validation, history digest check and cooperative owner are required.
    marker,db=paths(save)
    if not os.path.lexists(marker) and not os.path.lexists(db):return False
    if not (os.path.lexists(marker) and os.path.lexists(db) and _regular(marker) and _regular(db)):return True
    try:
        with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.1) as c:
            row=c.execute('SELECT stage FROM events ORDER BY seq DESC LIMIT 1').fetchone()
        return row is not None and row[0] not in ('native_cleared','history_closed_no_flag')
    except (sqlite3.Error,OSError):return True

async def zero_history_exists(client,ctx,bh):
    now=time.monotonic()
    if now-getattr(client,'_nuz_dl_zero_probe',-1e9)<2:return False
    client._nuz_dl_zero_probe=now
    s=session(ctx)
    if s is None:return False
    result=await bh.send_requests(s[2],[{'type':'NUZ_ASSOC'}])
    if type(result) is not list or len(result)!=1 or type(result[0]) is not dict:return False
    raw=result[0].get('save')
    return isinstance(raw,str) and Path(raw).is_absolute() and history_probe(raw)

async def abandon_history(db,w,client,ctx,event,expected_sent):
    # Old frame cannot prove the identity of a currently asserted bit. The
    # approved conservative policy drops it rather than risk a second death.
    # No legacy request file can authorize a send. No network effect here.
    a=db.inspect();active=a['active'];bound=BoundIntent(db,w)
    if active is None:return 'no_active_history'
    expected=bytes((0,expected_sent))
    if [(x,y,z) for x,y,z in w.guards if x==RECV and z==BUS]!=[(RECV,expected,BUS)]:return 'resolution_flag_mismatch'
    if not bound.identity_matches() or not await w.check() or client.previous_death_link!=ctx.last_death_link:return 'resolution_witness_refused'
    action='discard-current' if expected_sent else 'close-history-if-clear'
    ok,token=db.resolve_current(active['token'],a['head'],action,event,w.record)
    if not ok:return 'stale_resolution_request'
    if token is None:return 'history_closed_no_flag'
    if client.previous_death_link!=ctx.last_death_link or not await bound.matches(token):return 'automatic_abandon_deferred'
    if client.previous_death_link!=ctx.last_death_link:return 'automatic_abandon_deferred'
    step(db,token,'abandon_authorized','clear_started')
    if not await clear_bound(w):return 'automatic_abandon_deferred'
    step(db,token,'clear_started','native_cleared')
    return 'current_flag_discarded'

async def outbound(client,ctx,bh,lease,expected_sent=1):
    # Do not let a known pending inbound event be consumed by the outgoing path.
    if client.previous_death_link!=ctx.last_death_link:return report(client,'incoming_pending')
    try:
        if expected_sent==0 and not await zero_history_exists(client,ctx,bh):return
        async with capture(ctx,bh,lease,expected_sent=expected_sent) as w:
            # Zero-flag polling must never create a new journal.
            if expected_sent==0 and not all(os.path.lexists(p) for p in paths(w.record['save_path'])):return report(client,'resolution_missing_history')
            db=open_journal(w)
            name=ctx.player_names[ctx.slot]
            event={'time':time.time(),'source':name,'cause':f'{name} is out of usable POKéMON! {name} whited out!'}
            active=db.inspect()['active']
            if active is not None:
                return report(client,await abandon_history(db,w,client,ctx,event,expected_sent))
            if expected_sent==0:return
            return report(client,await Dispatcher(db,w,client,ctx).run(event))
    except (QueueError,IntentError,TransportRefused,TransportUncertain,OwnerUnavailable,OSError,ValueError,TypeError,bh.RequestFailedError) as e:
        return report(client,'outbound_deferred',str(e))

async def on(client,ctx,bh,root,eligible,expected_sent=1):
    try:
        with claim(root) as owned:
            return await outbound(client,ctx,bh,lambda:owned() and eligible(),expected_sent)
    except OwnerUnavailable as e:return report(client,'receipt_owner_busy',str(e))

async def off(client,ctx,bh,permit,current,expected_sent=1):
    # Existing managed coordinator owns its canonical SaveRAM lock; never
    # acquire a second incompatible lock nor bypass receipt admission.
    def eligible():
        p=permit
        return getattr(client,'_nuz_shell_coordinator',None) is p.coordinator and p.coordinator.base is p.baseline and current(p.coordinator,ctx,p.session)
    return await outbound(client,ctx,bh,eligible,expected_sent)
