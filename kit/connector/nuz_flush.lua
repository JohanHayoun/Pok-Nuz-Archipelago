-- C233 experimental atomic local bridge: only native complete adjacent saves.
local M={}
local sizes={0xf40,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0xf80,0x7d0}
local N=131072;local footer=string.rep(string.char(255),16)
local blank=string.rep(string.char(255),N)
local function u16(s,i)local a,b=s:byte(i,i+1);return a+256*b end
local function u32(s,i)return u16(s,i)+65536*u16(s,i+2) end
local function slot(s,k)
 local seen,g,trainer={},nil,nil
 for i=0,13 do
  local p=(14*k+i)*4096+1; local id,cs,sig,v=u16(s,p+0xff4),u16(s,p+0xff6),u32(s,p+0xff8),u32(s,p+0xffc)
  if id>13 or seen[id] or sig~=0x08012025 or v%2~=k or (g~=nil and g~=v) then return nil end
  local sum=0;for j=p,p+sizes[id+1]-1,4 do sum=(sum+u32(s,j))%4294967296 end
  if (math.floor(sum/65536)+sum)%65536~=cs then return nil end
  seen[id]=true;g=v;if id==0 then trainer=s:sub(p,p+8)..s:sub(p+10,p+13) end -- name+gender+trainer ID; byte 9 is a game warp flag, not identity
 end
 return {gen=g,slot=k,trainer=trainer}
end
local function selected(s)
 if type(s)~='string' or #s~=N then return nil end
 local a,b=slot(s,0),slot(s,1)
 if a and b then
  if (a.gen-b.gen)%4294967296==1 then return a end
  if (b.gen-a.gen)%4294967296==1 then return b end
  return nil
 end
 return a or b
end
M.selected=selected
local function read(path)
 local f=io.open(path,'rb');if not f then return nil end
 local s=f:read(N+17);f:close();return s
