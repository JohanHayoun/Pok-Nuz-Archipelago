"""Safari Ball guard for Connected without Turn-Over (LeafGreen Rev1, 16 MiB).

Beta report: in this profile the Safari Ball action was vanilla, so every Safari
Pokemon could be caught although Connected forbids wild captures. The guard
reuses the Turn-Over profile's refusal sequence (candidate_safari, already
verified natively) and, with the Shiny Clause, the certified shiny check of the
ball guard. Source: native/safari_connected/guard.s (built at 0x08f3f000).
"""
import hashlib, struct
from .candidate_shiny import GUARD_SHA as SHINY_SHA, START as SHINY_START, OPTION as SHINY_OPTION
BASE = 0x08000000
CODE = 0xf3f000
CODE_BYTES = bytes.fromhex('10b56c466b46072293439d46002010490978104a104b00f008f8a54610bc08bc9e46002802d00d48004718470c4a0d490d48007840180078107000210b48018041800b490b4808600b490a20087070473c00f008404002025500f0089d6c01087f3d0202f23b0202f63b020288290202883d02027cf0f308f73b020210e500121800f600')
CODE_SHA = 'd51773cc2dae95a00e0258b44eccc47ef94ee12b06e1b9abdbcb0aa74b8b8d36'
SHINY_ENTRY, REFUSE_ENTRY = 0x08f3f001, 0x08f3f02d
ACTION = 0x252c90
VANILLA_ACTION = 0x08016c9d

def patch(rom, shiny_guard):
    if len(rom) != 0x1000000 or rom[0xbc] != 1 or rom[0x100:0x104] != b'\x05\0\0\0':
        raise ValueError('Nuz Safari (Connected): LeafGreen Rev1, non-Turn-Over only')
    if hashlib.sha256(CODE_BYTES).hexdigest() != CODE_SHA:
        raise ValueError('Nuz Safari (Connected): guard identity')
    if struct.unpack_from('<I', rom, ACTION)[0] != VANILLA_ACTION:
        raise ValueError('Nuz Safari (Connected): Safari action signature')
    if rom[0x16c9c:0x16cb0] != bytes.fromhex('0d4a0e490e4800784018007810700d4800210180'):
        raise ValueError('Nuz Safari (Connected): Safari throw signature')
    if rom[CODE:CODE + len(CODE_BYTES)] != b'\xff' * len(CODE_BYTES):
        raise ValueError('Nuz Safari (Connected): free space')
    end = SHINY_START + len(shiny_guard)
    shiny = (hashlib.sha256(shiny_guard).hexdigest() == SHINY_SHA
             and rom[SHINY_START:SHINY_START + SHINY_OPTION] == shiny_guard[:SHINY_OPTION]
             and rom[SHINY_START + SHINY_OPTION] == 1
             and rom[SHINY_START + SHINY_OPTION + 1:end] == shiny_guard[SHINY_OPTION + 1:])
    out = bytearray(rom)
    out[CODE:CODE + len(CODE_BYTES)] = CODE_BYTES
    struct.pack_into('<I', out, ACTION, SHINY_ENTRY if shiny else REFUSE_ENTRY)
    return bytes(out)
