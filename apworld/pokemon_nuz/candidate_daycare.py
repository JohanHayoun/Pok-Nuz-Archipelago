"""Lock all three daycare entrances in the active Turn-Over candidate only.
No external resources or compiler required by the patch client. All checks
precede edits. Preserve the native egg-hatching path; no migration of saves.
"""
import struct
SITES=((0x3c7520,0x081c5e9a),(0x3c86b0,0x08179c15),(0x3c04f4,0x0816fe2d))
NPC_SIGNATURE=bytes.fromhex('258701210d800200060106e8')
COMPAT_SIGNATURE=bytes.fromhex('f0b557464e464546')
STEP_SIGNATURE=bytes.fromhex('00f020f9')
DEST=0x102f400
TEXT='daycare is disabled.'

def encode(s):
    return bytes(0 if x==' ' else 0xfe if x=='\n' else 0xad if x=='.' else 0xd5+ord(x)-97 for x in s)+b'\xff'

def lock_daycare(rom):
    if len(rom)!=0x2000000 or rom[0xf17e00:0xf17e10]!=struct.pack('<IIII',1,1,2,0x0201be00):
        raise ValueError('Nuz daycare requires active candidate v1')
    for off,ptr in SITES:
        if rom[off:off+4]!=struct.pack('<I',ptr) or rom[ptr-0x8000000:ptr-0x8000000+len(NPC_SIGNATURE)]!=NPC_SIGNATURE:
            raise ValueError('Nuz daycare NPC signature')
    if rom[0x47384:0x4738c]!=COMPAT_SIGNATURE or rom[0x47140:0x47144]!=STEP_SIGNATURE:
        raise ValueError('Nuz daycare reproduction signature')
    text=DEST+16;msg=encode(TEXT)
    script=b'\x69\x0f\x00'+struct.pack('<I',0x08000000+text)+b'\x09\x04\x6b\x02'
    if rom[DEST:text+len(msg)]!=b'\xff'*(text+len(msg)-DEST):
        raise ValueError('Nuz daycare storage overlap')
    out=bytearray(rom)
    out[0x47384:0x47388]=bytes.fromhex('00207047')
    out[DEST:DEST+len(script)]=script;out[text:text+len(msg)]=msg
    for off,_ in SITES:struct.pack_into('<I',out,off,0x08000000+DEST)
    return bytes(out)
