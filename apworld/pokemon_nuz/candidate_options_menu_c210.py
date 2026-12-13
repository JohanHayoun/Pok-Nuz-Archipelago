"""C210: compact native options menu, LeafGreen Rev1. Applies only to generated ROMs."""
import hashlib
import pkgutil
BASE = 0x800000
CODE_SHA = 'f4a12920be822d936edc311d71b7740e93c3c84b12a84fd135b1c31454e1e217'
CHANGES = [(208, 'ffffffffffffffff', '004b18474f008008'), (569408, '00f0c4fb', '75f746f8'), (569428, '00f0bafb', '75f73cf8'), (569448, '00f0b0fb', '75f732f8'), (569468, '00f0a6fb', '75f728f8'), (570518, '00f099f9', '74f71bfe'), (216, 'ffffffffffffffff', '004b18477b008008'), (569490, '01f063f8', '75f721f8'), (570498, '00f06bfe', '74f729fe'), (224, 'ffffffffffffffff', '004b184795008008'), (570370, '00f0a7f8', '74f76dfe'), (232, 'ffffffffffffffff', '004b18470d018008'), (570694, '00f035fb', '74f7cffd'), (240, 'ffffffffffffffff', '004b18471b018008'), (569148, 'e5f7d8fc', '75f7d8f8'), (248, 'ffffffffffffffff', '004b184767008008'), (571380, '01386843', '74f780fc'), (4026412, '8d1244089a124408a7124408ba124408', '8d124408a7124408ba124408c9124408'), (573636, '042c', '032c'), (4026432, 'da124408e0124408ec124408fa124408', 'da124408e0124408fa12440805134408'), (573704, '042c', '032c'), (4026452, '10134408', '5e134408'), (573772, '062c', '002c')]
GUARDS = [(568748, 573852, 'ee2d122a4d4a83940ec157ca465a1c86b4adeebc8193990da247d9c587035237'), (4026348, 4026672, '1648c3bd83502dd0c6b663e85aef520e20bfafbd5a598560a6928e067563391b')]

def patch(rom):
    if len(rom) not in (0x1000000,0x2000000) or rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1 or rom[0x100:0x104]!=b'\x05\0\0\0':
        raise ValueError('Nuz C210 menu: LeafGreen Rev1 only')
    code=pkgutil.get_data(__package__, 'candidate_assets/menu_c210.bin')
    if hashlib.sha256(code).hexdigest()!=CODE_SHA or len(code)>512 or rom[BASE:BASE+len(code)]!=b'\xff'*len(code):
        raise ValueError('Nuz C210 menu: payload or allocation signature')
    for a,b,h in GUARDS:
        if hashlib.sha256(rom[a:b]).hexdigest()!=h:raise ValueError(f'Nuz C210 menu: native signature {a:x}')
    out=bytearray(rom)
    for off,old,new in CHANGES:
        old,new=bytes.fromhex(old),bytes.fromhex(new)
        if rom[off:off+len(old)]!=old:raise ValueError(f'Nuz C210 menu: site {off:x}')
        out[off:off+len(new)]=new
    out[BASE:BASE+len(code)]=code
    return bytes(out)
