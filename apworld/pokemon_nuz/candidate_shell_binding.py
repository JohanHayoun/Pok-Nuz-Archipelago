"""Explicit native queue ABI binding. No emulator or save ownership inferred.
Only the existing guarded C21 payloads in the C23 native candidate are
accepted. The caller must independently verify loaded-ROM HASH, file/session
ownership and a fresh native baseline. No runtime watcher is enabled here.
"""
import hashlib,struct
from .candidate_waiting import QueueError
from .candidate_shell_rom_guards import heap_guards
from .candidate_shedinja_off_queue import ADMISSION, RELEASE, HEAP_SITES, MESSAGES
from .turnover_save_profile import layout_signature,ALPHA11,ZONE61

def verify_rom(rom,expected_sha):
    if type(rom) is not bytes or hashlib.sha256(rom).hexdigest()!=expected_sha or layout_signature(rom) not in (ALPHA11,ZONE61):
        raise QueueError('unbound ROM or geometry')
    heap_guards(rom)
    from .candidate_autosave_c228 import field_guards
    try:field_guards(rom)
    except ValueError as exc:raise QueueError(str(exc)) from exc
    if (rom[0xf17e00:0xf17e10]!=b'\xff'*16 or any(rom[0x47986c:0x47986c+772]) or
        rom[0xf18000:0xf19000]!=ADMISSION+b'\xff'*(4096-len(ADMISSION)) or
        rom[0xf09000:0xf09000+len(RELEASE)]!=RELEASE or
        any(rom[o:o+len(x)]!=x for o,x in MESSAGES) or
        any(rom[o:o+2]!=b'\xdf\x21' for _,o in HEAP_SITES)):
        raise QueueError('native queue ABI not installed or unsupported')
    return expected_sha
