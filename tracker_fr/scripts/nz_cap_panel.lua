local FR=true
local label=FR and 'Niveau Limite Actuel' or 'Current Level Cap'
local item=ScriptHost:CreateLuaItem()
item.CanProvideCodeFunc=function(_,code)return code=='nz_current_cap' end
item.ProvidesCodeFunc=function()return 0 end
item.OnLeftClickFunc=function()end;item.OnRightClickFunc=function()end
item.SaveFunc=function()return {} end;item.LoadFunc=function()return true end
item.Icon=ImageReference:FromPackRelativePath('images/nuz_ui/zone_panel/blank.png')
item:SetOverlayAlign('center');item:SetOverlayColor('#ffffff');item:SetOverlayBackground('#d0000000');item:SetOverlayFontSize(20)
local seed,team,slot,enabled,last,display,tooltip
local function draw(text,detail)
 if display~=text or tooltip~=detail then item.Name=detail;item.Icon=ImageReference:FromPackRelativePath('images/nuz_ui/cap_centered/'..(text=='—' and 'empty' or text=='Désactivé' and 'Disabled' or text)..'.png');item:SetOverlay('');display=text;tooltip=detail end
end
local function clear()last=nil;draw('—',label)end
local function current()return enabled~=nil and Archipelago.Seed==seed and Archipelago.TeamNumber==team and Archipelago.PlayerNumber==slot and AutoTracker:GetConnectionState('AP')==3 end
local function reset(d)
 clear();enabled=nil;seed=Archipelago.Seed;team=Archipelago.TeamNumber;slot=Archipelago.PlayerNumber
 if type(d)=='table' and d.poptracker_checksum==TRACKER_CHECKSUM and d.nuzlocke_cap_tracker_abi==1 and (d.nuzlocke_level_cap==0 or d.nuzlocke_level_cap==1) and type(seed)=='string' and type(team)=='number' and type(slot)=='number' and slot>=1 then enabled=d.nuzlocke_level_cap end
end
local function bounce(msg)
 if not current() then clear();return end
 local p=type(msg)=='table' and msg.data
 if type(p)~='table' or p.type~='NuzlockeCapV1' or p.op~='snapshot' or p.seed~=seed or p.team~=team or p.slot~=slot or p.enabled~=enabled then return end
 if type(p.cap)~='number' or p.cap%1~=0 or p.cap<1 or p.cap>100 then clear();return end
 last=os.time()
 if enabled==1 then draw(tostring(p.cap),label..' : '..p.cap)
 else draw(FR and 'Désactivé' or 'Disabled',label..' — '..(FR and 'Référence : ' or 'Reference: ')..p.cap)end
end
clear()
Archipelago:AddClearHandler('nz cap clear',reset)
Archipelago:AddBouncedHandler('nz cap snapshot',bounce)
-- C272: the game sends the cap only outside battle; keep the last value while still connected to the same slot.
ScriptHost:AddOnFrameHandler('nz cap expiry',function()if last and not current() then clear()end end)
