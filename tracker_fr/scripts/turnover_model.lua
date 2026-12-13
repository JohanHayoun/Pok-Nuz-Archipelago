-- Diagnostic view-model only. No PopTracker hooks or layouts installed.
-- A stale or malformed packet always clears the six positions.
local function integer(x) return type(x)=="number" and x==math.floor(x) end
function turnover_rows(packet)
    if type(packet)~="table" or packet.version~=1 or type(packet.party)~="table" then return "unavailable", {} end
    if packet.status=="off" then return "off", {} end
    if packet.status~="ready" or #packet.party>6 then return "unavailable", {} end
    local n=#packet.party
    local keys=0
    for k in pairs(packet.party) do
        if not integer(k) or k<1 or k>n then return "unavailable", {} end
        keys=keys+1
    end
    if keys~=n then return "unavailable", {} end
    local slots, rows = {}, {}
    for i, mon in ipairs(packet.party) do
        if type(mon)~="table" or mon.age~=i or not integer(mon.slot) or mon.slot<1 or mon.slot>#packet.party or slots[mon.slot] or type(mon.egg)~="boolean" or not integer(mon.species) then return "unavailable", {} end
        if (mon.egg and mon.species~=0) or (not mon.egg and not ((mon.species>=1 and mon.species<=251) or (mon.species>=277 and mon.species<=411))) then return "unavailable", {} end
        slots[mon.slot]=true
        rows[i]={slot=mon.slot,species=mon.species,egg=mon.egg,oldest=(i==1)}
    end
    return "ready", rows
end
