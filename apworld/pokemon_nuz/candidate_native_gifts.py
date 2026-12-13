"""Turn-Over NPC trade guard and transactional Togepi gift for the AP 1.1.5 layout.
Patch only an already active v1 candidate; all preconditions checked before edits.
The existing GiveMonToPlayer hook performs the party/held-item transaction.
"""
import struct
BASE=0x08000000
CONFIG=0xf17e00
# (trade ID, object script pointer offset, exact entry, original prefix).
TRADES=(
 (0,0x3c72ec,0x081779cd,'6a5a160880000004b5f91a082b48020601427a1708'),
 (1,0x3c4534,0x08172bb4,'6a5a160880010004b5f91a082b4a020601292c1708'),
 (2,0x3b93ec,0x08168b06,'6a5a160880020004b5f91a082b4b0206017b8b1608'),
 (3,0x3c4e58,0x0817376d,'6a5a160880030004b5f91a082b4d020601e2371708'),
 (4,0x3c789c,0x0817834f,'6a5a160880040004b5f91a082b51020601c4831708'),
 (5,0x3c7bd8,0x08178898,'6a5a160880050004b5f91a082b570206010d891708'),
 (6,0x3c6698,0x08176472,'6a5a160880060004b5f91a082b74020601e7641708'),
 (7,0x3c66b0,0x081764f1,'6a5a16088007001904800880260d80fb001909800d802b750206018a651708'),
 (8,0x3c6748,0x081765ee,'6a5a160880080004b5f91a082b7602060163661708'),
)
TRADE_SCRIPT=0x102f480
TRADE_TEXT=0x102f490
EGG_SCRIPT=0x102f500
EGG_ENTRY=0x170d65
EGG_OLD=bytes.fromhex('43210d8006000601370e170829d4027aaf00c70331010167e82319083266049fd61a08058e0d170802')
EGG_SUCCESS=BASE+EGG_ENTRY+18 # textcolor following giveegg
EGG_FAILURE=0x08170e37 # original no-room path (sets retry flag, not got flag)
EGG_FAIL_SIG=bytes.fromhex('29d5020f000924190809046c02')
EGG_CALLERS=(0x170d35,0x170e45) # pointer operands, both intro and retry

def word(v):return struct.pack('<I',v)
def encode(s):
 return bytes(0 if x==' ' else 0xfe if x=='\n' else 0xad if x=='.' else 0xd5+ord(x)-97 for x in s)+b'\xff'

def chunks(species=175):
 text=encode('trades are disabled.\nturnover is active.')
 trade=b'\x6a\x5a\x0f\x00'+word(BASE+TRADE_TEXT)+b'\x09\x04\x6c\x02'
 # giveegg Togepi; compare VAR_RESULT with 0; nonzero -> native retry;
 # set got flag only after successful native party acquisition; original fanfare.
 egg=b'\x7a'+struct.pack('<H',species)+b'\x21\x0d\x80\x00\x00\x06\x05'+word(EGG_FAILURE)+b'\x29\xd4\x02\x05'+word(EGG_SUCCESS)
 return ((TRADE_SCRIPT,trade),(TRADE_TEXT,text),(EGG_SCRIPT,egg))

def patch_native_gifts(rom):
 if len(rom)!=0x2000000 or rom[CONFIG:CONFIG+16]!=struct.pack('<IIII',1,1,2,0x0201be00):
  raise ValueError('Nuz gifts require active Turn-Over candidate v1')
 # Existing native gift transaction must be installed (Thumb veneer + valid target).
 if rom[0x41680:0x41684]!=bytes.fromhex('004b1847') or not (0x09020001<=struct.unpack_from('<I',rom,0x41684)[0]<0x0902d000 and rom[0x41684]&1):
  raise ValueError('Nuz native gift hook signature')
 for trade,off,ptr,sig in TRADES:
  sig=bytes.fromhex(sig)
  if rom[off:off+4]!=word(ptr) or rom[ptr-BASE:ptr-BASE+len(sig)]!=sig:
   raise ValueError('Nuz trade signature '+str(trade))
 species=struct.unpack_from('<H',rom,EGG_ENTRY+16)[0]
 if not (1<=species<=251 or 277<=species<=411):raise ValueError('Nuz egg species operand')
 actual=rom[EGG_ENTRY:EGG_ENTRY+len(EGG_OLD)]
 if actual[:16]+actual[18:]!=EGG_OLD[:16]+EGG_OLD[18:] or rom[EGG_FAILURE-BASE:EGG_FAILURE-BASE+len(EGG_FAIL_SIG)]!=EGG_FAIL_SIG:
  raise ValueError('Nuz Togepi script signature')
 for off in EGG_CALLERS:
  if rom[off:off+4]!=word(BASE+EGG_ENTRY):raise ValueError('Nuz Togepi caller signature')
 for off,b in chunks(species):
  if rom[off:off+len(b)]!=b'\xff'*len(b):raise ValueError('Nuz gift storage overlap')
 out=bytearray(rom)
 for _,off,_,_ in TRADES:out[off:off+4]=word(BASE+TRADE_SCRIPT)
 for off,b in chunks(species):out[off:off+len(b)]=b
 # Redirect both entry paths by the common subscript, leaving text/flags intact.
 out[EGG_ENTRY:EGG_ENTRY+5]=b'\x05'+word(BASE+EGG_SCRIPT)
 return bytes(out)
