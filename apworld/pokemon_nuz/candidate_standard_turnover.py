"""Experimental Standard + Turn-Over only, applied AFTER capture-enabled embedded patch."""
import hashlib,json,struct
PAYLOAD=0x1038000
SHA='c07c258399b4622b2cda2a6389e3aa72a09a813cac2774ac2d51deaaeac04fb4'
START=0x81c70
ADMIT=0x1020404
START_OLD=bytes.fromhex('30b5041c0d1c2406240e2d042d0c09480121f7f783fd0006000e074a81000918c90089184c81281cc2f7f8ff30bc01bc0047')
ADMIT_OLD=bytes.fromhex('f0b503afdbb00c9316000c00050019a8202103f03bf900201090f8680b900628')
P=lambda v:struct.pack('<I',v)
def patch(rom,code,config):
 opt=json.loads(config)
 if set(opt)!={'version','shiny','duplicates'} or type(opt['version']) is not int or opt['version']!=1 or type(opt['shiny']) is not bool or type(opt['duplicates']) is not bool:raise ValueError('Standard Turn-Over lab options')
 if len(rom)!=0x2000000 or rom[0xbc]!=1 or rom[0x100:0x104]!=P(5):raise ValueError('Standard Turn-Over lab ROM profile')
 if len(code)!=7264 or hashlib.sha256(code).hexdigest()!=SHA or code[0x24:0x26]!=bytes(2):raise ValueError('Standard Turn-Over lab payload identity')
 checks={0x1022060:bytes.fromhex('80b500af064800680df0cafd002801d0012001e000f006f880bc02bc0847c046'),START:START_OLD,ADMIT:ADMIT_OLD,PAYLOAD:b'\xff'*len(code),0xf03000:b'CNZ1'+bytes(476),0xf17e00:struct.pack('<IIII',1,1,2,0x0201be00),0x18c:P(0x3e00),0xf00000:bytes.fromhex('004b184735000209'),0x2dd70:bytes.fromhex('004b184765000209'),0x1e0812:bytes.fromhex('2840d00209'),0x252c90:P(0x0902fc21),0xe3228:bytes.fromhex('004b184701ff0209'),0x9d410:bytes.fromhex('30b50004040c09040d0c201c01f0fefb')}
 for off,b in checks.items():
  if rom[off:off+len(b)]!=b:raise ValueError('Standard Turn-Over lab signature '+hex(off))
 out=bytearray(rom);out[PAYLOAD:PAYLOAD+len(code)]=code;out[PAYLOAD+0x24]=int(opt['shiny']);out[PAYLOAD+0x25]=int(opt['duplicates'])
 for off,target in [(START,0x09038001),(0x1022060,0x9038069)]:out[off:off+8]=bytes.fromhex('004b1847')+P(target)
 out[ADMIT:ADMIT+16]=bytes.fromhex('08b4024b9c4608bc6047c0462d800309')
 return bytes(out)
