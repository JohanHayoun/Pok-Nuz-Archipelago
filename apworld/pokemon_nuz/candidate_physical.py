import hashlib,json,struct
from .candidate_resources import Metadata
def sha(b):return hashlib.sha256(b).hexdigest()
class MapReader:
 def __init__(self,data,rom):self.data=data;self.rom=rom;self.maps={}
 def ptr(self,a):
  p=struct.unpack_from('<I',self.rom,a)[0]-0x08000000
  if not 0<=p<len(self.rom):raise ValueError(f'bad ROM pointer at {a:x}')
  return p
 def get(self,name):
  if name in self.maps:return self.maps[name]
  meta=self.data['maps'][name]; ident=self.data['constants'][name]; a=meta['header_address']['leafgreen_rev1']; r=self.rom
  width,height=struct.unpack_from('<II',r,self.ptr(a)); ev=self.ptr(a+4); n=r[ev+1]; w=[]; con=[]
  if not 0<width<=512 or not 0<height<=512:raise ValueError('bad map dimensions')
  if n:
   wa=self.ptr(ev+8)
   if wa!=meta['warp_table_address']['leafgreen_rev1']:raise ValueError('warp pointer mismatch')
   for i in range(n):
    x,y,elev,di,num,group=struct.unpack_from('<hhBBBB',r,wa+i*8)
    if not 0<=x<width or not 0<=y<height:raise ValueError('warp outside map')
    w.append(dict(index=i,x=x,y=y,elevation=elev,dest=(group<<8)|num,dest_warp=di))
  if struct.unpack_from('<I',r,a+12)[0]:
   ca=self.ptr(a+12); count=struct.unpack_from('<I',r,ca)[0]; cp=self.ptr(ca+4)
   if not 0<count<=16:raise ValueError('invalid connection count')
   for i in range(count):
    direction,offset,group,num=struct.unpack_from('<IiBB',r,cp+i*12)
    if direction not in range(1,7):raise ValueError('invalid direction')
    con.append(dict(direction=direction,offset=offset,dest=(group<<8)|num))
  result=dict(name=name,id=ident,width=width,height=height,warps=w,connections=con)
  self.maps[name]=result;return result
 def edge(self,sm,dm,kind,indices=None,dest_indices=None):
  s,d=self.get(sm),self.get(dm);rows=[]
  if kind=='warp':
   for i in indices:
    w=s['warps'][i]
    if w['dest']!=d['id'] or w['dest_warp'] not in dest_indices:raise ValueError(f'warp mismatch {sm}:{i}')
    v=d['warps'][w['dest_warp']]
    if v['dest']!=s['id'] or v['dest_warp'] not in indices:raise ValueError(f'warp reverse mismatch {sm}:{i}')
    rows.append(dict(kind=2,src=s['id'],dst=d['id'],sx=w['x'],sy=w['y'],dx=v['x'],dy=v['y'],sw=i,dw=w['dest_warp'],direction=0,offset=0))
  else:
   m=[v for v in s['connections'] if v['dest']==d['id']]
   if len(m)!=1:raise ValueError(f'connection mismatch {sm} -> {dm}')
   v=m[0];di=v['direction'];op={1:2,2:1,3:4,4:3}.get(di)
   if op is None or not any(a['dest']==s['id'] and a['direction']==op and a['offset']==-v['offset'] for a in d['connections']):raise ValueError(f'connection reverse mismatch {sm}')
   # Native coordinates at the last in-bounds tile and first destination tile.
   a=s['width'] if di in (1,2) else s['height'];b=d['width'] if di in (1,2) else d['height'];lo=max(0,v['offset']);hi=min(a,b+v['offset'])
   if lo>=hi:raise ValueError('empty shared border')
   for q in range(lo,hi):
    dq=q-v['offset']
    sx,sy,dx,dy={1:(q,s['height']-1,dq,0),2:(q,0,dq,d['height']-1),3:(0,q,d['width']-1,dq),4:(s['width']-1,q,0,dq)}[di]
    rows.append(dict(kind=1,src=s['id'],dst=d['id'],sx=sx,sy=sy,dx=dx,dy=dy,sw=255,dw=255,direction=di,offset=v['offset']))
  return rows

