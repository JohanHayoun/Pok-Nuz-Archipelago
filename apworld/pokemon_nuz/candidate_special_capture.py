"""Extend exact Turn-Over gift-common lab to ordinary single wild battle flags.
Safari, ghost, trainer and tutorial paths are deliberately NOT certified here.
"""
import struct
BASE=0x08000000
MASK=0x62404
CLASSIFY=0x102fc00
OFF=bytes.fromhex('07490968074a9143002902d10021064a10470349096804229143044a1047c046602b0202042406002d5f0a08256d0a08')
CHECK=bytes.fromhex('014908407047c046fbdbf9ff')
OLD_OFF=bytes.fromhex('0549096804229143002902d10021034a1047034a10470000602b02022d5f0a08256d0a08')

def thumb_bl(src,dst):
 d=dst-(src+4)
 if d%2 or not -(1<<22)<=d<(1<<22):raise ValueError('BL range')
 return struct.pack('<HH',0xf000|((d>>12)&0x7ff),0xf800|((d>>1)&0x7ff))

def patch_special(rom,enabled):
 if len(rom)!=0x2000000 or type(enabled) is not bool:raise ValueError('dimensions/options')
 if rom[0xf17e00:0xf17e10]!=struct.pack('<IIII',1,1,2,0x0201be00):raise ValueError('Turn-Over profile required')
 guards=[(0x1022068,bytes.fromhex('0421c9430842')),(0x1022128,bytes.fromhex('0421c9430842')),(0x102d040,bytes.fromhex('2b04602b0202fbffffffa0d002092860d00209')),(CLASSIFY,b'\xff'*len(CHECK))]
 if enabled:
  guards += [(0xf00000,bytes.fromhex('004b184735000209')),(0x2dd70,bytes.fromhex('004b184765000209')),(0x1e0812,bytes.fromhex('2840d00209'))]
 else:
  guards += [(0xf00000,OLD_OFF+b'\xff'*(len(OFF)-len(OLD_OFF))),(0x2dd70,bytes.fromhex('f0b54f464646c0b4')),(0x1e0812,bytes.fromhex('2a007c3d02'))]
 for off,expected in guards:
  if rom[off:off+len(expected)]!=expected:raise ValueError('special capture signature '+hex(off))
 out=bytearray(rom)
 if enabled:
  for off in (0x1022068,0x1022128):out[off:off+6]=thumb_bl(BASE+off,BASE+CLASSIFY)+bytes.fromhex('0028')
  out[CLASSIFY:CLASSIFY+len(CHECK)]=CHECK
  out[0x102d046:0x102d04a]=struct.pack('<I',~MASK&0xffffffff)
 else:
  out[0xf00000:0xf00000+len(OFF)]=OFF
 return bytes(out)
