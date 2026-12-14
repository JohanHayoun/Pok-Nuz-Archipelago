-- In-game test wrapper. run_ingame.py installs this file as connector/connector_nuz.lua in a
-- disposable COPY of the pack and renames the real one to connector_nuz_real.lua.
-- The scenario runs as a coroutine resumed at every frame start; it never calls
-- emu.frameadvance itself, so the real connector keeps its own loop untouched.
local OUT = assert(os.getenv('NUZ_TEST_OUT'), 'NUZ_TEST_OUT missing')
local SCENARIO = assert(os.getenv('NUZ_TEST_SCENARIO'), 'NUZ_TEST_SCENARIO missing')
local REQUESTS = os.getenv('NUZ_TEST_REQUESTS')       -- file the runner watches (server commands)
local FRAME_LIMIT = tonumber(os.getenv('NUZ_TEST_FRAME_LIMIT') or '200000')
-- Tests run unthrottled and silent, also through the real launcher (whose profile keeps normal speed).
-- AP waits use real time (T.until_real), so speed does not change what is tested.
if os.getenv('NUZ_TEST_THROTTLE') ~= '1' then
  pcall(emu.limitframerate, false)
  pcall(client.SetSoundOn, false)
end

local log = assert(io.open(OUT .. '/scenario.log', 'w'))
local results, frame, finished = {}, 0, false
local T = {}

local function line(s) log:write(string.format('[%07d] %s\n', frame, s)); log:flush() end
T.log = line

-- memory --------------------------------------------------------------------------------
local BUS = 'System Bus'
function T.u8(a) return memory.read_u8(a, BUS) end
function T.u16(a) return memory.read_u16_le(a, BUS) end
function T.u32(a) return memory.read_u32_le(a, BUS) end
function T.overworld() return T.u8(0x03003078) == 1 end        -- gMain.inOverworld (AP guard)
function T.sb1() local p = T.u32(0x03004f58); if p >= 0x02000000 and p < 0x02040000 then return p end end
-- The seed's spoiler (run_ingame: <work>/out, run_play: <work>/session/out). Zones differ per seed.
local spoiler_text
function T.spoiler()
  if spoiler_text then return spoiler_text end
  for _, sub in ipairs({ '\\..\\out', '\\..\\session\\out' }) do
    local dir = OUT:gsub('/', '\\') .. sub
    local pipe = io.popen('dir /b "' .. dir .. '\\*_Spoiler.txt" 2>nul')
    local name = pipe and pipe:read('l'); if pipe then pipe:close() end
    if name then
      local f = io.open(dir .. '\\' .. name, 'rb')
      if f then spoiler_text = f:read('a'):gsub('\r', ''); f:close(); return spoiler_text end
    end
  end
  return ''
end
-- Is this zone a check in this seed? (spoiler line 'Nuzlocke : <zone>: <item>')
function T.zone_in_seed(zone) return T.spoiler():find('\nNuzlocke : ' .. zone:gsub('%p', '%%%0') .. ': ') ~= nil end
-- Event flag. This build (AP FRLG layout) keeps flags at SaveBlock1 + 0x1130, not vanilla's 0xEE0 (client.py reads
-- the same place). 0x820.. badges 1-8, 0x828 has a Pokemon, 0x829 has the Pokedex, 0x262 delivered Oak's Parcel.
function T.flag(id) local b = T.sb1(); if not b then return false end; return (T.u8(b + 0x1130 + (id >> 3)) >> (id & 7)) & 1 == 1 end
function T.sb2() local p = T.u32(0x03004f5c); if p >= 0x02000000 and p < 0x02040000 then return p end end
function T.map()
  local p = T.sb1(); if not p then return -1, -1, -1, -1 end
  return T.u8(p + 4), T.u8(p + 5), memory.read_s16_le(p, BUS), memory.read_s16_le(p + 2, BUS)
