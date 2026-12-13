"""Reusable alpha11 Rev1 PC script candidate; no production installation.
Checks an exact script window and reserved payload before performing atomic in-memory edits.
Disabled mode is byte-identical. No diagnostic NPC redirection here.
"""
import hashlib,json,struct
from pathlib import Path
from .candidate_save_profile import ALPHA11,layout_signature
from .candidate_resources import ResourcePath
ROOT=ResourcePath("candidate_assets")
PLAN=json.loads((ROOT/'turnover_pc_plan.json').read_text())
START,END=0x1ad88d,0x1ad99c
WINDOW_SHA='469f3fe37e5e79910f07fe2487bd087e070e1999d512063ffe514142caa4b0f2'
PAYLOAD=0xf18000

def digest(x):return hashlib.sha256(x).hexdigest()

def patch_pc(rom,enabled):
 if type(enabled) is not bool:raise ValueError('mode must be bool')
 if layout_signature(rom) is not ALPHA11:raise ValueError('unsupported alpha11 Rev1 layout')
 if not enabled:return rom
 if digest(rom[START:END])!=WINDOW_SHA:raise ValueError('PC script signature mismatch')
 ops=[]
 for x in PLAN['patches']:
  o=int(x['offset'],16);e=bytes.fromhex(x['expected']);b=bytes.fromhex(x['replacement'])
  if len(e)!=len(b) or rom[o:o+len(e)]!=e:raise ValueError('PC region occupied or modified')
  if any(o<q+len(old) and q<o+len(e) for q,old,_ in ops):raise ValueError('overlap')
  ops.append((o,e,b))
 out=bytearray(rom)
 for o,e,b in ops:out[o:o+len(b)]=b
 for start,n in ((0x1ad8e8,6),(0x1ad930,5)):
  for i in range(n):
   off=start+i*11
   if out[off:off+4]!=(struct.pack('<I',0x08f18000) if i==0 else rom[off:off+4]):raise ValueError('dispatch')
 restored=bytearray(out)
 for o,e,b in ops:restored[o:o+len(b)]=e
 if restored!=rom:raise ValueError('out of plan changes')
 return bytes(out)
