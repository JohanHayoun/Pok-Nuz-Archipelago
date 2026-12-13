ScriptHost:LoadScript("scripts/autotracking/encounter_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/entrance_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/flag_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/item_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/location_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/nz_network_gates.lua")
ScriptHost:LoadScript("scripts/autotracking/nz_network_checks.lua")
ScriptHost:LoadScript("scripts/autotracking/nuz_zones.lua")
ScriptHost:LoadScript("scripts/autotracking/nuz_zone_challenge.lua")
ScriptHost:LoadScript("scripts/autotracking/pokemon_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/setting_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/tab_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/trainer_mapping.lua")

TRACKER_CHECKSUM = 0x4E555A01
NZ_IDENTITY_OK = false

CUR_INDEX = -1
PROG_CARD_KEY_COUNT = 0
PROG_PASS_COUNT = 0
PROG_ROD_COUNT = 0

PROG_CARD_KEY = {
    [0] = "card_key_2f",
    [1] = "card_key_3f",
    [2] = "card_key_4f",
    [3] = "card_key_5f",
    [4] = "card_key_6f",
    [5] = "card_key_7f",
    [6] = "card_key_8f",
    [7] = "card_key_9f",
    [8] = "card_key_10f",
    [9] = "card_key_11f"
}

PROG_PASS = {
    [0] = "tri_pass",
    [1] = "rainbow_pass"
}

PROG_PASS_SPLIT = {
    [0] = "one_pass",
    [1] = "two_pass",
    [2] = "three_pass",
    [3] = "four_pass",
    [4] = "five_pass",
    [5] = "six_pass",
    [6] = "seven_pass"
}

PROG_ROD = {
    [0] = "old_rod",
    [1] = "good_rod",
    [2] = "super_rod"
}

if Highlight then
    HIGHTLIGHT_LEVEL = {
        [0] = Highlight.Unspecified,
        [10] = Highlight.NoPriority,
        [20] = Highlight.Avoid,
        [30] = Highlight.Priority,
        [40] = Highlight.None
    }
end

DEXSANITY_LOCATIONS = {}
WILD_ENCOUNTER_LIST = {}
STATIC_ENCOUNTER_LIST = {}
POKEMON_TO_LOCATION = {}
FLY_DESTINATIONS = {}
ENTRANCES = {}

SEEN_POKEMON = {}
CAUGHT_POKEMON = {}

EVENT_ID = ""
FLY_UNLOCK_ID = ""
STATIC_ID = ""
POKEMON_ID = ""
POKEDEX_ID = ""
ENTRANCES_ID = ""
HINT_ID = ""

function resetItems()
    for _, value in pairs(ITEM_MAPPING) do
        if value[1] then
            local object = Tracker:FindObjectForCode(value[1])
            if object then
                if value[2] == "toggle" or value[2] == "progressive_toggle" then
                    object.Active = false
                elseif value[2] == "custom" then
                    local item = get_item(value[1])
                    if item then
                        item:setActive(0)
                    end
                end
            end
        end
    end
end

function resetLocations()
    for id, value in pairs(LOCATION_MAPPING) do
        for _, code in pairs(value) do
            local object = Tracker:FindObjectForCode(code)
            if object then
                if code:sub(1, 1) == "@" then
                    object.AvailableChestCount = object.ChestCount
                    object.Highlight = 0
                else
                    object.CurrentStage = 0
                    DEXSANITY_LOCATIONS[id] = code
                end
            end
        end
    end
end

function resetDarkCaves()
    for _, setting in pairs(ADDITIONAL_DARK_CAVES) do
        local object = Tracker:FindObjectForCode(setting)
        if object then
            object.CurrentStage = 0
        end
    end
end

function setTrainersanityVisibility()
    local checked_locations = Archipelago.CheckedLocations
    local missing_locations = Archipelago.MissingLocations
    remove_trainer_checks = {}
    for value, _ in pairs(TRAINER_MAPPING) do
        remove_trainer_checks[value] = true
    end
    for _, value in pairs(checked_locations) do
        if remove_trainer_checks[value] then
            remove_trainer_checks[value] = false
        end
    end
    for _, value in pairs(missing_locations) do
        if remove_trainer_checks[value] then
            remove_trainer_checks[value] = false
        end
    end
    for value, code in pairs(TRAINER_MAPPING) do
        local object = Tracker:FindObjectForCode(code)
        if object then
            if remove_trainer_checks[value] then
                object.Active = false
            else
                object.Active = true
            end
        end
    end
end

function setDexsanityLocations()
    local checked_locations = Archipelago.CheckedLocations
    local missing_locations = Archipelago.MissingLocations
    for _, value in pairs(checked_locations) do
        if DEXSANITY_LOCATIONS[value] then
            local object = Tracker:FindObjectForCode(DEXSANITY_LOCATIONS[value])
            if object then
                object.CurrentStage = 1
            end
        end
    end
    for _, value in pairs(missing_locations) do
        if DEXSANITY_LOCATIONS[value] then
            local object = Tracker:FindObjectForCode(DEXSANITY_LOCATIONS[value])
            if object then
                object.CurrentStage = 1
            end
        end
    end
