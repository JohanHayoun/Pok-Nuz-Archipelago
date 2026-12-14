-- run_play.py --flow resume|room, phase 2 (launcher --resume last): same save, same server game, reconnected.
return function(T)
  local state = T.read_state(T.OUT .. '/../results/state.txt')
  T.check('phase 1 state found', state ~= nil)
  if not state then return end
  T.wait(700); T.press('Start', 200)
  local ok = T.until_(function() return T.overworld() and T.sb1() ~= nil end, 6000, 'A', 90)
  T.check('continued the saved game to the overworld', ok)
  if not ok then return end
  T.wait(120); T.clear_text('B')
  local name, x, y = T.where()
  T.check('same place as the save', name == state.map and tostring(x) == state.x and tostring(y) == state.y,
          string.format('%s %d,%d (saved %s %s,%s)', name, x, y, state.map, state.x, state.y))
  T.check('same team size', tostring(T.party_count()) == state.party)
  -- The restarted server reloaded the game's progress (its .apsave), not a new game.
  T.check('server reloaded the saved game state', T.server_log_has('Loaded save file with [1-9]'))
  T.check('player reconnected to the server',
          T.until_real(function() return T.server_log_has('Tester %(Team #1%)[^\n]-has joined') end, 90, 'B', 60))
  T.shot('02_resumed')
end
