-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=zone_challenge nuzlocke_item_randomization=pokemon_uniquement
-- then: journey_resume
-- frames: 400000
-- A longer run in Challenge mode with items in their original places ("Pokemon only"):
-- Route 1 (no trainers: 5 wild wins) -> Oak's Parcel -> Pokedex -> Route 2 -> Viridian Forest (all trainers)
-- -> Pewter Gym (Brock, Boulder Badge). Each zone must be validated on the AP server.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  -- Zones are a per-seed selection: expect the server to validate a zone only if this seed has it.
  local function zone_check(zone, how)
    if not T.zone_in_seed(zone) then T.log(zone .. ' is not a zone check in this seed'); return end
    local pat = 'Nuzlocke : ' .. zone:gsub('%p', '%%%0') .. '%)'
    T.check('server validated ' .. zone .. ' (' .. how .. ')',
            T.until_real(function() return T.server_log_has(pat) end, 60, 'B', 60))
    T.clear_text('B')
  end
  T.check('spoiler found', T.spoiler() ~= '')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  T.make_strong()
  T.check('flags readable (has a Pokemon)', T.flag(0x828))

  -- Route 1: no trainers, so Challenge counts five wild battles won.
  T.wild = 'fight'
  T.travel('MAP_ROUTE1')
  local ok, why = T.grind(5)
  T.log(string.format('battles: %d wild, %d trainer', T.battles.wild, T.battles.trainer))
  T.check('won 5 wild battles on Route 1', ok, why)
  zone_check('Route 1', '5 wild wins')
  T.wild = 'flee'

  -- Oak's Parcel (original place) and delivery.
  T.travel('MAP_VIRIDIAN_CITY_MART')
  T.check("got Oak's Parcel", T.until_(function() return T.bag_has('key', 339) end, 3000, 'B', 30))
  T.clear_text('B')
  ok, why = T.travel('MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB')
  T.check("reached Oak's lab", ok, why or T.where())
  if not ok then return end
  T.go(6, 4); T.face('Up')
  T.until_(function() return not T.bag_has('key', 339) end, 3000, 'A', 40)   -- talk to Oak, through his speech
  T.clear_text('B', 120)
  local delivered = T.flag(0x262)
  T.check("delivered Oak's Parcel", delivered and not T.bag_has('key', 339), table.concat(T.bag_list('key'), ','))
  T.check('has the Pokedex', T.flag(0x829))
  T.shot('01_parcel_delivered')
  if not delivered then return end   -- the old man blocks Viridian's north exit until then

  -- Viridian Forest: every trainer.
  ok, why = T.travel('MAP_VIRIDIAN_FOREST')
  T.check('reached Viridian Forest', ok, why or T.where())
  if not ok then return end
  local n = 0
  for _, o in ipairs(T.objects()) do
    if o.trainer == 1 then
      local fought, how = T.fight_trainer(o)
      T.log(string.format('forest trainer %d at %d,%d: %s', o.id, o.x, o.y, how))
      if fought then n = n + 1 end
    end
  end
  T.check('fought every Viridian Forest trainer', n == 5, n .. '/5')
  zone_check('Viridian Forest', 'all trainers')
  T.shot('02_forest')

  -- Pewter Gym: the Camper, then Brock.
  ok, why = T.travel('MAP_PEWTER_CITY_GYM')
  T.check('reached Pewter Gym', ok, why or T.where())
  if not ok then return end
  local gym = T.objects()
  local camper = T.fight_trainer(gym[2]); T.log('camper: ' .. tostring(camper))
  local brock = T.fight_trainer(gym[1])
  T.clear_text('B', 120)
  T.check('beat Brock', brock)
  T.check('Boulder Badge flag set', T.until_(function() return T.flag(0x820) end, 3000, 'B', 30))
  zone_check('Pewter City', 'gym leader')
  T.clear_text('B', 120)
  T.shot('03_badge')

  -- Save by hand and record the state; phase 2 (journey_resume) restarts the game and compares.
  T.check('autosaves were published during the run', (T.commits or 0) >= 1, tostring(T.commits))
  local saved = T.save_game()
  T.check('manual save published by the save bridge', saved, tostring(T.commits))
  local name, x, y = T.where()
  T.write_state(T.OUT .. '/state.txt', { map = name, x = x, y = y, badge = T.flag(0x820), party = T.party_count(),
                                         dex = T.flag(0x829) })
  T.log(string.format('saved state: %s %d,%d party %d', name, x, y, T.party_count()))
end
