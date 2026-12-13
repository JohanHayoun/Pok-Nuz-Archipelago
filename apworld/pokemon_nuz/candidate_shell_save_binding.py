"""Explicit cooperative local SaveRAM binding for the existing C23 FIFO.
No automatic provisioning, game writes, or assertion that generic Lua knows
which file BizHawk will flush. Requires a configured local ROM/SaveRAM pair,
exclusive cooperative profile lease and clean native snapshot. Not yet a
production authorization; an emulator clone is outside this contract.
"""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import hashlib, os, stat, struct, json, tempfile
from .candidate_shell_observer import session, same, guards_for_rom, HEAP, BUS, MAIL
from .candidate_strict_transport import strict_request
from .candidate_frame_scope import stable_frame
from .candidate_shell_binding import verify_rom
from .candidate_waiting_witness import Sample, Witness, certify, adjacent, sha
from .candidate_waiting import QueueError, Checkpoint
from .candidate_shell_journal import ShellJournal
from . import candidate_bizhawk_save as bizsave
from .turnover_save_profile import ALPHA11, ZONE61, layout_signature, valid_pointer_triplet


def require(ok, msg):
    if not ok: raise QueueError(msg)


def regular(st):
    return (stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_ino!=0
            and not (getattr(st,'st_file_attributes',0)&0x400))


def path_for(p):
    p=Path(p).absolute()
    try: resolved=p.resolve(strict=True)
    except RuntimeError as e:raise QueueError('unresolvable local path') from e
    require(p==resolved and regular(p.stat(follow_symlinks=False)), 'noncanonical or unsafe local file')
    return p


def stable_file(p, size):
    p=path_for(p)
    fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0))
    try:
        a=os.fstat(fd)
        require(regular(a) and a.st_size==size,'wrong file geometry or hardlink')
        with os.fdopen(os.dup(fd),'rb') as f: data=f.read(size+1)
        b=os.fstat(fd); c=p.stat(follow_symlinks=False)
        fingerprint=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        require(len(data)==size and regular(b) and regular(c) and fingerprint(a)==fingerprint(b)==fingerprint(c),'local file changed during read')
        return data
    finally: os.close(fd)


def read_bound_save(path,mode=None,profile=ALPHA11):
    if mode is None:return stable_file(path,131072)
    require(mode==bizsave.MODE,'unknown SaveRAM mode')
    return bizsave.read_pair(path,stable_file,profile)


@dataclass(frozen=True)
class Bound:
    rom_path:str
    save_path:str
    team:int
    slot:int
    seed:str
    auth:str
    rom:bytes
    raw:bytes
    sample:Sample
    witness:Witness

    @property
    def profile(self):
        # Single canonical profile identity, independent of changing SaveRAM bytes.
        fields=[self.rom_path,self.save_path,self.team,self.slot,self.seed,self.auth]
        return 'local-shell-v1:'+sha(json.dumps(fields,ensure_ascii=True,separators=(',',':')).encode())

    @property
    def metadata(self):
        return json.dumps([self.rom_path,self.save_path,self.team,self.slot,self.seed,self.auth],ensure_ascii=True,separators=(',',':'))


