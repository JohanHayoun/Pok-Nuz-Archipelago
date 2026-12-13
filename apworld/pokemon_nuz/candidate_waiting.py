"""Experimental durable FIFO for already constructed FRLG Pokemon.
No emulator writes, no automatic save restoration, no AP acknowledgement.
All Checkpoints must come from an independently verified native load witness.
The adapter must hold the exclusive game/save guard until a transition resolves.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import hashlib, json, os, re, sqlite3, struct

HEX = re.compile(r'[0-9a-f]{64}\Z')
TOKEN = re.compile(r'(ap|native):[A-Za-z0-9_.:-]{1,120}\Z')
GROWTH = (0,0,0,0,0,0,1,1,2,3,2,3,1,1,2,3,2,3,1,1,2,3,2,3)
SCHEMA = 1

class QueueError(ValueError):
    pass

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def check_hash(h):
    if not isinstance(h,str) or not HEX.fullmatch(h):
        raise QueueError('invalid SHA256')
    return h

def identity(seed, slot, rom_sha, profile):
    if not isinstance(seed,str) or not seed or len(seed)>256 or type(slot) is not int or not 1<=slot<=65535 or not isinstance(profile,str) or not profile or len(profile)>128:
        raise QueueError('invalid queue identity')
    return json.dumps([SCHEMA,seed,slot,check_hash(rom_sha),profile],separators=(',',':'),ensure_ascii=True)

def inspect_mon(mon):
    """Strict header and encrypted BoxPokemon checksum. Preserve all 100 bytes.
    Egg underlying species must be valid too. Not a complete legality checker.
    Party extension bytes are retained but are not covered by the game checksum.
    """
    if type(mon) is not bytes or len(mon)!=100 or (mon[19]&7) not in (2,6):
        raise QueueError('invalid occupied Pokemon')
    pid,ot=struct.unpack_from('<II',mon)
    clear=[w^pid^ot for w in struct.unpack_from('<12I',mon,32)]
    if sum((w&65535)+(w>>16) for w in clear)&65535 != int.from_bytes(mon[28:30],'little'):
        raise QueueError('invalid Pokemon checksum')
    growth=clear[3*GROWTH[pid%24]]
    species= growth & 65535
    if not (1<=species<=251 or 277<=species<=411):
        raise QueueError('invalid internal species')
    return {'species':species,'egg':bool(mon[19]&4),'held':growth>>16,'pid_ot':mon[:8].hex(),'level':mon[84]}

@dataclass(frozen=True)
class Checkpoint:
    """Verified by adapter, NOT by this data class. Effect is a fingerprint of
    the expected relevant complete game state, not just Pokemon identity/index.
    generation must be the native save generation selected by strict load.
    """
    save_sha: str
    generation: int
    effect: str
    def __post_init__(self):
        check_hash(self.save_sha);check_hash(self.effect)
        if type(self.generation) is not int or not 0<=self.generation<=0xffffffff:
            raise QueueError('invalid generation')

@dataclass(frozen=True)
class Record:
    sequence: int
    source: str
    mon: bytes
    state: str

class WaitingQueue:
    def __init__(self,path,seed,slot,rom_sha,profile):
        self.path=Path(path).absolute()
        self.identity=identity(seed,slot,rom_sha,profile)
    @classmethod
    def create(cls,path,seed,slot,rom_sha,profile):
        """Explicit new-profile provisioning. Never recreate missing journal."""
        q=cls(path,seed,slot,rom_sha,profile)
        fd=os.open(q.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with q._db() as c:
            c.execute('CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, schema_version INTEGER NOT NULL, anchor_sha TEXT, anchor_gen INTEGER, anchor_effect TEXT)')
            c.execute('INSERT INTO meta VALUES (1,?,?,NULL,NULL,NULL)',(q.identity,SCHEMA))
            c.execute('''CREATE TABLE records (seq INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL UNIQUE,
                mon BLOB NOT NULL CHECK(length(mon)=100), sha TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('staged','waiting','released')))''')
            c.execute('''CREATE TABLE intent (id INTEGER PRIMARY KEY CHECK(id=1), op TEXT NOT NULL CHECK(op IN ('enqueue','release')),
                seq INTEGER NOT NULL REFERENCES records(seq), base_sha TEXT NOT NULL, base_gen INTEGER NOT NULL,
                base_effect TEXT NOT NULL, next_effect TEXT NOT NULL)''')
        return q
    @contextmanager
    def _db(self):
        c=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=2,isolation_level=None)
        try:
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('PRAGMA synchronous=FULL')
            if c.execute('PRAGMA journal_mode').fetchone()[0]!='delete':
                raise QueueError('unexpected journal mode')
            c.execute('BEGIN IMMEDIATE')
            yield c
            c.execute('COMMIT')
        except BaseException:
            if c.in_transaction:c.execute('ROLLBACK')
            raise
        finally:c.close()
    def _meta(self,c):
        if c.execute('SELECT identity,schema_version FROM meta WHERE id=1').fetchone()!=(self.identity,SCHEMA):
            raise QueueError('queue identity/schema mismatch')
    def _anchor(self,c):
        a=c.execute('SELECT anchor_sha,anchor_gen,anchor_effect FROM meta WHERE id=1').fetchone()
        if a==(None,None,None):return None
        return Checkpoint(*a)
    def _set_anchor(self,c,cp):
        c.execute('UPDATE meta SET anchor_sha=?,anchor_gen=?,anchor_effect=? WHERE id=1',(cp.save_sha,cp.generation,cp.effect))
    def _require_base(self,c,base):
        if type(base) is not Checkpoint:raise QueueError('checkpoint required')
        anchor=self._anchor(c)
        if anchor is None:self._set_anchor(c,base)
        elif anchor!=base:raise QueueError('checkpoint not anchored; verify intervening save lineage')
    def advance_anchor(self,old,new,*,fresh_verified,exclusive,lineage_verified):
        """Record an ordinary intervening save. Caller independently proves
        adjacent generation, old-slot preservation and same native profile.
        Never bypass an outstanding intent or accept a stale checkpoint.
        """
        if fresh_verified is not True or exclusive is not True or lineage_verified is not True or type(old) is not Checkpoint or type(new) is not Checkpoint:return False
        with self._db() as c:
            self._meta(c)
            if self._intent(c) or self._anchor(c)!=old or new.save_sha==old.save_sha or new.generation!=((old.generation+1)&0xffffffff):return False
            self._set_anchor(c,new);return True
    def lookup(self,source):
        """Recover the immutable prepared payload BEFORE any new RNG draw."""
        if not isinstance(source,str) or not TOKEN.fullmatch(source):raise QueueError('invalid source token')
        with self._db() as c:
            self._meta(c);self._intent(c)
            return self._record(c.execute('SELECT seq,source,mon,sha,state FROM records WHERE source=?',(source,)).fetchone())
    @staticmethod
    def _record(row):
        if row is None:return None
        seq,source,mon,h,state=row
        if not isinstance(source,str) or not TOKEN.fullmatch(source) or digest(mon)!=h:
            raise QueueError('damaged queue record')
        inspect_mon(mon)
        return Record(seq,source,mon,state)
    def _find(self,c,seq):
        r=self._record(c.execute('SELECT seq,source,mon,sha,state FROM records WHERE seq=?',(seq,)).fetchone())
        if r is None:raise QueueError('missing intent record')
        return r
    def _intent(self,c):
        row=c.execute('SELECT op,seq,base_sha,base_gen,base_effect,next_effect FROM intent WHERE id=1').fetchone()
        staged=c.execute("SELECT seq FROM records WHERE state='staged' ORDER BY seq").fetchall()
        if row is None:
            if staged:raise QueueError('orphan staged record')
            return None
        op,seq,sha,gen,effect,next_effect=row
        base=Checkpoint(sha,gen,effect);check_hash(next_effect)
        if base!=self._anchor(c) or base.effect==next_effect:raise QueueError('invalid intent checkpoint')
        r=self._find(c,seq)
        if op=='enqueue':
            if r.state!='staged' or staged!=[(seq,)]:raise QueueError('invalid enqueue intent')
        elif op=='release':
            if staged or r.state!='waiting' or c.execute("SELECT min(seq) FROM records WHERE state='waiting'").fetchone()[0]!=seq:
                raise QueueError('invalid FIFO release intent')
        else:raise QueueError('invalid operation')
        return op,r,base,next_effect
    def _new_intent(self,c,op,r,base,expected):
        if type(base) is not Checkpoint:raise QueueError('checkpoint required')
        check_hash(expected)
        if expected==base.effect:raise QueueError('effect must distinguish transition')
        self._require_base(c,base)
        c.execute('INSERT INTO intent VALUES(1,?,?,?,?,?,?)',(op,r.sequence,base.save_sha,base.generation,base.effect,expected))
    def stage_enqueue(self,source,mon,base,expected,*,storage_full,turnover=False):
        """Prepare immutable payload BEFORE acquisition acknowledgement.
        Existing source returns existing record (even after release), never reroll.
        Adapter authenticates source and records accepted source effects in save.
        """
        if turnover is not False:raise QueueError('Turn-Over does not use this FIFO')
        if storage_full is not True:raise QueueError('no verified full storage')
        if not isinstance(source,str) or not TOKEN.fullmatch(source):raise QueueError('invalid source token')
        inspect_mon(mon)
        if type(base) is not Checkpoint:raise QueueError('checkpoint required')
        check_hash(expected)
        with self._db() as c:
            self._meta(c);pending=self._intent(c)
            r=self._record(c.execute('SELECT seq,source,mon,sha,state FROM records WHERE source=?',(source,)).fetchone())
            if r is not None:
                if r.mon!=mon:raise QueueError('source already has a different Pokemon')
                if pending and pending[0]=='enqueue' and pending[1].sequence==r.sequence and pending[2:]!=(base,expected):raise QueueError('different replay plan')
                return r
            if pending:raise QueueError('unresolved transition')
            seq=c.execute("INSERT INTO records(source,mon,sha,state) VALUES(?,?,?,'staged')",(source,mon,digest(mon))).lastrowid
            r=self._find(c,seq);self._new_intent(c,'enqueue',r,base,expected);return r
    def waiting(self):
        """Only durably accepted records, oldest first; no staged entry."""
        with self._db() as c:
            self._meta(c);self._intent(c)
            return [self._record(r) for r in c.execute("SELECT seq,source,mon,sha,state FROM records WHERE state='waiting' ORDER BY seq")]
    def pending(self):
        """Read-only inspection, never authorization to write the game."""
        with self._db() as c:self._meta(c);return self._intent(c)
    def stage_release(self,base,expected,*,slot_available,turnover=False):
        """Adapter plans native deposit of exact FIFO head, no randomizer.
        slot_available must be established by the native storage adapter.
        No dequeue until next durable checkpoint matches the planned effect.
        """
        if turnover is not False:raise QueueError('Turn-Over does not use this FIFO')
        if slot_available is not True:raise QueueError('no verified free slot')
        with self._db() as c:
            self._meta(c);pending=self._intent(c)
            if pending:
                if pending[0]=='release' and pending[2:]==(base,expected):return pending[1]
                raise QueueError('unresolved transition')
            r=self._record(c.execute("SELECT seq,source,mon,sha,state FROM records WHERE state='waiting' ORDER BY seq LIMIT 1").fetchone())
            if r is None:return None
            self._new_intent(c,'release',r,base,expected);return r
    def resolve(self,loaded,*,fresh_verified,exclusive):
        """Classify a TRUSTED fresh native load witness. Only an exact baseline
        or adjacent generation+expected effect resolves. No live-RAM ack.
        Any unexpected evidence leaves intent and payload untouched.
        The caller is responsible for preventing another save until resolution.
        """
        if fresh_verified is not True or exclusive is not True or type(loaded) is not Checkpoint:
            return 'quarantine'
        with self._db() as c:
            self._meta(c);pending=self._intent(c)
            if pending is None:return 'idle' if self._anchor(c) in (None,loaded) else 'quarantine'
            op,r,base,effect=pending
            if loaded==base:return 'retry-exact'
            if loaded.save_sha==base.save_sha or loaded.generation!=((base.generation+1)&0xffffffff) or loaded.effect!=effect:
                return 'quarantine'
            c.execute('UPDATE records SET state=? WHERE seq=?',('waiting' if op=='enqueue' else 'released',r.sequence))
            c.execute('DELETE FROM intent WHERE id=1')
            self._set_anchor(c,loaded)
            return 'enqueued' if op=='enqueue' else 'released'
