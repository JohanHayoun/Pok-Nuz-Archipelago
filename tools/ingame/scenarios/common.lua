local C = {}
-- Title screen -> new game -> bedroom, by mashing A through the intro.
function C.new_game(T)
  T.wait(700); T.press('Start', 300); T.press('Start', 200); T.press('A', 600)
  local ok = T.until_(function() return T.overworld() and T.sb1() ~= nil end, 9000, 'A', 40)
  T.check('new game reached the overworld', ok)
  T.wait(120)
end
-- Fight by always choosing the first move until back in the overworld. Returns frames spent.
-- Returns true if a battle started and ended (back to a free overworld).
function C.battle(T, max_frames)
  local start = T.frame()
  if not T.until_(function() return not T.overworld() end, 900, 'B', 30) then return false, 'no battle started' end
  T.log('battle started')
  local ok = T.until_(function() return T.overworld() end, max_frames or 20000, 'A', 30)
  T.log('battle ended after ' .. (T.frame() - start) .. ' frames')
  return ok, T.frame() - start
end
-- From the bedroom: Oak escorts us to the lab, take the left ball, beat (or lose to) the rival.
function C.get_starter(T)
  T.travel('MAP_PALLET_TOWN')
  T.go(13, 2); T.hold('Up', 20)
  T.until_(function() return T.where() == 'MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB' and T.settled(5) end, 6000, 'B', 30)
  T.clear_text('B')                                         -- Oak's speech
  local ok, why = T.go(8, 5); if not ok then T.log('go to ball failed: ' .. tostring(why)) end
  T.interact('Up')
  T.until_(function() return T.party_count() == 1 end, 3000, 'A', 40)
  T.clear_text('B')                                         -- nickname: no; rival picks
  T.check('received starter', T.party_count() == 1, 'party ' .. T.party_count())
  if T.strong then T.make_strong() end
  T.go(6, 9, { stop_on_battle = true })                    -- leaving triggers the rival battle
  local fought = C.battle(T, 30000)
  T.clear_text('B')
  return fought
end
return C
