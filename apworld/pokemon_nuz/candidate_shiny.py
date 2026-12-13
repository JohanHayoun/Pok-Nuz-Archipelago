"""Connected Shiny Clause, non-Turn-Over only until native rotation refusal is safe."""
import hashlib,struct
GUARD_SHA='44ef014ac444b1290ebd35677db18282085fdd8a43ece86fe3f8d97b12020e29'
OLD=bytes.fromhex('0549096804229143002902d10021034a1047034a10470000602b02022d5f0a08256d0a08')
START=0xf00000
OPTION=0x3c

def patch_shiny(rom,guard):
    if len(rom)!=0x1000000 or rom[0xbc]!=1 or rom[0x100:0x104]!=b'\x05\0\0\0':
        raise ValueError('Nuz shiny profile: LeafGreen Rev1, non-Turn-Over only')
    if hashlib.sha256(guard).hexdigest()!=GUARD_SHA or len(guard)>512 or guard[OPTION]!=0:
        raise ValueError('Nuz shiny guard identity')
    if rom[START:START+len(OLD)]!=OLD or rom[START+len(OLD):START+len(guard)]!=b'\xff'*(len(guard)-len(OLD)):
        raise ValueError('Nuz shiny guard signature or space')
    for i in range(1,13):
        if struct.unpack_from('<I',rom,0x3e74b8+44*i+36)[0]!=0x08f00001:
            raise ValueError('Nuz shiny Ball dispatch')
    out=bytearray(rom);out[START:START+len(guard)]=guard;out[START+OPTION]=1
    return bytes(out)
