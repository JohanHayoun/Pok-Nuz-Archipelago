import json
from .candidate_physical import MapReader,export as pilot_export
from .candidate_resources import Metadata
KEYS=('src','dst','sx','sy','dx','dy','kind','sw','dw','direction')
# Directed candidate approaches. Not mandatory travel; alternative detours may
# invalidate the in-progress witness, never reduce the already earned cap.
CONNECTIONS={
 'route3_north': 'MAP_PEWTER_CITY', 'route24_east':'MAP_CERULEAN_CITY',
 'bill_house':'MAP_ROUTE24', 'route9_east':'MAP_CERULEAN_CITY',
 'route12_south':'MAP_LAVENDER_TOWN', 'route13_west':'MAP_ROUTE12',
 'route14_west':'MAP_ROUTE13','route15_west':'MAP_ROUTE14',
 'route17_south':'MAP_ROUTE16','route18_east':'MAP_ROUTE17',
 'route20_west':'MAP_ROUTE19',
}
DETOURS={
 'route12_south':['MAP_ROUTE12_NORTH_ENTRANCE_1F','MAP_ROUTE12_NORTH_ENTRANCE_2F'],
 'route15_west':['MAP_ROUTE15_WEST_ENTRANCE_1F','MAP_ROUTE15_WEST_ENTRANCE_2F'],
 'route18_east':['MAP_ROUTE18_EAST_ENTRANCE_1F','MAP_ROUTE18_EAST_ENTRANCE_2F'],
 'route20_west':['MAP_SEAFOAM_ISLANDS_'+s for s in ('1F','B1F','B2F','B3F','B4F')],
}
def key(e):return tuple(e[k] for k in KEYS)
def unique(edges):return list({key(e):e for e in edges}.values())
def export(rom,catalog):
    out=pilot_export(rom,catalog)
    with Metadata() as z:data=json.loads(z.read('pokemon_nuz/data/extracted_data.json'))
    r=MapReader(data,rom)
    def internal(members):
        edges=[]
        for a in members:
            ma=r.get(a)
            for b in members:
                if a==b:continue
                mb=r.get(b)
                if any(c['dest']==mb['id'] for c in ma['connections']):edges+=r.edge(a,b,'connection')
                for w in ma['warps']:
                    if w['dest']==mb['id']:
                        # Grouped doors may reverse to another tile of the same doorway.
                        group=[v['index'] for v in ma['warps'] if v['dest']==mb['id'] and v['dest_warp']==w['dest_warp']]
                        edges+=r.edge(a,b, 'warp',group,[w['dest_warp']])
        return unique(edges)
    for p in out['passages']:
        id=p['id']; sm=p['source_map']
        if 'pilot' in p:continue
        members=[sm,*DETOURS.get(id,[])]
        if id=='route6_south':
            entry=r.edge('MAP_ROUTE6_NORTH_ENTRANCE',sm,'warp',[1],[1,2])+r.edge('MAP_UNDERGROUND_PATH_SOUTH_ENTRANCE',sm,'warp',[0],[0])
        else:entry=r.edge(CONNECTIONS[id],sm,'connection')
        p['pilot']={'entry':unique(entry),'internal':internal(members),'members':[r.get(m)['id'] for m in members],'maps':members}
    # Keep legacy slot order for the four pilots. New route checkpoint ABI must
    # nevertheless be reviewed before any save migration is allowed.
    old=['forest_north','moon_east','rock_south','route21_south']
    out['passages'].sort(key=lambda p:(0,old.index(p['id'])) if p['id'] in old else (1,p['passage']))
    out['maps'].update(r.maps)
    entry_owner={}
    for p in out['passages']:
        for e in p['pilot']['entry']:
            if key(e) in entry_owner and entry_owner[key(e)]!=p['passage']:raise ValueError('ambiguous entry')
            entry_owner[key(e)]=p['passage']
    size=20*len(out['passages'])+16*sum(len(p['pilot']['entry'])+len(p['pilot']['internal'])+len(p['tiles']) for p in out['passages'])
    out['serialized_bytes']=size
    out['warning']='16 candidate passage geometries; blocked tiles, direction choices, native cause/commit, alternate paths and traversal feasibility are NOT established. No native hook. Not for personal saves.'
    return out
