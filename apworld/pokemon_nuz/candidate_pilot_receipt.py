"""Experimental OFF receipt transport recovery, bound to managed SaveRAM.
A native saved index is still the sole game acknowledgement; an unsaved
native rollback is not a durable item loss. Never change the native index.
"""
import struct
from pathlib import Path
from . import candidate_receipt_gate as gate
from . import candidate_watcher_arbitration as ar
from .candidate_receipt_owner import claim, OwnerUnavailable
from .candidate_strict_transport import strict_request
from .turnover_save_profile import layout_signature,valid_pointer_triplet,ALPHA11,ZONE61
from .candidate_waiting_witness import occupied
from .nuzlocke_ids import receipt_display
from .candidate_waiting import QueueError

async def pokemon_capacity(p,bh,gs,g1,code):
    """Only current active zone Pokémon codes. No native acknowledgement.
    Guard pointer/count and (when needed) the exact PC bytes in the same write.
    Return None on unsupported/corrupt states, never guess capacity.
    """
    rom=p.baseline.rom;profile=layout_signature(rom)
    if profile not in (ALPHA11,ZONE61) or rom[0xf03000:0xf03004]!=b'CNZ1':return None
    codes={struct.unpack_from('<H',rom,0xf03010+2*i)[0] for i in range(77) if rom[0xf03004+i//8]&(1<<(i%8))}
    if code not in codes:return None
    h=await strict_request(bh,p.session[2],gs,[(gate.POINTERS,12,BUS),(0x0202403d,1,BUS)],write=False)
    if h is None:return None
    a,b,c=struct.unpack('<III',h[0]);count=h[1][0]
    if h[0][:4]!=g1[1] or not valid_pointer_triplet(a,b,c,profile) or not 1<=count<=6:return None
    guards=((gate.POINTERS,h[0],BUS),(0x0202403d,h[1],BUS))
    if count<6:return True,guards
    data=await strict_request(bh,p.session[2],(*gs,*guards),[(c+4,420*80,BUS)],write=False)
    if data is None:return None
    pc=data[0]
    try:used=[occupied(pc[i:i+80]) for i in range(0,len(pc),80)]
    except QueueError:return None
    return not all(used),(*guards,(c+4,pc,BUS))
from .turnover_publication_journal import JournalError, UncertainPublication, RollbackPublication, rollback_record, next_recovery
from .turnover_mailbox_publish import BUS, MAIL, INDEX_OFFSET

async def handle(client,ctx,bh,p,guards):
    s=gate.session(ctx)
    if s is None or s[8]!=0 or p is None:return 'invalid'
    c=p.coordinator; root=Path(str(c.db_path)+'.receipts')
    def valid():
        return (getattr(client,'_nuz_shell_coordinator',None) is c and c.base is p.baseline
                and ar.current(c,ctx,p.session) and gate.same(s,gate.session(ctx)))
    if not valid():return 'changed'
    g1=guards.get('SAVE BLOCK 1');over=guards.get('IN OVERWORLD')
    if over!=gate.OVER or not isinstance(g1,tuple) or len(g1)!=3 or g1[0]!=gate.POINTERS or not isinstance(g1[1],bytes) or len(g1[1])!=4 or g1[2]!=BUS:return 'invalid'
    addr=int.from_bytes(g1[1],'little')+INDEX_OFFSET
    gs=(*p.guards,over,g1)
    try:
        with claim(root) as owned:
            def stable():return owned() and valid()
            if not stable():return 'changed'
            j=gate.journal_for(client,root)
            stored=j.load() if j else None
            snap=await strict_request(bh,p.session[2],gs,[(addr,2,BUS),(MAIL,6,BUS)],write=False)
            if snap is None or not stable():return 'changed'
            idx=int.from_bytes(snap[0],'little');mail=snap[1]
            exact=(over,g1,(addr,snap[0],BUS),(MAIL,mail,BUS))
            if stored:
                token,r=stored
                if s[4:8]!=r.identity or s[9][:len(r.prefix)]!=r.prefix:return 'recovery-identity'
                if idx==r.index+1 and mail[4]==0 and (mail==bytes(6) or mail[:4]+mail[5:]==r.payload[:4]+r.payload[5:]):
                    # The native consumer clears ready, not necessarily the other
                    # five bytes. Only erase the exact acknowledged reservation,
                    # under the same guards; retain the journal across ambiguous
                    # clear. A later zero mailbox plus matching index can finish.
                    if not stable() or gate.journal_for(client,root).load()!=stored:return 'recovery-unavailable'
                    if mail!=bytes(6):
                        from .candidate_shell_coordinator import CheckedTransport
                        if await ar.write(client,ctx,CheckedTransport(bh,stable),p,[(MAIL,bytes(6),BUS)],exact) is not True:return 'recovery-retry'
                    zero=(over,g1,(addr,snap[0],BUS),(MAIL,bytes(6),BUS))
                    verify=await strict_request(bh,p.session[2],(*p.guards,*zero),[(MAIL,6,BUS)],write=False)
                    if verify!=[bytes(6)] or not stable() or gate.journal_for(client,root).load()!=stored:return 'recovery-unavailable'
                    if type(r) is RollbackPublication and idx<len(r.prefix):
                        return 'recovery-advanced' if j.replace_recovery(token,r,next_recovery(r)) else 'journal-unavailable'
                    return 'recovered-ack' if j.finish_reconciled(token,r) else 'journal-unavailable'
                if idx<r.index and mail==bytes(6):
                    # No inference from index alone. Require a fresh, frame-locked
                    # strict Flash/RAM witness equal to the existing bound anchor.
                    from . import candidate_shell_save_binding as binding
                    from . import candidate_shell_observer as observer
                    from .candidate_shell_coordinator import CheckedTransport
                    base=p.baseline
                    if base.sample is None or base.sample.index!=idx:return 'recovery-conflict'
                    transport=CheckedTransport(bh,stable)
                    async def rebase(sess,rp,sp,rom,raw,live,extra):
                        if not stable() or not observer.same(p.session,sess):return 'recovery-conflict'
                        if (rp,sp,rom,raw)!=(base.rom_path,base.save_path,base.rom,base.raw):return 'recovery-conflict'
                        if live.index!=idx or live.mailbox!=bytes(6) or binding.certify(rom,raw,live,expected_rom_sha=base.witness.rom_sha)!=base.witness:return 'recovery-conflict'
                        check=await strict_request(transport,p.session[2],(*p.guards,*exact),[(addr,2,BUS),(MAIL,6,BUS)],write=False)
                        if check!=snap or not stable() or gate.journal_for(client,root).load()!=stored:return 'recovery-conflict'
                        if binding.read_bound_save(sp,c.save_mode,layout_signature(rom))!=raw:return 'recovery-conflict'
                        new=rollback_record(r,idx,base.witness.checkpoint.save_sha,base.witness.checkpoint.generation)
                        return 'recovery-rebased' if j.replace_recovery(token,r,new) else 'journal-unavailable'
                    try:
                        return await binding.read_current(ctx,transport,p.guards[0][0],base.rom_path,base.save_path,stable,save_mode=c.save_mode,consume_locked=rebase)
                    except (QueueError,OSError):return 'recovery-conflict'
                if idx!=r.index:return 'recovery-conflict' 
                if mail[4]!=0 and mail!=r.payload:return 'recovery-conflict'
            else:
                if mail[4]!=0:return 'pending'
                if idx>=len(s[9]):return 'empty'
                if idx>=65535:return 'overflow'
                code,flags,player=s[9][idx]
                if any(type(x) is not int for x in (code,flags,player)) or not 0<=code<=65535 or flags<0 or player<=0:return 'invalid'
                r=UncertainPublication(s[4:8],s[9][:idx+1],idx,struct.pack('<HHBB',code,idx+1,1,receipt_display(code,flags,player,s[5])))
                if not stable():return 'changed'
                j=gate.journal_for(client,root,create=True);token=j.reserve(r)
                if token is None:return 'quarantined'
            # Keep the exact reservation even after success, until native ack.
            # A partial payload with ready=0 may be overwritten by this record only.
            if not stable() or gate.journal_for(client,root).load()!=(token,r):return 'journal-unavailable'
            b=r.payload
            from .candidate_shell_coordinator import CheckedTransport
            if int.from_bytes(b[:2],'little')>=32768:
                capacity=await pokemon_capacity(p,bh,gs,g1,int.from_bytes(b[:2],'little'))
                if capacity is None or not stable():return 'recovery-capacity-unavailable'
                free,cap_guards=capacity;exact=(*exact,*cap_guards)
                if not free:
                    # No ready bit while a full team/PC would prevent START.
                    # If an earlier exact owned packet is already present,
                    # withdraw it without acknowledging it, retaining record.
                    if mail==bytes(6):return 'capacity-wait'
                    if mail in (b,b[:4]+b'\0'+b[5:]):
                        result=await ar.write(client,ctx,CheckedTransport(bh,stable),p,[(MAIL,bytes(6),BUS)],exact)
                        return 'capacity-wait' if result is True else 'recovery-retry'
                    return 'recovery-conflict'
            if mail==b:return 'pending' 
            result=await ar.write(client,ctx,CheckedTransport(bh,stable),p,[(MAIL,b[:4],BUS),(MAIL+5,b[5:],BUS),(MAIL+4,b[4:5],BUS)],exact)
            return 'published' if result is True else 'recovery-retry'
    except (JournalError,OwnerUnavailable,OSError):return 'journal-unavailable'
