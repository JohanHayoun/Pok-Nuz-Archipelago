"""Read-only BizHawk 2.11.1 SaveRAM adapter (Test11 observed format).
This selects a candidate, not an authorization. The caller must certify the
live native witness, ROM identity, session, lease and journal lineage as before.
Never writes, renames, restores, or selects a .bak file.
"""
from pathlib import Path
from .turnover_load_witness import select_strict
from .turnover_save_profile import ALPHA11
from .candidate_waiting import QueueError

FLASH_SIZE=0x20000
TRAILER=b'\xff'*16
MODE='bizhawk-2.11.1-gba-test11'

def normalize(data,profile=ALPHA11):
    if type(data) is not bytes or len(data)!=FLASH_SIZE+16 or data[FLASH_SIZE:]!=TRAILER:
        raise QueueError('unrecognized BizHawk SaveRAM format')
    raw=data[:FLASH_SIZE]
    if select_strict(raw,profile=profile) is None:
        raise QueueError('invalid native SaveRAM sectors')
    return raw

def select(primary,auto,profile=ALPHA11):
    a=normalize(primary,profile)
    if auto is None:return a
    b=normalize(auto,profile)
    if a==b:return a
    sa,ga,ca=select_strict(a,profile=profile)
    sb,gb,cb=select_strict(b,profile=profile)
    if ca[0][:0xe]!=cb[0][:0xe]:raise QueueError('different native trainers')
    delta=(gb-ga)&0xffffffff
    if delta in (0,0x80000000):raise QueueError('ambiguous SaveRAM generations')
    old,new,slot,gap=(a,b,sa,delta) if delta<0x80000000 else (b,a,sb,(-delta)&0xffffffff)
    if gap==1 and old[slot*14*4096:(slot+1)*14*4096]!=new[slot*14*4096:(slot+1)*14*4096]:
        raise QueueError('adjacent SaveRAM previous slot differs')
    # The primary may be many saves behind during a running session. This is
    # only a candidate, not proof of ancestry: existing checkpoint/certify
    # gates still apply, including strict adjacency to the journal checkpoint.
    return new

def read_pair(path,stable_file,profile=ALPHA11):
    p=Path(path)
    if not p.name.endswith('.SaveRAM') or p.name.endswith('.AutoSaveRAM.SaveRAM'):
        raise QueueError('configure the primary SaveRAM path only')
    ap=p.with_name(p.name[:-len('.SaveRAM')]+'.AutoSaveRAM.SaveRAM')
    def read():
        a=stable_file(p,FLASH_SIZE+16)
        # lexists also detects a broken symlink, which stable_file must reject.
        import os
        b=stable_file(ap,FLASH_SIZE+16) if os.path.lexists(ap) else None
        return a,b
    first=read();second=read()
    if first!=second:raise QueueError('SaveRAM pair changed during read')
    return select(*first,profile=profile)
