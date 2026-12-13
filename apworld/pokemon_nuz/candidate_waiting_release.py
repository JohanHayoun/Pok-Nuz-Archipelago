"""Experimental release-only bridge between the durable FIFO and real saves.
Intentionally not a production client. The caller must stop the emulator,
authenticate the local profile, prove a fresh load, and hold exclusive access
across native release, manual save and reload. No API admits new acquisitions.
A separate proof row is inserted/deleted atomically with the release intent.
"""
from dataclasses import dataclass
import json,struct
from .candidate_waiting import WaitingQueue,QueueError,inspect_mon,digest
from .candidate_waiting_witness import certify,canonical,sha,u32
from .candidate_waiting_protocol import project,request

@dataclass(frozen=True)
class Release:
    record:object
    base:object
    expected:str
    request:bytes
    destination:object

def expected(s,mon):
    p,d=project(s,mon)
    sb=bytearray(p.sb1);key=u32(p.sb2,0xf2c);stat=u32(sb,0x1450)^key
    if stat>=0xffffff:raise QueueError('save counter outside proven range')
    struct.pack_into('<I',sb,0x1450,(stat+1)^key)
    return sha(canonical(bytes(sb),p.sb2,p.party,p.pc)),d

def selected_hash(raw,slot):return sha(raw[slot*14*4096:(slot+1)*14*4096])
def tail_hash(raw):return sha(raw[28*4096:])

