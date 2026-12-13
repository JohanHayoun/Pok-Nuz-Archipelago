"""Local diagnostic ROM builder, not a Team Turn-Over release. Stdlib only."""
import argparse, hashlib, json, re, struct, sys
from pathlib import Path
from .candidate_resources import ResourcePath
D=ResourcePath("candidate_assets/diagnostics")
from .candidate_save_profile import ALPHA11,layout_signature
MANIFEST=json.loads((D/'fixture_manifest.json').read_text())
sha=lambda x: hashlib.sha256(x).hexdigest()
BASE=0x08000000
BL=re.compile(rb'(?=([\x00-\xff][\xf0-\xf7][\x00-\xff][\xf8-\xff]))')
def calls(rom,targets):
    out={x:[] for x in targets}
    for m in BL.finditer(rom):
        o=m.start()
        if o&1:continue
        a,b=struct.unpack('<HH',m[1]); d=((a&0x7ff)<<12)|((b&0x7ff)<<1)
        t=o+4+d-(0x800000 if d&0x400000 else 0)
        if t in out:out[t].append(o)
    return out

def make_fixture(rom,variant):
    if variant not in ('passage','tas','tas-demarrage'):raise ValueError('variante inconnue')
    if not isinstance(rom,bytes) or layout_signature(rom) is not ALPHA11:raise ValueError('profil ROM alpha 11 Rev 1 incompatible')
    for g in MANIFEST['guards']:
        o,n=g['offset'],g['length']
        if sha(rom[o:o+n])!=g['sha256']:raise ValueError(f'signature ROM incompatible à {o:#x}')
    if rom[0xf14000:0xf18000]!=b'\xff'*0x4000:raise ValueError('espace des modules Turn-Over déjà occupé')
    for o,old in ((0x41680,'70b5061c094c2268'),(0x416fc,'f0b5474680b48046')):
        if rom[o:o+8]!=bytes.fromhex(old):raise ValueError('branchement acquisition/PC déjà modifié')
    expected={int(k):v for k,v in MANIFEST['heap_call_sites'].items()}
    if calls(rom,expected)!=expected:raise ValueError('inventaire des appels heap incompatible')
    for t in expected:
        for bit in (0,1):
            if struct.pack('<I',BASE+t+bit) in rom:raise ValueError('pointeur brut heap inattendu')
    planned=[]
    for op in MANIFEST['variants'][variant]:
        o,n=op['offset'],op['length']; old=rom[o:o+n]
        if sha(old)!=op['expected_sha256']:raise ValueError(f'zone non compatible {o:#x}')
        replacement=(D/op['file']).read_bytes() if 'file' in op else bytes.fromhex(op['replacement'])
        if len(replacement)!=n or sha(replacement)!=op['replacement_sha256']:raise ValueError('module diagnostic altéré')
        if op.get('file')=='entry_disabled.bin' and replacement[0x3e00:0x3e10]!=struct.pack('<IIII',0,0,2,0):raise ValueError('activation interdite')
        if any(o<q+len(v) and q<o+n for q,v,_ in planned):raise ValueError('chevauchement')
        planned.append((o,replacement,old))
    out=bytearray(rom)
    for o,new,_ in planned:out[o:o+len(new)]=new
    restored=bytearray(out)
    for o,new,old in planned:
        if restored[o:o+len(new)]!=new:raise ValueError('vérification après patch')
        restored[o:o+len(old)]=old
    if restored!=rom:raise ValueError('modification hors plan')
    result=bytes(out)
    return result,dict(variant=variant,diagnostic_only=True,turnover_active=False,input_sha256=sha(rom),output_sha256=sha(result),patch_regions=len(planned),changed_bytes=sum(sum(a!=b for a,b in zip(new,old)) for _,new,old in planned),fixture_reference=sha(rom)==MANIFEST['reference_alpha_sha256'])

