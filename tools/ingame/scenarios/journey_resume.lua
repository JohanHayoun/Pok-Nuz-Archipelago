-- Phase 2 of journey (run_ingame '-- then:'): the launcher restarts the same ROM and profile; the game must
-- continue from the save made at the end of phase 1, and the AP client must reconnect.
return function(T)
  local state = T.read_state(T.OUT .. '/../results/state.txt')
  T.check('phase 1 state found', state ~= nil)
  if not state then return end
  -- Title screen -> CONTINUE (first entry of the menu when a save exists).
  -- (B would back out of the CONTINUE menu, so only A here)
  T.wait(700); T.press('Start', 200)
  local ok = T.until_(function() return T.overworld() and T.sb1() ~= nil end, 6000, 'A', 90)
  T.check('continued the saved game to the overworld', ok)
  if not ok then return end
  T.wait(120); T.clear_text('B')
  local name, x, y = T.where()
  T.check('same place as the save', name == state.map and tostring(x) == state.x and tostring(y) == state.y,
          string.format('%s %d,%d (saved %s %s,%s)', name, x, y, state.map, state.x, state.y))
  T.check('Boulder Badge kept', tostring(T.flag(0x820)) == state.badge)
  T.check('Pokedex kept', tostring(T.flag(0x829)) == state.dex)
  T.check('same team size', tostring(T.party_count()) == state.party, T.party_count() .. ' vs ' .. state.party)
  -- The AP client stays connected to the server and reconnects to the new BizHawk (client.log next to server.log).
  local client_log = (os.getenv('NUZ_TEST_SERVER_LOG') or ''):gsub('server%.log$', 'client.log')
  T.check('AP client reconnected to the restarted game',
          T.until_real(function()
            local f = io.open(client_log, 'r'); if not f then return false end
            local text = f:read('a'); f:close()
            local n = 0; for _ in text:gmatch('\nConnected to BizHawk') do n = n + 1 end
            return n >= 2
          end, 60, 'B', 60))
  T.shot('resumed')
end