async def read_current(ctx,bh,auth_addr,rom_path,save_path,lease,*,evolution=False,save_mode=None,consume_locked=None):
    """Capture stable, read-only native witness via official transport.
    Caller holds cooperative lease; this is not an emulator filesystem lock.
    Double snapshot avoids accepting a moving observed save at acquisition scope.
    """
    s=session(ctx);require(s is not None and lease(),'unowned or inactive session')
    rp,sp=path_for(rom_path),path_for(save_path);require(rp!=sp,'same file')
    rom=stable_file(rp,0x1000000);digest=sha(rom)
    profile=layout_signature(rom);require(profile in (ALPHA11,ZONE61),'unsupported save layout');raw=read_bound_save(sp,save_mode,profile)
    verify_rom(rom,digest);require(rom[auth_addr:auth_addr+16]==s[-1],'foreign ROM auth')
    con=s[2]
    async def hash_check():
        require(same(s,session(ctx)) and lease(),'session or lease changed')
        res=await bh.send_requests(con,[{'type':'HASH'}])
        require(type(res) is list and len(res)==1 and type(res[0]) is dict and set(res[0])=={'type','value'} and res[0]['type']=='HASH_RESPONSE' and type(res[0]['value']) is str and res[0]['value'].lower()==hashlib.sha1(rom).hexdigest(),'foreign loaded ROM hash')
        require(same(s,session(ctx)) and lease(),'session or lease changed')
    guards=[(auth_addr,s[-1],'ROM'),*guards_for_rom(rom),HEAP]
    async def read(req,extra=()):
        require(same(s,session(ctx)) and lease(),'session or lease changed')
        r=await strict_request(bh,con,guards+list(extra),req,write=False)
        require(r is not None and same(s,session(ctx)) and lease(),'read guard or lease refused')
        return r
    hdr=[(0x03004f58,12,BUS),(0x030052f0,2,BUS),(0x030052e0,4,BUS),(0x0202403d,1,BUS),(0x03003078,1,BUS),(MAIL,6,BUS)]
    async def snapshot():
        h=await read(hdr);ptr=struct.unpack('<III',h[0]);require(valid_pointer_triplet(*ptr,profile),'invalid native pointers')
        a,b,c=ptr;g=[(x,v,d) for (x,_,d),v in zip(hdr,h)]
        sb1,sb2,party=await read([(a,0x3e00,BUS),(b,profile.sb2_size,BUS),(0x02024298,600,BUS)],g)
        pc,=await read([(c,0x83d0,BUS)],g)
        proof=None
        if h[1]==bytes(2) and h[4]==b'\x01' and h[5]==bytes(6):
            first_commit=getattr(bh,'first_commit',None)
            if first_commit is not None and await first_commit(con) is True:
                require(read_bound_save(sp,save_mode,profile)==raw and same(s,session(ctx)) and lease(),'first-save file or session changed')
                proof=sha(raw)
        sample=Sample(ptr,int.from_bytes(h[1],'little'),int.from_bytes(h[2],'little'),h[3][0],int.from_bytes(sb1[0x3de8:0x3dea],'little'),h[4][0],h[5],sb1,sb2,party,pc,proof)
        extra=await read([(0x0201bf00,140,BUS),(0x03004fe0,640,BUS)],g) if evolution else ()
        return sample,tuple(extra)
    def checked_result(live,again):
        require(live==again and read_bound_save(sp,save_mode,profile)==raw and stable_file(rp,0x1000000)==rom and same(s,session(ctx)) and lease(),'native or local file changed')
        return s,str(rp),str(sp),rom,raw,live[0],live[1]
    async with stable_frame(bh,con,lambda: same(s,session(ctx)) and lease()):
        await hash_check();live=await snapshot();again=await snapshot();await hash_check()
        if consume_locked is not None:
            require(callable(consume_locked),'invalid locked consumer')
            return await consume_locked(*checked_result(live,again))
    return checked_result(live,again)

async def capture(ctx,bh,auth_addr,rom_path,save_path,lease,*,save_mode=None):
    s,rp,sp,rom,raw,live,_=await read_current(ctx,bh,auth_addr,rom_path,save_path,lease,save_mode=save_mode)
    w=certify(rom,raw,live,expected_rom_sha=sha(rom))
    return Bound(rp,sp,s[5],s[6],s[7],ctx.auth,rom,raw,live,w)


class LocalJournalGuard:
    """Cooperative primary-path scope. A journal must keep its file identity;
    SaveRAM may be replaced by the emulator. No claim of hostile-writer safety.
    A witnessed path divergence permanently retires this guard.
    """
    def __init__(self,rp,sp,db,lease,*,create=False):
        self.rp=rp;self.sp=sp;self.db=db;self.lease=lease
        self.active=True;self.identity=None;self.creating=create
        self.directory=sp.parent.stat()
        self.rom_identity=self._rom_fingerprint(path_for(rp).stat(follow_symlinks=False))
        require(db==sp.with_name(sp.name+'.nuz.sqlite'),'wrong journal path')
        if os.path.lexists(db):self.seal()
        else:require(create,'existing journal required')
        require(self.valid(),'unsafe local association')

    @staticmethod
    def _rom_fingerprint(st):
        return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)

    def seal(self):
        require(self.active,'retired local association')
        st=path_for(self.db).stat(follow_symlinks=False)
        require(self.identity is None or os.path.samestat(self.identity,st),'journal replaced')
        self.identity=st;self.creating=False

    def valid(self):
        if not self.active:return False
        try:
            require(self.lease(),'owner lost')
            require(path_for(self.rp)==self.rp and path_for(self.sp)==self.sp,'local path changed')
            require(os.path.samestat(self.directory,self.sp.parent.stat()),'save directory replaced')
            require(self._rom_fingerprint(self.rp.stat(follow_symlinks=False))==self.rom_identity,'ROM file changed')
            # Primary, auto and DB must be separate regular canonical paths.
            auto=self.sp.with_name(self.sp.name[:-len('.SaveRAM')]+'.AutoSaveRAM.SaveRAM')
            if os.path.lexists(auto):path_for(auto)
            if self.identity is not None:
                require(os.path.samestat(self.identity,path_for(self.db).stat(follow_symlinks=False)),'journal replaced')
            elif not self.creating or os.path.lexists(self.db):
                require(False,'unexpected journal publication')
            for suffix in ('-journal','-wal','-shm'):
                side=self.db.with_name(self.db.name+suffix)
                if os.path.lexists(side):path_for(side)
        except (OSError,QueueError):self.active=False
        return self.active