end

function onClear(slot_data)
    NZ_IDENTITY_OK = false
    nz_zone_reset()
    local version_mismatch = Tracker:FindObjectForCode("version_mismatch")
    if type(slot_data) == "table" and slot_data["poptracker_checksum"] == TRACKER_CHECKSUM then
        NZ_IDENTITY_OK = true
        print("NZ_IDENTITY_ACCEPTED")
        version_mismatch.Active = false
    else
        version_mismatch.Active = true
        print("NZ_IDENTITY_REJECTED")
        resetItems()
        resetLocations()
        nz_network_sync(nil,nil)
        return
    end
    PLAYER_NUMBER = Archipelago.PlayerNumber or -1
    TEAM_NUMBER = Archipelago.TeamNumber or 0
    CUR_INDEX = -1
    PROG_CARD_KEY_COUNT = 0
    PROG_PASS_COUNT = 0
    PROG_ROD_COUNT = 0
    FLY_DESTINATIONS = {}
    ENTRANCES = {}
    DEXSANITY_LOCATIONS = {}
    POKEMON_TO_LOCATION = {}
    SEEN_POKEMON = {}
    CAUGHT_POKEMON = {}
    resetItems()
    resetLocations()
    nz_network_sync(Archipelago.CheckedLocations, Archipelago.MissingLocations)
    resetDarkCaves()
    if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
        print(dump_table(slot_data))
    end
    WILD_ENCOUNTER_LIST = slot_data["wild_encounters"]
    STATIC_ENCOUNTER_LIST = slot_data["static_encounters"]
    for location, dex_numbers in pairs(WILD_ENCOUNTER_LIST) do
        for _, dex_number in pairs(dex_numbers) do
            if POKEMON_TO_LOCATION[dex_number] == nil then
                POKEMON_TO_LOCATION[dex_number] = {}
            end
            table.insert(POKEMON_TO_LOCATION[dex_number], location)
        end
    end
    for key, value in pairs(slot_data) do
        if key == "remove_badge_requirement" then
            for hm, code in pairs(BADGE_FOR_HM) do
                local object = Tracker:FindObjectForCode(code)
                if object then
                    if table_contains(slot_data["remove_badge_requirement"], hm) then
                        object.CurrentStage = 0
                    else
                        object.CurrentStage = 1
                    end
                end
            end
        elseif key == "additional_dark_caves" then
            for _, setting in pairs(slot_data["additional_dark_caves"]) do
                local object = Tracker:FindObjectForCode(ADDITIONAL_DARK_CAVES[setting])
                if object then
                    object.CurrentStage = 1
                end
            end
        elseif key == "fly_destinations" then
            FLY_DESTINATIONS = slot_data["fly_destinations"]
        elseif key == "entrances" then
            ENTRANCES = slot_data["entrances"]
        elseif key == "rematchsanity" then
            local object = Tracker:FindObjectForCode("rematchsanity_setting")
            if object then
                if slot_data["rematchsanity"] == 1 then
                    if slot_data["rematch_requirements"] ~= 0 then
                        object.CurrentStage = 2
                    else
                        object.CurrentStage = 1
                    end
                else
                    object.CurrentStage = 0
                end
            end
        elseif SLOT_CODES[key] then
            local object = Tracker:FindObjectForCode(SLOT_CODES[key].code)
            if object then
                if SLOT_CODES[key].type == "toggle" then
                    object.Active = value
                elseif SLOT_CODES[key].type == "progressive" then
                    object.CurrentStage = SLOT_CODES[key].mapping[value]
                elseif SLOT_CODES[key].type == "consumable" then
                    object.AcquiredCount = value
                elseif SLOT_CODES[key].type == "requirement" then
                    local item = get_item(SLOT_CODES[key].code)
                    item:setType(SLOT_CODES[key].mapping[value])
                elseif SLOT_CODES[key].type == "requirement_count" then
                    local item = get_item(SLOT_CODES[key].code)
                    item:setStage(value)
                end
            elseif AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
                print(string.format("No setting could be found for key: %s", key))
            end
        end
    end
    if has("trainersanity_on") then
        setTrainersanityVisibility()
    end
    setDexsanityLocations()
    nz_zone_sync(slot_data, Archipelago.CheckedLocations, Archipelago.MissingLocations)
    if PLAYER_NUMBER > -1 then
        updateEvents(0, true)
        updateFlyUnlocks(0, true)
        updateStatics(0, true)
        updatePokemon({
            ["seen"] = {},
            ["caught"] = {}
        })
        updatePokedex(0)
        EVENT_ID = "pokemon_nuz_events_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        FLY_UNLOCK_ID = "pokemon_nuz_fly_unlocks_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        STATIC_ID = "pokemon_nuz_statics_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        POKEMON_ID = "pokemon_nuz_pokemon_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        POKEDEX_ID = "pokemon_nuz_pokedex_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        ENTRANCES_ID = "pokemon_nuz_entrances_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        HINT_ID = "_read_hints_" .. TEAM_NUMBER .. "_" .. PLAYER_NUMBER
        Archipelago:SetNotify({EVENT_ID, FLY_UNLOCK_ID, STATIC_ID, POKEMON_ID, POKEDEX_ID, ENTRANCES_ID, HINT_ID})
        Archipelago:Get({EVENT_ID, FLY_UNLOCK_ID, STATIC_ID, POKEMON_ID, POKEDEX_ID, ENTRANCES_ID, HINT_ID})
    end
