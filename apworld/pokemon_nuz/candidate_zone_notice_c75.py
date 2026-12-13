import hashlib,struct
P=lambda x:struct.pack("<I",x)
C=0xf44000;S=0xf45000
OLD=bytes.fromhex('10b56c466b46072293439d46280000f02bfba54610bc08bc9e46014b18470000af11f008')
def patch(rom,code,data,ref):
 if not any(rom[0xf03004:0xf0300e]):return rom
 if rom[0xf43f00:0xf43f04]!=b'NZCA' or rom[0xf40100:0xf40100+len(OLD)]!=OLD:raise ValueError('ABI')
 if rom[0xf011e2:0xf011ec]!=bytes.fromhex('200003b0f0bc02bc0847') or hashlib.sha256(rom[0x6b910:0x6b928]).hexdigest()!='96546240761881f363c5fae66b4c6184c2ed9aa784b341a9cf940367cfa7d705':raise ValueError('native script ABI')
 # Verify the exact poll implementation against the C70 pinned payload.
 variants=(ref,ref.replace(P(0x090200e5),P(0x08f10091)))
 if rom[0xf40000:0xf40000+len(ref)] not in variants:raise ValueError('C70 payload identity')
 if len(code)>S-C or len(data)!=77*2*128 or rom[C:S+len(data)]!=b'\xff'*(S+len(data)-C):raise ValueError('occupied')
 out=bytearray(rom);out[C:C+len(code)]=code;out[S:S+len(data)]=data;out[0xf40100:0xf40108]=b'\x00\x4b\x18\x47'+P(0x08f44001);return bytes(out)