class ReleaseJournal(WaitingQueue):
    @classmethod
    def create(cls,*args,**kwargs):
        q=super().create(*args,**kwargs)
        with q._db() as c:
            c.execute('''CREATE TABLE release_proof (id INTEGER PRIMARY KEY CHECK(id=1),
              seq INTEGER NOT NULL REFERENCES records(seq), rom TEXT NOT NULL, trainer BLOB NOT NULL,
              slot INTEGER NOT NULL CHECK(slot IN (0,1)), old_slot_sha TEXT NOT NULL, tail_sha TEXT NOT NULL,
              kind TEXT NOT NULL CHECK(kind IN ('party','box')), box INTEGER, destination_slot INTEGER NOT NULL,
              expected TEXT NOT NULL)''')
        return q
    def witness(self,rom,raw,s):
        return certify(rom,raw,s,expected_rom_sha=json.loads(self.identity)[3])
    @staticmethod
    def proof(c):return c.execute('SELECT seq,rom,trainer,slot,old_slot_sha,tail_sha,kind,box,destination_slot,expected FROM release_proof WHERE id=1').fetchone()
    def begin(self,rom,raw,s,*,fresh_verified,exclusive):
        if fresh_verified is not True or exclusive is not True:raise QueueError('exclusive fresh reload required')
        w=self.witness(rom,raw,s)
        with self._db() as c:
            self._meta(c);pending=self._intent(c);proof=self.proof(c)
            if pending is None and proof is not None:raise QueueError('orphan release proof')
            if pending is not None and (pending[0]!='release' or proof is None or pending[2]!=w.checkpoint):raise QueueError('unresolved or foreign intent')
            r=self._record(c.execute("SELECT seq,source,mon,sha,state FROM records WHERE state='waiting' ORDER BY seq LIMIT 1").fetchone())
            if r is None:return None
            # Only the head may carry an item in this isolated pilot. The
            # native insertion checks capacity for that unit; the general
            # external tally is not yet attached to ordinary gains.
            ids=set()
            resident={m[:8] for m in [*(s.party[i*100:(i+1)*100] for i in range(s.count)),*(s.pc[4+i*80:4+(i+1)*80] for i in range(420)),*(s.sb1[o:o+80] for o in (0x31d0,0x325c,0x3d18))] if m[19]&7}
            for row in c.execute("SELECT seq,source,mon,sha,state FROM records WHERE state='waiting'"):
                rec=self._record(row);info=inspect_mon(rec.mon)
                if rec.mon[:8] in ids or rec.mon[:8] in resident:raise QueueError('queue identity conflict')
                ids.add(rec.mon[:8])
                if rec.sequence!=r.sequence and info['held']:raise QueueError('queued held-item integration unavailable')
            req,d=request(s,r.mon);effect,d2=expected(s,r.mon);assert d==d2
            data=(r.sequence,w.rom_sha,w.trainer,w.slot,selected_hash(raw,w.slot),tail_hash(raw),d.kind,d.box,d.slot,effect)
            if pending:
                if pending[1]!=r or pending[3]!=effect or proof!=data:raise QueueError('different retry plan')
            else:
                self._new_intent(c,'release',r,w.checkpoint,effect)
                c.execute('INSERT INTO release_proof VALUES(1,?,?,?,?,?,?,?,?,?,?)',data)
            return Release(r,w.checkpoint,effect,req,d)
    def reconcile(self,rom,raw,s,*,fresh_verified,exclusive,commit=True):
        if type(commit) is not bool:raise QueueError('invalid commit mode')
        if fresh_verified is not True or exclusive is not True:return 'quarantine'
        try:w=self.witness(rom,raw,s)
        except QueueError:return 'quarantine'
        with self._db() as c:
            self._meta(c);pending=self._intent(c);proof=self.proof(c)
            if pending is None:
                return 'idle' if proof is None and self._anchor(c)==w.checkpoint else 'quarantine'
            if pending[0]!='release' or proof is None:return 'quarantine'
            _,r,base,effect=pending;seq,romsha,trainer,slot,slotsha,tailsha,kind,box,pos,expected_=proof
            if (seq,romsha,trainer,expected_)!=(r.sequence,w.rom_sha,w.trainer,effect):return 'quarantine'
            if w.checkpoint==base:
                if slot!=w.slot or selected_hash(raw,slot)!=slotsha or tail_hash(raw)!=tailsha:return 'quarantine'
                try:rq,d=request(s,r.mon);e,d2=expected(s,r.mon)
                except QueueError:return 'quarantine'
                return 'retry-exact' if (d.kind,d.box,d.slot,e)==(kind,box,pos,effect) else 'quarantine'
            cp=w.checkpoint
            if cp.save_sha==base.save_sha or cp.generation!=((base.generation+1)&0xffffffff) or cp.effect!=effect or w.slot==slot or selected_hash(raw,slot)!=slotsha or tail_hash(raw)!=tailsha:return 'quarantine'
            if kind=='party' and box is None and 0<=pos<s.count<=6:actual=s.party[100*pos:100*(pos+1)];wanted=r.mon
            elif kind=='box' and type(box) is int and 0<=box<14 and 0<=pos<30:at=4+80*(30*box+pos);actual=s.pc[at:at+80];wanted=r.mon[:80]
            else:return 'quarantine'
            if actual!=wanted:return 'quarantine'
            # The entire projected storage is already covered by effect; also
            # enforce unique identity across party, PC and daycare.
            mons=[s.party[100*i:100*(i+1)] for i in range(s.count)]
            mons.extend(s.pc[4+80*i:4+80*(i+1)] for i in range(420))
            mons.extend(s.sb1[o:o+80] for o in (0x31d0,0x325c,0x3d18))
            if sum(bool(m[19]&7) and m[:8]==r.mon[:8] for m in mons)!=1:return 'quarantine'
            if not commit:return 'released'  # same proof, no mutation
            c.execute("UPDATE records SET state='released' WHERE seq=?",(seq,))
            c.execute('DELETE FROM intent WHERE id=1');c.execute('DELETE FROM release_proof WHERE id=1');self._set_anchor(c,cp)
            return 'released'
    # Prevent accidentally using the unauthenticated legacy release/resolve
    # methods on a release-proof journal. Enqueue remains outside this pilot.
    def stage_release(self,*a,**kw):raise QueueError('use verified begin')
    def resolve(self,*a,**kw):raise QueueError('use verified reconcile')
    def stage_enqueue(self,*a,**kw):raise QueueError('enqueue not integrated in release pilot')
