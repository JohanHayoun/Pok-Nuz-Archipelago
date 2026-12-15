"""Opt-in alpha 11 diagnostic publisher. Not wired to the client or ROM.
Caller must prove identity/session/readiness, runtime address ownership and
serialize client operations. Guarded writes are not a reset/ABA/flash proof.
Never increment saved index here: the native delivery owns acknowledgement.
"""
import struct
if __package__:
    from .turnover_save_profile import ALPHA11, valid_pointer_triplet
    from .nuzlocke_ids import receipt_display
else:
    from turnover_save_profile import ALPHA11, valid_pointer_triplet
    from nuzlocke_ids import receipt_display
BUS='System Bus'
POINTERS=0x03004f58
MAIL=0x0203f714
OWNER=0x0201be00  # candidate only, never use before allocation is proved
INDEX_OFFSET=0x3de8

def _valid_guard(g):
    return (isinstance(g,(tuple,list)) and len(g)==3 and type(g[0]) is int
            and 0<=g[0]<=0xffffffff and isinstance(g[1],bytes) and bool(g[1])
            and isinstance(g[2],str) and bool(g[2]))

async def publish(guarded_read, guarded_write, *, enabled, ready, identity_guards,
                  overworld_guard, items, slot):
    """Adapters mirror BizHawk guarded_read/write minus ctx. items is a frozen
    sequence of (item id, flags, source player). Return 'published' only on
    True from guarded_write. No fallback unguarded write or automatic retry.
    Caller re-reads on next poll after a refusal/uncertain transport result.
    A successful publication is NOT acknowledgement or delivery.
    """
    if type(enabled) is not int or enabled!=1 or ready is not True:
        return 'inactive'
    if (not isinstance(identity_guards,(tuple,list)) or not identity_guards
        or not all(_valid_guard(g) for g in identity_guards)
        or not _valid_guard(overworld_guard) or overworld_guard[1]!=b'\x01'
        or overworld_guard[2]!=BUS or type(slot) is not int or slot<=0
        or not isinstance(items,tuple)):
        return 'invalid'
    guards=[tuple(g) for g in identity_guards]+[tuple(overworld_guard),(OWNER,bytes(4),BUS)]
    p=await guarded_read([(POINTERS,12,BUS)],guards)
    if not isinstance(p,(tuple,list)) or len(p)!=1 or not isinstance(p[0],bytes) or len(p[0])!=12:
        return 'changed'
    sb1,sb2,pc=struct.unpack('<III',p[0])
    if not valid_pointer_triplet(sb1,sb2,pc,ALPHA11):return 'invalid'
    guards=guards+[(POINTERS,p[0],BUS)]
    index_addr=sb1+INDEX_OFFSET
    snap=await guarded_read([(index_addr,2,BUS),(MAIL,6,BUS)],guards)
    if (not isinstance(snap,(tuple,list)) or len(snap)!=2
        or any(not isinstance(v,bytes) or len(v)!=n for v,n in zip(snap,(2,6)))):
        return 'changed'
    idx=int.from_bytes(snap[0],'little')
    if snap[1][4]!=0:return 'pending'
    if idx>=len(items):return 'empty'
    if idx==65535:return 'overflow'
    item=items[idx]
    if (not isinstance(item,tuple) or len(item)!=3 or any(type(v) is not int for v in item)
        or not 0<=item[0]<=65535 or item[1]<0 or item[2]<0):return 'invalid'  # player 0 = server (/send, start inventory)
    code,flags,player=item
    # Verify the exact snapshot again in the same guarded-write request.
    # Publish ready LAST. No writes to saved index or DeathLink bytes.
    write=[(MAIL,struct.pack('<HH',code,idx+1),BUS),
           (MAIL+5,bytes([receipt_display(code,flags,player,slot)]),BUS),
           (MAIL+4,b'\x01',BUS)]
    ok=await guarded_write(write,guards+[(index_addr,snap[0],BUS),(MAIL,snap[1],BUS)])
    return 'published' if ok is True else 'changed'
