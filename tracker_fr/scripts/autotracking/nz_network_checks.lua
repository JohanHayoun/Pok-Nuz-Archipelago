-- C105: AP authoritative network check membership and idempotent completion.
-- Physical local item acquisition is NOT inferred from absent AP location IDs.
local pending, enabled, counts = {}, {}, {}
local ready = false
local function sections(id,fn)
    local seen={}
    for _,code in ipairs(LOCATION_MAPPING[id] or {}) do
        if code:sub(1,1)=='@' and not seen[code] then
            seen[code]=true;fn(code)
        end
    end
end
function nz_network_sync(checked,missing)
    ready = type(checked)=='table' and type(missing)=='table'
    pending, enabled, counts = {}, {}, {}
    if ready then
        local done={}
        for _,id in pairs(checked) do done[id]=true end
        for _,id in pairs(missing) do if not done[id] then pending[id]=true end end
        for id in pairs(done) do sections(id,function(code)enabled[code]=true end) end
        for id in pairs(pending) do sections(id,function(code)enabled[code]=true;counts[code]=(counts[code] or 0)+1 end) end
    end
    for code,gate in pairs(NZ_NETWORK_GATES) do
        local object=Tracker:FindObjectForCode(code)
        local toggle=Tracker:FindObjectForCode(gate)
        if toggle then toggle.Active=enabled[code]==true end
        if object then
            local n=counts[code] or 0
            if n>object.ChestCount then print('C105 network count exceeds static section capacity: '..code) end
            object.AvailableChestCount=math.min(n,object.ChestCount)
        end
    end
end
function nz_network_check(id)
    if not ready or not pending[id] then return false end
    pending[id]=nil
    sections(id,function(code)
        counts[code]=math.max(0,(counts[code] or 0)-1)
        local object=Tracker:FindObjectForCode(code)
        if object then object.AvailableChestCount=math.min(counts[code],object.ChestCount) end
    end)
    return true
end
