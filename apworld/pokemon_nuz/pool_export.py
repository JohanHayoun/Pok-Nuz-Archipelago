"""Seed-specific filtered pools; no ROM address allocated here."""
import struct
MAGIC=b'NZP2'
BYTES=52

def export_pools(candidates, zone_names, valid_species, whitelist=(), blacklist=()):
    valid=set(valid_species); white=set(whitelist); black=set(blacklist)
    if not white <= valid or not black <= valid or len(set(zone_names))!=len(zone_names):
        raise ValueError('Nuzlocke : filtres ou zones invalides')
    if not set(candidates)<=set(zone_names): raise ValueError('Nuzlocke : zone inconnue')
    result={}
    for zone, slots in sorted(candidates.items()):
        species={s.species for s in slots}
        if not species <= valid: raise ValueError('Nuzlocke : espèce inconnue : '+zone)
        allowed=(species & white if white else species)-black
        if not allowed: raise ValueError('Nuzlocke : aucun Pokémon admissible : '+zone)
        result[zone]=tuple(sorted(allowed))
    return result

def encode_pools(pools, zone_names, valid_species):
    valid=set(valid_species)
    if len(zone_names)!=77 or len(set(zone_names))!=77 or not set(pools)<=set(zone_names):
        raise ValueError('Nuzlocke : catalogue de zones incompatible')
    def bits(values):
        b=bytearray(BYTES)
        for s in values:
            if type(s) is not int or s not in valid or not 1<=s<416: raise ValueError('Nuzlocke : espèce invalide')
            b[s>>3]|=1<<(s&7)
        return bytes(b)
    local=[]; glob=set()
    for z in zone_names:
        v=tuple(pools.get(z,()))
        if z in pools and not v: raise ValueError('Nuzlocke : pool vide')
        glob.update(v);local.append(bits(v))
    return MAGIC+struct.pack('<HH',77,BYTES)+bits(glob)+b''.join(local)

def check_selection(pools, selected):
    if set(pools)!=set(selected) or any(s.species not in pools[z] for z,s in selected.items()):
        raise ValueError('Nuzlocke : sélection initiale incompatible avec les pools')
