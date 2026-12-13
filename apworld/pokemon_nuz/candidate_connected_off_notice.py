"""Experimental Connected OFF notice, installed after cap/daycare patches."""
import hashlib,struct
SHA='6609c8f620b90632173c8fb05ba3b28395adf18b4011409da7f624dada1a696d'
CODE=0xf17000; END=0xf17500; SITE=0xf01224
P=lambda x:struct.pack('<I',x)
HASHES=((0xf01154,0xf0128e,'4bbb07631da103377c232d5d81d16a8770a2baf516fda0edd2541012a161ea25'),(0xa4f28,0xa4f90,'d97ed2a18b9dd810d31feea6af6a8c647145f788dbafa835d6a1a7aceb09c602'),(0x6b910,0x6b93c,'538e70b9fa3346a0912d45d3d5609eaa45a09db23b24e641f1511c8d552f6104'),(0x8e68,0x8e88,'7447844bb2e0a2e19b3c47d5c73fb67c85f624def3aa552e3432032f32ee9492'),(0x3b1448,0x3b1454,'0565a26bc3a65faadd00b9b64caca907f5e9dee0e71da406b8570ac65e590918'))
def digest(x):return hashlib.sha256(x).hexdigest()
def encode(text):
 return b''.join(b'\xfd\x02' if c=='1' else bytes([0 if c==' ' else 0xfe if c=='\n' else 0xab if c=='!' else 0xbb+ord(c)-65 if c.isupper() else 0xd5+ord(c)-97]) for c in text)+b'\xff'
def patch(rom,code):
 if len(rom)!=0x1000000 or rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1 or rom[0xf03000:0xf03004]!=b'CNZ1' or digest(code)!=SHA or len(code)>0x400:raise ValueError('notice off profile/payload')
 # Standard has no converted zone rewards; preserve its ROM byte-for-byte.
 if not any(rom[0xf03004:0xf0300e]):return rom
 if rom[CODE:END]!=b'\xff'*(END-CODE):raise ValueError('notice off region occupied')
 for a,b,h in HASHES:
  if digest(rom[a:b])!=h:raise ValueError('notice off signature '+hex(a))
 out=bytearray(rom);out[CODE:CODE+len(code)]=code
 out[SITE:SITE+8]=bytes.fromhex('004b1847')+P(0x08f17001)
 for pos,textpos,msg in ((0xf17400,0xf17480,'1 joined your team!'),(0xf17420,0xf174c0,'1 was sent\nto your PC!')):
  script=b'\x69\x0f\x00'+P(0x08000000+textpos)+b'\x09\x04\x6b\x02';text=encode(msg)
  out[pos:pos+len(script)]=script;out[textpos:textpos+len(text)]=text
 return bytes(out)
