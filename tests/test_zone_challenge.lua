-- Stubbed check of nz_zone_access in Challenge mode. Usage: run_lua_win.py <biz> tests/test_zone_challenge.lua <tracker dir>
local dir=arg[1]
AccessibilityLevel={None=0,Partial=1,Inspect=2,SequenceBreak=3,Normal=4,Cleared=5}
ACCESS_LEVEL={[0]=0,[1]=1,[2]=2,[3]=3,[4]=4,[5]=5}
function and_access(...) local a=AccessibilityLevel.Cleared for _,v in pairs({...}) do if ACCESS_LEVEL[v]<ACCESS_LEVEL[a] then a=v end end return a end
function or_access(...) local a=AccessibilityLevel.None for _,v in pairs({...}) do if ACCESS_LEVEL[v]>ACCESS_LEVEL[a] then a=v end end return a end
local regions,locs={},{}
function region_access(r) return regions[r] or 0 end
function location_access(l) return locs[l] or 0 end
Tracker={FindObjectForCode=function() return nil end}
dofile(dir..'/scripts/autotracking/nuz_zones.lua'); dofile(dir..'/scripts/autotracking/nuz_zone_challenge.lua')
local function sync(mode) nz_zone_sync({nuzlocke_zones={['Route 12']={check_id=32805},['Berry Forest']={check_id=32769}},nuzlocke_zone_dynamic_mode=mode},{}, {32805,32769}) end
regions['Route 12 (North)']=4; regions['Berry Forest']=4
sync('traversal'); assert(nz_zone_access(32805)==4,'traversal keeps zone rule')
sync('challenge'); assert(nz_zone_access(32805)==0,'challenge: trainers not reachable -> not green')
for _,n in ipairs(NZ_ZONE_CHALLENGE[32805].all) do locs[n]=4 end
assert(nz_zone_access(32805)==4,'all trainers reachable -> green')
locs[NZ_ZONE_CHALLENGE[32805].all[1]]=3; assert(nz_zone_access(32805)==3,'one sequence break -> sequence break')
assert(nz_zone_access(32769)==0,'wild: no method -> not green')
locs['Berry Forest Good Rod']=4; assert(nz_zone_access(32769)==4,'one method -> green')
print('PASS zone access '..dir)
