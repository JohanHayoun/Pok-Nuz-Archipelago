-- Actual Lua bridge, simulated BizHawk interfaces. No emulator or production writes.
local source,first,second,dir=arg[1],arg[2],arg[3],arg[4]
local N=131072;local footer=string.rep(string.char(255),16);local blank=string.rep(string.char(255),N)
local function read(p)local f=io.open(p,'rb');if not f then return nil end;local b=f:read('*a');f:close();return b end
local function write(p,b)local f=assert(io.open(p,'wb'));assert(f:write(b));f:close() end
local a,b=read(first):sub(1,N),read(second):sub(1,N)
local path=dir..'/test.SaveRAM';local mirror=path..'.nuz-committed'
local config,frame,raw,gen,load,over,paused,form,core,game,tick,onload,hash
local function init(existing,missing_mirror,profile)
 profile=profile or "enabled16"
 local bytes={}
 local function put(a,s) for i=1,#s do bytes[a+i-1]=s:byte(i) end end
 local function word(a,v)put(a,string.pack("<I4",v))end
 local function rb(a)return bytes[a] or 0 end
 put(0xac,"BPGE");put(0xbc,string.char(1));word(0x1b8,0x4e5a0001);put(0x108,"nuz green version AP");word(0x7024c,0x47184b00)
 local turn=profile:find("32") and 1 or 0;local legacy=turn==1 and 0x0903f055 or 0x08f09019
 if profile:find("disabled") then word(0x70250,legacy);put(0x810800,string.rep(string.char(255),12)) else put(0x70250,string.char(0x01,0x00,0x81,0x08));word(0x810800,0x53415a4e);word(0x810804,legacy);put(0x810808,string.char(1,turn,1,0)) end
 if profile=="invalid" then put(0x810808,string.char(4)) end
 os.remove(path);os.remove(mirror)
 if existing then write(path,a..footer);if not missing_mirror then write(mirror,a..footer) end end
 config={};frame=0;raw=existing and a or blank;gen=existing and 1 or 0;load=existing and 1 or 0;over=1;paused=false;hash='romhash'
 core={GetType=function()return {FullName='BizHawk.Emulation.Cores.Nintendo.GBA.MGBAHawk'}end};game={}
 form={MovieSession={},Emulator=core,Game=game,CurrentlyOpenRom='nuz.gba',GetType=function()return {FullName='BizHawk.Client.EmuHawk.MainForm'}end}
 -- Mirrors .NET FormCollection: indexer kept for old connectors, enumerator added (Windows fix).
 local forms={[0]=form,Count=1};forms.GetEnumerator=function(self)local i=-1;local e={};e.MoveNext=function(it)i=i+1;it.Current=self[i];return i<self.Count end;return e end
 local app={OpenForms=forms}
 local imports={['System.Windows.Forms.Application']=app,['BizHawk.Client.Common.PathEntryExtensions']={SaveRamAbsolutePath=function()return path end,AutoSaveRamAbsolutePath=function()return path..'.auto' end},['System.Object']={ReferenceEquals=function(x,y)return x==y end},['System.IO.File']={Exists=function(p)return read(p)~=nil end},['System.IO.Path']={GetDirectoryName=function()return dir end}}
 luanet={load_assembly=function()end,import_type=function(x)return imports[x]end}
 client={getversion=function()return '2.11.1'end,getconfig=function()return config end,pause=function()paused=true end};emu={getsystemid=function()return 'GBA'end,framecount=function()return frame end};gameinfo={getromhash=function()return hash end}
 memory={getmemorydomainsize=function()return N end,read_u32_le=function(addr,domain)if domain=='ROM' then return rb(addr)+256*rb(addr+1)+65536*rb(addr+2)+16777216*rb(addr+3) end;assert(addr==0x030052e0);return gen end,read_u8=function(addr,domain)if domain=='ROM' then return rb(addr) end;assert(addr==0x03003078);return over end,read_u16_le=function(addr,domain)assert(addr==0x030052f0);return load end,read_bytes_as_array=function(p,n,domain)assert(domain=='SRAM');return {raw:byte(p+1,p+n)}end}
 gui={addmessage=function()end};event={onloadstate=function(f)onload=f end,onframeend=function(f)tick=f end}
 local getenv=os.getenv;os.getenv=function(k)if k=='NUZ_EXPECTED_SAVE_DIR' then return dir elseif k=='NUZ_EXPECTED_PRIMARY' then return path end;return getenv(k)end
 local ok,err=pcall(function()dofile(source).install(function(p,old,new)assert(read(p)==old);write(p,new)end)end);os.getenv=getenv;assert(ok,err)
end
local results=0
local function test(name,want)local got=NUZ_FIRST_SAVE_PROOF();assert(got==want,name);results=results+1;print('PASS '..name)end
local function step()frame=frame+30;tick()end
local function commit(r,g)raw=r;gen=g;step();step()end
init(false);test('blank not authorized',false);raw=a;gen=1;step();test('not yet stable/published',false);step();test('complete first native publication',true)
load=1;test('ordinary reload not first-save proof',false);load=0;over=0;test('unsafe overworld',false);over=1
local old=raw;raw=blank;test('Flash mismatch',false);raw=old;gen=2;test('generation mismatch',false);gen=1
write(mirror,blank..footer);test('checkpoint mismatch',false);write(mirror,a..footer)
write(path,blank..footer);test('primary mismatch',false);write(path,a..footer)
hash='foreign';test('ROM identity changed',false);hash='romhash';test('restored valid inputs before next tick',true)
commit(b,2);test('second complete generation same fresh launch',true);assert(read(path)==b..footer and read(mirror)==b..footer)
onload();test('state reload permanently revokes',false)
init(true);test('existing profile cannot claim fresh proof',false);load=0;test('existing profile status zero still denied',false)
init(false);write(path,a..footer);write(mirror,a..footer);raw=a;gen=1;test('externally inserted valid file is not proof',false);step();assert(paused);test('external change revokes',false)
init(false);local damaged=a:sub(1,14*4096)..string.char((a:byte(14*4096+1)+1)%256)..a:sub(14*4096+2);commit(damaged,1);test('corrupt native sectors cannot publish',false);assert(not read(path) and not read(mirror))
init(false);commit(a,1);frame=0;test('frame reversal refuses proof',false)
local ok,err=pcall(init,true,true);assert(not ok and tostring(err):find('checkpoint absent or differs'));assert(read(path)==a..footer and not read(mirror));results=results+1;print('PASS valid primary without independent checkpoint refused')
for _,p in ipairs({'disabled16','disabled32','enabled32'}) do init(false,false,p);commit(a,1);test(p..' first native publication',true);commit(b,2);test(p..' second native publication',true);assert(read(path)==b..footer and read(mirror)==b..footer) end
local ok,err=pcall(init,false,false,'invalid');assert(not ok and tostring(err):find('flush association unavailable'));results=results+1;print('PASS invalid mode refused')
print('TOTAL '..results)
os.remove(path);os.remove(mirror)
