"""Opt-in local pilot. No implicit path discovery or automatic DB creation.
Caller must have verified the emulator's actual SaveRAM and hold its cooperative
lease; generic BizHawk does not supply that evidence. Never install by default.
"""
import asyncio, logging, sqlite3
from . import candidate_shell_save_binding as binding
from . import candidate_shell_admission as admission
from . import candidate_shell_journal as journal
from . import candidate_shell_observer as observer
from .candidate_waiting_storage import plan
from .candidate_waiting import QueueError

class CheckedTransport:
    """Recheck session and ownership at the actual transport boundary."""
    def __init__(self,bh,valid):self.bh=bh;self.valid=valid
    async def send_requests(self,ctx,requests):
        if not self.valid():raise QueueError('session/lease lost before request')
        result=await self.bh.send_requests(ctx,requests)
        if not self.valid():raise QueueError('session/lease lost after request; reconcile')
        return result
    def __getattr__(self,name):return getattr(self.bh,name)

class Coordinator:
    def __init__(self,rom_path,save_path,db_path,lease,local_verified,*,save_mode=None):
        self.rom_path=rom_path;self.save_path=save_path;self.db_path=db_path
        self.lease=lease;self.local_verified=local_verified;self.save_mode=save_mode
        self.base=None;self.session=None;self.lock=asyncio.Lock()
    def invalidate(self):self.base=None;self.session=None
    async def tick(self,ctx,bh,auth_addr):
        async with self.lock:
            s=observer.session(ctx)
            if s is None or not self.lease() or not self.local_verified():
                self.invalidate();return 'unbound'
            if not self.session or not observer.same(self.session,s):
                self.invalidate();self.session=s
            def valid():return self.lease() and self.local_verified() and observer.same(s,observer.session(ctx))
            transport=CheckedTransport(bh,valid)
            status=None
            try:
                status,digest=await observer.inspect(ctx,transport,auth_addr)
                if status=='pending-unbound':
                    async def consume(sess,rp,sp,rom,raw,live,extra):
                        binding.require(observer.same(s,sess),'session changed')
                        b=self.base
                        if b is None:
                            b=binding.recover_pending_base(self.db_path,sess,rp,sp,rom,raw,live,valid)
                        binding.require((rp,sp,rom,raw)==(b.rom_path,b.save_path,b.rom,b.raw),'baseline changed')
                        packet,tasks=extra
                        binding.require(binding.sha(packet)==digest,'request changed since observation')
                        q,mode=binding.reopen(self.db_path,b,valid)
                        binding.require(mode=='exact','baseline not current')
                        p=admission.prepare(rom,b.raw,b.sample,raw,live,packet,tasks,expected_rom_sha=b.witness.rom_sha,exclusive=True,fresh_verified=True)
                        binding.require(valid(),'ownership lost before stage')
                        admission.stage(q,p)
                        self.base=b
                        # No authorization until the exact intent is durable. Guard ROM auth too.
                        from dataclasses import replace
                        p=replace(p,guards=p.guards+((auth_addr,s[-1],'ROM'),))
                        binding.require(valid() and binding.read_bound_save(sp,self.save_mode,binding.layout_signature(rom))==raw,'save changed before authorization')
                        await admission.authorize(q,p,transport,s[2])
                        return 'admission-authorized'
                    return await binding.read_current(ctx,transport,auth_addr,self.rom_path,self.save_path,valid,evolution=True,save_mode=self.save_mode,consume_locked=consume)
                if status!='idle':return status
                # Only a clean native witness can advance an anchor or trigger release.
                async def consume_clean(sess,rp,sp,rom,raw,live,extra):
                    binding.require(observer.same(s,sess),'session changed')
                    w=binding.certify(rom,raw,live,expected_rom_sha=binding.sha(rom))
                    b=binding.Bound(rp,sp,sess[5],sess[6],sess[7],ctx.auth,rom,raw,live,w)
                    outcome=binding.reconcile_bound(self.db_path,b,valid)
                    if outcome=='quarantine':self.invalidate();return outcome
                    q,_=binding.reopen(self.db_path,b,valid)
                    self.base=b
                    if outcome in ('enqueued','released'):return outcome
                    pending=q.pending()
                    if pending and pending[0]=='enqueue':return 'retry-admission'
                    waiting=q.waiting()
                    if not waiting:return 'idle'
                    if plan(b.sample.party,b.sample.count,b.sample.pc,incoming=waiting[0].mon).kind=='full':return 'waiting-full'
                    binding.require(valid() and binding.read_bound_save(b.save_path,self.save_mode,binding.layout_signature(b.rom))==b.raw,'save changed before release')
                    await journal.publish_release(q,b.rom,b.raw,b.sample,transport,s[2],exclusive=True,fresh_verified=True)
                    return 'release-published'
                return await binding.read_current(ctx,transport,auth_addr,self.rom_path,self.save_path,valid,save_mode=self.save_mode,consume_locked=consume_clean)
            except (QueueError,OSError,sqlite3.Error) as e:
                # Preserve the last certified baseline for an ordinary unsaved
                # state; changed session invalidates it on the next tick.
                logging.getLogger('Client').warning('Nuz shell pilot deferred: %s',e) if status == 'pending-unbound' else logging.getLogger('Client').debug('Nuz shell pilot deferred: %s',e)
                return 'deferred'

async def watch(client,ctx,bh,auth_addr):
    # Deliberately opt-in: the generic connector cannot prove actual save path.
    c=getattr(client,'_nuz_shell_coordinator',None)
    if c is None:return await observer.observe_watcher(client,ctx,bh,auth_addr)
    if getattr(client,'game_version',None)!='leafgreen_rev1':c.invalidate();return 'unbound'
    return await c.tick(ctx,bh,auth_addr)