end

function onItem(index, item_id, item_name, player_number)
    if not NZ_IDENTITY_OK then return end
    if index <= CUR_INDEX then
        return
    end
    CUR_INDEX = index
    local value = ITEM_MAPPING[item_id]
    if not value then
        return
    end
    if not value[1] then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("onItem: could not find code for id %s", item_id))
        end
        return
    end
    if value[1] == "prog_card_key" then
        addProgressiveCardKey()
    elseif value[1] == "prog_pass" then
        addProgressivePass()
    elseif value[1] == "prog_rod" then
        addProgressiveRod()
    else
        local object = Tracker:FindObjectForCode(value[1])
        if object then
            if value[2] == "toggle" or value[2] == "progressive_toggle" then
                object.Active = true
            elseif value[1] == "pokedex" then
                local item = get_item(value[1])
                item:setActive(1)
            end
        elseif AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("onItem: could not find object for code %s", v[1]))
        end
    end
end

function addProgressiveCardKey()
    if PROG_CARD_KEY_COUNT <= 9 then
        local object = Tracker:FindObjectForCode(PROG_CARD_KEY[PROG_CARD_KEY_COUNT])
        if object then
            object.Active = true
            PROG_CARD_KEY_COUNT = PROG_CARD_KEY_COUNT + 1
        end
    end
end

function addProgressivePass()
    if has("island_passes_vanilla") or has("island_passes_prog") then
        if PROG_PASS_COUNT <= 1 then
            local object = Tracker:FindObjectForCode(PROG_PASS[PROG_PASS_COUNT])
            if object then
                object.Active = true
                PROG_PASS_COUNT = PROG_PASS_COUNT + 1
            end
        end
    else
        if PROG_PASS_COUNT <= 6 then
            local object = Tracker:FindObjectForCode(PROG_PASS_SPLIT[PROG_PASS_COUNT])
            if object then
                object.Active = true
                PROG_PASS_COUNT = PROG_PASS_COUNT + 1
            end
        end
    end
end

function addProgressiveRod()
    if PROG_ROD_COUNT <= 2 then
        local object = Tracker:FindObjectForCode(PROG_ROD[PROG_ROD_COUNT])
        if object then
            object.Active = true
            PROG_ROD_COUNT = PROG_ROD_COUNT + 1
        end
    end
end

function onLocation(location_id, location_name)
    if not NZ_IDENTITY_OK then return end
    if nz_zone_check(location_id) then return end
    nz_network_check(location_id)
    local value = LOCATION_MAPPING[location_id]
    if not value then
        return
    end
    for _, code in pairs(value) do
        local object = Tracker:FindObjectForCode(code)
        if object then
            if code:sub(1, 1) == "@" then
                -- handled above, from the authoritative pending set
            else
                object.CurrentStage = 2
            end
        elseif AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("onLocation: could not find object for code %s", code))
        end
    end
end

function onNotify(key, value, old_value)
    if not NZ_IDENTITY_OK then return end
    if key == EVENT_ID then
        updateEvents(value, false)
    elseif key == FLY_UNLOCK_ID then
        updateFlyUnlocks(value, false)
    elseif key == STATIC_ID then
        updateStatics(value, false)
    elseif key == POKEMON_ID then
        updatePokemon(value)
    elseif key == POKEDEX_ID then
        updatePokedex(value)
    elseif key == ENTRANCES_ID then
        updateEntrances(value)
    elseif key == HINT_ID then
        updateHints(value)
    end
end

function onNotifyLaunch(key, value)
    if not NZ_IDENTITY_OK then return end
    if key == EVENT_ID then
        updateEvents(value, false)
    elseif key == FLY_UNLOCK_ID then
        updateFlyUnlocks(value, false)
    elseif key == STATIC_ID then
        updateStatics(value, false)
    elseif key == POKEMON_ID then
        updatePokemon(value)
    elseif key == POKEDEX_ID then
        updatePokedex(value)
    elseif key == ENTRANCES_ID then
        updateEntrances(value)
    elseif key == HINT_ID then
        updateHints(value)
    end
end

function onBounce(json)
    if not NZ_IDENTITY_OK then return end
    local data = json["data"]
    if data then
        if data["type"] == "MapUpdate" then
            updateMap(data["mapId"], data["sectionId"])
        end
    end
end

function updateEvents(value, reset)
    if value then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updateEvents: Value - %s", value))
        end
        for bit, event in pairs(EVENT_FLAG_MAPPING) do
            local bitmask = 2 ^ bit
            if reset or (value & bitmask ~= event.value) then
                event.value = value & bitmask
                if event.code == "fresh_water" or event.code == "soda_pop" or event.code == "lemonade" then
                    Tracker:FindObjectForCode(event.code).Active =
                        Tracker:FindObjectForCode(event.code).Active or event.value
                else
                    Tracker:FindObjectForCode(event.code).Active = event.value
                end
            end
        end
    end
