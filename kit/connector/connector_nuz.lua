-- C234 qualification wrapper. The normal Nuz launch loads this file with --lua.
local dir=assert(os.getenv('NUZ_CONNECTOR_DIR'),'use Nuz launcher')..'/'
local status=assert(os.getenv('NUZ_START_STATUS'),'missing launcher handshake')
local function report(value) local tmp=status..'.tmp';local f=assert(io.open(tmp,'w'));f:write(value);f:close();assert(os.rename(tmp,status)) end
package.path=dir..'?.lua;'..package.path
local ok,err=pcall(function()
 -- Resolve the actual AP socket before arming disk writes.
 local major,minor=_VERSION:match('Lua (%d+)%.(%d+)')
 if tonumber(major)>5 or (tonumber(major)==5 and tonumber(minor)>=3) then require('lua_5_3_compat') end
 require('socket');require('base64');require('json')
 local writer=dofile(dir..'worker_writer.lua').new()
 dofile(dir..'nuz_flush.lua').install(writer)
end)
if not ok then
 report('REFUSED: '..tostring(err));print('NUZ START REFUSED: '..tostring(err));gui.addmessage('Nuz save bridge failed - see Lua console');client.pause()
 return
end
report('READY');print('NUZ START READY')
dofile(dir..'connector_c127.lua')
