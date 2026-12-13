"""Pure Python final AP procedure. No compiler, filesystem access or subprocess on patch client."""
import hashlib,json

def digest(data): return hashlib.sha256(data).hexdigest()

def apply_candidate(rom, payload):
    p=json.loads(payload)
    if p.get('version')!=1 or len(rom)!=0x1000000 or digest(rom)!=p.get('base'):
        raise ValueError('Nuz candidate: incompatible base ROM')
    out=bytearray(rom); end=0
    for off,old,new in p['edits']:
        a,b=bytes.fromhex(old),bytes.fromhex(new)
        if type(off) is not int or off<end or not a or len(a)!=len(b) or off+len(a)>len(rom) or rom[off:off+len(a)]!=a:
            raise ValueError('Nuz candidate: incompatible edit')
        out[off:off+len(a)]=b;end=off+len(a)
    code=bytes.fromhex(p['code']); pools=bytes.fromhex(p['pools'])
    if not 0<len(code)<0xe000 or len(pools)!=4064 or pools[:8]!=b'NZP2M\x004\x00':
        raise ValueError('Nuz candidate: invalid payload dimensions')
    out.extend(b'\xff'*0x1000000)
    out[0x1020000:0x1020000+len(code)]=code
    out[0x102e000:0x102e000+len(pools)]=pools
    if digest(out)!=p.get('result'):raise ValueError('Nuz candidate: result hash mismatch')
    return bytes(out)
