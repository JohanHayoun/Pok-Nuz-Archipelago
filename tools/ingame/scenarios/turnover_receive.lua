-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone nuzlocke_team_turnover=true
-- C272: with Team Turn-Over on, items from outside this world must reach the game. A Pokemon reward
-- not found by this player (here sent by the server, player 0) used to stop every delivery
-- ("delivery suspended (journal-unavailable)" in the client).
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local party = T.party_count()
  -- A Pokemon reward of this seed (the game only accepts rewards from its own table).
  local mon = T.spoiler():match(' %- [^\n]-: (Pok[^:\n]-mon: [^\n]-%))')
  T.check('found a Pokemon reward in the spoiler', mon ~= nil)
  T.request('/send Tester ' .. (mon or 'Potion'))
  T.wait(300)
  local ok, why = T.travel('MAP_PALLET_TOWN')
  T.check('walked out to Pallet Town', ok, why or T.where())
  local got_mon = T.until_real(function() return T.party_count() > party end, 90, 'B', 60)
  T.check('Pokemon from outside this world joined the team', got_mon, 'party ' .. T.party_count())
  T.clear_text('B')
  T.request('/send Tester Potion')
  local got = T.until_real(function() return T.bag_has('items', 13) end, 60, 'B', 60)
  T.check('a later item still arrives (queue not stuck)', got, table.concat(T.bag_list('items'), ','))
  T.clear_text('B')
  T.shot('01_received')
end