end
-- gPlayerParty from extracted_data (0x02024298 in this build); 100 bytes per Pokemon, personality+otId first.
T.PARTY = 0x02024298
function T.party_count()
  local n = 0
  for i = 0, 5 do if T.u32(T.PARTY + 100 * i + 4) ~= 0 or T.u32(T.PARTY + 100 * i) ~= 0 then n = n + 1 end end
  return n
end
function T.battle_flags() return T.u32(0x02022b60) end
-- Bag pockets: the game's gBagPockets table (5 x {ItemSlot *slots; u8 capacity}), found by shape:
-- five entries whose first two pointers fall inside SaveBlock1 (0x02039b30 in this build; items at
-- sb1+0x360 cap 120, key items sb1+0x540 cap 80). sb1+0x310 is the PC item box, not the bag.
local POCKET_INDEX = { items = 1, key = 2, balls = 3, tmhm = 4, berries = 5 }
local pockets_addr
local function pockets()
  local sb = T.sb1(); if not sb then return nil end
  local function ok(a)
    local p1, p2 = T.u32(a), T.u32(a + 8)
    return p1 > sb + 0x300 and p1 < sb + 0x400 and p2 > p1 and p2 < sb + 0x800 and T.u8(a + 4) > 0 and T.u8(a + 12) > 0
  end
  if pockets_addr and ok(pockets_addr) then return pockets_addr end
  pockets_addr = nil
  for a = 0x02039b30, 0x02039b30 do if ok(a) then pockets_addr = a end end
  if not pockets_addr then for a = 0x02000000, 0x0203fff0, 4 do if ok(a) then pockets_addr = a; break end end end
  if pockets_addr then line(string.format('gBagPockets at %08x', pockets_addr)) end
  return pockets_addr
