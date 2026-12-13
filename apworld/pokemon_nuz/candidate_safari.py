"""Safari action guard, transactional capture and separate Ball refund (Rev1)."""
import struct
BASE=0x08000000
CODE=0x102fc20
MASK=0x62484
PTR=lambda a:struct.pack('<I',a)
CODE_BYTES=bytes.fromhex('10b5204800688021084212d01e4908420fd11e48007801280bd31e2809d81c4800f02ef8002804d010bc01bc86461948004710bc01bc8646174a184918480078401800781070002116480180418016491648086016490a20087070471548008805280bd1074800688021084205d0074801781e2901d20131017070470e4800470047c046602b02027bdbf9ff3c9c0302612002099d6c01087f3d0202f23b0202f63b020288290202883d020200fd0209f73b02027c3d020299210209')
REFUSE=bytes.fromhex('10e500121800f6')
AFTER=bytes.fromhex('2a007c3d02020500')+PTR(0x0902fd2e)+bytes.fromhex('600b100b01f177081e08100f013a2e963e020200f22877081e08')
def bl(src,dst):
 d=dst-src-4
 if d%2 or not -(1<<22)<=d<(1<<22):raise ValueError('BL range')
 return struct.pack('<HH',0xf000|((d>>12)&0x7ff),0xf800|((d>>1)&0x7ff))
def patch_safari(rom,enabled):
 if len(rom)!=0x2000000 or type(enabled) is not bool:raise ValueError('dimensions/options')
 expected={0xf17e00:struct.pack('<IIII',1,1,2,0x0201be00),0x252c90:PTR(0x08016c9d),0x16c9c:bytes.fromhex('0d4a0e490e4800784018007810700d4800210180'),0x16ce8:PTR(0x02039c3c),0x1e0794:PTR(0x081e080c),0x1e080c:bytes.fromhex('1001019801ef'),CODE:b'\xff'*len(CODE_BYTES),0x102fd00:b'\xff'*len(REFUSE),0x102fd20:b'\xff'*len(AFTER)}
 if enabled:
  expected.update({0x102fc00:bytes.fromhex('014908407047c046fbdbf9ff'),0x102d046:PTR(0xfff9dbfb),0x1022162:bytes.fromhex('00f019f8'),0x102d06f:bytes.fromhex('f0600b100b01f177081e08100f013a2e963e020200f22877081e08'),0x2dd70:bytes.fromhex('004b184765000209'),0x1e0812:bytes.fromhex('2840d00209')})
 else:
  expected.update({0x2dd70:bytes.fromhex('f0b54f464646c0b4'),0x1e0812:bytes.fromhex('2a007c3d02')})
 for off,old in expected.items():
  if rom[off:off+len(old)]!=old:raise ValueError('Safari signature '+hex(off))
 out=bytearray(rom)
 def put(off,b):out[off:off+len(b)]=b
 put(CODE,CODE_BYTES);put(0x102fd00,REFUSE);put(0x252c90,PTR(0x0902fc21 if enabled else 0x0902fc59))
 if enabled:
  put(0x102fc08,PTR(~MASK&0xffffffff));put(0x102d046,PTR(~MASK&0xffffffff));put(0x1022162,bl(0x09022162,0x0902fc7c));put(0x102d070,b'\x28'+PTR(0x0902fd20));put(0x102fd20,AFTER)
 return bytes(out)
