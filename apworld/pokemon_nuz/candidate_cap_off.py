"""Experimental standalone cap reference on 16MiB LeafGreen Rev1, no Turn-Over."""
import hashlib,json,struct
from .candidate_milestones import export as milestone_export
from .candidate_physical_full import export as physical_export
from .candidate_materialize_cap_off import materialize
BASE=0xf10000
END=0xf17e00
P=lambda v:struct.pack('<I',v)
HOOKS=((0x55cd8,'5630007800286cd0','nz_off_new_hook'),(0x56630,'0a4b0b4802685068','nz_probe_hook'),(0xdffe4,'30b50006050e0948','nz_off_save_hook'),(0xf0121c,'8978002400940194','nz_off_reward_hook'),(0x21f30,'1ef0f6fb64280ad0','nz_exp_check1'),(0x22214,'38211ef083fa6428','nz_exp_check2'),(0x12d2d0,'382113f725fa6428','nz_candy_check'),(0x2210a,'27682c48874200dd071c2760','nz_exp_clamp'))
def patch(rom,options):
 opt=json.loads(options)
 if set(opt)!={'version','restrict'} or type(opt['version']) is not int or opt['version']!=1 or type(opt['restrict']) is not bool:raise ValueError('cap off option')
 if len(rom)!=0x1000000 or rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1 or rom[0x100:0x104]!=P(5) or rom[0x18c:0x190]!=P(0x3e00) or rom[0xf03000:0xf03004]!=b'CNZ1':raise ValueError('cap off ROM profile')
 if rom[BASE:END]!=b'\xff'*(END-BASE):raise ValueError('cap off region occupied')
 for off,old,_ in HOOKS:
  old=bytes.fromhex(old)
  if rom[off:off+len(old)]!=old:raise ValueError('cap off hook '+hex(off))
 # Tag includes the existing reservation/Standard layer, distinct for distinct ROMs.
 tag=int(hashlib.sha256(rom).hexdigest()[:8],16);catalog=milestone_export(rom);physical=physical_export(rom,catalog)
 code,names=materialize(catalog,physical,tag,opt['restrict']);assert len(code)<END-BASE
 out=bytearray(rom);out[BASE:BASE+len(code)]=code
 for off,old,symbol in HOOKS:
  dest=names[symbol]
  if not (dest&1 and 0x08f10000<=dest<0x08f17e00):raise ValueError('cap off target')
  b=bytes.fromhex('004b1847')+P(dest) if off%4==0 else bytes.fromhex('014b1847c046')+P(dest)+bytes.fromhex('c046')
  assert len(b)==len(bytes.fromhex(old));out[off:off+len(b)]=b
 from .candidate_daycare_off import patch as patch_daycare
 from .candidate_resources import resource
 from .candidate_connected_off_notice import patch as patch_notice
 base=patch_daycare(bytes(out),resource("candidate_assets/integration_beta_daycare_off/native.bin"),opt["restrict"])
 return patch_notice(base,resource("candidate_assets/integration_beta_connected_off_notice/native.bin"))
