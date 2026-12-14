-- Overworld navigation for in-game scenarios, on top of the wrapper's T API.
-- Uses mapdata.lua (tools/ingame/mapdata.py, extracted from the same patched ROM).
return function(T, M)
  local DIR = { Up = {0, -1}, Down = {0, 1}, Left = {-1, 0}, Right = {1, 0} }
  local LEDGE_DIR = { ['v'] = 'Down', ['^'] = 'Up', ['<'] = 'Left', ['>'] = 'Right' }

  function T.where()
    local g, n, x, y = T.map()
    return M._by_id[g * 256 + n] or string.format('?%d.%d', g, n), x, y
  end
  local function cell(m, x, y)
    if x < 0 or y < 0 or x >= m.w or y >= m.h then return nil end
    local r = m.rows[y + 1]; return r:sub(x + 1, x + 1)
  end
  T.cell = function(x, y) local name = T.where(); return M[name] and cell(M[name], x, y) end

  -- Extra blocked tiles learned at runtime (NPCs, wrong behaviours), per map.
  local learned = {}
  local function blocked_set(name)
    learned[name] = learned[name] or {}
    return learned[name]
  end
  function T.block(x, y) local name = T.where(); blocked_set(name)[x .. ',' .. y] = true end

  -- BFS from (sx,sy) to any tile satisfying goal(x,y); returns list of directions.
  local function path(name, sx, sy, goal, allow)
    local m = M[name]; if not m then return nil end
    local extra = blocked_set(name)
    local prev, q, head = { [sx .. ',' .. sy] = false }, { {sx, sy} }, 1
    while head <= #q do
      local x, y = q[head][1], q[head][2]; head = head + 1
      if goal(x, y) then
        local out, k = {}, x .. ',' .. y
        while prev[k] do table.insert(out, 1, prev[k][3]); k = prev[k][1] .. ',' .. prev[k][2] end
        return out
      end
      for d, v in pairs(DIR) do
        local nx, ny = x + v[1], y + v[2]
        local c = cell(m, nx, ny)
        local key = nx .. ',' .. ny
        if c and prev[key] == nil and not extra[key] then
          local ok = c == '.' or c == 'g' or (allow and allow(nx, ny, c))
          if c == 'd' then ok = goal(nx, ny) end
          if LEDGE_DIR[c] == d then
            -- a ledge is jumped over: land two tiles away
            local lx, ly = nx + v[1], ny + v[2]
            local lc = cell(m, lx, ly)
            local lkey = lx .. ',' .. ly
            if lc and (lc == '.' or lc == 'g') and prev[lkey] == nil and not extra[lkey] then
              prev[lkey] = {x, y, d}; q[#q + 1] = {lx, ly}
            end
            ok = false
          end
          if ok then prev[key] = {x, y, d}; q[#q + 1] = {nx, ny} end
        end
      end
    end
  end

  -- One step: hold the direction until the position (or map) changes.
  local FACE = { Down = 1, Up = 2, Left = 3, Right = 4 }
  -- Free = in the overworld and the player object is not frozen by a script or text box.
  -- 0x03000eb1: global script context mode (found by RAM diff: 0 when free; non-zero during signs,
  -- cutscenes, give-Pokemon prompts). The frozen bit alone misses some text boxes.
  function T.script_running() return T.u8(0x03000eb1) ~= 0 end
  function T.free() return T.overworld() and not T.script_running() and T.frozen() == false end
  -- Returns true (moved), false,'locked' (script/text) or false,'bump' (faced it, did not move).
  local function step(d)
    local name, x, y = T.where()
    if not T.overworld() then return false, 'battle' end
    if not T.free() then return false, 'locked' end
    for _ = 1, 40 do
      if not T.overworld() then return false, 'battle' end
      T.hold(d, 1)
      local n2, x2, y2 = T.where()
      if n2 ~= name or x2 ~= x or y2 ~= y then
        T.wait(2)
        return true
      end
    end
    if not T.free() then return false, 'locked' end
    return false, (T.facing() == FACE[d]) and 'bump' or 'noturn'
  end
  T.step = step

  -- Called when the overworld is interrupted (battle, whiteout text). Default: mash A until free.
  T.on_battle = T.on_battle or function()
    -- Each turn plan starts with B presses (clear text, back out of any submenu; harmless in the action menu).
    -- Wild battles alternate RUN with attacking, the attack rotating over move slots 1-4:
    --   * only attacking can loop forever (Tackle vs a randomized Shedinja with Wonder Guard, until no PP);
    --   * only running can loop forever (Arena Trap, Shadow Tag, Magnet Pull block escape).
    -- Trainer battles (gBattleTypeFlags 0x08) cannot be fled: attack only, still rotating moves.
    -- Action menu grid: FIGHT BAG / POKEMON RUN; move grid: 1 2 / 3 4. Up+Left resets either cursor to the top left.
    T.wait(10)
    local trainer = not T.overworld() and (T.u32(0x02022b60) & 0x08) ~= 0
    T.log('interrupted by battle/text at ' .. T.where() .. (T.overworld() and '' or (trainer and ' (trainer battle)' or ' (wild battle)')))
    local CLEAR = { 'B', 'B', 'B', 'B', 'B', 'B' }
    local RUN = { 'Down', 'Right', 'A' }
    local function fight(k)
      local keys = { 'Up', 'Left', 'A', 'Up', 'Left' }
      if k % 2 == 1 then keys[#keys + 1] = 'Right' end
      if k >= 2 then keys[#keys + 1] = 'Down' end
      keys[#keys + 1] = 'A'; return keys
    end
    local plans = {}
    for k = 0, 3 do
      if not trainer then plans[#plans + 1] = RUN end
      plans[#plans + 1] = fight(k)
    end
    local n = 0
    local function done() return T.overworld() and T.settled(30) end
    T.until_(function()
      if done() then return true end
      if n > 0 and n % 10 == 0 then T.shot(string.format('battle_%07d', T.frame())) end  -- long battle: keep evidence
      n = n + 1
      local plan = plans[(n - 1) % #plans + 1]
      for _, key in ipairs(CLEAR) do if T.overworld() then return false end; T.hold(key, 4); T.wait(16) end
      for _, key in ipairs(plan) do if T.overworld() then return false end; T.hold(key, 4); T.wait(10) end
      T.wait(60)
      return false
    end, 30000)
    T.clear_text('B')
    if T.strong then T.make_strong() end  -- a level-up in that battle recalculated the stats
  end
  -- Called when a step fails (script, NPC, dialog). Default: tap B to close text.
  T.on_stuck = T.on_stuck or function(tries, why) if why == 'locked' then T.press('B', 20) else T.wait(20) end end

  -- Walk to a tile of the current map that satisfies goal (or exact x,y).
  function T.go(goal_or_x, y_or_nil, opts)
    opts = opts or {}
    local goal = goal_or_x
    if type(goal_or_x) == 'number' then local gx, gy = goal_or_x, y_or_nil; goal = function(x, y) return x == gx and y == gy end end
    local start_map = T.where()
    local fails, locked_for = 0, 0
    while true do
      local name, x, y = T.where()
      if name ~= start_map then return true, 'map changed' end
      if goal(x, y) then return true end
      local p = path(name, x, y, goal, opts.allow)
      if not p then
        local b = {}; for k in pairs(blocked_set(name)) do b[#b + 1] = k end
        return false, string.format('no path in %s from %d,%d (learned blocks: %s)', name, x, y, table.concat(b, ' '))
      end
      local moved = true
      for i = 1, math.min(#p, opts.replan_every or 6) do
        local n0, x0, y0 = T.where()
        local stepped, why = step(p[i])
        if why == 'battle' then
          if opts.stop_on_battle then return false, 'battle' end
          T.on_battle(); break
        end
        if not stepped then
          moved = false
          local v = DIR[p[i]]
          if why ~= 'locked' then fails = fails + 1 end
          if why == 'bump' and fails % 3 == 0 then blocked_set(name)[(x0 + v[1]) .. ',' .. (y0 + v[2])] = true; T.log('learned block ' .. name .. ' ' .. (x0 + v[1]) .. ',' .. (y0 + v[2])) end
          T.on_stuck(fails, why)
          if why == 'locked' then locked_for = (locked_for or 0) + 1; if locked_for > 600 then return false, 'locked by a script for too long' end end
          break
        end
        local n1 = T.where(); if n1 ~= n0 then return true, 'map changed' end
      end
      if moved then fails = 0 end
      if fails > 30 then return false, string.format('stuck in %s at %d,%d', name, x, y) end
    end
  end

  local function wait_map_change(from, timeout)
    return T.until_(function() local n = T.where(); return n ~= from and T.overworld() end, timeout or 600)
  end

  -- Use a warp or connection from the current map toward map `to`.
  local function cross(name, edge)
    local m = M[name]
    if edge.kind == 'warp' then
      local w = edge.w
      local ok = T.go(function(x, y) return x == w.x and y == w.y end)
      local now = T.where()
      if now == name then
        -- standing on a mat/stairs warp: walk "into" it
        for _, d in ipairs({'Down', 'Up', 'Left', 'Right'}) do
          T.hold(d, 20); T.wait(10)
          if T.where() ~= name then break end
        end
      end
    else
      local d = ({ north = 'Up', south = 'Down', west = 'Left', east = 'Right' })[edge.c.dir]
      local onedge = function(x, y)
        return (d == 'Up' and y == 0) or (d == 'Down' and y == m.h - 1) or (d == 'Left' and x == 0) or (d == 'Right' and x == m.w - 1)
      end
      local ok, why = T.go(onedge)
      if not ok then return false, why end
      step(d)
    end
    wait_map_change(name, 600)
    T.settled(10)
    return T.where() ~= name
  end

  -- Route across maps by warps and connections (BFS over the map graph).
  function T.travel(target, opts)
    for _ = 1, 60 do
      local name = T.where()
      if name == target then return true end
      local prev, q, head = { [name] = false }, { name }, 1
      while head <= #q and prev[target] == nil do
        local cur = q[head]; head = head + 1
        local m = M[cur]
        if m then
          for _, w in ipairs(m.warps) do
            if M[w.to] and prev[w.to] == nil then prev[w.to] = { cur, { kind = 'warp', w = w } }; q[#q + 1] = w.to end
          end
          for _, c in ipairs(m.conns) do
            if M[c.to] and prev[c.to] == nil then prev[c.to] = { cur, { kind = 'conn', c = c } }; q[#q + 1] = c.to end
          end
        end
      end
      if prev[target] == nil then return false, 'no route from ' .. name .. ' to ' .. target end
      local k = target
      while prev[k][1] ~= name do k = prev[k][1] end
      local edge = prev[k][2]
      T.log('travel ' .. name .. ' -> ' .. k .. ' (' .. edge.kind .. ')')
      local ok, why = cross(name, edge)
      if not ok and T.where() == name then
        T.log('cross failed: ' .. tostring(why))
        if opts and opts.strict then return false, why end
      end
    end
    return T.where() == target
  end

  -- Face a direction and press A (talk / interact).
  -- Turn to a direction (without stepping if the tile ahead is blocked). Returns true if facing it.
  function T.face(d)
    for _ = 1, 3 do
      if T.facing() == FACE[d] then return true end
      for _ = 1, 6 do T.hold(d, 1); if T.facing() == FACE[d] then break end end
      T.wait(6)
    end
    return T.facing() == FACE[d]
  end
  function T.interact(d)
    if d and not T.face(d) then T.log('could not face ' .. d) end
    T.press('A', 30)
  end
  -- Mash a button until the overworld is controllable again (text closed, battle over).
  function T.clear_text(button, max)
    for _ = 1, max or 60 do
      local free = true
      for _ = 1, 30 do if not T.free() then free = false; break end; T.wait(1) end
      if free then return true end
      T.press(button or 'B', 20)
    end
    return false
  end
end