class _LeaseJournal(ShellJournal):
    def __init__(self,path,b,lease):
        super().__init__(path,b.seed,b.slot,b.witness.rom_sha,b.profile)
        self.lease=lease

    @contextmanager
    def _db(self):
        require(self.lease(),'profile lease lost before SQLite open')
        with super()._db() as c:
            require(self.lease(),'profile lease lost after SQLite open')
            yield c
            require(self.lease(),'profile lease lost before SQLite commit')


def queue_for(path,b,lease=None):
    if lease is not None:return _LeaseJournal(path,b,lease)
    return ShellJournal(path,b.seed,b.slot,b.witness.rom_sha,b.profile)


def _publish_closed(scratch,dst,platform):
    # Windows rename is no-replace (unlike POSIX rename). Same directory tree,
    # no cross-volume copy, no surviving second hardlink after publication.
    if platform=='nt':os.rename(scratch,dst)
    elif platform=='posix':os.link(scratch,dst)
    else:raise QueueError('unsupported journal publication platform')


def provision(path,b,lease):
    """Explicit first creation, publish only a complete closed database.
    No replacement, no repair of an existing profile, no automatic retry.
    Same-filesystem no-replace publication (Windows rename / POSIX hardlink); unsupported filesystems
    fail closed. The private staging directory may survive abrupt termination.
    No claim of physical power-loss durability on Windows or network storage.
    """
    require(lease(),'profile lease required')
    dst=Path(path).absolute()
    require(dst.parent==dst.parent.resolve(strict=True),'noncanonical journal directory')
    require(not os.path.lexists(dst),'journal already exists')
    require(type(b.raw) is bytes and len(b.raw)==131072 and sha(b.raw)==b.witness.checkpoint.save_sha,'invalid certified baseline')
    with tempfile.TemporaryDirectory(prefix='.nuz-provision-',dir=dst.parent) as stage:
        scratch=Path(stage)/'journal.sqlite'
        q=ShellJournal.create(scratch,b.seed,b.slot,b.witness.rom_sha,b.profile)
        with q._db() as c:
            require(lease(),'profile lease lost')
            q._meta(c);q._set_anchor(c,b.witness.checkpoint)
            c.execute('CREATE TABLE local_binding (id INTEGER PRIMARY KEY CHECK(id=1), metadata TEXT NOT NULL, raw BLOB NOT NULL, trainer BLOB NOT NULL, slot INTEGER NOT NULL)')
            c.execute('INSERT INTO local_binding VALUES(1,?,?,?,?)',(b.metadata,b.raw,b.witness.trainer,b.witness.slot))
            require(lease(),'profile lease lost')
        # Validate the completed database using the ordinary reopen path before
        # it becomes visible under its final name. No SQLite handle stays open.
        reopen(scratch,b,lease)
        require(not any(scratch.with_name(scratch.name+x).exists() for x in ('-journal','-wal','-shm')),'unclosed journal sidecar')
        with scratch.open('r+b') as f:os.fsync(f.fileno())
        require(lease(),'profile lease lost before publication')
        # Do not use os.replace or POSIX rename: neither is exclusive.
        _publish_closed(scratch,dst,os.name)
    if os.name=='posix':
        fd=os.open(dst.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
        try:os.fsync(fd)
        finally:os.close(fd)
    return queue_for(dst,b)


def reopen(path,b,lease):
    """Exact or adjacent ordinary save only; unresolved intents never advanced.
    Atomic binding/anchor update in the SAME existing FIFO database.
    No game memory authorization or queue release here.
    """
    require(lease(),'profile lease required')
    q=queue_for(path,b,lease)
    with q._db() as c:
        require(lease(),'profile lease lost');q._meta(c)
        row=c.execute('SELECT metadata,raw,trainer,slot FROM local_binding WHERE id=1').fetchone()
        require(row is not None and row[0]==b.metadata and row[2]==b.witness.trainer,'foreign local binding')
        old=q._anchor(c);require(old is not None and sha(row[1])==old.save_sha,'damaged baseline')
        now=b.witness.checkpoint
        intent=q._intent(c);proof=q.proof(c)
        require((intent is not None and intent[0]=='release')==(proof is not None),'inconsistent release proof')
        if old==now:
            require(row[1]==b.raw and row[3]==b.witness.slot,'baseline mismatch')
            return q,'exact'
        require(intent is None and proof is None,'unresolved transaction; use reconciliation')
        prev=Witness(b.witness.rom_sha,row[2],row[3],old,b.witness.scope)
        require(adjacent(row[1],prev,b.raw,b.witness),'nonadjacent or foreign save lineage')
        require(lease(),'profile lease lost');q._set_anchor(c,now)
        c.execute('UPDATE local_binding SET raw=?,slot=? WHERE id=1',(b.raw,b.witness.slot))
        return q,'advanced'


class _TransitionJournal(_LeaseJournal):
    """Use existing queue resolve/finish_release, and update binding atomically
    whenever they advance the checkpoint. Bound to one fresh witness and lease.
    Internal reconciliation object, not a new database or write authority.
    """
    def __init__(self,path,b,lease):
        super().__init__(path,b,lease)
        self.bound=b;self.lease=lease

    def _meta(self,c):
        super()._meta(c);b=self.bound
        require(self.lease(),'profile lease lost')
        row=c.execute('SELECT metadata,raw,trainer,slot FROM local_binding WHERE id=1').fetchone()
        require(row is not None and row[0]==b.metadata and row[2]==b.witness.trainer,'foreign local binding')
        old=self._anchor(c);require(old is not None and sha(row[1])==old.save_sha,'damaged baseline')
        if old==b.witness.checkpoint:
            require(row[1]==b.raw and row[3]==b.witness.slot,'baseline mismatch')
        else:
            prev=Witness(b.witness.rom_sha,row[2],row[3],old,b.witness.scope)
            require(adjacent(row[1],prev,b.raw,b.witness),'nonadjacent or foreign save lineage')

    def _set_anchor(self,c,cp):
        self._meta(c);b=self.bound
        require(cp==b.witness.checkpoint and self.lease(),'checkpoint or lease changed')
        super()._set_anchor(c,cp)
        c.execute('UPDATE local_binding SET raw=?,slot=? WHERE id=1',(b.raw,b.witness.slot))


def reconcile_bound(path,b,lease):
    """Reconcile only a clean exact or adjacent witness on the same local
    binding. Existing enqueue/release semantics and the new binding update
    share one SQLite transaction. No authorization; caller must use capture.
    """
    require(lease(),'profile lease required')
    q=_TransitionJournal(path,b,lease)
    with q._db() as c:
        q._meta(c);intent=q._intent(c);proof=q.proof(c)
        require((intent is not None and intent[0]=='release')==(proof is not None),'inconsistent release proof')
        if intent is None:
            return 'idle' if q._anchor(c)==b.witness.checkpoint else 'ordinary-save'
    if intent[0]=='enqueue':return q.resolve(b.witness.checkpoint,fresh_verified=True,exclusive=True)
    return q.finish_release(b.rom,b.raw,b.sample)


def recover_pending_base(path,s,rp,sp,rom,raw,live,lease):
    """Recover only a previously certified exact anchor, never certify a new
    live baseline while an evolution is pending. The reconstructed Sample is
    a serialization of the anchored Flash, NOT an observed clean RAM sample.
    Caller must have obtained stable live/file evidence via read_current.
    No SQLite or game writes; the existing admission checks still apply.
    """
    from .turnover_load_witness import select_strict
    from .candidate_waiting_witness import u16
    import base64
    require(lease(),'profile lease required')
    selected=select_strict(raw,profile=layout_signature(rom))
    require(selected is not None,'invalid anchored flash')
    slot,gen,sec=selected
    sb1=b''.join(sec[1:5]);sb2=sec[0];pc=b''.join(sec[5:14])
    sample=Sample(live.pointers,1,gen,sb1[0x34],u16(sb1,0x3de8),1,bytes(6),sb1,sb2,sb1[0x38:0x290],pc)
    w=certify(rom,raw,sample,expected_rom_sha=sha(rom))
    require(live.generation==gen and live.sb2[:14]==w.trainer,'foreign live generation or trainer')
    b=Bound(rp,sp,s[5],s[6],s[7],base64.b64encode(s[-1]).decode(),rom,raw,sample,w)
    q=queue_for(path,b,lease)
    with q._db() as c:
        require(lease(),'profile lease lost');q._meta(c)
        row=c.execute('SELECT metadata,raw,trainer,slot FROM local_binding WHERE id=1').fetchone()
        require(row==(b.metadata,b.raw,w.trainer,w.slot) and q._anchor(c)==w.checkpoint,'no exact certified baseline')
        intent=q._intent(c);proof=q.proof(c)
        require(proof is None and (intent is None or intent[0]=='enqueue'),'competing release intent')
    require(lease(),'profile lease lost')
    return b
