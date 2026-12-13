ScriptHost:LoadScript("scripts/custom_items/class.lua")
ScriptHost:LoadScript("scripts/custom_items/custom_item.lua")
ScriptHost:LoadScript("scripts/custom_items/badges_gyms_requirement.lua")
ScriptHost:LoadScript("scripts/custom_items/cerulean_cave_requirement.lua")
ScriptHost:LoadScript("scripts/custom_items/entrance.lua")
ScriptHost:LoadScript("scripts/custom_items/fly_destination.lua")
ScriptHost:LoadScript("scripts/custom_items/fossil_requirement.lua")
ScriptHost:LoadScript("scripts/custom_items/pokedex.lua")
ScriptHost:LoadScript("scripts/custom_items/pokedex_requirement.lua")

BadgesGymsRequirement("Conseil 4 (Elite Four)", "elite_four_requirement", 8, 8)
BadgesGymsRequirement("Revanche du Conseil 4", "elite_four_rematch_requirement", 8, 8)
BadgesGymsRequirement("Passage de la Route 22", "route_22_gate_requirement", 7, 8)
BadgesGymsRequirement("Garde de la Route 23", "route_23_guard_requirement", 7, 8)
BadgesGymsRequirement("Arène de Jadielle (Viridian Gym)", "viridian_gym_requirement", 7, 7)
CeruleanCaveRequirement()
PokedexRequirement("Assistant du Prof. Chen · Route 2", "route_2_oaks_aide_requirement", 0)
PokedexRequirement("Assistant du Prof. Chen · Route 10", "route_10_oaks_aide_requirement", 0)
PokedexRequirement("Assistant du Prof. Chen · Route 11", "route_11_oaks_aide_requirement", 0)
PokedexRequirement("Assistant du Prof. Chen · Route 16", "route_16_oaks_aide_requirement", 0)
PokedexRequirement("Assistant du Prof. Chen · Route 15", "route_15_oaks_aide_requirement", 0)
FossilRequirement("Fossiles du Laboratoire Pokémon")
Pokedex()

WARPS = {}

for region, region_data in pairs(REGION_DATA) do
    if region_data["warps"] ~= nil then
        for warp, warp_data in pairs(region_data["warps"]) do
            Entrance(warp, region, "door_closed", "door_open")
            WARPS[warp] = true
        end
    end
    if region_data["flys"] ~= nil then
        for fly, fly_data in pairs(region_data["flys"]) do
            FlyDestination(fly, fly_data["image"], fly_data["fly_unlock"])
        end
    end
end
