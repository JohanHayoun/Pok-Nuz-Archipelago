"""C65 reviewed catalogue traversal candidate, not production."""
import hashlib,struct
from pathlib import Path
WINDOWS={0: ([('nz_common_load', 16910116, 128, '252936e436dee72c05bd8f64565fc5934b4390030d2567bab05e775a8ab32905'), ('nz_common_update', 16910740, 232, '38889b537fa2d38ca2da94b254bda127dfff03297a1e5577089bcec728e15eb3'), ('nz_match_connection', 16910972, 456, '3c2187f34309eae6d45729b3deaa3e8c47b37d91caead6b2d09baea0e8b3ccab'), ('nz_common_match_warp', 16925728, 364, 'd1bac204ac90ba4f394e4accd72523624e667331b4e3d4a560a0857d785c1239'), ('record_write', 16915704, 80, 'b5e48f83a92e1fb6739d61a067f3a770786e69c8c4b9b36282227946772733a7'), ('nz_warp_probe', 16915784, 388, '731ce3a7d89062689dd7cadc9f97415b0a61407e579130c669c4028657c2b9ec'), ('candidate', 16915548, 156, 'fd23c71e59946db205b2f7c5d505693aadedb4c1e0d26eb51fc7f3de0916496c')], 16928856, b'PP\x02\tpN\x02\t'), 1: ([('nz_common_load', 15794764, 128, '4b8f9af981b4dc738c4009cfe07f358558c0349a547a092eaaf38a6299491dec'), ('nz_common_update', 15795388, 232, '8b37ac30c72d89a41864bd835f1a98ca146f539a4eae7215d1ec0729f1853d62'), ('nz_match_connection', 15795620, 456, 'c2790230cb7a7c341955cf0a0045c972b72d14599f5e48064b8ac219cddcdf70'), ('nz_common_match_warp', 15799532, 364, 'b8051911101be75b31001bcc87ccd789a85221994eccd2962cb01efc15474e2c'), ('record_write', 15796940, 148, '42f02143e4d14d38341dce84099b3a80e67beed5d2470cae740cd029973b7534'), ('nz_warp_probe', 15797088, 240, '17acd90caf04b35c66ba36fd9b1ed2e2b6f9b6c0321f051a2565b21e14b316b3')], 15800548, b'\xdc\x18\xf1\x08\xfc\x16\xf1\x08')}
BASE=0xf40000; MODE=0xf43f00; BATTLE=0x821e8; POLL=0xf0116c
BATTLE_SIG=bytes.fromhex('00b581b0694600200880a021c904094a684668f15ffa0020802185f7e3f80648007800f0d1fa01280ad104487ef7a2f90ce00000000100019e3e0202817f050804487ef797f904490448086001b001bc00470000d9800508704f0003a509')
POLL_SIG=bytes.fromhex('0b213d4a00f090f8002820d068792979090209183b48814219d83c4802683c4b9a4214d1384a515c4a1e4c2a0fd80723134001219940d20880180079014206d02f482818835c194201d10b438354')
TAIL=bytes.fromhex('314e30790024012814d1')
def patch(rom,payload,mode):
 if mode not in ('standard','challenge','traversal'):raise ValueError('mode')
 if type(rom)!=bytes or len(rom) not in (0x1000000,0x2000000) or rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1:raise ValueError('profile')
 if rom[0xf03000:0xf03004]!=b'CNZ1':raise ValueError('config')
 active=any(rom[0xf03004:0xf0300e]);
 if mode=='standard':
  if active:raise ValueError('standard with active checks')
  return rom
 if not active:raise ValueError('connected without active checks')
 if rom[315484:315488]!=bytes.fromhex('400f0002') or rom[4349484:4349488]!=bytes.fromhex('0000400f'):raise ValueError('storage ABI')
 if rom[BATTLE:BATTLE+len(BATTLE_SIG)]!=BATTLE_SIG or rom[POLL-12:POLL-12+len(POLL_SIG)]!=POLL_SIG or rom[0xf011ae:0xf011ae+len(TAIL)]!=TAIL:raise ValueError('native window')
 if rom[0x568ec:0x568ec+24]!=bytes.fromhex('70b581b0041c0d1c161c240624162d062d16360636160123') or rom[0x56630:0x56634]!=bytes.fromhex('004b1847'):raise ValueError('movement hooks')
 if not 0x100<len(payload)<=MODE-BASE or rom[BASE:MODE+8]!=b'\xff'*(MODE+8-BASE):raise ValueError('payload geometry/occupation')
 if rom[0xf0300d]&0xe0:raise ValueError('nonexistent zone')
 target=struct.unpack_from('<I',rom,0x56634)[0]
 tails={0x090200e5:'10b5704601f02efe10bc08bc9e460b4b0b480268506891681860596009484168',0x08f10091:'10b5704600f064fd10bc08bc9e460b4b0b480268506891681860596009484168'}
 if target not in tails:raise ValueError('unknown historical cap target')
 address=(target&~1)-0x08000000
 if rom[address:address+32]!=bytes.fromhex(tails[target]):raise ValueError('historical cap signature')
 literal=struct.pack('<I',0x090200e5)
 if payload.count(literal)!=1:raise ValueError('cap relocation literal')
 payload=payload.replace(literal,struct.pack('<I',target))
 off=int(target==0x08f10091)
 # The old consumer is retired only in the connected candidate. Verify the
 # complete immutable code ranges of all callable functions (seed data excluded).
 windows,ref,reference=WINDOWS[off]
 for name,start,length,digest in windows:
  if hashlib.sha256(rom[start:start+length]).hexdigest()!=digest:raise ValueError('historical code mismatch '+name)
 if rom[ref:ref+8]!=reference or not any(rom[ref+8:ref+12]):raise ValueError('cap table identity')
 out=bytearray(rom);out[BASE:BASE+len(payload)]=payload;out[MODE:MODE+8]=b'NZCA'+bytes([int(mode=='challenge'),off,0,0]);
 # Preserve original wrapper register saves and native warp implementation;
 # remove only the call to the pre-arrival historical probe.
 out[address+4:address+8]=bytes.fromhex('c046c046');
 for site,target in ((BATTLE,0x08f40001),(POLL,0x08f40101),(0x568ec,0x08f40201),(0x56630,0x08f40301)):out[site:site+8]=bytes.fromhex('004b1847')+struct.pack('<I',target)
 return bytes(out)
