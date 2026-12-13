import hashlib,json
from .candidate_resources import Metadata,resource
def read_team(rom,off):
    kind,n=rom[off],rom[off+32]
    stride=(16 if kind&1 else 8)
    ptr=struct.unpack_from('<I',rom,off+36)[0]-0x08000000
    if kind not in range(4) or not 1<=n<=6 or not 0<=ptr<=len(rom)-stride*n: raise ValueError((off,kind,n,ptr))
    lv=[struct.unpack_from('<H',rom,ptr+j*stride+2)[0] for j in range(n)]
    if not all(1<=x<=100 for x in lv): raise ValueError((off,lv))
    return lv

def group(k):
    name=k.split('/')[0].removeprefix('TRAINER_SCALING_')
    # Explicit physical aggregates, not logical reachability or gameplay gates.
    for prefix in ('MT_MOON','ROCK_TUNNEL','SSANNE','POKEMON_TOWER','ROCKET_HIDEOUT','SILPH_CO','POKEMON_MANSION','VICTORY_ROAD'):
        if name.startswith(prefix+'_'): return prefix
    return name

import struct
GYMS = dict(zip(('PIERRE','ONDINE','MAJOR_BOB','ERIKA','KOGA','MORGANE','AUGUSTE','GIOVANNI'),
                ('BROCK','MISTY','LT_SURGE','ERIKA','KOGA','SABRINA','BLAINE','GIOVANNI')))
AGGREGATES = ('MT_MOON','ROCK_TUNNEL','SSANNE','POKEMON_TOWER','ROCKET_HIDEOUT','SILPH_CO','POKEMON_MANSION','VICTORY_ROAD')

def sha(b): return hashlib.sha256(b).hexdigest()

def trainer_cap(teams):
    if not teams: raise ValueError('no eligible trainers')
    if any(not 1<=len(t)<=6 or any(type(n) is not int or not 1<=n<=100 for n in t) for t in teams): raise ValueError('invalid levels')
    maxima=[max(t) for t in teams]; d=4*len(maxima)
    return min(100,max(max(maxima),(5*sum(maxima)+d-1)//d))

def source_zone(m,zones):
    if m=='MAP_ROUTE21_NORTH': return 'ROUTE21' if 'ROUTE21' in zones else None
    if not m: return None
    g=m.removeprefix('MAP_')
    if g in zones: return g
    for p in AGGREGATES:
        if g.startswith(p+'_') and p in zones: return p
    return None

def export(rom):
    with Metadata() as z:
        data=json.loads(z.read('pokemon_nuz/data/extracted_data.json'))
        scaling=json.loads(z.read('pokemon_nuz/data/scalings/trainers.json'))
        regions={}
        for n in ('routes','dungeons','cities','unique','islands'):
            regions.update(json.loads(z.read('pokemon_nuz/data/regions/'+n+'.json')))
    teams={}; seen_groups=set(); excluded=[]
    def team(n): return read_team(rom,data['trainers'][n]['address']['leafgreen_rev1'])
    for key,v in scaling.items():
        if not v['kanto']: continue
        g=group(key)
        if '_GYM' in g or 'POKEMON_LEAGUE' in g: continue
        seen_groups.add(g)
        for label,ids in v['locations'].items():
            if len(ids)!=1 or ids[0].startswith(('TRAINER_RIVAL_','TRAINER_LEADER_','TRAINER_CHAMPION_','TRAINER_ELITE_FOUR_')):
                excluded.append([g,label,ids]);continue
            teams.setdefault(g,{})[ids[0]]=team(ids[0])
    zones={g:dict(trainer_count=len(t),cap=trainer_cap(list(t.values())),teams=t) for g,t in teams.items() if t}
    bosses={g:dict(trainer='TRAINER_LEADER_'+n,cap=max(team('TRAINER_LEADER_'+n))) for g,n in GYMS.items()}
    old={"proposed":json.loads(resource("candidate_assets/proposed.json"))}
    # Source and next challenge are independently checked. A destination can be a transit city.
    candidates=[]; rejected=[]
    for p in old['proposed']:
        p=dict(p); edge=dict(p['edge'])
        if p['id']=='route18_east':
            # Old edge ended at a gate exit into Route18, not at Fuchsia.
            k='REGION_ROUTE18/EAST'; dest='REGION_FUCHSIA_CITY/MAIN'
            if regions[k]['exits'][dest]!='Route 18 East Exit': raise ValueError('Route18 metadata changed')
            edge=dict(kind='connection',source=k,source_map=regions[k]['parent_map'],destination=dest,destination_map=regions[dest]['parent_map'],label=regions[k]['exits'][dest])
        src=source_zone(edge['source_map'],zones)
        target=zones.get(p['next']) or bosses.get(p['next'])
        if not src or not target:
            rejected.append(dict(id=p['id'],reason='no eligible trainer-bearing source or target',edge=edge,next=p['next']));continue
        candidates.append(dict(id=p['id'],source_zone=src,source_trainers=zones[src]['trainer_count'],next=p['next'],grant=target['cap'],edge=edge))
    if 'VIRIDIAN_FOREST' not in zones: raise ValueError('initial trainer zone missing')
    # Only use the two staged champion grants already explored in the previous study.
    # Other branches preserve the historical victory profile until a route is chosen.
    order=list(GYMS); victories={}
    for i,g in enumerate(order):
        target=({'PIERRE':'MT_MOON','ERIKA':'ROUTE12'}.get(g) or (order[i+1] if i<7 else None))
        if target is None:
            # Preserve the earlier Lance reference, without assuming League routing is complete.
            target='LANCE'; cap=max(team('TRAINER_ELITE_FOUR_LANCE'))
        else: cap=(zones.get(target) or bosses.get(target))['cap']
        victories[g]=dict(grant=max(bosses[g]['cap'],cap),next=target,staged=g in ('PIERRE','ERIKA'))
    return dict(ap_sha256='cb7edcc03895bf53608d09622db41307be12ec295dccf76b77736a0c894491c9',rom_sha256=sha(rom),initial=zones['VIRIDIAN_FOREST']['cap'],zones=zones,bosses=bosses,lance=max(team('TRAINER_ELITE_FOUR_LANCE')),
        passages=candidates,rejected=rejected,victory_candidates=victories,groups_without_eligible_trainers=sorted(seen_groups-set(zones)),excluded=excluded,
        limitations='Laboratory catalog; exact ROM/AP compatibility and native movement provenance must be established by caller. Trainer scaling at runtime, all alternative routes, direct Misty, League and victory mapping remain open. No empty map is a milestone. A city without trainers may be the destination of a valid exit from a trainer zone.')

