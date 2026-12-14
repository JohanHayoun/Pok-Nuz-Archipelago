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
  local function path(name, sx, sy, goal, allow, visited_out)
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
    if visited_out then for k in pairs(prev) do visited_out[k] = true end end
  end
  -- Every tile reachable on foot from (sx,sy) in map `name` (ledges one way), as a set of 'x,y'.
  local function flood(name, sx, sy)
    local seen = {}
    path(name, sx, sy, function() return false end, nil, seen)
    return seen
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

  -- Test moves written into our active battler (gBattleMons, plain memory; party data is encrypted):
  -- Surf hits nearly everything; Shadow Ball and Flamethrower are super effective on Shedinja (Wonder Guard);
  -- Flamethrower and Thunderbolt cover Water Absorb. on_battle rotates over the 4 slots, so one always lands.
  local TEST_MOVES = { 57, 247, 53, 85 }   -- Surf, Shadow Ball, Flamethrower, Thunderbolt
  -- Every copy of our boosted battler (attack..spDef at +0x02..+0x0A and max HP at +0x2C all 999 after
  -- T.make_strong()). The first match is a battle controller buffer; gBattleMons (what the move menu reads)
  -- comes later in EWRAM, so all matches are written.
  local battle_mons, rescans = {}, 0
  local function is_mon(a)
    return T.u16(a + 2) == 999 and T.u16(a + 4) == 999 and T.u16(a + 6) == 999 and T.u16(a + 8) == 999
       and T.u16(a + 10) == 999 and T.u16(a + 0x2C) == 999 and T.u16(a) > 0 and T.u16(a) < 440
  end
  local function find_battle_mons()
    -- gBattleMons is filled a moment after the battle starts (an earlier copy exists first): rescan on the
    -- first turns of every battle, then keep the list while it stays valid.
    -- once found, a copy stays ours while it holds the same species (a level-up recalculates its stats,
    -- which breaks the 999 pattern until give_test_moves writes them again)
    local valid = #battle_mons > 0 and rescans <= 0
    for _, a in ipairs(battle_mons) do if T.u16(a) ~= T.battle_species then valid = false end end
    if valid then return battle_mons end
    rescans = rescans - 1
    battle_mons = {}
    for a = 0x02000000, 0x0203FF00, 2 do
      if is_mon(a) then battle_mons[#battle_mons + 1] = a; T.battle_species = T.u16(a) end
    end
    local list = {}
    for _, a in ipairs(battle_mons) do list[#list + 1] = string.format('%08x', a) end
    local text = #list > 0 and ('battle mon copies at ' .. table.concat(list, ' ')) or 'battle mon not found'
    if text ~= T.last_mon_log then T.log(text); T.last_mon_log = text end
    return battle_mons
  end
  function T.give_test_moves()
    if not T.strong or T.overworld() then return false end
    local found = find_battle_mons()
    for _, a in ipairs(found) do
      -- keep the test boost through level-ups: stats, HP and max HP back to 999
      for off = 2, 10, 2 do memory.write_u16_le(a + off, 999, 'System Bus') end
      memory.write_u16_le(a + 0x28, 999, 'System Bus'); memory.write_u16_le(a + 0x2C, 999, 'System Bus')
      for i = 1, 4 do
        memory.write_u16_le(a + 0x0C + 2 * (i - 1), TEST_MOVES[i], 'System Bus')
        memory.write_u8(a + 0x24 + (i - 1), 30, 'System Bus')
      end
    end
    return #found > 0
  end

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
    if trainer or T.wild ~= 'fight' then
      for k = 0, 3 do
        if not trainer then plans[#plans + 1] = RUN end
        plans[#plans + 1] = fight(k)
      end
    else  -- T.wild == 'fight' (Challenge zones without trainers count wild wins): attack, flee only as a last resort
      for _ = 1, 2 do for k = 0, 3 do plans[#plans + 1] = fight(k) end end
      plans[#plans + 1] = RUN
    end
    rescans = 4
    T.battles = T.battles or { wild = 0, trainer = 0 }
    if trainer then T.battles.trainer = T.battles.trainer + 1 else T.battles.wild = T.battles.wild + 1 end
    local n = 0
    local function done() return T.overworld() and T.settled(30) end
    T.until_(function()
      if done() then return true end
      if n > 0 and n % 10 == 0 then T.shot(string.format('battle_%07d', T.frame())) end  -- long battle: keep evidence
      n = n + 1
      if T.strong then T.give_test_moves() end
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
      if not p and next(blocked_set(name)) then
        -- learned walls can be wrong (a bump during an arrival animation): forget them once and retry
        T.log('no path: forgetting learned blocks in ' .. name); learned[name] = {}
        p = path(name, x, y, goal, opts.allow)
      end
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
  -- Step across a map edge; a wild battle on that step (edge tiles can be tall grass) is fought, then retried.
  local function step_out(from, d)
    for _ = 1, 5 do
      local _, why = step(d)
      if why == 'battle' then T.on_battle()
      elseif why == 'locked' then T.on_stuck(1, why) end
      if wait_map_change(from, 120) then T.settled(10); return true end
    end
    return false
  end

  -- Use a warp or connection from the current map toward map `to`.
  local function cross(name, edge)
    local m = M[name]
    if edge.kind == 'warp' then
      local w = edge.w
      local ok, gwhy = T.go(function(x, y) return x == w.x and y == w.y end)
      if not ok and tostring(gwhy):find('no path') then return false, gwhy end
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
      step_out(name, d); return T.where() ~= name
    end
    wait_map_change(name, 600)
    T.settled(10)
    return T.where() ~= name
  end

  -- Exits of map `name` reachable from (x,y): warps (tile or a neighbour reachable) and connections (an edge
  -- tile reachable), each with where it lands: {kind, w|c, tile={x,y} to walk to, to=map, ax, ay}.
  local function exits_from(name, x, y)
    local m = M[name]; local seen = flood(name, x, y); local out = {}
    local function reach(tx, ty) return seen[tx .. ',' .. ty] end
    for _, w in ipairs(m.warps) do
      local dest = M[w.to]
      local dw = dest and dest.warps[w.to_warp + 1]
      if dw and (reach(w.x, w.y) or reach(w.x + 1, w.y) or reach(w.x - 1, w.y) or reach(w.x, w.y + 1) or reach(w.x, w.y - 1)) then
        out[#out + 1] = { kind = 'warp', w = w, to = w.to, ax = dw.x, ay = dw.y }
      end
    end
    for _, c in ipairs(m.conns) do
      local dest = M[c.to]
      if dest then
        local tiles = {}
        if c.dir == 'north' or c.dir == 'south' then
          local ty = c.dir == 'north' and 0 or m.h - 1
          for tx = 0, m.w - 1 do tiles[#tiles + 1] = { tx, ty, tx - c.offset, c.dir == 'north' and dest.h - 1 or 0 } end
        else
          local tx = c.dir == 'west' and 0 or m.w - 1
          for ty = 0, m.h - 1 do tiles[#tiles + 1] = { tx, ty, c.dir == 'west' and dest.w - 1 or 0, ty - c.offset } end
        end
        local seen_dest = {}
        for _, t in ipairs(tiles) do
          local dc = cell(dest, t[3], t[4])
          if reach(t[1], t[2]) and (dc == '.' or dc == 'g') and not seen_dest[t[3] .. ',' .. t[4]] then
            -- one exit per landing region: skip landings already covered by a previous landing's flood
            local region = flood(c.to, t[3], t[4])
            local dup = false
            for k in pairs(seen_dest) do if region[k] then dup = true; break end end
            for k in pairs(region) do seen_dest[k] = true end
            if not dup then out[#out + 1] = { kind = 'conn', c = c, tile = { t[1], t[2] }, to = c.to, ax = t[3], ay = t[4] } end
          end
        end
      end
    end
    return out
  end

  -- Plan from the current position: BFS over (map, landing tile) nodes, using only reachable exits.
  local function plan_route(target)
    local name, x, y = T.where()
    local start = { map = name, x = x, y = y }
    local covered = {}   -- map -> set of tiles already flooded by a visited node
    local q, head = { start }, 1
    start.prev = false
    while head <= #q do
      local node = q[head]; head = head + 1
      if node.map == target then
        local first = node
        while first.prev and first.prev.prev do first = first.prev end
        return first.edge
      end
      covered[node.map] = covered[node.map] or {}
      for k in pairs(flood(node.map, node.x, node.y)) do covered[node.map][k] = true end
      for _, e in ipairs(exits_from(node.map, node.x, node.y)) do
        local cov = covered[e.to]
        if M[e.to] and not (cov and cov[e.ax .. ',' .. e.ay]) then
          local nxt = { map = e.to, x = e.ax, y = e.ay, prev = node, edge = e }
          covered[e.to] = covered[e.to] or {}; covered[e.to][e.ax .. ',' .. e.ay] = true
          q[#q + 1] = nxt
        end
      end
    end
  end

  -- Route across maps by warps and connections, re-planned from the real position after every crossing.
  function T.travel(target, opts)
    for _ = 1, 60 do
      local name = T.where()
      if name == target then return true end
      local edge = plan_route(target)
      if not edge then return false, 'no route from ' .. name .. ' to ' .. target end
      T.log('travel ' .. name .. ' -> ' .. edge.to .. ' (' .. edge.kind .. ')')
      local ok, why
      if edge.kind == 'conn' then
        local d = ({ north = 'Up', south = 'Down', west = 'Left', east = 'Right' })[edge.c.dir]
        ok, why = T.go(edge.tile[1], edge.tile[2])
        if ok and T.where() == name then step_out(name, d) end
      else
        ok, why = cross(name, edge)
      end
      if T.where() == name then
        T.log('cross failed: ' .. tostring(why))
        if opts and opts.strict then return false, why end
      end
    end
    return T.where() == target
  end

  -- Walk in tall grass of the current map until `n` more wild battles happened (T.wild decides fight/flee).
  function T.grind(n, max_steps)
    T.battles = T.battles or { wild = 0, trainer = 0 }
    local goal_count = T.battles.wild + n
    local name = T.where(); local m = M[name]
    local _, x, y = T.where()
    local ok = T.go(function(gx, gy) return cell(m, gx, gy) == 'g' and (cell(m, gx + 1, gy) == 'g' or cell(m, gx - 1, gy) == 'g') end)
    if not ok then return false, 'no grass reachable' end
    _, x, y = T.where()
    local d1, d2 = 'Right', 'Left'
    if cell(m, x + 1, y) ~= 'g' then d1, d2 = 'Left', 'Right' end
    for i = 1, max_steps or 2000 do
      if T.battles.wild >= goal_count then return true end
      local okstep, why = step((i % 2 == 1) and d1 or d2)
      if why == 'battle' then T.on_battle()
      elseif why == 'locked' then T.on_stuck(1, why) end
      if T.where() ~= name then return false, 'left the map' end
    end
    return T.battles.wild >= goal_count, 'steps exhausted'
  end

  -- Fight a trainer object of the current map (mapdata objs entry): walk next to it, face it, talk.
  -- If the trainer spots us on the way, that battle counts. Returns true if a trainer battle happened.
  function T.fight_trainer(o)
    T.battles = T.battles or { wild = 0, trainer = 0 }
    local before = T.battles.trainer
    local name = T.where()
    blocked_set(name)[o.x .. ',' .. o.y] = true
    local spots = { { 0, 1, 'Up' }, { 0, -1, 'Down' }, { 1, 0, 'Left' }, { -1, 0, 'Right' } }
    local how = 'no battle (already beaten?)'
    -- Retry: turning to face the trainer can take a step into tall grass and start a wild battle instead.
    for _ = 1, 4 do
      local ok = T.go(function(x, y)
        for _, s in ipairs(spots) do if x == o.x + s[1] and y == o.y + s[2] then return true end end
        return false
      end)
      if T.battles.trainer > before then T.clear_text('B'); return true, 'spotted' end
      if not ok then return false, 'could not reach trainer ' .. o.id end
      local _, x, y = T.where()
      for _, s in ipairs(spots) do
        if x == o.x + s[1] and y == o.y + s[2] then T.face(s[3]) end
      end
      if T.overworld() then T.press('A', 30) end
      local started = T.until_(function() return not T.overworld() end, 900, 'A', 40)
      if started then T.on_battle() else T.clear_text('B') end
      if T.battles.trainer > before then return true, 'fought' end
      if not started then return false, how end
      how = 'a wild battle got in the way'
    end
    return false, how
  end
  function T.objects(name) return (M[name or T.where()] or {}).objs or {} end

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
