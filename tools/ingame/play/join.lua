-- Driven by run_play.py --flow hostjoin: two-player game hosted with --host, played with --join.
-- The Route 1 check must reach the host's server (its reward may belong to the other player).
return function(T)
  local C = dofile(T.scenario_dir .. '/../scenarios/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local ok, why = T.travel('MAP_VIRIDIAN_CITY')
  T.check('walked to Viridian City', ok, why or T.where())
  T.check('host server recorded the Route 1 check', T.until_real(function() return T.server_log_has('Nuzlocke : Route 1%)') end, 90))
  T.shot('01_viridian')
end
