-- C235: delegate durable writes to the dedicated local launcher.
local M={}
function M.new()
 local spool=assert(os.getenv('NUZ_SAVE_SPOOL'),'missing save worker')..'/'
 local socket=require('socket').socket
 local function exists(p)local f=io.open(p,'rb');if f then f:close();return true end;return false end
 return function(p,old,new)
  assert(type(p)=='string' and not p:find('[\r\n]'),'invalid path')
  assert(type(new)=='string' and #new==131088,'invalid payload')
  assert(old==nil or (type(old)=='string' and #old==131088),'invalid old payload')
  local req=spool..'request.bin';local res=spool..'response.txt';local tmp=spool..'request.new'
  assert(not exists(req) and not exists(res) and not exists(tmp),'worker request already present')
  local f=assert(io.open(tmp,'wb'));assert(f:write(p,'\n',tostring(old and #old or 0),'\n',old or '',new));assert(f:close());assert(os.rename(tmp,req))
  local deadline=socket.gettime()+10
  repeat
   local r=io.open(res,'rb')
   if r then local msg=r:read('*a');r:close();assert(os.remove(res));assert(msg=='OK',msg);return end
   socket.sleep(.01)
  until socket.gettime()>deadline
  error('save worker timeout; inspect checkpoint')
 end
end
return M
