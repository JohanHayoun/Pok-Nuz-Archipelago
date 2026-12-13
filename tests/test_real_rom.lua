-- Real, locally generated ROM bytes; no ROM data embedded in test fixture.
local source=arg[1];local old=arg[2];local m=dofile(source);local previous=dofile(old);local total=0
for i=3,#arg do
 local p=arg[i];local f=assert(io.open(p,'rb'));local rom=f:read('*a');f:close()
 local changes={};local function rb(a)return changes[a] or assert(rom:byte(a+1)) end
 memory={read_u8=function(a,d)assert(d=='ROM');return rb(a)end,read_u32_le=function(a,d)assert(d=='ROM');return rb(a)+256*rb(a+1)+65536*rb(a+2)+16777216*rb(a+3)end}
 local enabled=rom:sub(0x810801,0x810804)=='NZAS'
 assert(m.rom_supported(),p);assert(previous.rom_supported()==not enabled,p..' old behavior');total=total+1;print('PASS real '..p..' mode '..(enabled and rb(0x810808) or 0)..' prior '..tostring(previous.rom_supported()))
 for _,a in ipairs({0xac,0xbc,0x108,0x1b8,0x7024c,0x70250,0x810800,0x810804,0x810808}) do
  changes[a]=(rb(a)+4)%256;assert(not m.rom_supported(),p..' mutation '..string.format('%x',a));changes={};total=total+1
 end
 if enabled then
  changes[0x70250]=1;changes[0x70251]=0x81;changes[0x70252]=0;changes[0x70253]=8;assert(not m.rom_supported(),'old mistaken pointer');changes={};total=total+1
 end
end
print('TOTAL '..total)
