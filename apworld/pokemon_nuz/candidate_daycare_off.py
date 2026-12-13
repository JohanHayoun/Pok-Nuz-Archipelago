"""Standalone non-Turn-Over breeding block plus optional daycare EXP hooks."""
import struct,hashlib
SHA='75f21d58747b53c666ccd915a19faaf6347a4c16a949f588df0519638a6de58e'
CODE=0xf16000
SCRIPT=0xf16800
TEXT=0xf16820
SITES=((0x47110,'311c88310919086801300860',0x08f16001),(0x464a8,'291c8831096840181990',0x08f1601b),(0x4657a,'201c1921faf77df940191490',0x08f16039),(0x471fc,'216809480918086801300860',0x08f16065))
P=lambda v:struct.pack('<I',v)
def patch(rom,code,restrict):
 if type(restrict) is not bool or len(rom)!=0x1000000 or hashlib.sha256(code).hexdigest()!=SHA or rom[0x55cd8:0x55ce0]!=bytes.fromhex('004b18470100f108') or rom[0xf158f4:0xf158f8]!=P(int(restrict)):raise ValueError('daycare off profile')
 if hashlib.sha256(rom[0xf10d54:0xf10d64]).hexdigest()!='eaa726a70e6cee5ad6a2cc6daa03f179b8f00b9630e0defa6c605b34094338a2':raise ValueError('daycare cap ABI')
 if rom[0x47384:0x4738c]!=bytes.fromhex('f0b557464e464546') or rom[0x47140:0x47144]!=bytes.fromhex('00f020f9'):raise ValueError('daycare breeding signature')
 for off,ptr in ((0x3c7520,0x081c5e9a),(0x3c86b0,0x08179c15),(0x3c04f4,0x0816fe2d)):
  if rom[off:off+4]!=P(ptr) or rom[ptr-0x8000000:ptr-0x8000000+12]!=bytes.fromhex('258701210d800200060106e8'):raise ValueError('daycare NPC signature')
 for off,old,_ in SITES:
  if rom[off:off+len(bytes.fromhex(old))]!=bytes.fromhex(old):raise ValueError('daycare EXP signature')
 if rom[CODE:TEXT+0x40]!=b'\xff'*(TEXT+0x40-CODE):raise ValueError('daycare region occupied')
 out=bytearray(rom);out[0x47384:0x47388]=bytes.fromhex('00207047');out[0x3c04f4:0x3c04f8]=P(0x08000000+SCRIPT)
 script=b'\x69\x0f\x00'+P(0x08000000+TEXT)+b'\x09\x04\x6b\x02';text=bytes(0 if x==' ' else 0xad if x=='.' else 0xbb+ord(x)-65 if x.isupper() else 0xd5+ord(x)-97 for x in 'Breeding is disabled.')+b'\xff'
 out[SCRIPT:SCRIPT+len(script)]=script;out[TEXT:TEXT+len(text)]=text
 if restrict:
  out[CODE:CODE+len(code)]=code
  for off,old,target in SITES:
   jump=bytes.fromhex('014b18470046' if off%4 else '004b1847')+P(target);n=len(bytes.fromhex(old));out[off:off+n]=jump+bytes.fromhex('0046')*((n-len(jump))//2)
 return bytes(out)
