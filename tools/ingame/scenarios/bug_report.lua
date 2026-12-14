-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone nuzlocke_item_randomization=pokemon_uniquement
-- Tester play log (kit/connector/nuz_log.lua): events.txt records places, team and battles; holding L+R+Select
-- one second saves a bug snapshot (screenshot, savestate, save files, info) in <session>/bugs/.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  local dir = os.getenv('NUZ_LOG_DIR')
  T.check('launcher made a session log folder', dir ~= nil and dir ~= '', tostring(dir))
  if not dir then return end
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  T.wild = 'fight'
  T.travel('MAP_ROUTE1')
  T.grind(2)
  T.wild = 'flee'
  T.settled(30)
  T.check('saved the game', T.save_game())   -- so the snapshot has a save file to copy
  T.settled(30)
  T.hold({ 'L', 'R', 'Select' }, 75); T.wait(60)
  local function read(path) local f = io.open(path, 'rb'); if not f then return nil end; local d = f:read('a'); f:close(); return d end
  local events = read(dir .. '/events.txt') or ''
  T.check('events: session start', events:find('session start: ROM') ~= nil)
  T.check('events: team', events:find('team: ') ~= nil)
  T.check('events: entered a map', events:find('enter map %d+%.%d+') ~= nil)
  T.check('events: rival battle (trainer)', events:find('battle start %(trainer%)') ~= nil)
  T.check('events: wild battle start', events:find('battle start %(wild%)') ~= nil)
  T.check('events: wild battle won', events:find('battle end %(wild%): won') ~= nil)
  T.check('events: save bridge lines', events:find('lua: Nuz flush') ~= nil)
  local id = events:match('BUG REPORTED %(L%+R%+Select%) %-> bugs/([%d_%-]+)_%*')
  T.check('events: bug reported with L+R+Select', id ~= nil, tostring(id))
  if not id then return end
  local base = dir .. '/bugs/' .. id
  local info = read(base .. '_info.txt') or ''
  T.check('bug: info with place and team', info:find('place: map') ~= nil and info:find('team: ') ~= nil)
  T.check('bug: screenshot', (read(base .. '_screen.png') or ''):sub(2, 4) == 'PNG')
  T.check('bug: savestate', #(read(base .. '_state.State') or '') > 10000)
  T.check('bug: save file copy', #(read(base .. '_save.SaveRAM') or '') == 131088)
  T.shot('after_bug')
end
