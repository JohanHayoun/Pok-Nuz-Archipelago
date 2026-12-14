-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone nuzlocke_item_randomization=pokemon_uniquement
-- The test bot's battle moves: in wild battles on Route 1 it must use the test moves (Surf ...), not Tackle,
-- and win (T.wild = 'fight'), so Challenge wild-win counts are reliable.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  T.wild = 'fight'
  T.travel('MAP_ROUTE1')
  local ok, why = T.grind(3)
  T.check('won 3 wild battles on Route 1', ok, why)
  -- a test move went into the battle data (log line 'battle mon copies at ...' names where)
  T.check('test moves written into the battle data', T.last_mon_log ~= nil and T.last_mon_log:find('copies at') ~= nil,
          tostring(T.last_mon_log))
  T.shot('after')
end
