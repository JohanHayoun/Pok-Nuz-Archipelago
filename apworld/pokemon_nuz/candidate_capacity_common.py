"""Seed-independent reservation hooks, only on the experimental Turn-Over path."""
import hashlib
import struct

def digest(data): return hashlib.sha256(data).hexdigest()
SHOP_SHA='d903aacb5c5322302006b1acde0c7dd22a3c7cc9ffc47de10c6b469c5498c8a3'
AP_SHA='70813f10623b9a90632efcff6094bdec6e4c48ef6d8aaa5198f1bba5f769114a'
HOOKS=((0xa0910,bytes.fromhex('60896188fcf71efe'),0x09031001),
       (0xf01154,bytes.fromhex('004b184701000209'),0x09033001))
REGIONS=((0x1031000,0x1033000),(0x1033000,0x1035000))
# Guard the native AddBagItem prologue and the pre-existing AP gate prologue.
HASHES=((0x9d554,0x9d5a4,'151ab8434619839ff34bc24bd85f5fc5a15992bbcddd30c81a743933fbdb89b5'),
        (0x1020000,0x1020040,'55e7782362cc4429203ec313dd6e43aebc6038530574d4f21ce193b1e5a5c627'))
def patch(rom,shop,ap):
    if len(rom)!=0x2000000 or digest(shop)!=SHOP_SHA or digest(ap)!=AP_SHA:
        raise ValueError('capacity ROM dimensions or binary digest')
    for pos,old,_ in HOOKS:
        if rom[pos:pos+len(old)]!=old: raise ValueError(f'capacity hook {pos:x}')
    for start,end,expected in HASHES:
        if digest(rom[start:end])!=expected: raise ValueError(f'capacity callee {start:x}')
    for (start,end),code in zip(REGIONS,(shop,ap)):
        if not 0<len(code)<=end-start or rom[start:end]!=b'\xff'*(end-start):
            raise ValueError(f'capacity occupied {start:x}')
    out=bytearray(rom)
    for pos,_,target in HOOKS: out[pos:pos+8]=bytes.fromhex('004b1847')+struct.pack('<I',target)
    for (start,_),code in zip(REGIONS,(shop,ap)): out[start:start+len(code)]=code
    return bytes(out)
