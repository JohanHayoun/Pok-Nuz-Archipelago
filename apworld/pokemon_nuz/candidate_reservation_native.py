"""Extend the existing shared Turn-Over reservation, without changing its callers."""
import hashlib,struct
SHA='6d0a4ee3541c063f00c75b11a179223898c1c0b2d0c7e83ea3e5f0cd4413d5a0'
SITE=0x10312b0; CODE=0x103c000
OLD=bytes.fromhex('f0b503afa3b009930792764bfd68ea18')
VENEER=bytes.fromhex('08b4024b9c4608bc6047c04601c00309')
HASHES=((0x1031000,2372,'d903aacb5c5322302006b1acde0c7dd22a3c7cc9ffc47de10c6b469c5498c8a3'),)
P=lambda x:struct.pack('<I',x)
def patch(rom,code):
 if len(rom)!=0x2000000 or rom[0xf17e00:0xf17e10]!=struct.pack('<IIII',1,1,2,0x0201be00) or len(code)!=4548 or hashlib.sha256(code).hexdigest()!=SHA:raise ValueError('reservation profile or payload')
 for off,n,h in HASHES:
  if hashlib.sha256(rom[off:off+n]).hexdigest()!=h:raise ValueError('reservation signature '+hex(off))
 checks={SITE:OLD,0xa0910:bytes.fromhex('004b1847')+P(0x09031001),0xf01154:bytes.fromhex('004b1847')+P(0x09033001),0x6c460:bytes.fromhex('004b1847')+P(0x09035001),0x18c:P(0x3e00),CODE:b'\xff'*0x2000}
 for off,b in checks.items():
  if rom[off:off+len(b)]!=b:raise ValueError('reservation hook or occupied region '+hex(off))
 out=bytearray(rom);out[SITE:SITE+len(VENEER)]=VENEER;out[CODE:CODE+len(code)]=code;return bytes(out)
