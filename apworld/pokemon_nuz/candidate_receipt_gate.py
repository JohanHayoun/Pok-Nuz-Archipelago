"""Candidate ABI 1 guarded publication with durable local quarantine.
Only native code may change saved item index. An uncertain reservation can
be reconciled on the official sequential connector with the matching game,
stream, item prefix and guarded native mailbox/index. This is transport
recovery, not a durable save proof. Experimental single-emulator profile;
no savestate rollback, concurrent cloned ROM or restored journal support.
"""
import base64
import binascii
import struct
from pathlib import Path
from contextlib import ExitStack
from .candidate_receipt_owner import claim, OwnerUnavailable
from .turnover_publication_journal import JournalError, UncertainPublication
from .turnover_journal_profile import open_profile, provision_profile
from .turnover_mailbox_publish import publish, BUS, OWNER, MAIL, INDEX_OFFSET
from .turnover_save_profile import ALPHA11, valid_pointer_triplet
from .candidate_tracker_heartbeat import ROM_MODE, ROM_POOL, ROM_CHECKSUM, RUNTIME, HEAP

OVER = (0x03003078, b'\x01', BUS)
POINTERS = 0x03004f58

def session(ctx):
    try:
        server, emulator, options = ctx.server, ctx.bizhawk_ctx, ctx.slot_data
        socket = server.socket
        if socket.closed or not isinstance(options, dict): return None
        team, slot, seed = ctx.team, ctx.slot, ctx.server_seed_name
        mode = options.get('nuzlocke_team_turnover', 0)
        if type(mode) is not int or mode not in (0,1): return None
        if type(team) is not int or team < 0 or type(slot) is not int or slot < 1 or not isinstance(seed,str) or not seed: return None
        auth = base64.b64decode(ctx.auth, validate=True)
        if len(auth) != 16 or base64.b64encode(auth).decode('ascii') != ctx.auth: return None
        items = tuple((i.item,i.flags,i.player) for i in ctx.items_received)
        return (server,socket,emulator,options,team,slot,seed,auth,mode,items,options.get("nuzlocke_turnover_tracker_abi"))
    except (AttributeError,TypeError,ValueError,binascii.Error): return None

def same(a,b):
    return b is not None and all(a[i] is b[i] for i in range(4)) and a[4:] == b[4:]

def journal_for(client,root,*,create=False):
    root=Path(root).absolute()
    prior=getattr(client,'_nuz_receipt_profile',None)
    try:
        root.lstat()
    except FileNotFoundError:
        if prior is not None: raise JournalError('profile disappeared')
        if not create:return None
        # First use only. Failed or competing provisioning leaves any partial
        # profile blocked; never overwrite/recreate a damaged existing profile.
        try: journal=provision_profile(root)
        except (OSError,JournalError) as e:raise JournalError('profile provisioning failed') from e
    else:journal=open_profile(root)
    binding=(root,journal.expected_id)
    if prior is not None and prior!=binding:raise JournalError('profile changed')
    client._nuz_receipt_profile=binding
    return journal

def stream_of(s):
    """The AP 0.6.8 BizHawk context uses one serialized TCP stream pair.
    No recovery via a memory adapter which cannot supply the live pair.
    """
    try:
        ctx=s[2]
        streams=ctx.streams
        if (type(streams) is not tuple or len(streams)!=2 or
                ctx.connection_status.name!='CONNECTED' or streams[1].is_closing()):
            return None
        return streams
    except (AttributeError,TypeError):return None

async def observe_recovery(record, s, rd, identity_guards):
    """Return classification, exact guards and candidate retry state.
    The synchronous generic Lua connector processes GUARD/READ as a single
    request; a successful matching response on the current stream is the
    ordering barrier. The native index remains the sole acknowledgement.
    """
    if s[4:8] != record.identity or s[9][:len(record.prefix)] != record.prefix:
        return 'recovery-identity',None,None
    gs = [*identity_guards, OVER, (OWNER, bytes(4), BUS)]
    p = await rd([(POINTERS, 12, BUS)], gs)
    if not isinstance(p, (list, tuple)) or len(p) != 1 or not isinstance(p[0], bytes) or len(p[0]) != 12:
        return 'recovery-unavailable',None,None
    sb1, sb2, pc = struct.unpack('<III', p[0])
    if not valid_pointer_triplet(sb1, sb2, pc, ALPHA11):
        return 'recovery-unavailable',None,None
    snap = await rd([(sb1 + INDEX_OFFSET, 2, BUS), (MAIL, 6, BUS)], [*gs, (POINTERS, p[0], BUS)])
    if not isinstance(snap, (list, tuple)) or len(snap) != 2 or any(not isinstance(v, bytes) or len(v) != n for v, n in zip(snap, (2, 6))):
        return 'recovery-unavailable',None,None
    idx = int.from_bytes(snap[0], 'little')
    exact=[*gs,(POINTERS,p[0],BUS),(sb1+INDEX_OFFSET,snap[0],BUS),(MAIL,snap[1],BUS)]
    if idx == record.index:
        if snap[1] == record.payload:
            return 'recovery-pending',exact,snap
        if snap[1][4] == 0:
            return 'recovery-retry',exact,snap
    elif idx == record.index + 1 and snap[1][4] == 0:
        # Native acknowledgement is the saved index. The mailbox retains
        # the previous payload after live commit, or is cleared on cold load.
        # No other payload is accepted. This resolves the transport only,
        # just as a successful guarded-write response would; not durability.
        if snap[1]==bytes(6) or snap[1][:4]+snap[1][5:]==record.payload[:4]+record.payload[5:]:
            return 'recovery-ack-observed',exact,snap
    return 'recovery-conflict',None,None

