-- C257 unit test for kit/connector/nuz_log.lua with fake BizHawk APIs (no emulator).
-- run: py -3 tools/run_lua_win.py <bizhawk> tests/test_nuz_log.lua <nuz_log.lua> <scratch dir>
local LOG_LUA, DIR = arg[1], arg[2]
local passed, failed = 0, 0

-- fake memory
local mem = {}
local function w8(a, v) mem[a] = v & 0xff end
local function w16(a, v) w8(a, v); w8(a + 1, v >> 8) end
local function w32(a, v) w16(a, v & 0xffff); w16(a + 2, (v >> 16) & 0xffff) end
local function r8(a) return mem[a] or 0 end
memory = {
  read_u8 = function(a) return r8(a) end,
  read_u16_le = function(a) return r8(a) | (r8(a + 1) << 8) end,
  read_s16_le = function(a) local v = r8(a) | (r8(a + 1) << 8); return v >= 0x8000 and v - 0x10000 or v end,
  read_u32_le = function(a) return r8(a) | (r8(a + 1) << 8) | (r8(a + 2) << 16) | (r8(a + 3) << 24) end,
}
local frame, callbacks, keys, pad, shots, states, messages = 0, {}, {}, {}, {}, {}, {}
emu = { framecount = function() return frame end }
event = { onframeend = function(fn) callbacks[#callbacks + 1] = fn end }
input = { get = function() return keys end }
joypad = { get = function() return pad end }
gameinfo = { getromname = function() return 'AP 1 P1 Tester' end }
client = { getversion = function() return '2.11.1' end,
           screenshot = function(p) shots[#shots + 1] = p; local f = io.open(p, 'wb'); f:write('\137PNG'); f:close() end }
savestate = { save = function(p) states[#states + 1] = p; local f = io.open(p, 'wb'); f:write('state'); f:close() end }
gui = { addmessage = function(m) messages[#messages + 1] = m end }
local real_print = print
print = function() end   -- the logger wraps print; keep test output clean
local function say(s) real_print(s) end
local function check(name, ok) if ok then passed = passed + 1; say('PASS log ' .. name) else failed = failed + 1; say('FAIL log ' .. name) end end

local SB1, PARTY, ENEMY = 0x02025000, 0x02024298, 0x02024040
w32(0x03004f58, SB1)
local function set_mon(base, i, pid, name, level, hp, max)
  local a = base + 100 * i
  w32(a, pid); w32(a + 4, 1)
  for k = 0, 9 do w8(a + 8 + k, 0xFF) end
  for k = 1, #name do w8(a + 7 + k, 0xBB + name:byte(k) - 65) end   -- capitals only
  w8(a + 0x54, level); w16(a + 0x56, hp); w16(a + 0x58, max)
end
local function place(g, n, x, y) w8(SB1 + 4, g); w8(SB1 + 5, n); w16(SB1, x); w16(SB1 + 2, y) end
local function run(n) for _ = 1, n do frame = frame + 1; for _, fn in ipairs(callbacks) do fn() end end end
local function events() local f = io.open(DIR .. '/events.txt', 'r'); local t = f and f:read('a') or ''; if f then f:close() end; return t end

os.execute('mkdir "' .. DIR:gsub('/', '\\') .. '\\bugs" 2>nul')
local save_dir = DIR .. '/save'; os.execute('mkdir "' .. save_dir:gsub('/', '\\') .. '" 2>nul')
local sf = io.open(save_dir .. '/AP 1 P1 Tester.SaveRAM', 'wb'); sf:write(string.rep('\0', 131088)); sf:close()
local real_getenv = os.getenv
os.getenv = function(k) if k == 'NUZ_EXPECTED_SAVE_DIR' then return save_dir end; return real_getenv(k) end

local M = dofile(LOG_LUA)
M.install(DIR)
-- overworld, Route 1, one Pokemon
w8(0x03003078, 1); place(3, 19, 10, 20); set_mon(PARTY, 0, 111, 'BULBA', 5, 20, 20)
run(30)
local e = events()
check('session start', e:find('session start: ROM AP 1 P1 Tester, BizHawk 2.11.1') ~= nil)
check('team line', e:find('team: BULBA Lv5 20/20') ~= nil)
check('enter map', e:find('enter map 3.19 %(10,20%)') ~= nil)
-- moving inside a map is not a new entry
place(3, 19, 11, 20); run(30)
check('no entry for a step', select(2, events():gsub('enter map', '')) == 1)
-- wild battle: leave the overworld, enemy appears, wins, back
w8(0x03003078, 0); w32(0x02022b60, 0x04); set_mon(ENEMY, 0, 222, 'RATTATA', 3, 12, 12); run(20)
check('battle start', events():find('battle start %(wild%): RATTATA Lv3 12/12 vs BULBA Lv5 20/20') ~= nil)
w16(ENEMY + 0x56, 0); w8(PARTY + 0x54, 6); run(20)
check('level up', events():find('BULBA grew to Lv6') ~= nil)
w8(0x03003078, 1); run(20)
check('battle won', events():find('battle end %(wild%): won') ~= nil)
-- trainer battle, our Pokemon faints, we lose
w8(0x03003078, 0); w32(0x02022b60, 0x08); set_mon(ENEMY, 0, 333, 'ONIX', 12, 40, 40); run(20)
check('trainer battle start', events():find('battle start %(trainer%)') ~= nil)
w16(PARTY + 0x56, 0); run(20)
check('faint logged', events():find('FAINTED: BULBA Lv6') ~= nil)
w8(0x03003078, 1); run(20)
check('battle lost', events():find('battle end %(trainer%): lost') ~= nil)
-- a catch
w8(0x03003078, 0); w32(0x02022b60, 0x04); set_mon(ENEMY, 0, 444, 'PIDGEY', 4, 15, 15); run(20)
set_mon(PARTY, 1, 444, 'PIDGEY', 4, 15, 15); w8(0x03003078, 1); run(20)
check('battle caught', events():find('battle end %(wild%): caught') ~= nil)
check('team add', events():find('team %+ PIDGEY Lv4') ~= nil)
-- badge
w8(SB1 + 0x1130 + (0x820 >> 3), 1); run(20)
check('badge', events():find('badges: 1') ~= nil)
-- F12 once per press
keys = { F12 = true }; run(5); keys = {}; run(5)
check('F12 snapshot', #shots == 1 and #states == 1 and events():find('BUG REPORTED %(F12%)') ~= nil)
-- L+R+Select: nothing before one second, one snapshot after
pad = { L = true, R = true, Select = true }; run(30)
check('combo needs a hold', #shots == 1)
run(40); pad = {}; run(5)
check('combo snapshot', #shots == 2 and events():find('BUG REPORTED %(L%+R%+Select%)') ~= nil)
local id = events():match('BUG REPORTED %(L%+R%+Select%) %-> bugs/([%d_%-]+)_%*')
local f = id and io.open(DIR .. '/bugs/' .. id .. '_info.txt', 'r'); local info = f and f:read('a') or ''; if f then f:close() end
check('info file', info:find('place: map 3.19') ~= nil and info:find('team: BULBA') ~= nil and info:find('Last events:') ~= nil)
local sv = id and io.open(DIR .. '/bugs/' .. id .. '_save.SaveRAM', 'rb'); check('save copied', sv ~= nil and #sv:read('a') == 131088); if sv then sv:close() end
check('on-screen message', #messages == 2)
-- prints go to the log
print('Nuz flush committed generation 3 frame 1'); print('Looking for client...')
check('prints logged', events():find('lua: Nuz flush committed generation 3') ~= nil and events():find('Looking for client') == nil)
-- a failure turns the logger off without raising
memory.read_u8 = function() error('boom') end
local ok = pcall(run, 20)
check('error contained', ok and events():find('logger stopped after an error') ~= nil)
run(20)
check('stopped after error', select(2, events():gsub('logger stopped', '')) == 1)
say(string.format('TOTAL %d passed, %d failed', passed, failed))
if failed > 0 then error('nuz_log tests failed') end
