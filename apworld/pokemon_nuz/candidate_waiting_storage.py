"""Read-only destination proposal for known LeafGreen Rev1 PC layout.
Requires authenticated, exclusive snapshots, mode non-Turn-Over only.
This does not emulate GiveMonToPlayer or write storage; native adapter must
revalidate and perform the actual insertion, then certify saved effects.
"""
from dataclasses import dataclass
from .candidate_waiting import QueueError,inspect_mon,digest
PC_BYTES=0x83d0
BOXES=14
SLOTS=30
BOX_BYTES=80

@dataclass(frozen=True)
class Destination:
    kind:str
    box:int|None
    slot:int|None
    snapshot_sha:str

def plan(party,count,pc,*,incoming=None,turnover=False):
    if turnover is not False:raise QueueError('never deposit evicted Turn-Over Pokemon')
    if type(party) is not bytes or len(party)!=600 or type(count) is not int or not 0<=count<=6 or type(pc) is not bytes or len(pc)!=PC_BYTES or pc[0]>=BOXES:
        raise QueueError('invalid storage snapshot')
    candidate=None if incoming is None else inspect_mon(incoming)['pid_ot']
    def occupied(mon):
        if not mon[19]&7:return False
        info=inspect_mon(mon if len(mon)==100 else mon+bytes(20))
        if candidate is not None and info['pid_ot']==candidate:raise QueueError('incoming identity already in storage; reconcile first')
        return True
    for i in range(6):
        if occupied(party[i*100:(i+1)*100])!=(i<count):raise QueueError('party count mismatch')
    free=None
    # Proposal order starts in the selected box, then wraps. No claims about
    # original game deposit algorithm; adapter must enforce native destination.
    for i in range(BOXES):
        box=(pc[0]+i)%BOXES
        for slot in range(SLOTS):
            at=4+BOX_BYTES*(box*SLOTS+slot)
            if not occupied(pc[at:at+BOX_BYTES]) and free is None:free=(box,slot)
    witness=digest(bytes([count])+party+pc)
    if count<6:return Destination('party',None,count,witness)
    if free is not None:return Destination('box',*free,witness)
    return Destination('full',None,None,witness)
