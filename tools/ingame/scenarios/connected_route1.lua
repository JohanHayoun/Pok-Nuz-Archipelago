-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone
-- With the AP server and client: Route 1 is validated by reaching Viridian (Exploration),
-- the server records the check, and an item sent from the server reaches the bag.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local ok, why = T.travel('MAP_VIRIDIAN_CITY')
  T.check('walked to Viridian City', ok, why or T.where())
  T.shot('01_viridian')
  local sent = T.until_real(function() return T.server_log_has('Nuzlocke : Route 1%)') end, 60)
  T.check('server recorded the Route 1 zone check', sent)
  local key_before = #T.bag_list('key')
  local reward = T.until_real(function() return #T.bag_list('key') > key_before or T.party_count() > 1 end, 60, 'B', 60)
  T.check('Route 1 reward arrived (key item or Pokemon)', reward, 'key ' .. table.concat(T.bag_list('key'), ',') .. ' party ' .. T.party_count())
  T.request('/send Tester Potion')
  local got = T.until_real(function() return T.bag_has('items', 13) end, 60, 'B', 60)
  T.check('Potion sent by the server reached the bag', got, table.concat(T.bag_list('items'), ','))
  T.clear_text('B')
  T.shot('02_after_receipt')
end
