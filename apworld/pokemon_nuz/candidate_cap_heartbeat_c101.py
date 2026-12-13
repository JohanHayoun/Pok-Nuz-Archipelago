"""Read-only C101 cap telemetry; native table and checkpoint are authoritative."""
import base64,binascii,struct,time
TYPE='NuzlockeCapV1';BUS='System Bus';ROM_BASE=0x08000000
# Exact C66 common reference layout in the two C100 native candidates.
OFFSETS={0:0xf118e4,1:0x1025058}
def decode_cap(offset,ref,seed,physical,buffer,position,record,victory):
 if tuple(map(len,(ref,seed,physical,buffer,position,record,victory)))!=(12,478,8,16384,6,10,1):return None
 pp,sp,tag=struct.unpack('<III',ref)
 if pp!=ROM_BASE+offset-8 or sp!=ROM_BASE+offset-488 or not tag:return None
 rp,n=struct.unpack('<IB3x',physical);base=ROM_BASE+offset+16
 def region(p,size):
  i=p-base
  return buffer[i:i+size] if 0<=i<=len(buffer)-size and p%4==0 else None
 routes=region(rp,20*n)
 if not 1<=n<=64 or routes is None:return None
 if record[:2]!=b'\x4e\x02' or not 1<=record[2]<=100 or record[3]>n or int.from_bytes(record[4:8],'little')!=tag or binascii.crc_hqx(record[:8],65535)!=int.from_bytes(record[8:],'little'):return None
 if record[3]:
  ep,ip,xp,ne,ni,nx,passage,zone=struct.unpack_from('<3I3H2B',routes,20*(record[3]-1))
  if not (1<=ne<=1024 and 0<=ni<=1024 and 1<=nx<=1024 and 1<=passage<=64 and 1<=zone<=64):return None
  entries=region(ep,16*ne);internal=region(ip,16*ni) if ni else b'';exits=region(xp,16*nx)
  if None in (entries,internal,exits):return None
  maps={struct.unpack_from('<H',entries,i+2)[0] for i in range(0,len(entries),16)}|{struct.unpack_from('<H',internal,i+j)[0] for i in range(0,len(internal),16) for j in (0,2)}|{struct.unpack_from('<H',exits,i)[0] for i in range(0,len(exits),16)}
  if position[4]*256+position[5] not in maps:return None
 z,p,initial=seed[:3]
 if not(1<=z<=64 and p<=64 and 1<=initial<=z):return None
 zones=[struct.unpack_from('<HB',seed,4+i*4) for i in range(z)];boss=seed[260:269]
 if any(not t or not 1<=c<=100 for t,c in zones) or any(not 1<=b<=100 for b in boss):return None
 def target(k,i):return zones[i-1][1] if k==1 and 1<=i<=z else boss[i-1] if k==2 and 1<=i<=9 else 0
 for i in range(p):
  source,k,j=seed[269+3*i:272+3*i]
  if not 1<=source<=z or not target(k,j):return None
 grants=[target(*seed[461+2*i:463+2*i]) for i in range(8)]
 if not all(grants) or record[2]<zones[initial-1][1]:return None
 return max([record[2]]+[max(grants[i],boss[i]) for i in range(8) if victory[0]&(1<<i)])
def session(ctx):return ctx.server_seed_name,ctx.team,ctx.slot,ctx.auth
async def publish_cap(client,ctx,guards,bizhawk,auth_addr,*,clock=time.monotonic):
 opts=ctx.slot_data
 if client.game_version!='leafgreen_rev1' or not isinstance(opts,dict) or opts.get('nuzlocke_cap_tracker_abi')!=1:return
 enabled=opts.get('nuzlocke_level_cap');turnover=opts.get('nuzlocke_team_turnover')
 if enabled not in (0,1) or turnover not in (0,1):return
 identity=session(ctx);seed,team,slot,auth=identity
 if not isinstance(seed,str) or not seed or type(team)is not int or team<0 or type(slot)is not int or slot<1 or not isinstance(auth,str):return
 try:raw=base64.b64decode(auth,validate=True)
 except (ValueError,binascii.Error):return
 if len(raw)!=16 or ctx.server is None or ctx.server.socket.closed or not {'IN OVERWORLD','SAVE BLOCK 1','SAVE BLOCK 2'}<=guards.keys():return
 sb=int.from_bytes(guards['SAVE BLOCK 1'][1],'little');sb2=int.from_bytes(guards['SAVE BLOCK 2'][1],'little')
 if sb2<0x0202459c or (sb2-0x0202459c)&~0x6c or sb!=sb2+0xfb0:return
 server,socket,emulator=ctx.server,ctx.server.socket,ctx.bizhawk_ctx
 def same():return ctx.server is server and server.socket is socket and not socket.closed and ctx.bizhawk_ctx is emulator and ctx.slot_data is opts and session(ctx)==identity
 t=clock();prev=getattr(client,'_nz_cap_last',None)
 if prev and prev[0]==identity and 0<=t-prev[1]<1:return
 client._nz_cap_last=(identity,t);o=OFFSETS[turnover]
 required=[guards[k] for k in ('IN OVERWORLD','SAVE BLOCK 1','SAVE BLOCK 2')]+[(auth_addr,raw,'ROM')]
 req=[(o,12,'ROM'),(o-488,478,'ROM'),(o-8,8,'ROM'),(o+16,16384,'ROM'),(sb,6,BUS),(sb+0x3df6,10,BUS),(sb+0x11c6,1,BUS)]
 data=await bizhawk.guarded_read(emulator,req,required)
 if not same() or data is None or len(data)!=7:return
 cap=decode_cap(o,*data)
 if cap is not None and same():await ctx.send_msgs([dict(cmd='Bounce',slots=[slot],data=dict(type=TYPE,op='snapshot',seed=seed,team=team,slot=slot,enabled=int(enabled),cap=cap))])
