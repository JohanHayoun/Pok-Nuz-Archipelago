"""Read-only host diagnostic for establishing a *candidate* load witness.
Native selector uses a valid-sector bitmask, last observed valid counter and
parity, with a special UINT32_MAX -> 0 case. We accept only a stricter subset:
each signed slot must contain exactly 14 unique checksum-valid sectors of one
counter matching its physical parity. Reject all damaged/ambiguous signed
slots, rather than pretending the native game necessarily rejects them.
No native flash I/O, no C witness injection, no proof of emulator flush.
Caller must sample after LoadSerializedGame, under a proven guard.
"""
from struct import unpack_from
from .turnover_flash_readback import SECTOR, SIGNATURE, read_slot, coherent_snapshot
from .turnover_tracker import LEDGER_OFFSET, LEDGER_SIZE
from .turnover_save_profile import AP_BASE, ALPHA11, ZONE61, known


def select_strict(flash, *, profile=AP_BASE):
    if not known(profile):return None
    if type(flash) is not bytes or len(flash) != 32*SECTOR:
        return None
    candidates = []
    for slot in (0, 1):
        start = slot*14*SECTOR
        headers = [unpack_from('<HHII', flash, start+i*SECTOR+0xff4) for i in range(14)]
        signed = [h for h in headers if h[2] == SIGNATURE]
        if not signed:
            # Native treats any unsigned slot as empty; stricter host check
            # rejects interrupted writes and unknown data instead.
            if flash[start:start+14*SECTOR] != b'\xff'*(14*SECTOR):
                return None
            continue
        if len(signed) != 14 or len({h[3] for h in signed}) != 1:
            return None
        generation = signed[0][3]
        sectors = read_slot(flash, slot, generation,profile=profile)
        if sectors is None:
            return None
        candidates.append((slot, generation, sectors))
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    a,b=candidates
    if {a[1],b[1]} == {0,0xffffffff}:
        return a if a[1]==0 else b
    return max(candidates,key=lambda x:x[1])


def verify_loaded(flash, *, native_status, native_generation, count, party, ledger, ap_index, profile=AP_BASE, alpha_extension=None):
    """Return selected slot and summary only when the observed live fields
    match it byte-for-byte. Status 1 is necessary, never sufficient.
    Caller must independently guarantee same ROM/session, sample timing,
    stable memory and native flash read provenance; this function is not a
    native hook, nor an authorization to turn on Team Turn-Over.
    """
    if (type(native_status) is not int or native_status != 1 or
        type(native_generation) is not int or not 0<=native_generation<=0xffffffff or
        type(count) is not int or not 0<=count<=6 or
        type(party) is not bytes or len(party)!=600 or
        type(ledger) is not bytes or len(ledger)!=LEDGER_SIZE or
        type(ap_index) is not int or not 0<=ap_index<=65535):
        return None
    # Historical witness has no zone-counter parameter: fail closed.
    if profile is ZONE61:return None
    if profile is ALPHA11:
        if type(alpha_extension) is not bytes or len(alpha_extension)!=20:return None
    elif alpha_extension is not None:return None
    selected=select_strict(flash,profile=profile)
    if selected is None: return None
    slot,generation,sectors=selected
    if generation!=native_generation:return None
    summary=coherent_snapshot(sectors,profile=profile)
    if summary is None:return None
    sb1=b''.join(sectors[1:5]);pc=b''.join(sectors[5:14])
    if (count!=summary['count'] or ap_index!=summary['ap_index'] or
        party!=sb1[0x38:0x38+600] or ledger!=pc[LEDGER_OFFSET:LEDGER_OFFSET+LEDGER_SIZE]):
        return None
    if profile is ALPHA11 and sb1[0x3dec:0x3e00]!=alpha_extension:return None
    return dict(summary,slot=slot,generation=generation,profile=profile.name)
