"""Scope reservation to the ordinary standard giveitem route, not every script.
The script commits the bag addition before the success message, and returns a
truthful VAR_RESULT. AP-specific early exits and unrelated scripts are unchanged.
"""
import hashlib,struct

def digest(data): return hashlib.sha256(data).hexdigest()
SHA='f3719f5f1ceacc226349914271676617b1f9b4b8166bcc06cee4294929db7c6c'
HOOK=0x6c460
OLD=bytes.fromhex('011c084d0906090e201c31f073f80006')
ENTRY=0x1ad6c2
ENTRY_OLD=bytes.fromhex('04e2d61a084400800180049fd61a0803')
REGION=(0x1035000,0x1037000)
SCRIPT=0x1037100
FAIL=0x1037140
TEXT=0x1037180
HASHES=((0x6b724,0x6b73a,'40ae106cf77da667a9564c746a237ecf48be070ebc92096af2b25d60f0cd5ab1'),
        (0x9d554,0x9d5a4,'151ab8434619839ff34bc24bd85f5fc5a15992bbcddd30c81a743933fbdb89b5'),
        (0x1031000,0x1031944,'d903aacb5c5322302006b1acde0c7dd22a3c7cc9ffc47de10c6b469c5498c8a3'),
        (0x1ad6e2,0x1ad6f7,'4608bc27509b6b95d9e5a04bd461764cda2df65a085989ef20e5bcf24abcef55'),
        (0x1ad69f,0x1ad6a5,'a01d54a60b6e29eadff3248bb83e542e4e5d26e59243e1407508c5f751607fe9'))
P=lambda pos:struct.pack('<I',0x08000000+pos)
CALL=lambda pos:b'\x04'+P(pos)
SET_RESULT=lambda v:b'\x16\x0d\x80'+struct.pack('<H',v)
def encode(s):
 return bytes(0 if x==' ' else 0xfe if x=='\n' else 0xad if x=='.' else 0xbb+ord(x)-65 if x.isupper() else 0xd5+ord(x)-97 for x in s)+b'\xff'

def chunks():
 # Native result 0 means no acquisition. Do not display success until committed.
 ok=b'\x44\x00\x80\x01\x80\x21\x0d\x80\x00\x00\x06\x01'+P(FAIL)+CALL(0x1ad6e2)+CALL(0x1ad69f)+SET_RESULT(1)+b'\x03'
 fail=b'\x0f\x00'+P(TEXT)+b'\x09\x04'+CALL(0x1ad69f)+SET_RESULT(0)+b'\x03'
 return ((SCRIPT,ok),(FAIL,fail),(TEXT,encode('No room in the Bag.\nMake space and try again.')))

def patch(rom,code):
 start,end=REGION
 if len(rom)!=0x2000000 or digest(code)!=SHA or len(code)>end-start:
  raise ValueError('script gift dimensions/code digest')
 if rom[HOOK:HOOK+len(OLD)]!=OLD or rom[ENTRY:ENTRY+len(ENTRY_OLD)]!=ENTRY_OLD:
  raise ValueError('script gift signature')
 for a,b,h in HASHES:
  if digest(rom[a:b])!=h:raise ValueError(f'script gift callee {a:x}')
 if rom[start:end]!=b'\xff'*(end-start) or rom[SCRIPT:SCRIPT+256]!=b'\xff'*256:raise ValueError('script gift occupied')
 out=bytearray(rom)
 out[HOOK:HOOK+8]=bytes.fromhex('004b1847')+P(0x1035001)
 out[ENTRY:ENTRY+5]=b'\x05'+P(SCRIPT)
 out[start:start+len(code)]=code
 for pos,data in chunks():out[pos:pos+len(data)]=data
 return bytes(out)
