"""OFF lab adapter for accepted native shell. Uses the existing FIFO, never a
second Pokemon queue. Caller owns exclusive stopped native session and verified
baseline; this is NOT a production client or authorization for personal saves.
"""
from dataclasses import dataclass
import json,struct
from .candidate_waiting import QueueError,inspect_mon
from .candidate_waiting_witness import certify,canonical,sha,u32,adjacent
from .candidate_waiting_protocol import fnv,plan
from .turnover_save_profile import layout_signature,valid_pointer_triplet
ST=0x0201bf00; TASKS=0x03004fe0; BUS='System Bus'; MAIL=0x0203f714
from .candidate_shell_binding import verify_rom
from .candidate_shell_rom_guards import heap_guards
from .candidate_strict_transport import strict_request
@dataclass(frozen=True)
class Prepared:
    rom_sha:str
    source:str
    packet:bytes
    checkpoint:object
    expected:str
    task:int
    guards:tuple

def require(ok,msg):
    if not ok:raise QueueError(msg)

def prepare(rom,raw,base,live_raw,live,packet,tasks,*,expected_rom_sha,exclusive,fresh_verified):
    verify_rom(rom,expected_rom_sha)
    require(exclusive is True and fresh_verified is True,'exclusive native baseline required')
    w=certify(rom,raw,base,expected_rom_sha=expected_rom_sha)
    profile=layout_signature(rom)
    require(len(live.sb2)==len(base.sb2)==profile.sb2_size,'mixed save geometry')
    require(base.sb2[0xf30:]==live.sb2[0xf30:],'zone counters changed since baseline')
    require(raw==live_raw and live.generation==base.generation and live.sb2[:14]==w.trainer,'baseline or trainer changed')
    require(valid_pointer_triplet(*live.pointers,profile) and live.overworld==0 and len(live.mailbox)==6 and live.mailbox[4]==0 and base.index<=live.index<=65535,'not isolated evolution')
    require(type(packet) is bytes and len(packet)==140 and packet[132:]==bytes(8),'packet geometry/authorization')
    ready,magic,gen,idx,slot,pid,ot=struct.unpack_from('<7I',packet)
    require((ready,magic,gen,idx)==(1,0x3153574e,live.generation,live.index) and 0<=slot<live.count<=6 and u32(packet,128)==fnv(packet[4:128]),'packet header or CRC')
    require(type(tasks) is bytes and len(tasks)==640,'task geometry')
    matches=[i for i in range(16) if tasks[40*i+4] and struct.unpack_from('<HH',tasks,40*i+10)==(301,302)]
    require(len(matches)==1,'ambiguous evolution task');i=matches[0];t=tasks[40*i:40*i+40]
    require(struct.unpack_from('<HH',t,28)==(slot,4),'choice not accepted or source slot changed')
    source=struct.pack('<II',pid,ot);m=packet[28:128];src=live.party[100*slot:100*(slot+1)]
    require(src[:8]==source and inspect_mon(src)['species']==302,'source not evolved Ninjask')
    # This pilot supports a source present in the last save; no invented
    # reconstruction of an unsaved catch, migration, or a foreign source.
    old=[base.party[100*j:100*(j+1)] for j in range(base.count) if base.party[100*j:100*j+8]==source]
    require(len(old)==1 and inspect_mon(old[0])['species']==301,'source not anchored as Ningale')
    info=inspect_mon(m);newpid=u32(m,0)
    require(info['species']==303 and not info['egg'] and info['held']==0 and m[4:8]==source[4:] and newpid!=pid and newpid%600==pid%600 and ((newpid^(newpid>>16)^pid^(pid>>16))&65535)==0,'invalid native shell identity')
    require(plan(live.party,live.count,live.pc,incoming=m).kind=='full','storage not full')
    for off in (0x31d0,0x325c,0x3d18):require(not(live.sb1[off+19]&7 and live.sb1[off:off+8]==m[:8]),'duplicate in daycare')
    sb=bytearray(live.sb1);sb[0x34]=live.count;sb[0x38:0x290]=live.party;key=u32(live.sb2,0xf2c);stat=u32(sb,0x1450)^key
    require(stat<0xffffff,'save counter outside proven range');struct.pack_into('<I',sb,0x1450,(stat+1)^key)
    expected=sha(canonical(bytes(sb),live.sb2,live.party,live.pc))
    token='native:shedinja:'+w.checkpoint.save_sha+':'+source.hex()
    s1,s2,pc=live.pointers
    gs=[(0x40e944,rom[0x40e944:0x40e954],'ROM'),(0xf17e00,b'\xff'*16,'ROM'),(0xf18000,rom[0xf18000:0xf18010],'ROM'),(0x7024c,rom[0x7024c:0x70254],'ROM'),*heap_guards(rom),(0x03000a38,struct.pack('<II',0x02000000,0x1be00),BUS),(0x03004f58,struct.pack('<III',s1,s2,pc),BUS),(0x030052e0,struct.pack('<I',live.generation),BUS),(0x03003078,bytes([live.overworld]),BUS),(MAIL,live.mailbox,BUS),(ST,packet,BUS),(TASKS+40*i,t,BUS),(0x02024298,live.party,BUS),(0x0202403d,bytes([live.count]),BUS),(pc,live.pc,BUS)]
    # Guard the same semantic windows as the verified save-effect witness.
    for a,b in ((0x290,0x848),(0x1130,0x1550),(0x3168,0x31a8),(0x31d0,0x32ec),(0x3d18,0x3da4),(0x3de8,0x3e00)):
        gs.append((s1+a,live.sb1[a:b],BUS))
    for a,b in ((0,0x100),(0xf2c,len(live.sb2))):gs.append((s2+a,live.sb2[a:b],BUS))
    require(sum(4*((len(v)+2)//3)+120 for _,v,_ in gs)<65536,'connector budget')
    return Prepared(expected_rom_sha,token,packet,w.checkpoint,expected,i,tuple(gs))

def stage(q,p):
    require(json.loads(q.identity)[3]==p.rom_sha,'foreign queue')
    # Existing FIFO transaction, no separate queue. Refuse previously resolved
    # sources and competing payloads before any RAM write.
    prior=q.pending()
    old=q.lookup(p.source)
    require(old is None or old.state=='staged' and prior and prior[1]==old,'already resolved source')
    require(all(r.mon[:8]!=p.packet[28:36] for r in q.waiting()),'duplicate queued identity')
    r=q.stage_enqueue(p.source,p.packet[28:128],p.checkpoint,p.expected,storage_full=True)
    require(q.pending()==('enqueue',r,p.checkpoint,p.expected),'journal stage not current')
    return r

async def authorize(q,p,bh,ctx):
    require(json.loads(q.identity)[3]==p.rom_sha,'foreign queue')
    pending=q.pending()
    require(pending is not None and pending[0]=='enqueue' and pending[1].source==p.source and pending[1].mon==p.packet[28:128] and pending[2:]==(p.checkpoint,p.expected),'no exact durable intent')
    streams=ctx.streams;require(streams is not None,'connector disconnected')
    # Native validates digest and magic before exit. Magic last; ambiguous
    # transport never implies commit and must be reconciled after reload.
    ok=await strict_request(bh,ctx,list(p.guards),[(ST+132,p.packet[128:132],BUS),(ST+136,struct.pack('<I',0x41434b31),BUS)],write=True)
    require(ctx.streams is streams and ok is True,'native guard refused or session changed')


def reconcile(q,rom,old_raw,old_sample,raw,new_sample,*,expected_rom_sha,exclusive,fresh_verified):
    verify_rom(rom,expected_rom_sha)
    require(exclusive is True and fresh_verified is True,'exclusive reload required')
    require(json.loads(q.identity)[3]==expected_rom_sha,'foreign queue')
    old=certify(rom,old_raw,old_sample,expected_rom_sha=expected_rom_sha);new=certify(rom,raw,new_sample,expected_rom_sha=expected_rom_sha)
    if new!=old and not adjacent(old_raw,old,raw,new):return 'quarantine'
    return q.resolve(new.checkpoint,fresh_verified=True,exclusive=True)
