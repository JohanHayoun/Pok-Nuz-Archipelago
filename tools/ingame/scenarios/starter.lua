-- options: game_mode=nuzlocke_connected
-- New game, Oak, take a starter, rival battle, back in control. Party must be 1 Pokemon.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  T.check('starts in bedroom', T.where() == 'MAP_PALLET_TOWN_PLAYERS_HOUSE_2F', T.where())
  local fought = C.get_starter(T)
  T.shot('01_after_rival')
  T.check('rival battle finished', fought)
  T.check('won the rival battle (still in the lab)', T.where() == 'MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB', T.where())
  T.check('still one Pokemon after rival', T.party_count() == 1, T.party_count())
  local ok, why = T.travel('MAP_ROUTE1')
  T.check('free to walk to Route 1', ok, why or T.where())
  T.shot('02_route1')
end
