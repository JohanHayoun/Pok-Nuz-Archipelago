-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone nuzlocke_item_randomization=pokemon_uniquement
-- Pokemon-only item mode: the Route 1 zone reward is a Pokemon, and Oak's Parcel is still given by
-- the Viridian Mart clerk as in the original game (not an AP check).
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local start_keys = table.concat(T.bag_list('key'), ',')
  T.log('starting key items: ' .. start_keys)
  local ok, why = T.travel('MAP_VIRIDIAN_CITY')
  T.check('walked to Viridian City', ok, why or T.where())
  T.check('server recorded the Route 1 zone check', T.until_real(function() return T.server_log_has('Nuzlocke : Route 1%)') end, 60))
  T.check('server says the Route 1 reward is a Pokemon', T.server_log_has('Pok[^\n]-mon: [^\n]-%(Nuzlocke : Route 1%)'))
  local got_mon = T.until_real(function() return T.party_count() >= 2 end, 60, 'B', 60)
  T.check('Route 1 Pokemon reward joined the party', got_mon, 'party ' .. T.party_count())
  T.clear_text('B')
  T.check('no key item arrived from AP', table.concat(T.bag_list('key'), ',') == start_keys, table.concat(T.bag_list('key'), ','))
  ok, why = T.travel('MAP_VIRIDIAN_CITY_MART')
  T.check('entered the Viridian Mart', ok, why or T.where())
  local parcel = T.until_(function() return T.bag_has('key', 339) end, 3000, 'B', 30)
  T.check("clerk gave Oak's Parcel natively", parcel, table.concat(T.bag_list('key'), ','))
  T.clear_text('B')
  T.shot('01_parcel')
  T.wait(600)
  T.check("Oak's Parcel spot is not an AP check", not T.server_log_has('Parcel'))
end