end
local function flash()
 local parts={};for p=0,N-1,4096 do
  local a=memory.read_bytes_as_array(p,4096,'SRAM');local t={};for i=1,4096 do t[i]=string.char(a[i]) end;parts[#parts+1]=table.concat(t)
 end
 return table.concat(parts)
end
local function nextok(old,oldmeta,new,newmeta)
 if not newmeta then return false end
 if not oldmeta then return old==blank and newmeta.gen==1 end
 local p=oldmeta.slot*14*4096+1
 return (newmeta.gen-oldmeta.gen)%4294967296==1 and newmeta.trainer==oldmeta.trainer and old:sub(p,p+14*4096-1)==new:sub(p,p+14*4096-1)
end
M.nextok=nextok
-- C242: manual-only ROMs intentionally have no AutoSave hook/configuration.
-- The disk bridge remains active for native manual saves.
local function rom_supported()
 local function u(a)return memory.read_u32_le(a,'ROM')end
 local function b(a)return memory.read_u8(a,'ROM')end
 if u(0xac)~=0x45475042 or b(0xbc)~=1 or u(0x1b8)~=0x4e5a0001 then return false end
 local title='nuz green version AP'
 for i=1,32 do if b(0x108+i-1)~=(title:byte(i) or 0) then return false end end
 if u(0x7024c)~=0x47184b00 then return false end
 local hook=u(0x70250);local original=u(0x810804)
 if hook==0x08f09019 or hook==0x0903f055 then
  return u(0x810800)==0xffffffff and original==0xffffffff and u(0x810808)==0xffffffff
 end
 local turn=b(0x810809);local mode=b(0x810808)
 return hook==0x08810001 and u(0x810800)==0x53415a4e and mode>=1 and mode<=3 and b(0x81080a)==1 and b(0x81080b)==0 and ((turn==0 and original==0x08f09019) or (turn==1 and original==0x0903f055))
end
M.rom_supported=rom_supported
function M.install(writer)
 assert(type(writer)=="function", "atomic writer required")
 luanet.load_assembly('System.Windows.Forms');luanet.load_assembly('BizHawk.Client.Common');luanet.load_assembly('mscorlib');luanet.load_assembly('System')
 local app=assert(luanet.import_type('System.Windows.Forms.Application'));local ext=assert(luanet.import_type('BizHawk.Client.Common.PathEntryExtensions'));local obj=assert(luanet.import_type('System.Object'));local file=assert(luanet.import_type('System.IO.File'))
 local function snap()
  if client.getversion()~='2.11.1' or emu.getsystemid()~='GBA' or memory.getmemorydomainsize('SRAM')~=N then return nil end
  if not rom_supported() then return nil end
  local cfg=client.getconfig();if cfg.AutosaveSaveRAM or cfg.AutoLoadLastSaveSlot or cfg.AutoSaveLastSaveSlot then return nil end
  local f,count=nil,0;local e=app.OpenForms:GetEnumerator();while e:MoveNext() do local x=e.Current;if x and x:GetType().FullName=='BizHawk.Client.EmuHawk.MainForm' then f=x;count=count+1 end end -- enumerate: indexer returns nil on Windows .NET
  if count~=1 or f.MovieSession.Movie~=nil or f.IsRewinding or f.Emulator:GetType().FullName~='BizHawk.Emulation.Cores.Nintendo.GBA.MGBAHawk' then return nil end
  local p=ext.SaveRamAbsolutePath(cfg.PathEntries,f.Game,nil);local a=ext.AutoSaveRamAbsolutePath(cfg.PathEntries,f.Game,nil)
  if file.Exists(a) then return nil end
  return {form=f,core=f.Emulator,game=f.Game,rom=f.CurrentlyOpenRom,path=p,hash=gameinfo.getromhash(),frame=emu.framecount()}
 end
 local initial=snap();assert(initial,'flush association unavailable')
 local path=assert(luanet.import_type('System.IO.Path'))
 local expected_dir=assert(os.getenv('NUZ_EXPECTED_SAVE_DIR'),'missing launcher SaveRAM path')
 local expected_primary=os.getenv('NUZ_EXPECTED_PRIMARY') or ''
 assert(path.GetDirectoryName(initial.path)==expected_dir,'SaveRAM directory differs from validated profile')
 assert(expected_primary=='' or initial.path==expected_primary,'SaveRAM filename differs from validated primary')
 local old=flash();local meta=selected(old);local disk=read(initial.path)
 assert((disk==old..footer and meta) or (old==blank and (not disk or disk==blank..footer)),'initial Flash / disk mismatch')
 -- Independent last committed checkpoint: native BizHawk close cannot write this path.
 local checkpoint=initial.path..'.nuz-committed'
 local mirror=read(checkpoint)
 assert((meta and disk and mirror==disk) or (not meta and mirror==nil),'checkpoint absent or differs: audit before recovery')
 local revoked=false;local frame=initial.frame;local pending=nil;local stamp=nil
 local started_blank=(old==blank and not meta and not mirror);local first_published=false
 -- Scoped to this installed bridge, same core, no state reload or rewind.
 _G.NUZ_FIRST_SAVE_PROOF=function()
  if revoked or not started_blank or not first_published or not meta then return false end
  local s=snap();if not s or s.frame<frame or s.path~=initial.path or s.rom~=initial.rom or s.hash~=initial.hash or not obj.ReferenceEquals(s.core,initial.core) or not obj.ReferenceEquals(s.game,initial.game) or not obj.ReferenceEquals(s.form,initial.form) then return false end
  if memory.read_u16_le(0x030052f0,'System Bus')~=0 or memory.read_u8(0x03003078,'System Bus')~=1 or memory.read_u32_le(0x030052e0,'System Bus')~=meta.gen then return false end
  return disk==mirror and read(s.path)==disk and read(checkpoint)==mirror and flash()==old
 end
 local function revoke(reason) if not revoked then print('Nuz flush suspended: '..reason);gui.addmessage('Nuz save bridge suspended - see Lua console');client.pause() end;revoked=true end
 event.onloadstate(function()revoke('state load')end,'Nuz C234 revoke state')
 local function tick()
  if revoked then client.pause();return end
  local now=emu.framecount();if now<frame then revoke('frame reversal');return end;frame=now
  if now%30~=0 then return end
  local s=snap();if not s or s.path~=initial.path or s.rom~=initial.rom or s.hash~=initial.hash or not obj.ReferenceEquals(s.core,initial.core) or not obj.ReferenceEquals(s.game,initial.game) or not obj.ReferenceEquals(s.form,initial.form) then revoke('association changed');return end
  if read(s.path)~=disk or read(checkpoint)~=mirror then revoke('primary or checkpoint changed externally');return end
  local gen=memory.read_u32_le(0x030052e0,'System Bus')
  if meta and gen==meta.gen then pending=nil;return end
  if not meta and gen==0 then return end
  local raw=flash();local m=selected(raw)
  if not m or m.gen~=gen or not nextok(old,meta,raw,m) then pending=nil;return end
  if pending~=raw then pending=raw;stamp=now;return end
  if now-stamp<30 then return end
  writer(s.path,disk,raw..footer)
  writer(checkpoint,mirror,raw..footer);mirror=raw..footer
  local written=read(s.path);if written~=raw..footer then revoke('atomic writer verification failed');return end
  if started_blank and not meta and m.gen==1 then first_published=true end
  old,meta,disk,pending=raw,m,written,nil;print('Nuz flush committed generation '..m.gen..' frame '..now)
  -- Cosmetic only, after both publications and read-back; cannot revoke a valid save.
  pcall(gui.addmessage,'Nuz: save secured')
 end
 event.onframeend(function()local ok,e=pcall(tick);if not ok then revoke(tostring(e))end end,'Nuz C234 native flush')
 print('Nuz flush armed generation '..tostring(meta and meta.gen or 'blank'))
end
return M