end

function updateFlyUnlocks(value, reset)
    if value then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updateFlyUnlocks: Value - %s", value))
        end
        for bit, fly_unlock in pairs(FLY_UNLOCK_FLAG_MAPPING) do
            local bitmask = 2 ^ bit
            if reset or (value & bitmask ~= fly_unlock.value) then
                fly_unlock.value = value & bitmask
                Tracker:FindObjectForCode(fly_unlock.code).Active = fly_unlock.value
            end
        end
    end
end

function updateStatics(value, reset)
    if value then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updateStatics: Value - %s", value))
        end
        for bit, static in pairs(STATIC_FLAG_MAPPING) do
            local bitmask = 2 ^ bit
            if reset or (value & bitmask ~= static.value) then
                static.value = value & bitmask
                for _, name in pairs(static.names) do
                    if STATIC_ENCOUNTER_LIST[name] then
                        local dex_number = STATIC_ENCOUNTER_LIST[name]
                        local code = Tracker:FindObjectForCode(POKEMON_MAPPING[dex_number])
                        if CAUGHT_POKEMON[dex_number] or (SEEN_POKEMON[dex_number] and code.CurrentStage == 0) then
                            local object = Tracker:FindObjectForCode(ENCOUNTER_MAPPING_STATICS[name])
                            if object then
                                if static.value ~= 0 then
                                    object.AvailableChestCount = 0
                                else
                                    object.AvailableChestCount = object.ChestCount
                                end
                            end
                        end
                    end
                end
            end
        end
    end
end

function updatePokemon(pokemon)
    if pokemon then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updatePokemon: Pokemon - %s", dump_table(pokemon)))
        end
        local seen_pokemon = {}
        local caught_pokemon = {}
        for _, dex_number in pairs(pokemon["seen"]) do
            seen_pokemon[dex_number] = true
        end
        for _, dex_number in pairs(pokemon["caught"]) do
            caught_pokemon[dex_number] = true
        end
        for dex_number, code in pairs(POKEMON_MAPPING) do
            if caught_pokemon[dex_number] then
                Tracker:FindObjectForCode(code).Active = true
            else
                Tracker:FindObjectForCode(code).Active = false
            end
        end
        if has("encounter_tracking_on") then
            for key, location in pairs(ENCOUNTER_MAPPING_WILDS) do
                local object = Tracker:FindObjectForCode(location)
                if object and WILD_ENCOUNTER_LIST[key] ~= nil then
                    object.AvailableChestCount = #WILD_ENCOUNTER_LIST[key]
                end
            end
            for dex_number, encounters in pairs(POKEMON_TO_LOCATION) do
                local code = Tracker:FindObjectForCode(POKEMON_MAPPING[dex_number])
                if caught_pokemon[dex_number] or (seen_pokemon[dex_number] and code.CurrentStage == 0) then
                    for _, encounter in pairs(encounters) do
                        local object_name = ENCOUNTER_MAPPING_WILDS[encounter]
                        if object_name then
                            local object = Tracker:FindObjectForCode(object_name)
                            if object then
                                object.AvailableChestCount = object.AvailableChestCount - 1
                            end
                        end
                    end
                end
            end
        end
        for _, static in pairs(STATIC_FLAG_MAPPING) do
            for _, name in pairs(static.names) do
                if STATIC_ENCOUNTER_LIST[name] then
                    local dex_number = STATIC_ENCOUNTER_LIST[name]
                    local code = Tracker:FindObjectForCode(POKEMON_MAPPING[dex_number])
                    if caught_pokemon[dex_number] or (seen_pokemon[dex_number] and code.CurrentStage == 0) then
                        local object = Tracker:FindObjectForCode(ENCOUNTER_MAPPING_STATICS[name])
                        if object then
                            if static.value ~= 0 then
                                object.AvailableChestCount = 0
                            else
                                object.AvailableChestCount = object.ChestCount
                            end
                        end
                    end
                end
            end
        end
        SEEN_POKEMON = seen_pokemon
        CAUGHT_POKEMON = caught_pokemon
    end
end

function updatePokedex(value)
    if value then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updatePokedex: Value - %s", value))
        end
        local pokedex = get_item("pokedex")
        pokedex:setStage(value)
    end
end

function updateEntrances(entrances)
    if entrances then
        if AUTOTRACKER_ENABLE_DEBUG_LOGGING_AP then
            print(string.format("updateEntrances: Entrances - %s", dump_table(entrances)))
        end
        for map_id_str, warp_ids in pairs(entrances) do
            for _, warp_id in pairs(warp_ids) do
                local map_id = tonumber(map_id_str)
                local entrance_name = ENTRANCE_MAPPING[map_id][warp_id]
                if entrance_name then
                    local entrance = get_item(entrance_name)
                    if entrance then
                        entrance:setConnectedRegion(ENTRANCES[entrance_name])
                    end
                end
            end
        end
    end
end

