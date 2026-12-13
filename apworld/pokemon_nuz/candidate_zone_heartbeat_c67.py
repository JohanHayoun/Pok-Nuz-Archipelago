"""C67 read-only publisher. No checks, reward or save writes. C66 ABI only."""
import base64,binascii,json,pkgutil,secrets,time
BUS='System Bus';PERIOD=1.0;TYPE='NuzlockeZoneV1'

def bit(buf,n):return (buf[n//8]>>(n%8))&1

def decode(record):
 if len(record)!=16:return None
 crc=0
 for b in record[:15]:
  crc^=b
  for _ in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
 v=[(int.from_bytes(record[:15],'little')>>(i*3))&7 for i in range(40)]
 return v if crc==record[15] and max(v)<=5 else None

def sample(cat,mode,active,position,record,flags,checks):
 if mode not in ('challenge','traversal') or tuple(map(len,(position,record,flags,checks,active)))!=(6,16,288,10,10):return None,None
 m=position[4]*256+position[5];row=cat['maps'].get(str(m));v=decode(record)
 if row is None or v is None:return m,None
 z,w,h,native,slot,labels=row;x=int.from_bytes(position[:2],'little');y=int.from_bytes(position[2:4],'little')
 if x>=w or y>=h or not bit(active,z) or checks[-1]&224 or active[-1]&224:return m,None
 g=cat['goals'][z];kind=g['kind'];valid=bool(bit(checks,z));cur=total=None;targets=[]
 if kind=='safari':targets=[] if valid else ['secret_house']
 elif mode=='challenge':
  if kind=='wild':cur=v[g['counter_index']];total=5
  elif kind in ('gym','trainers'):cur=sum(bit(flags,f) for f in g['flags']);total=len(g['flags'])
  else:return m,None
  if valid!=(cur==total):return m,None # inconsistent/transitional: wait for native poll
 elif str(z) in cat.get('terminals',{}):
  kind='terminal';targets=[] if valid else [cat['terminals'][str(z)]]
 else:
  kind='traversal'
  if not labels or slot not in (0,1):return m,None
  if not valid:
   # Pending or unqualified entries cannot establish an expected exit.
   index=v[32]+6*v[33]+36*v[34];state=v[28+2*slot]+6*v[29+2*slot];side=4 if state==16 and len(labels)==4 else state&3
   if v[39] or index!=native or not (1<=state<=15 or state==16 and len(labels)==4) or not 1<=side<=len(labels):return m,None
   targets=[t for i,t in enumerate(labels,1) if i!=side]
   if not targets:return m,None
 return m,dict(zone_id=z,kind=kind,validated=valid,current=cur,total=total,targets=targets)

def session(ctx):return (ctx.server_seed_name,ctx.team,ctx.slot,ctx.auth)
async def publish_zone(client,ctx,guards,bizhawk,auth_addr,*,clock=time.monotonic,catalog=None):
 opts=ctx.slot_data
 if client.game_version!='leafgreen_rev1' or not isinstance(opts,dict) or opts.get('game_mode')!=1 or opts.get('nuzlocke_zone_dynamic_abi')!=1:return
 mode=opts.get('nuzlocke_zone_dynamic_mode');identity=session(ctx);seed,team,slot,auth=identity
 if mode not in ('challenge','traversal') or not isinstance(seed,str) or not seed or type(team)is not int or team<0 or type(slot)is not int or slot<1 or not isinstance(auth,str):return
 try:raw=base64.b64decode(auth,validate=True)
 except (ValueError,binascii.Error):return
 if len(raw)!=16 or ctx.server is None or ctx.server.socket.closed or not {'IN OVERWORLD','SAVE BLOCK 1','SAVE BLOCK 2'}<=guards.keys():return
 sb=int.from_bytes(guards['SAVE BLOCK 1'][1],'little');sb2=int.from_bytes(guards['SAVE BLOCK 2'][1],'little')
 if sb2<0x0202459c or (sb2-0x0202459c)&~0x6c or sb!=sb2+0xfb0:return
 server,socket,emulator=ctx.server,ctx.server.socket,ctx.bizhawk_ctx
 def same():return ctx.server is server and server.socket is socket and not socket.closed and ctx.bizhawk_ctx is emulator and ctx.slot_data is opts and session(ctx)==identity
 t=clock();prev=getattr(client,'_nz_zone_last',None)
 if prev and prev[0]==identity and 0<=t-prev[1]<PERIOD:return
 client._nz_zone_last=(identity,t)
 required=[guards[k] for k in ('IN OVERWORLD','SAVE BLOCK 1','SAVE BLOCK 2')]+[(auth_addr,raw,'ROM'),(0xf43f00,b'NZCA'+bytes([int(mode=='challenge')]),'ROM'),(0xf03000,b'CNZ1','ROM')]
 req=[(sb,6,BUS),(sb2+0xf30,16,BUS),(sb+0x1130,288,BUS),(sb+0x3dec,10,BUS),(0xf03004,10,'ROM')]
 data=await bizhawk.guarded_read(emulator,req,required)
 if not same() or data is None or len(data)!=5:return
 if catalog is None:
  catalog=getattr(client,'_nz_zone_catalog',None)
  if catalog is None:
   catalog=json.loads(pkgutil.get_data(__package__,'candidate_zone_catalog_c67.json'));client._nz_zone_catalog=catalog
 active=data[4];pools=opts.get('nuzlocke_zone_pools');server_locations=ctx.server_locations
 if not isinstance(pools,dict) or len(active)!=10 or active[-1]&224:return
 expected={r['id'] for r in catalog['goals'] if r['zone'] in pools and pools[r['zone']] and 32768+r['id'] in server_locations}
 if expected!={i for i in range(77) if bit(active,i)}:return
 m,g=sample(catalog,mode,active,*data[:4]);
 if m is None:return
 # Guarded read is one batch; in-flight session change invalidates publication.
 if same():
  payload=dict(type=TYPE,op='snapshot',seed=seed,team=team,slot=slot,token=secrets.token_hex(16),mode=mode,map_id=m,goal=g)
  if mode=='challenge':
   # Already guarded native flags; only active trainer-goal flags, no checks or writes.
   eligible=sorted({f for goal in catalog['goals'] if goal['id'] in expected and goal['kind']=='trainers' for f in goal['flags']})
   payload.update(trainer_flags_abi=1,trainer_flags=[f for f in eligible if bit(data[2],f)],trainer_flags_count=len(eligible))
  await ctx.send_msgs([dict(cmd='Bounce',slots=[slot],data=payload)])
