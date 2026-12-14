-- Driven by run_play.py through the real one-button flow (ArchipelagoLauncher "Pokemon Nuz'" --solo).
-- Reaching Viridian validates Route 1 (Exploration); its reward must come back from the local server.
return function(T)
  local C = dofile(T.scenario_dir .. '/../scenarios/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local ok, why = T.travel('MAP_VIRIDIAN_CITY')
  T.check('walked to Viridian City', ok, why or T.where())
  -- The reward can be a Pokemon, a key item or a badge: check the local server saw the check and sent it.
  local sent = T.until_real(function() return T.server_log_has('Tester sent [^\n]-to Tester %(Nuzlocke : Route 1%)') end, 90, 'B', 60)
  T.check('local server received the Route 1 check and sent its reward', sent)
  T.shot('01_viridian')
end