async def handle(client,ctx,guards,bizhawk,auth_addr,journal_root):
    """Returns legacy only for a matching non-candidate ROM and slot.
    A lost response cannot be treated as a definitive refusal. Reconcile
    the one reserved publication before any new publication.
    """
    if getattr(client,'_nuz_receipt_busy',False): return 'busy'
    s=session(ctx)
    if s is None or client.game_version != 'leafgreen_rev1': return 'invalid'
    if not isinstance(guards,dict) or guards.get('IN OVERWORLD') != OVER: return 'invalid'
    g1,g2=guards.get('SAVE BLOCK 1'),guards.get('SAVE BLOCK 2')
    for g,a in ((g1,POINTERS),(g2,POINTERS+4)):
        if not isinstance(g,tuple) or len(g)!=3 or g[0]!=a or not isinstance(g[1],bytes) or len(g[1])!=4 or g[2]!=BUS: return 'invalid'
    client._nuz_receipt_busy=True
    stream=stream_of(s)
    owners=ExitStack()
    owned=lambda:True  # Non-candidate OFF dispatch must not create an ON lock.
    def stable():
        return owned() and same(s,session(ctx)) and (stream is None or stream_of(s) is stream)
    try:
        async def rd(req,gs):
            if not stable(): return None
            v=await bizhawk.guarded_read(s[2],req,gs)
            return v if stable() else None
        basic=[(auth_addr,s[7],'ROM'),ROM_CHECKSUM]
        if s[8]==0:
            # Refuse legacy delivery if the active ROM identifies as the
            # candidate, including stale or absent Turn-Over slot data.
            r=await rd([(ROM_MODE[0],len(ROM_MODE[1]),'ROM')],basic)
            if not isinstance(r,(list,tuple)) or len(r)!=1 or not isinstance(r[0],bytes) or len(r[0])!=len(ROM_MODE[1]): return 'invalid'
            if r[0]!=b'\xff'*len(ROM_MODE[1]): return 'mode-mismatch'
            return 'legacy'
        if type(s[10]) is not int or s[10]!=1: return 'abi-mismatch'
        # One cooperative owner across inspection, reservation, publication and
        # reconciliation, including awaited transport responses. Reuse OFF lock
        # semantics. This is not an emulator lock or a clone-support contract.
        try:owned=owners.enter_context(claim(journal_root))
        except OwnerUnavailable:return 'receipt-owner-busy'
        if not stable():return 'changed'
        identity_guards=[*basic,ROM_MODE,ROM_POOL,RUNTIME,HEAP,g1,g2]
        try:
            journal=journal_for(client,journal_root)
            stored=journal.load() if journal is not None else None
        except (OSError,JournalError):return 'journal-unavailable'
        if stored is not None:
            if stream is None:return 'recovery-no-stream'
            status,exact,snap=await observe_recovery(stored[1],s,rd,identity_guards)
            def unchanged():
                current=journal_for(client,journal_root)
                return (current is not None and current.expected_id==journal.expected_id and current.load()==stored)
            try:
                if not unchanged():return 'journal-unavailable'
                if not stable():return 'recovery-unavailable'
                if exact is None:return status
                if status in ('recovery-pending','recovery-ack-observed'):
                    # Confirm the complete tuple again under the exact guard.
                    # A transition between samples leaves the reservation intact.
                    verify=await rd([(MAIL,6,BUS)],exact)
                    if verify!=[snap[1]] or not stable() or not unchanged():return 'recovery-unavailable'
                elif status=='recovery-retry':
                    # The prior payload has not been acknowledged in this live
                    # state. Retry only the existing record; never reserve or
                    # advance the saved index. A partial write with ready=0 is
                    # safely overwritten by the exact record.
                    payload=stored[1].payload
                    req=[(MAIL,payload[:4],BUS),(MAIL+5,payload[5:],BUS),(MAIL+4,payload[4:5],BUS)]
                    v=await bizhawk.guarded_write(s[2],req,exact)
                    if v is not True or not stable() or not unchanged():return 'recovery-unavailable'
                else:return status
                # This resolves the transport reservation, not the durability
                # of the native save. If a normal save is rolled back, AP may
                # replay from the native saved index, just as on normal startup.
                if not journal.finish_reconciled(*stored):return 'journal-unavailable'
                client._nuz_receipt_uncertain=False
                return {'recovery-pending':'recovered-pending','recovery-ack-observed':'recovered-ack','recovery-retry':'recovered-retry'}[status]
            except (OSError,JournalError):return 'journal-unavailable'
        if getattr(client,'_nuz_receipt_uncertain',False): return 'quarantined'
        failure=None
        async def wr(req,gs):
            nonlocal failure
            if not stable():return False
            try:
                current=journal_for(client,journal_root,create=True)
                code,next_index=struct.unpack('<HH',req[0][1]);index=next_index-1
                record=UncertainPublication(s[4:8],s[9][:index+1],index,req[0][1]+req[2][1]+req[1][1])
                token=current.reserve(record)
                if token is None:failure='quarantined';return False
            except (OSError,JournalError):failure='journal-unavailable';return False
            client._nuz_receipt_uncertain=True
            v=await bizhawk.guarded_write(s[2],req,gs)
            if type(v) is bool and stable():
                try:
                    observed=journal_for(client,journal_root)
                    if observed is not None and observed.expected_id==current.expected_id and current.finish_definitive(token,record):
                        client._nuz_receipt_uncertain=False
                        return v
                except (OSError,JournalError):pass
            return False
        result=await publish(rd,wr,enabled=1,ready=True,
            identity_guards=identity_guards,
            overworld_guard=OVER,items=s[9],slot=s[5])
        return 'uncertain' if getattr(client,'_nuz_receipt_uncertain',False) else failure or result
    finally:
        try:owners.close()
        finally:client._nuz_receipt_busy=False
