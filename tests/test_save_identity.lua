-- Regression (Lua bridge side): same cases as test_save_identity.py, using nuz_flush.lua's
-- exported selected()/nextok(). Usage: run_lua_win.py <bizhawk> test_save_identity.lua <nuz_flush.lua> <fixtures dir> <c250 nuz_flush.lua>
local function read(p) local f=assert(io.open(p,'rb'));local b=f:read('*a');f:close();return b:sub(1,131072) end
local new=dofile(arg[1]); local old=dofile(arg[3])
local fx={}; for _,n in ipairs({'gen1','gen2','gen3','gen2_name_changed','gen2_tid_changed'}) do fx[n]=read(arg[2]..'/byte9_'..n..'.SaveRAM.fixture') end
local function nextok(M,a,b) return M.nextok(fx[a],M.selected(fx[a]),fx[b],M.selected(fx[b])) end
local cases={{'gen1->gen2 byte9 flip','gen1','gen2',true},{'gen2->gen3 byte9 flip back','gen2','gen3',true},
 {'changed name refused','gen1','gen2_name_changed',false},{'changed trainer ID refused','gen1','gen2_tid_changed',false},{'skipped generation refused','gen1','gen3',false}}
local n=0
for _,c in ipairs(cases) do
 local got=nextok(new,c[2],c[3]); assert(got==c[4],'FAIL '..c[1]..' got '..tostring(got)); n=n+1; print('PASS '..c[1])
end
assert(nextok(old,'gen1','gen2')==false and nextok(old,'gen2','gen3')==false,'C250 reference no longer reproduces the bug'); n=n+1; print('PASS C250 reference refuses (bug reproduced)')
print('TOTAL '..n)
