"""Experimental native autosave; only exact C224 LeafGreen Rev1 field ABI."""
import hashlib,struct
from .nuzlocke_ids import ZONE_NAMES
CODE=0x810000; CONFIG=0x810800; HOOK=0x7024c
OFF=bytes.fromhex('004b18471990f008'); ON=bytes.fromhex('004b184755f00309')
NEW=bytes.fromhex('004b184701008108')
CODE_SHA='038fc3b4bf156417cd557866cff3e8dc95e52450495afbb80ebea35bfca4aebc'

def encode(mode,addresses):
    if mode not in range(4):raise ValueError('invalid auto_save')
    m=bytearray(462)
    for a in addresses:
        if a is None:continue
        if 0<=a<2304:idx,bit=divmod(a,8)
        elif 0x5000<=a<0x5000+416:idx,bit=divmod(a-0x5000,8);idx+=288
        elif 0x6000<=a<0x6000+96:idx,bit=divmod(a-0x6000,6);idx=340+4*idx;bit+=2
        elif 32768<=a<32768+len(ZONE_NAMES):idx,bit=divmod(a-32768,8);idx+=404
        elif 0x5200<=a<0x5200+384:idx,bit=divmod(a-0x5200,8);idx+=414
        else:raise ValueError(f'C228 unknown check address {a}')
        m[idx]|=1<<bit
    return bytes([mode])+m

def patch(rom,code,config):
    if len(config)!=463 or config[0]>3:raise ValueError('C228 configuration')
    if not config[0]:return rom
    if hashlib.sha256(code).hexdigest()!=CODE_SHA or len(code)>0x800:raise ValueError('C228 code identity')
    if rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1 or len(rom) not in (0x1000000,0x2000000):raise ValueError('C228 ROM ABI')
    turn=len(rom)==0x2000000;old=ON if turn else OFF
    if rom[HOOK:HOOK+8]!=old or rom[CODE:CODE+0x1000]!=b'\xff'*0x1000:raise ValueError('C228 hook or reserved space')
    raw=struct.pack('<IIBBBB',0x53415a4e,struct.unpack_from('<I',old,4)[0],config[0],turn,1,0)+config[1:]
    r=bytearray(rom);r[CODE:CODE+len(code)]=code;r[CONFIG:CONFIG+len(raw)]=raw;r[HOOK:HOOK+8]=NEW
    return bytes(r)

def field_guards(rom):
    """Keep exact legacy hook or authenticate the new code and config."""
    hook=rom[HOOK:HOOK+8]
    if hook==OFF:return ((HOOK,OFF,'ROM'),)
    if hook!=NEW:raise ValueError('C228 unsupported field hook')
    import pkgutil
    code=pkgutil.get_data(__package__,'candidate_autosave_c228.bin')
    raw=rom[CONFIG:CONFIG+474]
    if (hashlib.sha256(code).hexdigest()!=CODE_SHA or rom[CODE:CODE+len(code)]!=code or len(raw)!=474 or raw[:8]!=b'NZAS'+OFF[4:] or raw[8] not in (1,2,3) or raw[9:12]!=b'\0\1\0'):
        raise ValueError('C228 unrecognized autosave wrapper')
    return ((HOOK,NEW,'ROM'),(CODE,code,'ROM'),(CONFIG,raw,'ROM'))


def slot_field_guards(mode,addresses):
    import pkgutil
    if mode not in (1,2,3):raise ValueError('invalid enabled mode')
    code=pkgutil.get_data(__package__,'candidate_autosave_c228.bin')
    if hashlib.sha256(code).hexdigest()!=CODE_SHA:raise ValueError('C228 code identity')
    raw=struct.pack('<IIBBBB',0x53415a4e,struct.unpack_from('<I',OFF,4)[0],mode,0,1,0)+encode(mode,addresses)[1:]
    return ((HOOK,NEW,'ROM'),(CODE,code,'ROM'),(CONFIG,raw,'ROM'))
