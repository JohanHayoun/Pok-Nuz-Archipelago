"""Experimental deferred native notification extension for the pinned common Turn-Over ABI."""
import hashlib,struct
SHA='7624c62f1c28ff560b83b31696335e7de8f07f246a67490a866c9588d6384eb4'
CODE=0x103a000
SCRIPT=0x103b000
HOOKS=((0x1021ecc,bytes.fromhex('f0b503afa3b00500'),0x0903a001),(0x7024c,bytes.fromhex('004b18475511f008'),0x0903a019))
HASHES=((0x1021ecc,0x148,'002e85292b4fe63fdefd73286607f0ad8cdb7e06c8eec0cee565b29d8721b271'),(0x1021c5c,0x9c,'fd23c71e59946db205b2f7c5d505693aadedb4c1e0d26eb51fc7f3de0916496c'),(0x10227c4,0x100,'6aba1d8136e0df08578e6c71f118273b85d5cde88e26f8a202323d1a11caf73a'),(0x102345a,0x9c,'06241404fccdfaf54cf4a3f7aac2fe15046a33b00f130a358ca613eec31d0175'),(0x1024158,0x78,'2f676bfe475ae21d85a8de84c07e0eafae69d6fa6ed2ace89068719092df0482'),(0x1033000,0x26,'191b0f3591c416b919b073f182231c75b1847c2f14d39efd17d256bba50678e3'),(0x6ee1c,0xe,'2d1ea80a4dd41f2cc18ea15d4e0748bcfce618f178462d83a295e2dff1217071'),(0x6b910,0x18,'96546240761881f363c5fae66b4c6184c2ed9aa784b341a9cf940367cfa7d705'),(0x3b1448,8,'01d85ae90f939959f023f49dc9cfc9e77ffea786ae753b8685563abdc1dc889b'),(0x248b1c,0x11b4,'a1d6a18af896762205e870cbc17f5e046982d17820f305ad5e8dd9f8c24f4c3e'),(0x102f800,0x1d0,'bd0352ec5d8bacbfd62a8f32183a8cde0c6d5f69fe1e0d890463c25c4fb3fbff'))
P=lambda x:struct.pack('<I',x)
def encode(s):
 return b''.join(bytes([0]) if c==' ' else b'\xfd\x02' if c=='1' else b'\xfd\x03' if c=='2' else b'\xad' if c=='.' else b'\xab' if c=='!' else bytes([0xd5+ord(c)-97]) for c in s)+b'\xff'
def chunks():
 msg=lambda off:b'\x0f\x00'+P(0x08000000+off)+b'\x09\x04'
 end=b'\x23'+P(0x0903a041)+b'\x6b\x02'
 return ((SCRIPT,b'\x69'+msg(SCRIPT+0x100)+end),(SCRIPT+0x20,b'\x69'+msg(SCRIPT+0x140)+msg(SCRIPT+0x100)+end),(SCRIPT+0x100,encode('1 joined your team!')),(SCRIPT+0x140,encode('2 left your team.')))
def patch(rom,code):
 if len(rom)!=0x2000000 or rom[0xf17e00:0xf17e10]!=struct.pack('<IIII',1,1,2,0x0201be00) or len(code)>0x1000 or hashlib.sha256(code).hexdigest()!=SHA:raise ValueError('notice profile or code')
 for off,old,_ in HOOKS:
  if rom[off:off+len(old)]!=old:raise ValueError('notice hook '+hex(off))
 for off,n,h in HASHES:
  if hashlib.sha256(rom[off:off+n]).hexdigest()!=h:raise ValueError('notice signature '+hex(off))
 if rom[CODE:SCRIPT+0x200]!=b'\xff'*(SCRIPT+0x200-CODE):raise ValueError('notice occupied')
 out=bytearray(rom);out[CODE:CODE+len(code)]=code
 for off,_,target in HOOKS:out[off:off+8]=b'\x00\x4b\x18\x47'+P(target)
 for off,s in chunks():out[off:off+len(s)]=s
 return bytes(out)
