"""One SQLite queue for local native shell admission and guarded release.
Laboratory only; the caller must own exclusive stopped execution and cold saves.
No migration of production or previously created journals.
"""
from .candidate_waiting_release import ReleaseJournal
from .candidate_waiting import WaitingQueue,QueueError
from .candidate_waiting_witness import adjacent
from . import candidate_shell_admission as admission
from .candidate_shell_binding import verify_rom
from .candidate_shell_rom_guards import heap_guards
from .candidate_strict_transport import strict_request
import json
import struct
RAM=0x0201be00
class ShellJournal(ReleaseJournal):
    def stage_enqueue(self,source,mon,base,expected,*,storage_full,turnover=False):
        if not source.startswith('native:shedinja:'):raise QueueError('unsupported local source')
        with self._db() as c:
            if self.proof(c) is not None:raise QueueError('release proof outstanding')
        return WaitingQueue.stage_enqueue(self,source,mon,base,expected,storage_full=storage_full,turnover=turnover)
    def resolve(self,loaded,*,fresh_verified,exclusive):
        p=self.pending()
        if not p or p[0]!='enqueue':raise QueueError('only local admission through this method')
        return WaitingQueue.resolve(self,loaded,fresh_verified=fresh_verified,exclusive=exclusive)
    def advance(self,rom,old_raw,old,new_raw,new):
        a=self.witness(rom,old_raw,old);b=self.witness(rom,new_raw,new)
        if not adjacent(old_raw,a,new_raw,b) or not self.advance_anchor(a.checkpoint,b.checkpoint,fresh_verified=True,exclusive=True,lineage_verified=True):raise QueueError('unverified ordinary save')
    def finish_release(self,rom,raw,s):
        return super().reconcile(rom,raw,s,fresh_verified=True,exclusive=True)
async def publish_release(q,rom,raw,s,bh,ctx,*,exclusive,fresh_verified):
    verify_rom(rom,json.loads(q.identity)[3])
    if exclusive is not True or fresh_verified is not True:raise QueueError('exclusive fresh reload required')
    r=q.begin(rom,raw,s,fresh_verified=True,exclusive=True)
    if r is None:raise QueueError('empty queue')
    streams=ctx.streams
    if streams is None:raise QueueError('no transport')
    s1,s2,pc=s.pointers;bus=admission.BUS
    gs=[(0x40e944,rom[0x40e944:0x40e954],'ROM'),(0xf17e00,b'\xff'*16,'ROM'),(0x7024c,rom[0x7024c:0x70254],'ROM'),*heap_guards(rom),(0x03000a38,struct.pack('<II',0x02000000,0x1be00),bus),(0x03004f58,struct.pack('<III',s1,s2,pc),bus),(0x030052e0,struct.pack('<I',s.generation),bus),(0x03003078,b'\x01',bus),(admission.MAIL,bytes(6),bus),(RAM,bytes(128),bus),(0x02024298,s.party,bus),(0x0202403d,bytes([s.count]),bus),(pc,s.pc,bus)]
    for a,b in ((0x290,0x8bc),(0x1130,0x1550),(0x3168,0x31a8),(0x31d0,0x32ec),(0x3d18,0x3da4),(0x3de8,0x3e00)):gs.append((s1+a,s.sb1[a:b],bus))
    for a,b in ((0,0x100),(0xf2c,len(s.sb2))):gs.append((s2+a,s.sb2[a:b],bus))
    if sum(4*((len(v)+2)//3)+120 for _,v,_ in gs)>=65536:raise QueueError('connector budget')
    if await strict_request(bh,ctx,gs,[(RAM+4,r.request[4:],bus),(RAM,struct.pack('<I',1),bus)],write=True) is not True or ctx.streams is not streams:raise QueueError('release guard refused or session changed')
    return r
