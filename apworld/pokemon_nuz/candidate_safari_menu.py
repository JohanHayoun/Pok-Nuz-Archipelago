"""Experimental Safari menu guard on the exact Rev1 Safari candidate."""
from pathlib import Path
import struct
ENTRY=0xe3228
PAYLOAD=0x102ff00
EXPECTED=bytes.fromhex('30b50b48c18d0122101c084000282ed0')
P=lambda n:struct.pack('<I',n)
CODE=(
 bytes.fromhex('30b51348c18d012211420dd0114800781149085c002807d106a001210f4b00f008f830bc01bc00470948c18d01220c4b18471847c8e9eee0e3d7dfd9f0febdd5e4e8e9e6d900d6e0e3d7dfd9d8adff0040300003d83b02020c4002023de40d0831320e08'),
 bytes.fromhex('30b51d48c18d0122114220d01b4800781b49085c00281ad11a480068802108420dd0194908420ad118480078012806d31e2804d8164b00f00ff8002807d107a00121144b00f008f830bc01bc00470a48c18d0122104b18471847c046c8e9eee0e3d7dfd9f0febdd5e4e8e9e6d900d6e0e3d7dfd9d8adff0040300003d83b02020c400202602b02027bdbf9ff3c9c0302612002093de40d0831320e08'),
)
def patch(rom,enabled):
    if len(rom)!=0x2000000 or type(enabled) is not bool:raise ValueError('ROM/options')
    code=CODE[int(enabled)]
    expected={ENTRY:EXPECTED,PAYLOAD:b'\xff'*len(code),0x252c90:P(0x0902fc21 if enabled else 0x0902fc59),0xe38f8:P(0x080e3229)}
    for pos,b in expected.items():
        if rom[pos:pos+len(b)]!=b:raise ValueError(f'signature {pos:x}')
    out=bytearray(rom);out[ENTRY:ENTRY+8]=bytes.fromhex('004b1847')+P(0x08000000+PAYLOAD+1);out[PAYLOAD:PAYLOAD+len(code)]=code
    return bytes(out)
if __name__=='__main__':
    import sys
    Path(sys.argv[2]).write_bytes(patch(Path(sys.argv[1]).read_bytes(),bool(int(sys.argv[3]))))
