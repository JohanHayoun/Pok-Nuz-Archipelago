"""Standalone experimental 16MiB Standard/Connected non-Turn-Over reservation."""
import hashlib,struct
SHA='297274a48ec6a447298aa6cbd9e8e54251a04d27f5119fa1cbbc56e93e45bbe6'
CODE=0xf06000
SCRIPT=0xf08000
FAIL=0xf08040
TEXT=0xf08080
HOOKS=((0xa0910,bytes.fromhex('60896188fcf71efe'),0x08f06001),(0x7024c,bytes.fromhex('004b18475511f008'),0x08f0600d),(0x6c460,bytes.fromhex('011c084d0906090e201c31f073f80006'),0x08f06031))
ENTRY=0x1ad6c2
ENTRY_OLD=bytes.fromhex('04e2d61a084400800180049fd61a0803')
HASHES=((0x6b724,0x6b73a,'40ae106cf77da667a9564c746a237ecf48be070ebc92096af2b25d60f0cd5ab1'),(0x9d554,0x9d5a4,'151ab8434619839ff34bc24bd85f5fc5a15992bbcddd30c81a743933fbdb89b5'),(0x1ad6e2,0x1ad6f7,'4608bc27509b6b95d9e5a04bd461764cda2df65a085989ef20e5bcf24abcef55'),(0x1ad69f,0x1ad6a5,'a01d54a60b6e29eadff3248bb83e542e4e5d26e59243e1407508c5f751607fe9'))
P=lambda v:struct.pack('<I',v)
PTR=lambda pos:P(0x08000000+pos)
CALL=lambda pos:b'\x04'+PTR(pos)
SET_RESULT=lambda v:b'\x16\x0d\x80'+struct.pack('<H',v)
def encode(s):
 return bytes(0 if x==' ' else 0xfe if x=='\n' else 0xad if x=='.' else 0xbb+ord(x)-65 if x.isupper() else 0xd5+ord(x)-97 for x in s)+b'\xff'
def chunks():
 ok=b'\x44\x00\x80\x01\x80\x21\x0d\x80\x00\x00\x06\x01'+PTR(FAIL)+CALL(0x1ad6e2)+CALL(0x1ad69f)+SET_RESULT(1)+b'\x03'
 fail=b'\x0f\x00'+PTR(TEXT)+b'\x09\x04'+CALL(0x1ad69f)+SET_RESULT(0)+b'\x03'
 return ((SCRIPT,ok),(FAIL,fail),(TEXT,encode('No room in the Bag.\nMake space and try again.')))
def patch(rom,code):
 if len(rom)!=0x1000000 or rom[0xbc]!=1 or rom[0x100:0x104]!=P(5) or rom[0x18c:0x190]!=P(0x3e00) or len(code)!=5012 or hashlib.sha256(code).hexdigest()!=SHA:raise ValueError('reservation off profile/payload')
 if rom[ENTRY:ENTRY+len(ENTRY_OLD)]!=ENTRY_OLD or rom[0xf01154:0xf0115c]!=bytes.fromhex('f0b503af83b03d48') or rom[0xf03000:0xf03004]!=b'CNZ1':raise ValueError('reservation off native signature')
 for off,old,_ in HOOKS:
  if rom[off:off+len(old)]!=old:raise ValueError('reservation off hook '+hex(off))
 for a,b,h in HASHES:
  if hashlib.sha256(rom[a:b]).hexdigest()!=h:raise ValueError('reservation off callee '+hex(a))
 if rom[CODE:SCRIPT+0x100]!=b'\xff'*(SCRIPT+0x100-CODE):raise ValueError('reservation off region occupied')
 out=bytearray(rom);out[CODE:CODE+len(code)]=code
 for off,_,target in HOOKS:out[off:off+8]=bytes.fromhex('004b1847')+P(target)
 out[ENTRY:ENTRY+5]=b'\x05'+PTR(SCRIPT)
 for pos,data in chunks():out[pos:pos+len(data)]=data
 return bytes(out)
