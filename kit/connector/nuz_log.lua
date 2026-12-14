-- C257 play log + bug snapshots for testers.
-- Writes <NUZ_LOG_DIR>/events.txt (one line per game event) and, when the player presses F12 or holds
-- L + R + Select for one second, a bug snapshot in <NUZ_LOG_DIR>/bugs/ (screenshot, savestate, save files, state).
-- It only reads game memory. It must never break the game: every call is guarded and the first error
-- turns the logger off (logged once).
local M = {}

local BUS = 'System Bus'
local SB1_PTR, OVERWORLD = 0x03004f58, 0x03003078        -- gSaveBlock1Ptr, gMain.inOverworld (AP guard)
local PARTY, ENEMY = 0x02024298, 0x02024040               -- gPlayerParty, gEnemyParty (extracted_data)
local BATTLE_FLAGS = 0x02022b60                           -- gBattleTypeFlags
local FLAGS = 0x1130                                      -- event flags in SaveBlock1 (AP FRLG layout)
local SAMPLE = 10                                          -- game-state sampling period (frames)
local HOLD = 60                                            -- L+R+Select hold time (frames)

local function u8(a) return memory.read_u8(a, BUS) end
local function u16(a) return memory.read_u16_le(a, BUS) end
local function u32(a) return memory.read_u32_le(a, BUS) end

-- Gen 3 text (English): letters, digits, a few signs.
local CHARS = { [0x00] = ' ', [0xAB] = '!', [0xAC] = '?', [0xAD] = '.', [0xAE] = '-', [0xB3] = "'", [0xB4] = "'",
                [0xB5] = '(M)', [0xB6] = '(F)', [0xB8] = ',', [0xBA] = '/' }