local W02_TITLES = {
    ["3F Corridor"] = "Couloir du 3F",
    ["Access"] = "Accès",
    ["Additional Dark Caves"] = "Grottes sombres supplémentaires",
    ["Agatha's Room"] = "Salle d’Agatha",
    ["Altering Cave"] = "Grotte Métamo (Altering Cave)",
    ["Area"] = "Zone",
    ["Badge Guy's House"] = "Maison du spécialiste des badges",
    ["Base Path B10F"] = "Base · B10F",
    ["Base Path B11F"] = "Base · B11F",
    ["Base Path B1F"] = "Base · B1F",
    ["Base Path B2F"] = "Base · B2F",
    ["Base Path B3F"] = "Base · B3F",
    ["Base Path B4F"] = "Base · B4F",
    ["Base Path B5F"] = "Base · B5F",
    ["Base Path B6F"] = "Base · B6F",
    ["Base Path B7F"] = "Base · B7F",
    ["Base Path B8F"] = "Base · B8F",
    ["Base Path B9F"] = "Base · B9F",
    ["Berry Forest"] = "Bois Baies (Berry Forest)",
    ["Berry Powder Man's House"] = "Poudre Baie",
    ["Bike Shop"] = "Magasin de vélos",
    ["Bill's Grandpa's House"] = "Maison du grand-père de Léo",
    ["Birth Island"] = "Île Aurore (Birth Island)",
    ["Bond Bridge"] = "Pont du Lien (Bond Bridge)",
    ["Bruno's Room"] = "Salle d’Aldo",
    ["Canyon Entrance"] = "Entrée Canyon (Canyon Entrance)",
    ["Cape Brink"] = "Cap Falaise (Cape Brink)",
    ["Captain's Office"] = "Bureau du capitaine",
    ["Celadon City"] = "Céladopole (Celadon City)",
    ["Center"] = "Centre",
    ["Center (Bottom)"] = "Centre (bas)",
    ["Center (Top)"] = "Centre (haut)",
    ["Cerulean Cave"] = "Grotte Azurée (Cerulean Cave)",
    ["Cerulean City"] = "Azuria (Cerulean City)",
    ["Champion's Room"] = "Salle du Maître",
    ["Cinnabar Island"] = "Cramois’Île (Cinnabar Island)",
    ["Cities"] = "Villes",
    ["Condominiums"] = "Résidence",
    ["Copycat's House"] = "Maison de la Copieuse",
    ["Corridor"] = "Couloir",
    ["Cubone House"] = "Maison d’Osselait",
    ["Current Level Cap"] = "Niveau Limite Actuel",
    ["Day Care"] = "Pension",
    ["Deck"] = "Pont",
    ["Department Store"] = "Centre commercial",
    ["Diglett's Cave"] = "Cave Taupiqueur (Diglett's Cave)",
    ["Dilford Chamber"] = "Chambre Dilford (Dilford Chamber)",
    ["Dotted Hole"] = "Trou Percé (Dotted Hole)",
    ["Dungeons"] = "Donjons",
    ["East"] = "Est",
    ["East Entrance"] = "Entrée est",
    ["Elevator"] = "Ascenseur",
    ["Ember Spa"] = "Source Braise (Ember Spa)",
    ["Entrance"] = "Entrée",
    ["Entrances"] = "Entrées",
    ["Events"] = "Événements",
    ["Experiment Room"] = "Salle d’expérimentation",
    ["Exterior"] = "Extérieur",
    ["Extra Items"] = "Objets supplémentaires",
    ["Fishing House"] = "Maison du pêcheur",
    ["Five Island"] = "Île 5 (Five Island)",
    ["Five Island Town"] = "Ville Île 5 (Five Island Town)",
    ["Five Isle Meadow"] = "Pré de l’Île 5 (Five Isle Meadow)",
    ["Fly House"] = "Maison de Vol",
    ["Fly Unlocks"] = "Destinations de Vol",
    ["Forest"] = "Forêt",
    ["Fork"] = "Embranchement",
    ["Four Island"] = "Île 4 (Four Island)",
    ["Four Island Town"] = "Ville Île 4 (Four Island Town)",
    ["Fuchsia City"] = "Parmanie (Fuchsia City)",
    ["Game Corner"] = "Casino",
    ["Game Corner Prize Room"] = "Comptoir des prix du Casino",
    ["Gate"] = "Poste de garde",
    ["Green Path"] = "Chemin Vert (Green Path)",
    ["Gym"] = "Arène",
    ["Hall of Fame"] = "Panthéon",
    ["Hoenn Pokemon"] = "Pokémon de Hoenn",
    ["Hotel"] = "Hôtel",
    ["House"] = "Maison",
    ["Icefall Cave"] = "Grotte de Glace (Icefall Cave)",
    ["Indigo Plateau"] = "Plateau Indigo (Indigo Plateau)",
    ["Info House"] = "Maison d’information",
    ["Islands"] = "Îles",
    ["Items"] = "Objets",
    ["Items & Encounters"] = "Objets et rencontres",
    ["Johto Pokemon"] = "Pokémon de Johto",
    ["Kanto Pokemon"] = "Pokémon de Kanto",
    ["Kindle Road"] = "Route Tison (Kindle Road)",
    ["Kitchen"] = "Cuisine",
    ["Lance's Room"] = "Salle de Peter",
    ["Lavender Town"] = "Lavanville (Lavender Town)",
    ["League and postgame"] = "Ligue et après-Ligue",
    ["Level Cap"] = "Niveau Limite Actuel",
    ["Liptoo Chamber"] = "Chambre Liptoo (Liptoo Chamber)",
    ["Logic"] = "Logique",
    ["Lorelei's Room"] = "Salle d’Olga",
    ["Lost Cave"] = "Grotte Perdue (Lost Cave)",
    ["Lounge"] = "Salon",
    ["Mart"] = "Boutique Pokémon",
    ["Memorial Pillar"] = "Mémorial (Memorial Pillar)",
    ["Monean Chamber"] = "Chambre Monean (Monean Chamber)",
    ["Move Deleter's House"] = "Maison de l’Effaceur de Capacités",
    ["Mr. Psychic's House"] = "Maison de M. Psy",
    ["Mt. Ember"] = "Mont Braise (Mt. Ember)",
    ["Mt. Moon"] = "Mont Sélénite (Mt. Moon)",
    ["Museum"] = "Musée",
    ["Name Rater's House"] = "Maison du Spécialiste des Noms",
    ["Navel Rock"] = "Roc Nombri (Navel Rock)",
    ["Nidoran House"] = "Maison de Nidoran",
    ["North"] = "Nord",
    ["North Entrance"] = "Entrée nord",
    ["Oak's Lab"] = "Laboratoire du Prof. Chen",
    ["One Island"] = "Île 1 (One Island)",
    ["One Island Town"] = "Ville Île 1 (One Island Town)",
    ["Outcast Island"] = "Île du Lointain (Outcast Island)",
    ["Overworld"] = "Carte du monde",
    ["Pallet Town"] = "Bourg Palette (Pallet Town)",
    ["Party by seniority"] = "Équipe par ancienneté",
    ["Pattern Bush"] = "Forbuissons (Pattern Bush)",
    ["Pewter City"] = "Argenta (Pewter City)",
    ["Pidgey House"] = "Maison de Roucool",
    ["Player's House"] = "Maison du joueur",
    ["Pokemon Mansion"] = "Manoir Pokémon (Pokemon Mansion)",
    ["Pokemon Tower"] = "Tour Pokémon (Pokemon Tower)",
    ["Pokémon Center"] = "Centre Pokémon",
    ["Pokémon Fan Club"] = "Fan Club Pokémon",
    ["Pokémon Lab"] = "Laboratoire Pokémon",
    ["Pokémon League"] = "Ligue Pokémon",
    ["Pokémon Mansion"] = "Manoir Pokémon (Pokémon Mansion)",
    ["Pokémon Tower"] = "Tour Pokémon (Pokémon Tower)",
    ["Pokémon Trainer Fan Club"] = "Fan Club des Dresseurs",
    ["Power Plant"] = "Centrale (Power Plant)",
    ["Requirements"] = "Prérequis",
    ["Research Room"] = "Salle de recherche",
    ["Resort Gorgeous"] = "Camp de Vacances (Resort Gorgeous)",
    ["Rest House"] = "Maison de repos",
    ["Rival's House"] = "Maison du rival",
    ["Rixy Chamber"] = "Chambre Rixy (Rixy Chamber)",
    ["Robbed House"] = "Maison cambriolée",
    ["Rock Tunnel"] = "Grotte Sombre (Rock Tunnel)",
    ["Rocket Hideout"] = "Repaire Rocket (Rocket Hideout)",
    ["Rocket House"] = "Maison de la Team Rocket",
    ["Rocket Warehouse"] = "Entrepôt Rocket (Rocket Warehouse)",
    ["Roof"] = "Toit",
    ["Roof Room"] = "Pièce sur le toit",
    ["Room 1"] = "Cabine 1",
    ["Room 2"] = "Cabine 2",
    ["Room 3"] = "Cabine 3",
    ["Room 4"] = "Cabine 4",
    ["Room 5"] = "Cabine 5",
    ["Room 6"] = "Cabine 6",
    ["Room 7"] = "Cabine 7",
    ["Ruin Valley"] = "Vallée Ruine (Ruin Valley)",
    ["S.S. Anne"] = "Océane (S.S. Anne)",
    ["S.S. Anne Exterior"] = "Extérieur Océane (S.S. Anne Exterior)",
    ["Safari Zone"] = "Parc Safari (Safari Zone)",
    ["Safari Zone Office"] = "Bureau du Parc Safari",
    ["Safari Zone Warden's House"] = "Maison du gardien du Parc Safari",
    ["Saffron City"] = "Safrania (Saffron City)",
    ["School"] = "École",
    ["Scufib Chamber"] = "Chambre Scufib (Scufib Chamber)",
    ["Sea Cottage"] = "Maison de Léo (Sea Cottage)",
    ["Seafoam Islands"] = "Îles Écume (Seafoam Islands)",
    ["Secret House"] = "Cabane Secrète",
    ["Settings"] = "Paramètres",
    ["Sevault Canyon"] = "Canyon Sesor (Sevault Canyon)",
    ["Seven Island"] = "Île 7 (Seven Island)",
    ["Seven Island Town"] = "Ville Île 7 (Seven Island Town)",
    ["Silph Co."] = "Sylphe SARL (Silph Co.)",
    ["Six Island"] = "Île 6 (Six Island)",
    ["Six Island Town"] = "Ville Île 6 (Six Island Town)",
    ["South"] = "Sud",
    ["South Entrance"] = "Entrée sud",
    ["Starting Town"] = "Ville de départ",
    ["Summit"] = "Sommet",
    ["Summit Path 2F"] = "Sommet · 2F",
    ["Summit Path 3F"] = "Sommet · 3F",
    ["Summit Path 4F"] = "Sommet · 4F",
    ["Summit Path 5F"] = "Sommet · 5F",
    ["Summit and base"] = "Sommet et base",
    ["Tanoby Chambers"] = "Chambres Tanoby (Tanoby Chambers)",
    ["Tanoby Key"] = "Clé Tanoby (Tanoby Key)",
    ["Tanoby Ruins"] = "Ruines Tanoby (Tanoby Ruins)",
    ["Three Island"] = "Île 3 (Three Island)",
    ["Three Island Town"] = "Ville Île 3 (Three Island Town)",
    ["Three Isle Path"] = "Chemin Île 3 (Three Isle Path)",
    ["Three Isle Port"] = "Port Île 3 (Three Isle Port)",
    ["Trade House"] = "Maison des échanges",
    ["Trainer Tower"] = "Tour Dresseurs (Trainer Tower)",
    ["Trainer Tower Exterior"] = "Extérieur Tour Dresseurs (Trainer Tower Exterior)",
    ["Treasure Beach"] = "Plage Trésor (Treasure Beach)",
    ["Two Island"] = "Île 2 (Two Island)",
    ["Two Island Town"] = "Ville Île 2 (Two Island Town)",
    ["Underground Path (E-W)"] = "Souterrain E-O (Underground Path (E-W))",
    ["Underground Path (N-S)"] = "Souterrain N-S (Underground Path (N-S))",
    ["Vermilion City"] = "Carmin sur Mer (Vermilion City)",
    ["Viapois Chamber"] = "Chambre Viapois (Viapois Chamber)",
    ["Victory Road"] = "Route Victoire (Victory Road)",
    ["Viridian City"] = "Jadielle (Viridian City)",
    ["Viridian Forest"] = "Forêt de Jade (Viridian Forest)",
    ["Volunteer Pokémon House"] = "Maison Pokémon",
    ["Water Labyrinth"] = "Labyrinthe d’O (Water Labyrinth)",
    ["Water Path"] = "Agualcanal (Water Path)",
    ["Weepth Chamber"] = "Chambre Weepth (Weepth Chamber)",
    ["West"] = "Ouest",
    ["West Entrance"] = "Entrée ouest",
    ["Wonder News House"] = "Maison des actualités",
    ["Zone objective"] = "Objectif de zone",
}
local W02_PARENTS = {
    ["Cities/Celadon City"] = "Kanto II",
    ["Cities/Cerulean City"] = "Kanto I",
    ["Cities/Cinnabar Island"] = "Kanto II",
    ["Cities/Fuchsia City"] = "Kanto II",
    ["Cities/Indigo Plateau"] = "Kanto II",
    ["Cities/Lavender Town"] = "Kanto I",
    ["Cities/Pallet Town"] = "Kanto I",
    ["Cities/Pewter City"] = "Kanto I",
    ["Cities/Saffron City"] = "Kanto II",
    ["Cities/Vermilion City"] = "Kanto I",
    ["Cities/Viridian City"] = "Kanto I",
    ["Dungeons/Cerulean Cave"] = "III",
    ["Dungeons/Diglett's Cave"] = "I",
    ["Dungeons/Mt. Moon"] = "I",
    ["Dungeons/Pokémon Mansion"] = "III",
    ["Dungeons/Pokémon Tower"] = "II",
    ["Dungeons/Power Plant"] = "II",
    ["Dungeons/Rock Tunnel"] = "I",
    ["Dungeons/Rocket Hideout"] = "II",
    ["Dungeons/S.S. Anne"] = "I",
    ["Dungeons/Safari Zone"] = "II",
    ["Dungeons/Seafoam Islands"] = "III",
    ["Dungeons/Silph Co."] = "II",
    ["Dungeons/Silph Co./10F"] = "7F–11F",
    ["Dungeons/Silph Co./11F"] = "7F–11F",
    ["Dungeons/Silph Co./1F"] = "1F–6F",
    ["Dungeons/Silph Co./2F"] = "1F–6F",
    ["Dungeons/Silph Co./3F"] = "1F–6F",
    ["Dungeons/Silph Co./4F"] = "1F–6F",
    ["Dungeons/Silph Co./5F"] = "1F–6F",
    ["Dungeons/Silph Co./6F"] = "1F–6F",
    ["Dungeons/Silph Co./7F"] = "7F–11F",
    ["Dungeons/Silph Co./8F"] = "7F–11F",
    ["Dungeons/Silph Co./9F"] = "7F–11F",
    ["Dungeons/Underground Path (E-W)"] = "II",
    ["Dungeons/Underground Path (N-S)"] = "I",
    ["Dungeons/Victory Road"] = "III",
    ["Dungeons/Viridian Forest"] = "I",
    ["Islands/Navel Rock/1F"] = "Accès",
    ["Islands/Navel Rock/B1F"] = "Accès",
    ["Islands/Navel Rock/Base"] = "Base II",
    ["Islands/Navel Rock/Base Path B10F"] = "Base II",
    ["Islands/Navel Rock/Base Path B11F"] = "Base II",
    ["Islands/Navel Rock/Base Path B1F"] = "Sommet et base",
    ["Islands/Navel Rock/Base Path B2F"] = "Sommet et base",
    ["Islands/Navel Rock/Base Path B3F"] = "Sommet et base",
    ["Islands/Navel Rock/Base Path B4F"] = "Base I",
    ["Islands/Navel Rock/Base Path B5F"] = "Base I",
    ["Islands/Navel Rock/Base Path B6F"] = "Base I",
    ["Islands/Navel Rock/Base Path B7F"] = "Base I",
    ["Islands/Navel Rock/Base Path B8F"] = "Base I",
    ["Islands/Navel Rock/Base Path B9F"] = "Base I",
    ["Islands/Navel Rock/Exterior"] = "Accès",
    ["Islands/Navel Rock/Fork"] = "Accès",
    ["Islands/Navel Rock/Summit"] = "Sommet et base",
    ["Islands/Navel Rock/Summit Path 2F"] = "Accès",
    ["Islands/Navel Rock/Summit Path 3F"] = "Accès",
    ["Islands/Navel Rock/Summit Path 4F"] = "Sommet et base",
    ["Islands/Navel Rock/Summit Path 5F"] = "Sommet et base",
    ["Routes/Route 1"] = "R. 1–6",
    ["Routes/Route 10"] = "R. 7–12",
    ["Routes/Route 11"] = "R. 7–12",
    ["Routes/Route 12"] = "R. 7–12",
    ["Routes/Route 13"] = "R. 13–18",
    ["Routes/Route 14"] = "R. 13–18",
    ["Routes/Route 15"] = "R. 13–18",
    ["Routes/Route 16"] = "R. 13–18",
    ["Routes/Route 17"] = "R. 13–18",
    ["Routes/Route 18"] = "R. 13–18",
    ["Routes/Route 19"] = "R. 19–24",
    ["Routes/Route 2"] = "R. 1–6",
    ["Routes/Route 20"] = "R. 19–24",
    ["Routes/Route 21"] = "R. 19–24",
    ["Routes/Route 22"] = "R. 19–24",
    ["Routes/Route 23"] = "R. 19–24",
    ["Routes/Route 24"] = "R. 19–24",
    ["Routes/Route 25"] = "R. 25",
    ["Routes/Route 3"] = "R. 1–6",
    ["Routes/Route 4"] = "R. 1–6",
    ["Routes/Route 5"] = "R. 1–6",
    ["Routes/Route 6"] = "R. 1–6",
    ["Routes/Route 7"] = "R. 7–12",
    ["Routes/Route 8"] = "R. 7–12",
    ["Routes/Route 9"] = "R. 7–12",
}
function updateMap(mapId, sectionId)
    if has("auto_tab_on") then
        -- Unknown/transient maps can be reported during native reload. Keep the current view.
        local sections = TAB_MAPPING[mapId]
        local tabs = sections and sections[sectionId]
        if tabs then
            local path = ""
            for i, tab in ipairs(tabs) do
                path = (i == 1) and tab or (path .. "/" .. tab)
                if W02_PARENTS[path] then Tracker:UiHint("ActivateTab", W02_PARENTS[path]) end
                Tracker:UiHint("ActivateTab", W02_TITLES[tab] or tab)
            end
        end
    end
end

function updateHints(value)
    if Highlight then
        for _, hint in ipairs(value) do -- loop over all hints provided
            if hint.finding_player == PLAYER_NUMBER then -- we only care about hints for the connected slot
                local location_table = LOCATION_MAPPING[hint.location]
                for _, location in ipairs(location_table) do -- loop through the table of locations contained in the hinted LOCATIONAMPPING[ID]
                    if location:sub(1, 1) == "@" then -- this one checks if the code is an actual section because items dont have the highlight property so the pokedex checks wont highlight when hinted
                        local obj = Tracker:FindObjectForCode(location)
                        if obj then
                            obj.Highlight = HIGHTLIGHT_LEVEL[hint.status]
                        else
                            print(string.format("No object found for code: %s", location))
                        end
                    end
                end
            end
        end
    end
end

Archipelago:AddClearHandler("clear handler", onClear)
Archipelago:AddItemHandler("item handler", onItem)
Archipelago:AddLocationHandler("location handler", onLocation)
Archipelago:AddSetReplyHandler("notify handler", onNotify)
Archipelago:AddRetrievedHandler("notify launch handler", onNotifyLaunch)
Archipelago:AddBouncedHandler("bounce handler", onBounce)
