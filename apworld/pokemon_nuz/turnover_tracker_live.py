"""Read-only candidate transport. No hook in the APworld, no live server tests.
A caller must prove ROM/seed/slot/readiness and own the guard contracts before
calling. ROM identity guards and runtime guard are supplied by that caller;
the actual guard address is not allocated. No Set/Get of durable team state.
"""
from .turnover_tracker import tracker_packet, PC_MIN, PARTY_ADDRESS, COUNT_ADDRESS, LEDGER_OFFSET, LEDGER_SIZE
import struct
from .turnover_save_profile import AP_BASE, valid_pointer_triplet, known
SB1,SB2,PC=0x0202554c,0x0202459c,PC_MIN
POINTERS=0x03004f58
BUS='System Bus'
def valid_pointers(raw, *, profile=AP_BASE):
    if not isinstance(raw,bytes) or len(raw)!=12:return False
    a,b,c=struct.unpack('<III',raw)
    return valid_pointer_triplet(a,b,c,profile)

async def sample(read, guarded_read, identity_guards, idle_guard, *, profile=AP_BASE):
    """The two adapters have the signatures of the original client's helpers
    minus ctx. The idle guard must be a verified native transaction owner word.
    Guarded reads alone cannot prove atomicity against ABA or arbitrary writes.
    """
    if not known(profile) or not identity_guards or not idle_guard:return None
    if (len(idle_guard)!=3 or type(idle_guard[0]) is not int or
        idle_guard[0]%4 or idle_guard[1]!=bytes(4) or idle_guard[2]!=BUS or
        not (0x02000000<=idle_guard[0]<=0x0203fffc or 0x03000000<=idle_guard[0]<=0x03007ffc)):
        return None
    p=await guarded_read([(POINTERS,12,BUS)],list(identity_guards)+[idle_guard])
    if p is None or len(p)!=1 or not valid_pointers(p[0],profile=profile):return None
    ptr=struct.unpack('<III',p[0])[2]
    guards=list(identity_guards)+[idle_guard,(POINTERS,p[0],BUS)]
    requests=[(COUNT_ADDRESS,1,BUS),(PARTY_ADDRESS,600,BUS),(ptr+LEDGER_OFFSET,LEDGER_SIZE,BUS)]
    snapshots=[]
    for _ in range(2):
        data=await guarded_read(requests,guards)
        if data is None or len(data)!=3 or any(not isinstance(x,bytes) or len(x)!=n for x,(_,n,_) in zip(data,requests)):return None
        snapshots.append((ptr,data[0][0],data[1],data[2]))
    return tuple(snapshots)

async def packet(read, guarded_read, *, enabled, ready, identity_guards, idle_guard, profile=AP_BASE):
    if type(enabled) is int and enabled==0:return tracker_packet(0,None,None)
    if type(enabled) is not int or enabled!=1 or ready is not True:return tracker_packet(1,None,None)
    pair=await sample(read,guarded_read,identity_guards,idle_guard,profile=profile)
    return tracker_packet(1,*(pair or (None,None)))

def bounce(team,slot,seed,payload):
    """Live-only message addressed to slot. Receiver also checks team and seed.
    Transport isn't authenticated against a malicious AP participant.
    """
    if type(team) is not int or team<0 or type(slot) is not int or slot<=0 or not isinstance(seed,str) or not seed:raise ValueError('invalid room identity')
    return {'cmd':'Bounce','slots':[slot],'data':{'type':'NuzlockeTurnoverV1','team':team,'slot':slot,'seed':seed,'packet':payload}}
