-- options: game_mode=nuzlocke_connected
-- Boot, start a new game by mashing through the intro, reach the bedroom in the overworld.
return function(T)
  T.wait(700); T.shot('00_title')
  T.press('Start', 300); T.press('Start', 200); T.press('A', 600)
  local start = T.frame()
  local reached = T.until_(function() return T.overworld() and T.sb1() ~= nil end, 9000, 'A', 40)
  T.check('reached overworld after intro', reached, 'frames ' .. (T.frame() - start))
  T.wait(120)
  local g, n, x, y = T.map()
  T.log(string.format('map %d.%d at %d,%d party %d', g, n, x, y, T.party_count()))
  T.shot('01_after_intro')
  T.check('save block 1 pointer valid', T.sb1() ~= nil, string.format('%08x', T.u32(0x03004f58)))
end