end
function T.bag_list(pocket)
  local out, base = {}, pockets()
  if not base then return out end
  local e = base + 8 * (POCKET_INDEX[pocket] - 1)
  local slots, cap = T.u32(e), T.u8(e + 4)
  for i = 0, cap - 1 do local id = T.u16(slots + 4 * i); if id ~= 0 then out[#out + 1] = id end end
  return out
end
function T.bag_has(pocket, item_id)
  for _, id in ipairs(T.bag_list(pocket)) do if id == item_id then return true end end
  return false
end

-- TEST ONLY: raise the plain (unencrypted) battle stats of every party Pokemon so scripted fights
-- are not decided by RNG. Party struct: +0x56 HP, +0x58 maxHP, +0x5a atk, def, spe, spa, spd.
-- Level-ups recalculate stats and undo this: T.strong makes nav.lua re-apply it after every battle.
function T.make_strong()
  T.strong = true
  for i = 0, T.party_count() - 1 do
    local b = T.PARTY + 100 * i
    for k = 0, 6 do memory.write_u16_le(b + 0x56 + 2 * k, 999, BUS) end
  end
  line('make_strong applied to ' .. T.party_count() .. ' Pokemon')
end
-- Player ObjectEvent (pokefirered layout): found once by scanning EWRAM for localId 0xFF at the
-- player's current coords (+7 map offset). flags bit 0 active, bit 8 frozen; +0x18 low nibble facing.
local player_obj
function T.player_obj()
  local _, _, x, y = T.map()
  if player_obj and T.u8(player_obj + 8) == 0xFF and memory.read_s16_le(player_obj + 16, BUS) == x + 7 then return player_obj end
  player_obj = nil
  for a = 0x02036000, 0x02038ffc, 4 do
    if T.u8(a + 8) == 0xFF and (T.u32(a) & 1) == 1 and memory.read_s16_le(a + 16, BUS) == x + 7 and memory.read_s16_le(a + 18, BUS) == y + 7 then
      player_obj = a; line(string.format('player object at %08x', a)); break
    end
  end
  return player_obj
end
function T.facing() local p = T.player_obj(); return p and (T.u8(p + 0x18) & 0x0f) end
function T.frozen() local p = T.player_obj(); return p and (T.u32(p) & 0x100) ~= 0 end

-- time and input ------------------------------------------------------------------------
function T.frame() return frame end
function T.wait(n) for _ = 1, n or 1 do coroutine.yield() end end
local held = nil
function T.hold(button, n) for _ = 1, n do held = button; coroutine.yield() end; held = nil end
function T.press(button, gap) T.hold(button, 4); T.wait(gap or 30) end
-- Wait until cond() is true; while waiting optionally tap a button every `every` frames.
function T.until_(cond, timeout, button, every)
  local start = frame
  while not cond() do
    if frame - start > (timeout or 3600) then return false end
    if button and (frame - start) % (every or 40) == 0 then T.hold(button, 4) else T.wait(1) end
  end
  return true
end
-- Wait for cond() up to `seconds` of REAL time (the emulator runs unthrottled; AP client polls in real time).
function T.until_real(cond, seconds, button, every)
  local deadline = os.time() + seconds
  local start = frame
  while not cond() do
    if os.time() > deadline then return false end
    if button and (frame - start) % (every or 40) == 0 then T.hold(button, 4) else T.wait(1) end
  end
  return true
end
-- Overworld and stable for `n` frames.
function T.settled(n)
  n = n or 30
  for _ = 1, n do if not T.overworld() then return false end; T.wait(1) end
  return true
end
-- Walk one tile at a time (16 frames each) while staying in the overworld.
function T.walk(dir, tiles) for _ = 1, tiles do T.hold(dir, 16); T.wait(4) end end

-- Save from the Start menu (cursor never moved before: POKeDEX, POKeMON, BAG, <player>, SAVE = 5th entry),
-- answer yes (and yes to overwrite), then wait for the save bridge to publish it. Returns true when published.
function T.save_game()
  local before = T.commits or 0
  T.press('Start', 40)
  for _ = 1, 4 do T.press('Down', 12) end
  T.press('A', 60)
  T.until_real(function() return (T.commits or 0) > before end, 30, 'A', 40)
  for _ = 1, 20 do T.press('B', 15) end
  return (T.commits or 0) > before
end
-- Small key=value state file shared between the phases of a scenario (run_ingame '-- then:').
function T.write_state(path, t)
  local f = io.open(path, 'w'); for k, v in pairs(t) do f:write(k .. '=' .. tostring(v) .. '\n') end; f:close()
end
function T.read_state(path)
  local t, f = {}, io.open(path, 'r'); if not f then return nil end
  for l in f:lines() do local k, v = l:match('^([^=]+)=(.*)$'); if k then t[k] = v end end
  f:close(); return t
end
T.OUT = OUT

-- results -------------------------------------------------------------------------------
function T.shot(name) client.screenshot(OUT .. '/' .. name .. '.png'); line('screenshot ' .. name) end
function T.check(name, ok, detail)
  results[#results + 1] = { name = name, ok = ok and true or false, detail = detail and tostring(detail) or '' }
  line((ok and 'PASS ' or 'FAIL ') .. name .. (detail and (' — ' .. tostring(detail)) or ''))
  return ok
end
-- Server log (connected runs): true if a line matches the Lua pattern.
local SERVER_LOG = os.getenv('NUZ_TEST_SERVER_LOG')
-- NUZ_TEST_SERVER_LOG_DIR: use the newest Server_*.txt there (server started later by the play flow).
local SERVER_LOG_DIR = os.getenv('NUZ_TEST_SERVER_LOG_DIR')
function T.server_log_has(pattern)
  local path = SERVER_LOG
  if (not path or path == '') and SERVER_LOG_DIR then
    local pipe = io.popen('dir /b /o-d "' .. SERVER_LOG_DIR .. '\\Server_*.txt" 2>nul')
    local newest = pipe and pipe:read('l'); if pipe then pipe:close() end
    path = newest and (SERVER_LOG_DIR .. '\\' .. newest)
  end
  if not path or path == '' then return false end
  local f = io.open(path, 'r'); if not f then return false end
  local text = f:read('a'); f:close()
  return text:find(pattern) ~= nil
end
function T.request(cmd)   -- ask the runner to do something outside the emulator (e.g. server command)
  assert(REQUESTS, 'no request channel')
  local f = assert(io.open(REQUESTS, 'a')); f:write(cmd .. '\n'); f:close(); line('request ' .. cmd)
end
local function write_results(status)
  local f = assert(io.open(OUT .. '/results.tsv', 'w'))
  f:write('status\t' .. status .. '\n')
  for _, r in ipairs(results) do f:write((r.ok and 'PASS' or 'FAIL') .. '\t' .. r.name .. '\t' .. r.detail:gsub('[\t\n]', ' ') .. '\n') end
  f:close()
end
function T.finish(status)
  if finished then return end
  finished = true
  write_results(status or 'done'); line('finish ' .. (status or 'done')); log:close()
  client.exit()
end

-- driver --------------------------------------------------------------------------------
local MAPDATA, NAV = os.getenv('NUZ_TEST_MAPDATA'), os.getenv('NUZ_TEST_NAV')
if MAPDATA and NAV then T.maps = dofile(MAPDATA); dofile(NAV)(T, T.maps) end
T.scenario_dir = SCENARIO:match('^(.*)[/\\]') or '.'
local scenario = assert(loadfile(SCENARIO))()
local co = coroutine.create(function()
  local ok, err = pcall(scenario, T)
  if not ok then T.check('scenario ran without Lua error', false, err); T.finish('error') else T.finish('done') end
end)
event.onframestart(function()
  if finished then return end
  frame = frame + 1
  if frame % 120 == 0 then  -- heartbeat for stall_hunt.py: frame, real time, connector state
    local hb = io.open(OUT .. '/heartbeat.txt', 'w')
    if hb then hb:write(string.format('%d %.1f %s\n', frame, os.time(), tostring(T.overworld and T.overworld()))); hb:close() end
  end
  if frame > FRAME_LIMIT then T.shot('zz_timeout'); T.check('scenario finished within frame limit', false, FRAME_LIMIT); T.finish('timeout'); return end
  if T.shot_every and frame % T.shot_every == 0 then client.screenshot(string.format('%s/t%07d.png', OUT, frame)) end
  if T.tracing and frame % T.tracing == 0 then
    local g, n, x, y = T.map(); local p = T.player_obj and T.player_obj()
    line(string.format('trace map %d.%d %d,%d ow %s flags %08x face %s party %d', g, n, x, y, tostring(T.overworld()), p and T.u32(p) or 0, tostring(T.facing and T.facing()), T.party_count()))
  end
  local ok, err = coroutine.resume(co)
  if not ok then T.check('scenario coroutine', false, err); T.finish('error') end
  if held then   -- one button name, or a list of buttons held together
    local pad = {}
    if type(held) == 'table' then for _, b in ipairs(held) do pad[b] = true end else pad[held] = true end
    joypad.set(pad)
  end
end, 'nuz_test_scenario')
line('scenario ' .. SCENARIO)

-- Copy every Lua print (connector, save bridge) into the scenario log too.
local real_print = print
print = function(...)
  local parts = {}
  for i = 1, select('#', ...) do parts[#parts + 1] = tostring((select(i, ...))) end
  local text = table.concat(parts, ' ')
  line('lua: ' .. text)
  if text:find('flush committed generation') then T.commits = (T.commits or 0) + 1 end   -- save bridge published a save
  real_print(...)
end
-- hand over to the real connector (save bridge + AP socket loop)
local dir = assert(os.getenv('NUZ_CONNECTOR_DIR')) .. '/'
dofile(dir .. 'connector_nuz_real.lua')
