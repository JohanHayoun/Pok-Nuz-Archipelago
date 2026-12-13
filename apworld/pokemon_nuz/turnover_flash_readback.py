"""Conservative, read-only host diagnostic for a complete FRLG save slot.
Never writes a save or selects a game-load slot. An expected full snapshot
must come from the trusted, locked native save session (after serialization).
A caller must independently verify game slot selection and terminal I/O.
Partial writes and ambiguous generations are intentionally not certified.
Format: pret/pokefirered src/save.c, include/save.h; sector sizes confirmed
by turnover_save_audit.py on target ROM. Not a native flash driver.
"""
from struct import unpack_from, iter_unpack
from .turnover_tracker import decode_snapshot, PC_MIN
from .turnover_save_profile import AP_BASE, known
SIZES=AP_BASE.sizes
SECTOR=4096
SIGNATURE=0x08012025

def checksum(data):
    if len(data)%4: raise ValueError('unaligned data')
    total=sum(x[0] for x in iter_unpack('<I',data))&0xffffffff
    return ((total>>16)+total)&0xffff

def read_slot(flash, slot, generation, *, profile=AP_BASE):
    if not known(profile): return None
    if not isinstance(flash,bytes) or len(flash)!=32*SECTOR or type(slot) is not int or slot not in (0,1) or type(generation) is not int or not 0<=generation<=0xffffffff or generation%2!=slot:
        return None
    found={}
    for i in range(14):
        offset=(slot*14+i)*SECTOR
        block=flash[offset:offset+SECTOR]
        sid,crc,signature,counter=unpack_from('<HHII',block,0xff4)
        if sid>=14 or sid in found or signature!=SIGNATURE or counter!=generation:
            return None
        data=block[:profile.sizes[sid]]
        if checksum(data)!=crc: return None
        found[sid]=data
    return tuple(found[i] for i in range(14))

def coherent_snapshot(sectors, *, profile=AP_BASE):
    if not known(profile): return None
    if not isinstance(sectors,tuple) or len(sectors)!=14 or any(not isinstance(s,bytes) or len(s)!=size for s,size in zip(sectors,profile.sizes)):
        return None
    block1=b''.join(sectors[1:5]); pc=b''.join(sectors[5:14])
    count=block1[0x34]; party=block1[0x38:0x38+600]; ledger=pc[0x834d:0x834d+117]
    rows=decode_snapshot(PC_MIN,count,party,ledger)
    if rows is None: return None
    return {'count':count,'rows':rows,'ap_index':unpack_from('<H',block1,0x3de8)[0]}

def verify_full(flash,slot,generation,expected, *, profile=AP_BASE):
    """Strict equality of all 14 serialized data payloads, plus coherence.
    No proof of power-loss safety, actual slot choice, or emulator flush.
    """
    summary=coherent_snapshot(expected,profile=profile)
    if summary is None: return None
    actual=read_slot(flash,slot,generation,profile=profile)
    if actual is None or actual!=expected: return None
    return summary
