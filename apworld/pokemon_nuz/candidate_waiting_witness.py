"""Read-only OFF-mode native reload witness, not a transaction authorizer.
Identity and exclusive sampling must be established by the future adapter.
The effect scope covers storage and audited acquisition fields, not every
possible script-specific state change; never use this alone to acknowledge FIFO.
"""
from dataclasses import dataclass
import struct,hashlib
from .turnover_save_profile import ALPHA11,ZONE61,valid_pointer_triplet,layout_signature
from .turnover_load_witness import select_strict
from .candidate_waiting import Checkpoint,inspect_mon,QueueError

POCKETS=((0x360,120),(0x540,80),(0x680,13),(0x6b4,58),(0x79c,43))
def sha(b):return hashlib.sha256(b).hexdigest()
def u16(b,i):return struct.unpack_from('<H',b,i)[0]
def u32(b,i):return struct.unpack_from('<I',b,i)[0]

@dataclass(frozen=True)
class Sample:
    pointers:tuple
    load_status:int
    generation:int
    count:int
    index:int
    overworld:int
    mailbox:bytes
    sb1:bytes
    sb2:bytes
    party:bytes
    pc:bytes
    first_commit_sha:str|None=None  # set only by guarded live connector capture

@dataclass(frozen=True)
class Witness:
    rom_sha:str
    trainer:bytes
    slot:int
    checkpoint:Checkpoint
    scope:str='storage-acquisition-dex-v2'

def occupied(m):
    if not m[19]&7:return False
    inspect_mon(m if len(m)==100 else m+bytes(20));return True

def scope_for(profile):
    return 'storage-acquisition-dex-zone61-v3' if profile is ZONE61 else 'storage-acquisition-dex-v2'

def valid_zone(record):
    if len(record)!=16:return False
    crc=0
    for b in record[:15]:
        crc^=b
        for _ in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
    packed=int.from_bytes(record[:15],'little')
    return crc==record[15] and all(((packed>>(3*i))&7)<=5 for i in range(40))

def canonical(sb,sb2,party,pc):
    if not (len(sb)==0x3e00 and len(sb2) in (0xf30,0xf40) and len(party)==600 and len(pc)==0x83d0 and pc[0]<14 and sb[0x34]<=6):raise QueueError('snapshot geometry')
    if party!=sb[0x38:0x290]:raise QueueError('live party differs from serialized party')
    for i in range(6):
        if occupied(party[100*i:100*(i+1)])!=(i<sb[0x34]):raise QueueError('party count mismatch')
    for i in range(420):occupied(pc[4+80*i:4+80*(i+1)])
    for off in (0x31d0,0x325c,0x3d18):occupied(sb[off:off+80])
    # The game rekeys on reload: compare decoded bag quantities, money, coins and game stats.
    key=u32(sb2,0xf2c);money=struct.pack('<IH',u32(sb,0x290)^key,u16(sb,0x294)^(key&65535))
    bag=b''.join(struct.pack('<HH',u16(sb,off+4*i),u16(sb,off+4*i+2)^(key&65535)) for off,n in POCKETS for i in range(n))
    stats=b''.join(struct.pack('<I',u32(sb,i)^key) for i in range(0x1450,0x1550,4))
    # Fixed-length fields ensure unambiguous digest; key and dynamic map object
    # cache are not included. Complete raw Flash is hashed separately.
    if len(sb2)==0xf40 and not valid_zone(sb2[0xf30:]):raise QueueError('invalid zone counter record')
    extension=b'' if len(sb2)==0xf30 else b'NZ-ZONE61\0'+sb2[0xf30:]
    return b'NZ-WAIT-WITNESS2\0'+sb2[:0xe]+sb2[0x18:0x100]+sb[0x34:0x38]+party+pc+money+sb[0x296:0x360]+bag+sb[0x1130:0x1450]+stats+sb[0x3168:0x31a8]+sb[0x31d0:0x32ec]+sb[0x3d18:0x3da4]+sb[0x3de8:0x3e00]+extension

def certify(rom,raw,s,*,expected_rom_sha):
    """Strict check for a freshly loaded, stopped OFF session. No emulator I/O."""
    profile=layout_signature(rom)
    if type(rom) is not bytes or type(raw) is not bytes or len(raw)!=131072 or sha(rom)!=expected_rom_sha or profile not in (ALPHA11,ZONE61) or rom[0xf17e00:0xf17e10]!=b'\xff'*16:raise QueueError('wrong ROM/profile')
    if type(s) is not Sample or type(s.pointers) is not tuple or len(s.pointers)!=3 or not valid_pointer_triplet(*s.pointers,profile) or not (s.load_status==1 or (s.load_status==0 and s.first_commit_sha==sha(raw))) or s.overworld!=1 or s.mailbox!=bytes(6):raise QueueError('not a clean native reload')
    if any(type(x) is not bytes or len(x)!=n for x,n in ((s.sb1,0x3e00),(s.sb2,profile.sb2_size),(s.party,600),(s.pc,0x83d0))):raise QueueError('invalid native sample geometry')
    selected=select_strict(raw,profile=profile)
    if selected is None:raise QueueError('invalid native flash')
    slot,gen,sec=selected;sb=b''.join(sec[1:5]);sb2=sec[0];pc=b''.join(sec[5:14]);party=sb[0x38:0x290]
    if gen!=s.generation or s.count!=sb[0x34] or s.count!=s.sb1[0x34] or s.index!=u16(sb,0x3de8) or s.index!=u16(s.sb1,0x3de8):raise QueueError('native generation or index mismatch')
    saved=canonical(sb,sb2,party,pc);live=canonical(s.sb1,s.sb2,s.party,s.pc)
    if saved!=live:raise QueueError('saved and live acquisition fields differ')
    return Witness(expected_rom_sha,sb2[:0xe],slot,Checkpoint(sha(raw),gen,sha(saved)),scope_for(profile))

def adjacent(old_raw,old,new_raw,new):
    """Only adjacent generation with previous slot and tail intact; no rollback."""
    if type(old) is not Witness or type(new) is not Witness or old.scope!=new.scope or old.rom_sha!=new.rom_sha or old.trainer!=new.trainer:return False
    if type(old_raw) is not bytes or type(new_raw) is not bytes or len(old_raw)!=131072 or len(new_raw)!=131072:return False
    if sha(old_raw)!=old.checkpoint.save_sha or sha(new_raw)!=new.checkpoint.save_sha or new.checkpoint.generation!=(old.checkpoint.generation+1)&0xffffffff or old.slot==new.slot:return False
    profile={scope_for(ALPHA11):ALPHA11,scope_for(ZONE61):ZONE61}.get(old.scope)
    if profile is None:return False
    os=select_strict(old_raw,profile=profile);ns=select_strict(new_raw,profile=profile)
    if not os or not ns or os[:2]!=(old.slot,old.checkpoint.generation) or ns[:2]!=(new.slot,new.checkpoint.generation):return False
    a=old.slot*14*4096;b=a+14*4096
    return old_raw[a:b]==new_raw[a:b] and old_raw[28*4096:]==new_raw[28*4096:]
