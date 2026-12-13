-- C233 candidate for BizHawk 2.11.1 / MGBAHawk only.
-- No fallback to the truncating native writer. Process-crash safety on tested local FS.
local M={}
local alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
local function base64(s)
 local t={};for i=1,#s,3 do
  local a,b,c=s:byte(i,i+2);local v=a*65536+(b or 0)*256+(c or 0)
  local x=math.floor(v/262144)%64+1;local y=math.floor(v/4096)%64+1;local z=math.floor(v/64)%64+1;local w=v%64+1
  t[#t+1]=alphabet:sub(x,x)..alphabet:sub(y,y)..(b and alphabet:sub(z,z) or '=')..(c and alphabet:sub(w,w) or '=')
 end;return table.concat(t)
end
local function read(p)
 local f=io.open(p,'rb');if not f then return nil end;local s=f:read(131089);f:close();return s
end
function M.new()
 luanet.load_assembly('mscorlib');luanet.load_assembly('System')
 local F=assert(luanet.import_type('System.IO.File'));local D=assert(luanet.import_type('System.IO.Directory'))
 local P=assert(luanet.import_type('System.IO.Path'));local FS=assert(luanet.import_type('System.IO.FileStream'))
 local FM=assert(luanet.import_type('System.IO.FileMode'));local FA=assert(luanet.import_type('System.IO.FileAccess'));local SH=assert(luanet.import_type('System.IO.FileShare'))
 local C=assert(luanet.import_type('System.Convert'));local G=assert(luanet.import_type('System.Guid'))
 local function no_link(p)
  local ok,a=pcall(function()return tostring(F.GetAttributes(p))end)
  assert(not ok or not a:find('ReparsePoint',1,true),'reparse path: '..p)
 end
 local function paths(p)
  assert(P.IsPathRooted(p),'absolute path required');assert(P.GetFullPath(p)==p,'noncanonical path')
  no_link(p);no_link(p..'.bak');local dir=P.GetDirectoryName(p)
  assert(D.Exists(dir),'save directory missing')
  while dir and dir~='' do no_link(dir);local up=P.GetDirectoryName(dir);if up==dir then break end;dir=up end
 end
 return function(p,old,new)
  assert(type(new)=='string' and #new==131088 and new:sub(-16)==string.rep(string.char(255),16),'invalid SaveRAM payload')
  paths(p);assert(read(p)==old,'primary changed before staging')
  assert(old~=nil or not F.Exists(p),'unreadable primary')
  local tmp=p..'.nuz-'..G.NewGuid():ToString('N')..'.tmp'
  local stream=nil
  local ok,err=pcall(function()
   local bytes=C.FromBase64String(base64(new))
   stream=FS(tmp,FM.CreateNew,FA.Write,SH.None)
   stream:Write(bytes,0,131088)
   stream:Flush(true);stream:Dispose();stream=nil
   assert(read(tmp)==new,'staged bytes differ')
   paths(p);assert(read(p)==old,'primary changed during staging')
   if old then F.Replace(tmp,p,p..'.bak') else F.Move(tmp,p) end
   assert(read(p)==new,'published bytes differ')
   if old then assert(read(p..'.bak')==old,'backup bytes differ') end
  end)
  if stream then pcall(function()stream:Dispose()end) end
  if F.Exists(tmp) then pcall(function()F.Delete(tmp)end) end
  if not ok then error(tostring(err)) end
 end
end
return M
