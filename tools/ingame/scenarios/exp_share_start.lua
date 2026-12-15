-- connected options: game_mode=nuzlocke_connected nuzlocke_check_mode=enter_zone nuzlocke_team_turnover=true nuzlocke_item_randomization=complet
-- C274 (user rule): the Exp. Share is never shuffled; every player starts with it. The ROM gives start items at a
-- new game and the server also sends them: the bag must hold exactly one Exp. Share.
return function(T)
  local C = dofile(T.scenario_dir .. '/common.lua')
  T.strong = true
  C.new_game(T)
  C.get_starter(T)
  local ok, why = T.travel('MAP_PALLET_TOWN')
  T.check('walked out to Pallet Town', ok, why or T.where())
  T.until_real(function() return false end, 20, 'B', 60)   -- let the client deliver the start inventory
  local count, where = 0, {}
  for _, pocket in ipairs({ 'items', 'key' }) do
    for _, id in ipairs(T.bag_list(pocket)) do
      if id == 430 or id == 182 then count = count + 1; where[#where + 1] = pocket .. ':' .. id end
    end
  end
  -- quantities are stored encrypted with the save's key: compare with the other key items (each held once)
  local base, raw, others = T.u32(0x02039b30 + 8), nil, {}
  for i = 0, T.u8(0x02039b30 + 12) - 1 do
    local id = T.u16(base + 4 * i)
    if id == 430 or id == 182 then raw = T.u16(base + 4 * i + 2) elseif id ~= 0 then others[#others + 1] = T.u16(base + 4 * i + 2) end
  end
  T.check('its quantity is 1 (same as the other key items)', raw ~= nil and #others > 0 and raw == others[1],
          tostring(raw) .. ' vs ' .. table.concat(others, ','))
  T.check('the bag holds the Exp. Share once', count == 1, count .. ' (' .. table.concat(where, ',') .. ') key=' .. table.concat(T.bag_list('key'), ','))
  T.shot('01_bag')
end
