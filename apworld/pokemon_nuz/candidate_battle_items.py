"""LeafGreen Rev1, reject battle bag items through the original refusal UI.
Balls and Berry Pouch navigation remain untouched. No field handler changes.
"""
import struct
TABLE=0x3e74b8
COUNT=450
STUB=0xf00200
# movs r1,#0; ldr r2,[pc,#0]; bx r2; nop; literal
# Literal at +8: the existing native 'can't use here' handler. The ldr at
# +2 uses aligned PC+4 = +4, so immediate must be 1 (4 bytes).
CODE=bytes.fromhex('0021014a104700002d5f0a08')
GROUPS={
 0x08f00001:tuple(range(1,13)),
 0x080a6ec5:(*range(13,34),38,39,40,41,44,*range(133,138),139,140,141,142),
 0x080a6efd:(34,35,36,37,138),
 0x080a6d85:tuple(range(73,80)),
 0x080a6f19:(80,81),
 0x080a709d:(175,),
 0x080a6d6d:(340,),
 0x080a66f5:(355,),
}
BLOCK={i for p,ids in GROUPS.items() if p not in (0x08f00001,0x080a66f5) for i in ids}
REFUSAL=bytes.fromhex('00b50006000e0906090e034b0422fff7d1ff01bc0047')
def patch_battle_items(rom):
 if len(rom) not in (0x1000000,0x2000000) or rom[0xbc]!=1 or rom[0x100:0x104]!=b'\x05\0\0\0':raise ValueError('Nuz battle items: LeafGreen Rev1 only')
 if rom[STUB:STUB+len(CODE)]!=b'\xff'*len(CODE) or rom[0xa5f2c:0xa5f2c+len(REFUSAL)]!=REFUSAL:raise ValueError('Nuz battle items: code signature')
 expected={i:p for p,ids in GROUPS.items() for i in ids}
 for i in range(COUNT):
  off=TABLE+44*i
  if struct.unpack_from('<H',rom,off+14)[0] not in (0,i) or struct.unpack_from('<I',rom,off+36)[0]!=expected.get(i,0):raise ValueError(f'Nuz battle item dispatch {i}')
 out=bytearray(rom);out[STUB:STUB+len(CODE)]=CODE
 for i in BLOCK:struct.pack_into('<I',out,TABLE+44*i+36,0x08000000+STUB+1)
 return bytes(out)

# Script's ordinary trainer switch prompt, preceded by five guards that
# already exclude Link, double, tower, and player-fainted branches.
SET_START=0x1df4af
SET_SIGNATURE=bytes.fromhex('2b05602b02020800000052f51d082b04602b02020200000052f51d082b04602b02020001000052f51d082b04602b02020100000052f51d082b04e43d02020000400052f51d082900f53f02020152f51d084f0b52f51d08')
SET_SITE=SET_START+70
SET_GOTO=bytes.fromhex('2852f51d08')
def patch_set_mode(rom):
 if len(rom) not in (0x1000000,0x2000000) or rom[0xbc]!=1 or rom[0x100:0x104]!=b'\x05\0\0\0':raise ValueError('Nuz fixed style: LeafGreen Rev1 only')
 if rom[SET_START:SET_START+len(SET_SIGNATURE)]!=SET_SIGNATURE or rom[0x1df552:0x1df562]!=bytes.fromhex('61034c034d03730310030062034e0300'):raise ValueError('Nuz fixed style: battle script signature')
 # Replace only the optional style condition with an unconditional script
 # jump to the same original send-out destination. Unreachable tail unchanged.
 out=bytearray(rom);out[SET_SITE:SET_SITE+len(SET_GOTO)]=SET_GOTO
 return bytes(out)
