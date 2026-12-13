"""Explicit layout profiles. These are geometry checks, not ROM authentication.
The AP base and alpha 11 network patch share pointer bases but not relocation
mask or SaveBlock1 size. Never infer the profile from a save or pointer alone.
"""
from dataclasses import dataclass
from struct import unpack_from

@dataclass(frozen=True)
class SaveProfile:
    name: str
    mask: int
    sb1_size: int
    sector4: int
    sb2_size: int=0xf30
    @property
    def sizes(self):
        return (self.sb2_size,0xf80,0xf80,0xf80,self.sector4)+(0xf80,)*8+(0x7d0,)
    @property
    def offsets(self):
        return tuple(d for d in range(0,128,4) if not d & ~self.mask)

AP_BASE=SaveProfile('ap_base_rev1',0x7c,0x3dec,0xf6c)
ALPHA11=SaveProfile('alpha11_network_rev1',0x6c,0x3e00,0xf80)
ZONE61=SaveProfile('zone61_network_rev1',0x6c,0x3e00,0xf80,0xf40)
PROFILES=(AP_BASE,ALPHA11,ZONE61)
SB1,SB2,PC=0x0202554c,0x0202459c,0x020293b8

def known(profile):
    return any(profile is p for p in PROFILES)

def valid_pointer_triplet(a,b,c,profile):
    return (known(profile) and all(type(x) is int for x in (a,b,c)) and
            b-SB2 in profile.offsets and a==SB1+b-SB2 and c==PC+b-SB2)

def layout_signature(rom):
    """Only a structural signature, not seed/ROM identity or authenticity."""
    if not isinstance(rom,bytes) or len(rom)!=0x1000000:return None
    if rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1:return None
    if tuple(unpack_from('<I',rom,o)[0] for o in range(0x4cf74,0x4cf8c,4))!=(0x03004f58,0x03004f5c,SB2,SB1,0x03004f60,PC):return None
    for p in PROFILES:
        if (all(unpack_from('<I',rom,o)[0]==p.sb1_size for o in (396,2505652,315480)) and
            unpack_from('<I',rom,315496)[0]==0x02004d1c+(p.sb1_size-0x3dec)+(p.sb2_size-0xf30) and
            unpack_from('<H',rom,315210)[0]==0x2100+p.mask and
            tuple(unpack_from('<HH',rom,0x425e2c+4*i) for i in range(14))==tuple(zip((0,0,0xf80,0x1f00,0x2e80,0,0xf80,0x1f00,0x2e80,0x3e00,0x4d80,0x5d00,0x6c80,0x7c00),p.sizes))):
            if p is ZONE61 and (unpack_from('<I',rom,315484)[0]!=0x02000f40 or rom[315312:315318]!=bytes.fromhex('f42000018146')):continue
            return p
    return None
