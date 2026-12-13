"""Serialize seed data into a versioned, prelinked ARM template. No compiler calls."""
import hashlib,struct
from .candidate_resources import ResourcePath
BASE=0x08f10000
GYMS=('PIERRE','ONDINE','MAJOR_BOB','ERIKA','KOGA','MORGANE','AUGUSTE','GIOVANNI')
EDGE_KEYS=('src','dst','sx','sy','dx','dy','kind','sw','dw','direction')
SHA='e6c568d15267ed328789d8af013087a0a86fd2b4732b6c41a9fc809737880a58'
def materialize(catalog,physical,tag,restrict,folder=None):
    if type(restrict) is not bool:raise ValueError("cap option")
    duplicates=True
    folder=folder or ResourcePath("candidate_assets/integration_beta_cap_off")
    code=bytearray((folder/'native.bin').read_bytes())
    if hashlib.sha256(code).hexdigest()!=SHA:raise ValueError('native template identity')
    if hashlib.sha256((folder/'symbols.txt').read_bytes()).hexdigest()!='e05eae5a498b8b4c9f0bb94be02cda4e7d4b8c4a8562f85e3237b570da1a6793':raise ValueError('template symbol file identity')
    names={w[2]:int(w[0],16) for line in (folder/'symbols.txt').read_text().splitlines() if len(w:=line.split())==3}
    # These addresses are part of the template ABI, not arbitrary writable offsets.
    for k,v in dict(seed=0x08f116fc,physical=0x08f118dc,ref=0x08f118e4,nz_seed_duplicates=0x08f118f0,nz_physical_buffer=0x08f118f4,nz_off_restrict=0x08f158f4).items():
        if names[k]!=v:raise ValueError('template symbol mismatch')
    def put(k,b):
        i=names[k]-BASE;code[i:i+len(b)]=b
    zones=list(catalog['zones']);passages=catalog['passages'];bosses=(*GYMS,'LANCE')
    if not 1<=len(zones)<=64 or len(passages)>64 or type(duplicates) is not bool:raise ValueError('seed table capacity')
    def z(g):return zones.index(g)+1
    def dst(g):return (1,z(g)) if g in zones else (2,bosses.index(g)+1)
    def cap(v):
        if type(v) is not int or not 1<=v<=100:raise ValueError('invalid cap')
        return v
    buf=bytearray(478);struct.pack_into('<BBB',buf,0,len(zones),len(passages),z('VIRIDIAN_FOREST'))
    for i,g in enumerate(zones):
        row=catalog['zones'][g];struct.pack_into('<HB',buf,4+4*i,row['trainer_count'],cap(row['cap']))
    buf[260:269]=bytes([cap(catalog['bosses'][g]['cap']) for g in GYMS]+[cap(catalog['lance'])])
    for i,p in enumerate(passages):struct.pack_into('<BBB',buf,269+3*i,z(p['source_zone']),*dst(p['next']))
    for i,g in enumerate(GYMS):struct.pack_into('<BB',buf,461+2*i,*dst(catalog['victory_candidates'][g]['next']))
    put('seed',buf)
    routes=[r for r in physical['passages'] if 'pilot' in r];addr=names['nz_physical_buffer'];buf=bytearray(20*len(routes))
    if not 1<=len(routes)<=255:raise ValueError('physical route count')
    for i,r in enumerate(routes):
        pointers=[];counts=[]
        for edges in (r['pilot']['entry'],r['pilot']['internal'],r['tiles']):
            pointers.append(addr+len(buf) if edges else 0);counts.append(len(edges))
            for e in edges:buf.extend(struct.pack('<6H4B',*(e[k] for k in EDGE_KEYS)))
        struct.pack_into('<3I3H2B',buf,20*i,*pointers,*counts,r['passage'],z(r['source_zone']))
    if len(buf)>16384:raise ValueError('physical table capacity')
    put('nz_physical_buffer',buf.ljust(16384,b'\0'));put('physical',struct.pack('<IB3x',addr,len(routes)))
    put('ref',struct.pack('<III',names['physical'],names['seed'],tag));put('nz_seed_duplicates',struct.pack('<I',int(duplicates)))
    put('nz_off_restrict',struct.pack('<I',int(restrict)))
    return bytes(code),names
