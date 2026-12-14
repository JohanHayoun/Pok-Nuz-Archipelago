-- run_play.py --flow resume|room, phase 1: play to Viridian (Route 1 check reaches the server), save, quit.
-- Phase 2 (resume.lua) is started with the launcher's --resume last.
return function(T)
  local C = dofile(T.scenario_dir .. '/../scenarios/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  local ok, why = T.travel('MAP_VIRIDIAN_CITY')
  T.check('walked to Viridian City', ok, why or T.where())
  T.check('server recorded the Route 1 check',
          T.until_real(function() return T.server_log_has('Nuzlocke : Route 1%)') end, 90, 'B', 60))
  T.wait(900)   -- let the server write its save (.apsave, every few seconds)
  -- The Nuz autosave may already have saved here; the manual save is tested by journey and bug_report.
  local saved = T.save_game()
  T.check('game saved (menu save or Nuz autosave)', saved or (T.commits or 0) > 0, 'commits ' .. tostring(T.commits))
  local name, x, y = T.where()
  T.write_state(T.OUT .. '/state.txt', { map = name, x = x, y = y, party = T.party_count() })
  T.shot('01_saved')
end