def parse_warp(w):
 a,b=w.split('/');s,i=a.split(':');d,j=b.split(':');return s,d,list(map(int,i.split(','))),list(map(int,j.split(',')))

def export(rom,table):
 if sha(rom)!=table['rom_sha256'] or 'cb7edcc03895bf53608d09622db41307be12ec295dccf76b77736a0c894491c9'!=table['ap_sha256']:raise ValueError('catalog identity mismatch')
 with Metadata() as z:data=json.loads(z.read('pokemon_nuz/data/extracted_data.json'))
 r=MapReader(data,rom);out=[]
 for i,p in enumerate(table['passages'],1):
  e=p['edge'];sm,dm=e['source_map'],e['destination_map']; correction=None
  if p['id']=='route21_south':
   correction='physical exit from MAP_ROUTE21_SOUTH, logical metadata parent MAP_ROUTE21_NORTH';sm='MAP_ROUTE21_SOUTH'
   r.edge('MAP_ROUTE21_NORTH',sm,'connection')
  rows=r.edge(*parse_warp(e['warp'])[:2],'warp',*parse_warp(e['warp'])[2:]) if e['kind']=='warp' else r.edge(sm,dm,'connection')
  out.append(dict(id=p['id'],passage=i,source_zone=p['source_zone'],source_trainers=p['source_trainers'],grant=p['grant'],source_map=sm,destination_map=dm,correction=correction,tiles=rows))
 # Narrow entry/exit provenance pilot: Forest, Moon, Rock and split Route 21.
 pilot=[('forest_north','MAP_ROUTE2_VIRIDIAN_FOREST_SOUTH_ENTRANCE','MAP_VIRIDIAN_FOREST','warp',[1],[1]),('moon_east','MAP_ROUTE4','MAP_MT_MOON_1F','warp',[0],[3]),('rock_south','MAP_ROUTE10','MAP_ROCK_TUNNEL_1F','warp',[0],[0]),('route21_south','MAP_PALLET_TOWN','MAP_ROUTE21_NORTH','connection',None,None)]
 for id,sm,dm,kind,idx,didx in pilot:
  # Destination reverse may point to a different member of the source warp group.
  # For exact singleton entry the outbound warp reverse check must include the complete destination group.
  if id=='forest_north':didx=[0,1,2]
  entry=r.edge(sm,dm,kind,idx,didx)
  p=next(x for x in out if x['id']==id)
  if id=='moon_east':members=[k for k in data['maps'] if k.startswith('MAP_MT_MOON_')]
  elif id=='rock_south':members=[k for k in data['maps'] if k.startswith('MAP_ROCK_TUNNEL_')]
  elif id=='route21_south':members=['MAP_ROUTE21_NORTH','MAP_ROUTE21_SOUTH']
  else:members=[dm]
  internal=[]
  for s in members:
   smap=r.get(s)
   for d in members:
    if s==d:continue
    dmap=r.get(d)
    if any(v['dest']==dmap['id'] for v in smap['connections']):internal+=r.edge(s,d,'connection')
    for w in smap['warps']:
     if w['dest']==dmap['id']:internal+=r.edge(s,d,'warp',[w['index']],[w['dest_warp']])
  p['pilot']=dict(entry=entry,internal=internal,members=[r.get(m)['id'] for m in members],maps=members)
 return dict(rom_sha256=sha(rom),ap_sha256='cb7edcc03895bf53608d09622db41307be12ec295dccf76b77736a0c894491c9',passages=out,maps=r.maps,warning='ROM geometry only. Shared border tiles include blocked tiles. Native transition source/cause/commit, walkability, and traversal lifecycle not proven. Pilot only.')

