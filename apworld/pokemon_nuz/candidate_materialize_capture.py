"""Serialize seed data into a versioned, prelinked ARM template. No compiler calls."""
import hashlib,struct
from .candidate_resources import ResourcePath
BASE=0x09020000
GYMS=('PIERRE','ONDINE','MAJOR_BOB','ERIKA','KOGA','MORGANE','AUGUSTE','GIOVANNI')
EDGE_KEYS=('src','dst','sx','sy','dx','dy','kind','sw','dw','direction')
SHA='f74e447d38942a3d4953e0cb2396bd28ed9cc10e3d883b19ebc6590435666147'
def materialize(catalog,physical,tag,duplicates,folder=None):
    folder=folder or ResourcePath("candidate_assets/integration_beta_capture")
    code=bytearray((folder/'native.bin').read_bytes())
    if hashlib.sha256(code).hexdigest()!=SHA:raise ValueError('native template identity')
    if hashlib.sha256((folder/'symbols.txt').read_bytes()).hexdigest()!='6c078065eefdb32e01986dc439ad08324d123bc6d1ef85f0647c8798498a5d84':raise ValueError('template symbol file identity')
    names={w[2]:int(w[0],16) for line in (folder/'symbols.txt').read_text().splitlines() if len(w:=line.split())==3}
    # These addresses are part of the template ABI, not arbitrary writable offsets.
    for k,v in dict(seed=0x09024e70,physical=0x09025050,ref=0x09025058,nz_seed_duplicates=0x09025064,nz_physical_buffer=0x09025068).items():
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
    return bytes(code),names
