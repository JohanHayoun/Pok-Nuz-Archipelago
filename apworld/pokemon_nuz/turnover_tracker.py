"""Read-only diagnostic adapter. Not connected to BizHawk or PopTracker.
The caller must validate the ROM and seed; the two snapshots must be collected
in separate guarded reads, with no mid-read writes by the game/client.
Repeated identical reads + CRC/identity checks reduce, not eliminate, races.
"""
from binascii import crc_hqx
from itertools import permutations
import struct
PARTY_ADDRESS=0x02024298
COUNT_ADDRESS=0x0202403d
PC_POINTER_ADDRESS=0x03004f60
PC_MIN=0x020293b8
PC_MAX=0x02029434
LEDGER_OFFSET=0x834d
LEDGER_SIZE=117
GROWTH=[p.index('G') for p in permutations('GAEM')]
def valid_pc_pointer(p):return type(p) is int and PC_MIN<=p<=PC_MAX and p%4==0
def decode_snapshot(pc_pointer, count, party, ledger):
 if not valid_pc_pointer(pc_pointer) or type(count) is not int or not 0<=count<=6 or len(party)!=600 or len(ledger)!=117:return None
 state=bytearray()
 for i in range(13):
  row=ledger[9*i:9*i+9]
  if row[8]!=255 or any(not 0xbb<=x<=0xca for x in row[:8]):return None
  state.extend(((row[j]-0xbb)<<4)|(row[j+1]-0xbb) for j in range(0,8,2))
 if state[0]!=1 or state[1]!=count or any(state[2+8*count:50]) or crc_hqx(state[:50],0xffff)!=int.from_bytes(state[50:],'little'):return None
 ids=[bytes(state[2+8*i:10+8*i]) for i in range(count)]
 if len(set(ids))!=count:return None
 team={}
 for i in range(6):
  m=party[100*i:100*i+100];h=m[19]&7
  if bool(h&2)!=(i<count) or h&1 or (not h&2 and h):return None
  if not h:continue
  identity=bytes(m[:8]);pid,ot=struct.unpack('<II',identity)
  if identity in team:return None
  blocks=struct.unpack_from('<12I',m,32);raw=[x^pid^ot for x in blocks]
  if sum((x&65535)+(x>>16) for x in raw)&65535!=int.from_bytes(m[28:30],'little'):return None
  species=0 if h&4 else raw[3*GROWTH[pid%24]]&65535
  if not h&4 and not (1<=species<=251 or 277<=species<=411):return None
  team[identity]={'slot':i+1,'species':species,'egg':bool(h&4)}
 if set(ids)!=set(team):return None
 return [dict(team[identity],age=i+1) for i,identity in enumerate(ids)]
def tracker_packet(enabled, sample1, sample2):
 """Status is explicit: don't leave stale team data on invalid/off states."""
 if enabled==0:return {'version':1,'status':'off','party':[]}
 if enabled!=1 or sample1 is None or sample1!=sample2:return {'version':1,'status':'unavailable','party':[]}
 rows=decode_snapshot(*sample1)
 return {'version':1,'status':'ready' if rows is not None else 'unavailable','party':rows or []}
def set_message(team,slot,packet):
 if type(team) is not int or team<0 or type(slot) is not int or slot<=0:raise ValueError('invalid slot')
 return {'cmd':'Set','key':f'pokemon_nuz_turnover_{team}_{slot}','default':{'version':1,'status':'unavailable','party':[]},'want_reply':False,'operations':[{'operation':'replace','value':packet}]}
