-- Presentation only. Never change game rules, checks or tracker item values.
local extra, profile, last = false, 7, nil
local seed, team, slot, seen
local party_wait = true
local function refresh()
    local mask = profile + (extra and 8 or 0)
    local key = ((profile >= 4 and party_wait) and "wait_" or "") .. mask
    if key == last then return end
    if Tracker:AddLayouts('layouts/nz_modules/' .. key .. '.json') then
        last = key
        print('NZ_MODULES_LAYOUT ' .. mask)
    end
end
function nz_modules_set_party_status(waiting)
    party_wait = waiting == true
    refresh()
end
function nz_modules_set_extra(value)
    extra = value == true
    refresh()
end
local function clear(d)
    profile = 7; seed=nil; team=nil; slot=nil; seen=false
    if type(d)=='table' and d.poptracker_checksum==TRACKER_CHECKSUM and type(Archipelago.Seed)=='string' and type(Archipelago.TeamNumber)=='number' and type(Archipelago.PlayerNumber)=='number' then
        seed=Archipelago.Seed; team=Archipelago.TeamNumber; slot=Archipelago.PlayerNumber
        -- Hide only modules explicitly disabled by a compatible profile.
        if d.nuzlocke_level_cap==0 then profile=profile-1 end
        if d.game_mode==0 then profile=profile-2 end
        if d.nuzlocke_team_turnover==0 then profile=profile-4 end
        print('NZ_MODULES_PROFILE ' .. profile .. ' mode=' .. tostring(d.game_mode) .. ' cap=' .. tostring(d.nuzlocke_level_cap) .. ' turnover=' .. tostring(d.nuzlocke_team_turnover))
    end
    refresh()
end
local function tick()
    local state = AutoTracker:GetConnectionState('AP')
    local bound = state==3 and seed~=nil and Archipelago.Seed==seed and Archipelago.TeamNumber==team and Archipelago.PlayerNumber==slot
    if bound then seen=true
    elseif seed~=nil and (state<=1 or seen or (state==3 and not bound)) then
        profile=7;seed=nil;team=nil;slot=nil;seen=false;refresh()
    end
end
Archipelago:AddClearHandler('nz modules profile',clear)
ScriptHost:AddOnFrameHandler('nz modules connection',tick)
refresh()
