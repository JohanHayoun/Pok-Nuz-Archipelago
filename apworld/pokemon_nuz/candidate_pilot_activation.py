"""Explicit laboratory activation; caller must stop watcher during entry/exit.
The caller supplies actual association evidence, not merely a configured path.
No automatic activation or fallback to legacy writes after an active pilot ends.
"""
from contextlib import asynccontextmanager
from pathlib import Path
import os
from . import candidate_shell_save_binding as binding
from . import candidate_shell_observer as observer
from . import candidate_shell_admission as admission
from .candidate_shell_coordinator import Coordinator, CheckedTransport
from .candidate_receipt_owner import claim
from .candidate_bizhawk_save import MODE

@asynccontextmanager
async def activate(client,ctx,bh,auth_addr,rom_path,save_path,local_verified,*,create=False):
    """One fixed journal and cooperative owner per canonical primary SaveRAM.
    Initial creation requires a clean witness. Existing journals also permit
    reattachment to an exact, previously certified pending evolution. A fresh client is needed after closing.
    Does not prove BizHawk path, process exclusivity, or disk flush by itself.
    """
    req=binding.require
    req(getattr(client,'game_version',None)=='leafgreen_rev1','wrong game')
    req(getattr(client,'_nuz_shell_coordinator',None) is None,'pilot already attached or retired')
    s=observer.session(ctx);req(s is not None and local_verified(),'unverified local contract')
    rp=binding.path_for(rom_path);sp=binding.path_for(save_path)
    req(rp!=sp and sp.name.endswith('.SaveRAM') and not sp.name.endswith('.AutoSaveRAM.SaveRAM'),'wrong primary save path')
    db=sp.with_name(sp.name+'.nuz.sqlite')
    # Never follow a redirected journal; existing databases are not repaired.
    if os.path.lexists(db):
        req(binding.path_for(db)==db and db.stat().st_nlink==1,'unsafe journal path')
    with claim(sp) as lease:
        guard=binding.LocalJournalGuard(rp,sp,db,lease,create=create)
        def valid():return guard.valid() and local_verified() and observer.same(s,observer.session(ctx))
        req(valid(),'ownership or session changed')
        transport=CheckedTransport(bh,valid)
        status,digest=await observer.inspect(ctx,transport,auth_addr)
        if status in ('pending-unbound','authorized-or-invalid'):
            authorized=status=='authorized-or-invalid'
            req(not create,'pending evolution cannot create journal')
            req(db.is_file() and binding.path_for(db)==db and db.stat().st_nlink==1,'existing journal required')
            sess,rps,sps,rom,raw,live,extra=await binding.read_current(ctx,transport,auth_addr,rp,sp,valid,evolution=True,save_mode=MODE)
            req(observer.same(s,sess),'session changed')
            b=binding.recover_pending_base(db,sess,rps,sps,rom,raw,live,valid)
            packet,tasks=extra
            if authorized:
                # A fully written native acknowledgement is not proof of commit.
                # Validate the exact previously staged intent, with the original
                # packet geometry, without publishing any authorization again.
                req(type(packet) is bytes and len(packet)==140 and packet[132:]==packet[128:132]+b'1KCA','invalid native authorization')
                packet=packet[:132]+bytes(8)
            else:
                req(binding.sha(packet)==digest,'request changed since observation')
            p=admission.prepare(rom,b.raw,b.sample,raw,live,packet,tasks,expected_rom_sha=b.witness.rom_sha,exclusive=True,fresh_verified=True)
            q,mode=binding.reopen(db,b,valid)
            req(mode=='exact','baseline not current')
            prior=q.pending()
            old=q.lookup(p.source)
            req(old is None or (prior is not None and prior[1]==old and old.state=='staged'),'already resolved source')
            req(not authorized or prior is not None,'authorized evolution without staged intent')
            req(prior is None or (prior[0]=='enqueue' and prior[1].source==p.source and prior[1].mon==packet[28:128] and prior[2:]==(p.checkpoint,p.expected)),'different pending intent')
            req(all(r.mon[:8]!=packet[28:36] for r in q.waiting()),'duplicate queued identity')
        else:
            req(status=='idle','unavailable or invalid native state')
            b=await binding.capture(ctx,transport,auth_addr,rp,sp,valid,save_mode=MODE)
            req(valid(),'ownership or session changed')
            if create:
                binding.provision(db,b,valid)
                guard.seal()
            else:
                req(db.is_file() and binding.path_for(db)==db and db.stat().st_nlink==1,'existing journal required')
                # A completed native admission may have been saved before the
                # previous process could reconcile. Inspect the existing journal
                # without mutation; only an exact adjacent enqueue or release effect is
                # eligible. The watcher still owns actual reconciliation.
                q=binding._TransitionJournal(db,b,valid)
                with q._db() as conn:
                    q._meta(conn)
                    old=q._anchor(conn);intent=q._intent(conn);proof=q.proof(conn)
                    adjacent_transition=old!=b.witness.checkpoint and intent is not None
                    if adjacent_transition:
                        op,record,base,effect=intent
                        now=b.witness.checkpoint
                        req(base==old and now.generation==((base.generation+1)&0xffffffff) and now.save_sha!=base.save_sha and now.effect==effect,'unresolved or divergent adjacent transaction')
                        req((op=='enqueue' and proof is None and record.state=='staged') or (op=='release' and proof is not None and record.state=='waiting'),'inconsistent adjacent intent')
                if adjacent_transition and op=='release':
                    # Full release proof, no mutation at attachment.
                    req(q.reconcile(b.rom,b.raw,b.sample,fresh_verified=True,exclusive=True,commit=False)=='released','invalid adjacent release proof')
                if not adjacent_transition:
                    binding.reopen(db,b,valid)
        req(valid() and getattr(client,'_nuz_shell_coordinator',None) is None,'activation changed')
        # Do not pin initial TCP session for the entire pilot: Coordinator
        # revalidates on every tick and handles a legitimate reconnect.
        active=True
        def live():return active and guard.valid()
        c=Coordinator(rp,sp,db,live,local_verified,save_mode=MODE)
        c.base=b;c.session=s
        client._nuz_shell_coordinator=c
        try:yield c
        finally:
            active=False;c.invalidate()
            # Keep the inactive pilot attached: ordinary handlers remain
            # gated instead of silently resuming legacy writes.
