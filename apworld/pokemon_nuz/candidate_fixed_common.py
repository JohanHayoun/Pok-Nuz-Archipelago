"""Transactional late-refusal guard for four Kanto fixed encounters, atop Safari menu candidate."""
import struct
P=lambda n:struct.pack('<I',n)
BASE=0x08000000
# 0x1cc is after the 12-byte gift receipt and before the notice FIFO.
MARK=0x0201bfcc
MAGIC=0xa7
ABORT=bytes.fromhex('10e5001218002e9e3e020204f7')
CODE=0x102fe00
EVENT=0x102fe40
EXIT=0x102ffb0
# Exact event sequences: Mewtwo, Articuno, Zapdos, Moltres.
EVENTS={0x16a332:0x05,0x16b009:0x07,0x16b7ba:0x08,0x16bba2:0x06}
def prefix(n):return bytes.fromhex('290708253701272a070829')+bytes([n,3])
def patch(rom,enabled):
 if len(rom)!=0x2000000 or type(enabled) is not bool:raise ValueError('ROM/options')
 if not enabled:return rom
 checks={0x10249d7:ABORT,0x1022194:P(BASE+0x10249d7),CODE:b'\xff'*0x40,EVENT:b'\xff'*0xc0,EXIT:b'\xff'*8}
 for pos,n in EVENTS.items():checks[pos]=prefix(n)
 for pos,old in checks.items():
  if rom[pos:pos+len(old)]!=old:raise ValueError(f'signature {pos:x}')
 r=bytearray(rom)
 def put(pos,data):r[pos:pos+len(data)]=data
 def goto(pos):return b'\x05'+P(BASE+pos)
 def setmark(n):return bytes([0x11,n])+P(MARK)
 put(CODE,b'\x2e'+P(MARK)+bytes([MAGIC])+ABORT)
 put(0x1022194,P(BASE+CODE))
 for i,(pos,n) in enumerate(EVENTS.items()):
  pre=prefix(n);dest=EVENT+i*0x30
  put(pos,goto(dest)+bytes(len(pre)-5))
  event=setmark(0)+pre[:10]+b'\x1f'+P(MARK)+bytes([MAGIC])+b'\x06\x01'+P(BASE+EXIT)+pre[10:]+goto(pos+len(pre))
  assert len(event)<=0x30
  put(dest,event)
 put(EXIT,setmark(0)+b'\x6c\x02')
 return bytes(r)

SNORLAX_CODE=0x103b200
SNORLAX_CASES=((0x1704a1,bytes.fromhex('295400290708295302b72a0708'),84,5,788),
       (0x170630,bytes.fromhex('298000290708b72a0708'),128,10,789))
P=lambda n:struct.pack('<I',n)
H=lambda n:struct.pack('<H',n)
sha=lambda b:hashlib.sha256(b).hexdigest()

def patch_snorlax(rom,enabled):
    if len(rom)!=0x2000000 or type(enabled) is not bool:raise ValueError('Snorlax ROM/options')
    if not enabled:return rom
    if rom[0x102fe00:0x102fe06]!=b'\x2e'+P(MARK)+b'\xa7':raise ValueError('Snorlax abort marker ABI')
    if rom[SNORLAX_CODE:SNORLAX_CODE+0x80]!=b'\xff'*0x80:raise ValueError('Snorlax script occupied')
    for pos,pre,hide,obj,fought in SNORLAX_CASES:
        if rom[pos:pos+len(pre)+3]!=pre+b'\x29'+H(fought):raise ValueError(f'Snorlax event signature {pos:x}')
    r=bytearray(rom)
    go=lambda pos:b'\x05'+P(BASE+pos)
    mark=lambda n:bytes([0x11,n])+P(MARK)
    for i,(pos,pre,hide,obj,fought) in enumerate(SNORLAX_CASES):
        dest=SNORLAX_CODE+i*0x40;abort=dest+0x28
        # Clear an unrelated previous marker before battle. Original clear-special
        # executes first on both paths. Only forced abort branches around native flags.
        event=mark(0)+pre+b'\x1f'+P(MARK)+b'\xa7\x06\x01'+P(BASE+abort)+go(pos+len(pre))
        rollback=mark(0)+b'\x2a'+H(hide)+b'\x55'+H(obj)+b'\x6c\x02'
        assert len(event)<=0x28 and len(rollback)<=0x18
        r[pos:pos+len(pre)]=go(dest)+bytes(len(pre)-5)
        r[dest:dest+len(event)]=event;r[abort:abort+len(rollback)]=rollback
    return bytes(r)

_fixed_patch_before_snorlax=patch
def patch(rom,enabled):
    return patch_snorlax(_fixed_patch_before_snorlax(rom,enabled),enabled)