for i = 0, 9 do CHARS[0xA1 + i] = string.char(48 + i) end
for i = 0, 25 do CHARS[0xBB + i] = string.char(65 + i); CHARS[0xD5 + i] = string.char(97 + i) end
local function text(a, n)
  local out = {}
  for i = 0, n - 1 do
    local c = u8(a + i); if c == 0xFF then break end
    out[#out + 1] = CHARS[c] or '?'
  end
  return table.concat(out)
end

local function sb1() local p = u32(SB1_PTR); if p >= 0x02000000 and p < 0x02040000 then return p end end
local function flag(id) local b = sb1(); return b and (u8(b + FLAGS + (id >> 3)) >> (id & 7)) & 1 == 1 end
local function mon(base, i)
  local a = base + 100 * i
  if u32(a) == 0 and u32(a + 4) == 0 then return nil end
  return { pid = u32(a), name = text(a + 8, 10), level = u8(a + 0x54), hp = u16(a + 0x56), max = u16(a + 0x58) }
end
local function team(base)
  local t = {}
  for i = 0, 5 do local m = mon(base, i); if m then t[#t + 1] = m end end
  return t
end
local function team_text(t)
  local parts = {}
  for _, m in ipairs(t) do parts[#parts + 1] = string.format('%s Lv%d %d/%d', m.name, m.level, m.hp, m.max) end
  return #parts > 0 and table.concat(parts, ', ') or '(none)'
end
local function place()
  local b = sb1(); if not b then return nil end
  return string.format('map %d.%d (%d,%d)', u8(b + 4), u8(b + 5), memory.read_s16_le(b, BUS), memory.read_s16_le(b + 2, BUS))
end
local function badges()
  local got = {}
  for i = 0, 7 do if flag(0x820 + i) then got[#got + 1] = tostring(i + 1) end end
  return #got > 0 and table.concat(got, ',') or 'none'
end

function M.install(dir)
  dir = dir:gsub('[/\\]$', '')
  local file = assert(io.open(dir .. '/events.txt', 'a'))
  local recent, alive = {}, true
  local function stamp() return os.date('%Y-%m-%d %H:%M:%S') end
  local function write(s)
    local l = string.format('%s [%d] %s', stamp(), emu.framecount(), s)
    file:write(l, '\n'); file:flush()
    recent[#recent + 1] = l; if #recent > 400 then table.remove(recent, 1) end
  end
  M.write = write

  -- Lua prints (AP connector, save bridge) go to the log too.
  local real_print = print
  print = function(...)
    local parts = {}
    for i = 1, select('#', ...) do parts[#parts + 1] = tostring((select(i, ...))) end
    local s = table.concat(parts, ' ')
    if alive and s ~= 'Looking for client...' then pcall(write, 'lua: ' .. s) end
    return real_print(...)
  end

  local ok_info, info = pcall(function()
    return string.format('session start: ROM %s, BizHawk %s, %s', gameinfo.getromname(), client.getversion(), _VERSION)
  end)
  write(ok_info and info or 'session start')

  -- state remembered between samples
  local last_place, last_party, last_badges, team_seen = nil, {}, nil, false
  local battle = nil          -- { enemy_pid, kind, party_before }
  local held, bug_count, f12_down = 0, 0, false

  local function snapshot(how)
    bug_count = bug_count + 1
    local id = os.date('%Y-%m-%d_%H-%M-%S') .. string.format('_%02d', bug_count)
    local base = dir .. '/bugs/' .. id
    write('=== BUG REPORTED (' .. how .. ') -> bugs/' .. id .. '_* ===')
    pcall(client.screenshot, base .. '_screen.png')
    pcall(savestate.save, base .. '_state.State')
    -- the save files as they are on disk
    local save_dir = os.getenv('NUZ_EXPECTED_SAVE_DIR')
    if save_dir then
      local name = gameinfo.getromname()
      for _, suffix in ipairs({ '.SaveRAM', '.SaveRAM.nuz-committed' }) do
        local src = io.open(save_dir .. '/' .. name .. suffix, 'rb')
        if src then
          local data = src:read('a'); src:close()
          local dst = io.open(base .. '_save' .. suffix, 'wb')
          if dst then dst:write(data); dst:close() end
        end
      end
    end
    local f = io.open(base .. '_info.txt', 'w')
    if f then
      f:write('Nuz bug report ', id, ' (', how, ')\n')
      f:write('ROM: ', tostring(gameinfo.getromname()), '\nBizHawk: ', tostring(client.getversion()), '\n')
      f:write('frame: ', emu.framecount(), '\n')
      f:write('place: ', tostring(place()), '\n')
      f:write('in overworld: ', tostring(u8(OVERWORLD) == 1), ', battle flags: ', string.format('%08x', u32(BATTLE_FLAGS)), '\n')
      f:write('team: ', team_text(team(PARTY)), '\n')
      if battle and battle.open then f:write('enemy: ', team_text(team(ENEMY)), '\n') end
      f:write('badges: ', badges(), '\n\nLast events:\n')
      for _, l in ipairs(recent) do f:write(l, '\n') end
      f:close()
    end
    gui.addmessage('Bug saved in nuz_logs - thank you! Tell us what you expected.')
  end
  M.snapshot = snapshot

  local function sample()
    local ow = u8(OVERWORLD) == 1
    -- battles: a new enemy party (wild mon created, trainer party loaded) while out of the overworld
    local enemy_pid = u32(ENEMY)
    if not ow and enemy_pid ~= 0 and u16(ENEMY + 0x58) > 0 and (not battle or battle.enemy_pid ~= enemy_pid) and not (battle and battle.open) then
      local kind = (u32(BATTLE_FLAGS) & 0x08) ~= 0 and 'trainer' or 'wild'
      battle = { enemy_pid = enemy_pid, kind = kind, open = true, party_before = #team(PARTY) }
      write(string.format('battle start (%s): %s vs %s', kind, team_text(team(ENEMY)), team_text(team(PARTY))))
    end
    if battle and battle.open and ow then
      battle.open = false
      local enemy, mine = team(ENEMY), team(PARTY)
      local enemy_hp, my_hp = 0, 0
      for _, m in ipairs(enemy) do enemy_hp = enemy_hp + m.hp end
      for _, m in ipairs(mine) do my_hp = my_hp + m.hp end
      local result = (#mine > battle.party_before and 'caught') or (my_hp == 0 and 'lost') or
                     (enemy_hp == 0 and 'won') or 'ended (fled or other)'
      write(string.format('battle end (%s): %s; enemy %s; team %s', battle.kind, result, team_text(enemy), team_text(mine)))
    end
    -- team: new members, faints (Nuzlocke deaths), level ups, departures
    local party = team(PARTY)
    local before = {}
    for _, m in ipairs(last_party) do before[m.pid] = m end
    local now = {}
    for _, m in ipairs(party) do
      now[m.pid] = true
      local b = before[m.pid]
      if not b then
        if team_seen then write(string.format('team + %s Lv%d', m.name, m.level)) end
      else
        if b.hp > 0 and m.hp == 0 and m.max > 0 then write(string.format('FAINTED: %s Lv%d', m.name, m.level)) end
        if m.level > b.level then write(string.format('%s grew to Lv%d', m.name, m.level)) end
      end
    end
    for _, m in ipairs(last_party) do if not now[m.pid] then write(string.format('team - %s Lv%d', m.name, m.level)) end end
    if not team_seen and sb1() and ow then team_seen = true; write('team: ' .. team_text(party)) end
    last_party = party
    -- places (overworld only, so warps do not log half-loaded maps), badges
    if ow then
      local p = place()
      if p and (not last_place or p:match('^map [%d.]+') ~= last_place:match('^map [%d.]+')) then write('enter ' .. p) end
      last_place = p or last_place
      local b = badges()
      if last_badges and b ~= last_badges then write('badges: ' .. b) end
      last_badges = b
    end
  end

  local function frame()
    if not alive then return end
    local ok, err = pcall(function()
      if emu.framecount() % SAMPLE == 0 then sample() end
      -- hotkeys: F12 (keyboard), L + R + Select held one second (keyboard or gamepad)
      local keys = input.get()
      if keys.F12 then
        if not f12_down then f12_down = true; snapshot('F12') end
      else f12_down = false end
      local pad = joypad.get()
      if pad.L and pad.R and pad.Select then
        held = held + 1
        if held == HOLD then snapshot('L+R+Select') end
      else held = 0 end
    end)
    if not ok then
      alive = false
      pcall(write, 'logger stopped after an error: ' .. tostring(err))
    end
  end
  event.onframeend(frame, 'nuz_log')
end

return M
