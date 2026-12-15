"""
Option definitions for Pokémon FireRed/LeafGreen
"""
from dataclasses import dataclass
from schema import And, Optional, Or, Schema
from Options import (Choice, DeathLink, DefaultOnToggle, NamedRange, OptionDict, OptionGroup, OptionSet,
                     PerGameCommonOptions, Range, Toggle, Visibility)
from .data import (data, ability_name_map, fly_blacklist_map, fly_plando_maps, move_name_map,
                   starting_town_blacklist_map, GAME_OPTIONS)


class GameVersion(Choice):
    'Choisir FireRed (Rouge Feu) ou LeafGreen (Vert Feuille).'
    display_name = 'Version du jeu'
    option_firered = 0
    option_leafgreen = 1
    default = 1


class Goal(Choice):
    'Objectif de fin de partie à atteindre dans Archipelago.'
    display_name = 'Objectif final'
    default = 0
    option_champion = 0
    option_champion_rematch = 1



class SkipIntro(Toggle):
    'Choisir le Pokémon de départ pendant le discours du Professeur Chen. Attention : les règles de génération Nuz actuelles exigent l’introduction normale et refusent ce réglage activé.'
    display_name = 'Passer l’introduction'


class SkipEliteFour(Toggle):
    'Aller directement au combat contre le Maître en entrant dans la Ligue\nPokémon.'
    display_name = 'Passer le Conseil 4'


class KantoOnly(Toggle):
    'Exclut les emplacements des îles Sevii, sauf Roc Nombri et Île Aurore dans\nle périmètre AP d’origine. CS06 Éclate-Roc et CS07 Cascade relocalisées ;\nPierre Soleil réintégrée en Progression. Le Maître des Capacités est\ntransféré chez l’Effaceur de Capacités à Parmanie.'
    display_name = 'Kanto uniquement'


class RandomStartingTown(Toggle):
    'Choisir une zone avec Centre Pokémon, hors Plateau Indigo.'
    display_name = 'Ville de départ aléatoire'


class StartingTownBlacklist(OptionSet):
    'Noms anglais. Sans effet si la ville de départ n’est pas randomisée.'
    display_name = 'Villes de départ exclues'
    valid_keys = list(starting_town_blacklist_map.keys())


class ShufflePokemonCenterEntrances(Toggle):
    'Mélanger les entrées des Centres Pokémon, y compris la maison du joueur. Le\nCentre de départ ne peut pas être remplacé par la maison.'
    display_name = 'Entrées des Centres Pokémon'


class ShuffleGymEntrances(Toggle):
    'Mélanger les entrées des Arènes entre elles.'
    display_name = 'Entrées des Arènes'


class ShuffleMartEntrances(Toggle):
    'Mélanger les entrées des Boutiques Pokémon, sauf le Centre Commercial de\nCéladopole.'
    display_name = 'Entrées des Boutiques'


class ShuffleHarborEntrances(Toggle):
    'Mélanger les entrées des ports entre elles.'
    display_name = 'Entrées des ports'


class ShuffleBuildingEntrances(Choice):
    'Inclut le Centre Commercial de Céladopole. Off : inchangé ; Simple :\nbâtiments à une ou plusieurs entrées séparés et passages multiples cohérents\n; Restricted : mêmes groupes mais sorties multiples indépendantes ; Full :\ntoutes les entrées mélangées. Plusieurs entrées signifie qu’elles sont\nreliées à l’intérieur du bâtiment.'
    display_name = 'Entrées des bâtiments'
    default = 0
    option_off = 0
    option_simple = 1
    option_restricted = 2
    option_full = 3


class ShuffleDungeonEntrances(Choice):
    'Off : inchangé ; Seafoam : échange des deux entrées des Îles Écume ; Simple\n: groupes à une ou plusieurs entrées séparés, accès multiples cohérents ;\nRestricted : mêmes groupes mais accès multiples indépendants ; Full : toutes\nles entrées mélangées.'
    display_name = 'Entrées des donjons'
    default = 0
    option_off = 0
    option_seafoam = 1
    option_simple = 2
    option_restricted = 3
    option_full = 4


class ShuffleInteriorWarps(Toggle):
    'Mélanger les passages intérieurs des bâtiments et donjons. Le Safari devient\nun donjon ordinaire. Les ascenseurs de Céladopole, Repaire Rocket et Sylphe\nSARL, ainsi que l’accès du Safari à son centre, ne sont pas mélangés. Dans\nla Grotte Perdue seules les deux échelles sont mélangées.'
    display_name = 'Passages intérieurs'


class ShuffleWarpTiles(Choice):
    'Off : inchangé ; Simple : mélange interne à un bâtiment ou donjon ; Full :\nmélange global.'
    display_name = 'Dalles de téléportation'
    default = 0
    option_off = 0
    option_simple = 1
    option_full = 2


class ShuffleDropdowns(Choice):
    'Off : inchangé ; Simple : mélange dans chaque donjon ; Full : mélange\nglobal. Les mauvaises chutes de la Grotte Métamo restent inchangées.'
    display_name = 'Passages par chute'
    default = 0
    option_off = 0
    option_simple = 1
    option_full = 2


class MixEntranceWarpPools(OptionSet):
    'Mélanger les groupes choisis lorsqu’ils sont activés et de restrictions\ncompatibles. Noms anglais ; All sélectionne tous les groupes compatibles. Le\nCentre de départ reste un Centre Pokémon ; les chutes ne sont incluses que\nsi les passages sont découplés.'
    display_name = 'Groupes de passages mixtes'
    valid_keys = ["Pokemon Centers", "Gyms", "Marts", "Harbors", "Buildings", "Dungeons", "Interiors", "Warp Tiles",
                  "Dropdowns", "All"]


class DecoupleEntrancesWarps(Toggle):
    'Les passages ne garantissent plus un retour à leur point d’origine. Le\nmélange Simple des bâtiments/donjons devient Restricted.'
    display_name = 'Découpler les passages'


class RandomizeFlyDestinations(Choice):
    """
    Randomizes where each fly point takes you. The new fly destinations can be almost any outdoor warp point in the
    game with a few exceptions (Cycling Road Gates for example).

    - Off: Fly destinations are not randomized
    - Area: Fly destinations will be randomized to a location in the same area as its original location (e.g. Vermilion Fly Destination would go to either Vermilion City, Route 6, or Route 11)
    - Map: Fly destinations will be randomized to a location on the same map as its original location (e.g. One Island Fly Destination would go to either One Island, Two Island, or Three Island)
    - Region: Fly destinations will be randomized to a location in the same region as its original location (e.g. Sevii fly destinations would go to another location on the Sevii Islands)
    - Completely Random: Fly destinations are completely random
    """
    display_name = "Randomize Fly Destinations"
    default = 0
    option_off = 0
    option_area = 1
    option_map = 2
    option_region = 3
    option_completely_random = 4


class FlyDestinationPlando(OptionDict):
    'Associer les points de Vol à des destinations précises par leurs noms\nanglais. Sans effet si les destinations de Vol ne sont pas randomisées.'
    display_name = 'Destinations de Vol imposées'
    schema = Schema({
        Optional("Pallet Town Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Viridian City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Pewter City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Route 4 Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Cerulean City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Vermilion City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Route 10 Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Lavender Town Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Celadon City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Fuchsia City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Saffron City Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Cinnabar Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Indigo Plateau Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("One Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Two Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Three Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Four Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Five Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Six Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
        Optional("Seven Island Fly Destination"): And(str, lambda s: s in fly_plando_maps.keys()),
    })


from .candidate_blacklist_c95 import BLACKLIST_KEYS


class NuzlockeItemRandomization(Choice):
    """
    Objets De Progression Uniquement = Progression. Les
    badges, les CS et les objets clés nécessaires aux
    accès et à l’histoire sont mélangés. Les CS06 et
    CS07 et la Pierre Soleil sont incluses à Kanto.
    Complet ajoute notamment les CT, Balls,
    consommables, objets tenus et d’évolution, fossiles,
    objets divers et Cherch’Objet. Le Multi Exp n’est
    jamais mélangé : chaque joueur l’a dès le départ.
    Pokémon Uniquement = aucun objet mélangé :
    badges, CS et objets clés restent à leur
    place d’origine. Les seuls checks sont les
    validations de zone, plus trois emplacements
    de Kanto qui reçoivent la CS06, la CS07 et la
    Pierre Soleil (absentes de Kanto à l’origine).
    Les boutiques fonctionnent comme dans le jeu
    d’origine. Les validations de zone sont
    indépendantes de ce choix.
    """
    display_name = 'Randomisation des objets'
    option_objets_de_progression_uniquement = 0
    option_complet = 1
    option_pokemon_uniquement = 2
    alias_tout = 1
    alias_progression = 0
    alias_all = 1
    alias_pokemon_only = 2
    default = 0


class NuzlockeItemBlacklist(OptionSet):
    """
    En mode Complet, ces objets restent disponibles en
    jeu sans être mélangés. Laissez la liste vide pour
    ne rien exclure.
    Choisissez les noms anglais proposés, par exemple
    Rare Candy pour Super Bonbon, ou un groupe comme
    Balls. La Pierre Soleil et les CS restent
    obligatoires. Cette liste ne filtre aucune espèce.
    """
    display_name = "Objets exclus du mélange en mode Complet"
    valid_keys = sorted(BLACKLIST_KEYS)
    default = frozenset()

    @classmethod
    def from_any(cls, data):
        # Old C95–C103 YAMLs may still explicitly exclude Sun Stone.
        # Drop only that obsolete entry, without accepting other invalid names.
        import logging
        if isinstance(data, str):
            values = [v.strip() for v in data.split(",")]
        elif isinstance(data, (list, tuple, set, frozenset)):
            values = list(data)
        else:
            return super().from_any(data)
        if "Sun Stone" in values:
            logging.warning("Nuz C104: Sun Stone is mandatory in Kanto; obsolete blacklist entry ignored")
            return super().from_any([v for v in values if v != "Sun Stone"])
        return super().from_any(data)


class ShuffleBadges(DefaultOnToggle):
    """
    Shuffle Gym Badges into the general item pool. If turned off, Badges will be shuffled among themselves.
    """
    display_name = "Shuffle Badges"


class ShuffleHiddenItems(Choice):
    """
    Shuffle Hidden Items into the general item pool.

    - Off: Hidden Items are not shuffled
    - Nonrecurring: Nonrecurring Hidden Items are shuffled
    - All: All Hidden Items are shuffled. Recurring Hidden Items will always appear and will not regenerate
    """
    display_name = "Shuffle Hidden Items"
    default = 0
    option_off = 0
    option_nonrecurring = 1
    option_all = 2


class ExtraKeyItems(Toggle):
    """
    Adds key items that are required to access the Rocket Hideout, Safari Zone, Pokemon Mansion, and Power Plant.

    Adds four new locations:
    - Item in the Celadon Rocket House
    - Item given by a Worker in the Fuchsia Safari Office
    - Item given by the Scientist in the Cinnabar Pokemon Lab Research Room
    - Hidden Item in the Cerulean Gym (requires Surf & Itemfinder)
    """
    display_name = "Extra Key Items"


class Shopsanity(Toggle):
    """
    Shuffles shop items into the general item pool. The Celadon Department Store 4F Held Items Shop is not shuffled.

    IMPORTANT NOTE: There is a non-randomized shop on the Pokecenter 2F where you can always buy Poke Balls, Potions, etc.
    """
    display_name = "Shopsanity"


class VendingMachines(Toggle):
    """
    Shuffles the Celadon Department Store vending machine items into the general item pool.

    At least one Fresh Water, Soda Pop, and Lemonade are guaranteed to be placed in a shop location.
    """
    display_name = "Vending Machines"


class Prizesanity(Toggle):
    """
    Shuffles the Celadon Game Corner Prize Room items and TMs into the general item pool.
    """
    display_name = "Prizesanity"


class ShopSlots(NamedRange):
    """
    Sets the number of slots per shop that can have progression items when shopsanity is on. Shop slots that cannot be
    progression items will be filled with a random normal shop item from your world.
    """
    display_name = "Shop Slots"
    default = 9
    range_start = 0
    range_end = 9
    special_range_names = {
        "none": 0,
        "all": 9,
    }


class ShopPrices(Choice):
    """
    Sets how shop item's prices are randomized.

    - Vanilla: Items cost their base price
    - Cheap: Items cost 50% of their base price
    - Affordable: Items cost between 50% - 100% of their base price
    - Standard: Items cost 50% - 150% of their base price
    - Expensive: Items cost 100% - 150% of their base price
    """
    display_name = "Shop Prices"
    default = 0
    option_vanilla = 0
    option_cheap = 1
    option_affordable = 2
    option_standard = 3
    option_expensive = 4


class ConsistentShopPrices(Toggle):
    """
    Sets whether all instances of an item will cost the same price in every shop (e.g. if a Potion's price in a shop is
    200 then all Potions in shops will cost 200).
    """
    display_name = "Consistent Shop Prices"


class KantoTrainersanity(NamedRange):
    """
    Beating a Kanto trainer gives you an item.

    You can specify how many Trainers should be a check between 0 and 357. Trainers that have checks will periodically
    have an exclamation mark appear above their head in game.

    Trainers are no longer missable. Each trainer will add a random filler item into the pool.
    """
    display_name = "Kanto Trainersanity"
    default = 0
    range_start = 0
    range_end = 357
    special_range_names = {
        "none": 0,
        "all": 357,
    }


class SeviiTrainersanity(NamedRange):
    """
    Beating a Sevii trainer gives you an item.

    You can specify how many Trainers should be a check between 0 and 99. Trainers that have checks will periodically
    have an exclamation mark appear above their head in game.

    Trainers are no longer missable. Each trainer will add a random filler item into the pool.
    """
    display_name = "Sevii Trainersanity"
    default = 0
    range_start = 0
    range_end = 99
    special_range_names = {
        "none": 0,
        "all": 99,
    }


class Rematchsanity(Toggle):
    """
    Beating each of a trainer's rematches gives you an item. Only the rematches for trainers who have a trainersanity
    item will give an item for rematchsanity.

    Each trainer rematch will add a random filler item into the pool.
    """
    display_name = "Rematchsanity"


class RematchRequirements(Choice):
    """
    Sets the requirement for being able to battle trainer's rematches.

    - Badges: Obtain some number of Badges
    - Gyms: Beat some number of Gyms
    """
    display_name = "Rematch Requirements"
    default = 1
    option_badges = 0
    option_gyms = 1


class Dexsanity(NamedRange):
    """
    Adding a "caught" Pokedex entry gives you an item (catching, evolving, trading, etc.).

    You can specify how many Pokedex entries should be a check between 0 and 386. Depending on your settings for
    randomizing wild Pokemon, there might not actually be as many locations as you specify. Pokemon that have checks
    will have a black silhouette of a pokeball in the Pokedex and in the battle HUD if you have seen them already.

    Defeating Gym Leaders provides seen Pokedex info, allowing you to see on the map where a Pokemon can be found in
    the wild.

    Each entry will add a random filler item into the pool.
    """
    display_name = "Dexsanity"
    default = 0
    range_start = 0
    range_end = 386
    special_range_names = {
        "none": 0,
        "all": 386,
    }


class Famesanity(Toggle):
    """
    Unlocking entries in the Fame Checker gives you an item.

    Each entry will add a random filler item into the pool.
    """
    display_name = "Famesanity"


class ShuffleFlyUnlocks(Choice):
    """
    Shuffles the ability to fly to Pokemon Centers into the pool. Entering the map that normally would unlock the
    fly point on the map gives a random item.

    - Off: Fly Unlocks are not shuffled
    - Exclude Indigo: Fly Unlocks are shuffled. Indigo Plateau Fly Unlock is vanilla
    - All: Fly Unlocks are shuffled
    """
    display_name = "Shuffle Fly Unlocks"
    default = 0
    option_off = 0
    option_exclude_indigo = 1
    option_all = 2


class PokemonRequestLocations(Toggle):
    """
    Shuffle the locations that require you to show a specific Pokemon to an NPC. If turned on, the Pokemon that are
    required will be found somewhere in the wild. Talking to the NPC that wants to see the Pokemon will provide you with
    the Pokedex info for where to find it as well as tell you the item they'll give.
    """
    display_name = "Pokemon Request Locations"


class ShufflePokedex(Choice):
    """
    Shuffle the Pokedex into the item pool, or start with it.

    The Pokedex is hard required for any of the Oak's Aide or Dexsanity locations and is logically required for any of
    the Pokemon Request Locations and In-Game Trades.
    """
    display_name = "Shuffle Pokedex"
    default = 2
    option_vanilla = 0
    option_shuffle = 1
    option_start_with = 2


class ShuffleRunningShoes(Choice):
    """
    Shuffle the running shoes into the item pool, or start with it.
    """
    display_name = "Shuffle Running Shoes"
    default = 2
    option_vanilla = 0
    option_shuffle = 1
    option_start_with = 2


class ShuffleBerryPouch(Toggle):
    """
    Shuffles the berry pouch into the item pool. If not shuffled then you will start with it.
    """
    display_name = "Shuffle Berry Pouch"


class ShuffleTMCase(Toggle):
    """
    Shuffles the TM case into the item pool. If not shuffled then you will start with it.
    """
    display_name = "Shuffle TM Case"


class ShuffleJumpingShoes(Toggle):
    """
    Shuffles the Jumping Shoes into the item pool. If not shuffled then you will start with it.

    The Jumping Shoes are a new item that grants you the ability to jump down ledges.
    """
    display_name = "Shuffle Jumping Shoes"


class PostGoalLocations(Toggle):
    'Inclure les emplacements accessibles seulement après l’objectif final. Si\nl’accès à la Grotte Azurée dépend de cet objectif, elle est exclue du\nmélange des donjons lorsque cette option est désactivée.'
    display_name = 'Emplacements après objectif'


class CardKey(Choice):
    """
    Sets how the card key that unlocks the doors in Silph Co. is handled. If Split or Progressive, nine new locations
    will be added to Silph Co. in the form of item balls on floors 2 through 11 (except for floor five).

    - Vanilla: There is one Card Key in the pool that unlocks every door in Silph Co.
    - Split: The Card Key is split into ten items, one for each floor of Silph Co. that has doors
    - Progressive: The Card Key is split into ten items, and you will always obtain them in order from 2F to 11F
    """
    display_name = "Silph Co. Card Key"
    default = 0
    option_vanilla = 0
    option_split = 1
    option_progressive = 2


class IslandPasses(Choice):
    """
    Sets how the passes that allow you to travel to the Sevii Islands are handled. If Split or Progressive, five new
    locations will be added to events related to the Sevii Islands.

    - Vanilla: The Tri Pass and Rainbow Pass are two separate items in the pool and can be found in any order
    - Progressive: There are two Progressive Passes in the pool. You will always obtain the Tri Pass before the Rainbow Pass
    - Split: The Tri Pass and Rainbow Pass are split into seven items, one for each island
    - Progressive Split: The Tri Pass and Rainbow Pass are split into seven items, and you will always obtain the Passes in order from the First Pass to the Seventh Pass
    """
    display_name = "Sevii Island Passes"
    default = 0
    option_vanilla = 0
    option_progressive = 1
    option_split = 2
    option_progressive_split = 3


class FishingRods(Choice):
    """
    Sets how the fishing rods are handled.

    - Vanilla: The fishing rods are all separate items in the pool and can be found in any order
    - Progressive: There are three Progressive Rods in the pool, and you will always obtain them in order from Old Rod to Super Rod
    """
    display_name = "Fishing Rods"
    default = 0
    option_vanilla = 0
    option_progressive = 1


class SplitTeas(Toggle):
    """
    Splits the Tea item into four different items. Each guard to Saffron City will require a different Tea to pass.
    Brock, Misty, and Erika will appear in the Celadon Condominiums after beating them and give you a randomized item.

    The Tea required to get past each guard are as follows:
    - Route 5: Blue Tea
    - Route 6: Red Tea
    - Route 7: Green Tea
    - Route 8: Purple Tea
    """
    display_name = "Split Teas"


class GymKeys(Toggle):
    """
    Adds keys that are needed to enter each of the gyms similar to the Secret Key. Renames the Secret Key to the
    Cinnabar Key.

    Adds seven new locations:
    - Item in the Pewter Museum 2F
    - Item from Man on a Date at Route 25
    - Item in Diglett's Cave B1F
    - Item in the Celadon Hotel
    - Item in the Safari Zone East Rest House
    - Item in the Saffron Dojo
    - Item from the Old Man near Viridian Gym
    """
    display_name = "Gym Keys"


class ItemAppearanceMatchesContents(Toggle):
    'Vert : progression ; bleu : utile ; rouge : remplissage ; pièges de couleur\naléatoire. Certaines récompenses scriptées restent rouges.'
    display_name = 'Couleur des objets au sol'


class ItemfinderRequired(Choice):
    'Off : non requis ; Logic : requis par la logique ; Required : requis en jeu.\nCertains objets cachés, notamment les Restes des Ronflex, exigent toujours\nle Cherch’Objet.'
    display_name = 'Cherch’Objet requis'
    default = 1
    option_off = 0
    option_logic = 1
    option_required = 2


class FlashRequired(Choice):
    'Off : non requis ; Logic : requis par la logique ; Required : requis en jeu\npour les grottes sombres.'
    display_name = 'Flash requis'
    default = 1
    option_off = 0
    option_logic = 1
    option_required = 2


class FameCheckerRequired(DefaultOnToggle):
    'Exiger le Fame Checker pour débloquer ses entrées. Les événements uniques\ncorrespondants sont rendus répétables.'
    display_name = 'MemoryDex requis'


class BicycleRequiresJumpingShoes(DefaultOnToggle):
    """
    Sets whether the Bicycle requires you to have the Jumping Shoes in order to jump down ledges while on the Bicycle.
    """
    display_name = "Bicycle Requires Jumping Shoes"


class AcrobaticBicycle(Toggle):
    """
    Sets whether the Bicycle is able to jump up ledges in addition to jumping down ledges. If the Bicycle Requires
    Jumping Shoes setting is on then the Jumping Shoes is necessary in order to jump up ledges as well.
    """
    display_name = "Acrobatic Bicycle"


class EvolutionsRequired(OptionSet):
    """
    Sets which types of locations and/or access rules that evolutions may be logically required for.
    """
    display_name = "Evolutions Required"
    valid_keys = ["HM Requirement", "Oak's Aides", "Dexsanity"]
    default = ["HM Requirement", "Oak's Aides", "Dexsanity"]


class EvolutionMethodsRequired(OptionSet):
    """
    Sets which types of evolutions may be logically required.
    """
    display_name = "Evolution Methods Required"
    valid_keys = ["Level", "Level Tyrogue", "Level Wurmple", "Evo Item", "Evo & Held Item", "Friendship"]
    default = ["Level", "Level Tyrogue", "Level Wurmple", "Evo Item", "Evo & Held Item", "Friendship"]


class ViridianCityRoadblock(Choice):
    'Vanilla : livrer le Colis de Chen ; Early Parcel : colis disponible dès le\ndébut (ignoré si ville de départ aléatoire) ; Open : passage libre.'
    display_name = 'Passage de Jadielle'
    default = 1
    option_vanilla = 0
    option_early_parcel = 1
    option_open = 2


class PewterCityRoadblock(Choice):
    'Open : libre ; Brock : Pierre vaincu ; Any Gym Leader : un champion vaincu ;\nBoulder Badge : Badge Roche ; Any Badge : un badge quelconque.'
    display_name = 'Passage d’Argenta'
    default = 1
    option_open = 0
    option_brock = 1
    option_any_gym = 2
    option_boulder_badge = 3
    option_any_badge = 4


class DiglettsCaveRoadblock(Choice):
    'Vanilla : arbre à couper ; Rock Smash : rocher à briser.'
    display_name = 'Accès à la Cave Taupiqueur'
    default = 0
    option_vanilla = 0
    option_rock_smash = 1


class RemoveCeruleanCityRoadblocks(Toggle):
    'Déplacer le policier et le Ramoloss sans devoir sauver Léo.'
    display_name = 'Sorties d’Azuria libres'


class BlockUndergroundPaths(Toggle):
    'Ajouter des rochers destructibles aux entrées.'
    display_name = 'Bloquer les Souterrains'


class Route9Roadblock(Choice):
    'Vanilla : arbre à couper ; Rock Smash : rocher à briser.'
    display_name = 'Accès Route 9'
    default = 0
    option_vanilla = 0
    option_rock_smash = 1


class Route10Waterfall(Toggle):
    'Ajouter une cascade reliant les parties nord et sud.'
    display_name = 'Cascade Route 10'


class BlockPokemonTower(Toggle):
    'Déplacer le combat obligatoire contre le fantôme devant l’escalier du rez-\nde-chaussée.'
    display_name = 'Accès Tour Pokémon'


class Route12Boulders(Toggle):
    'Ajouter des rochers bloquant les accès à Lavanville, Route 11 et Route 13.'
    display_name = 'Rochers Route 12'


class Route12Rocks(Toggle):
    'Empêcher de contourner Ronflex par Surf.'
    display_name = 'Obstacles Surf Route 12'


class Route16Rock(Toggle):
    'Ajouter un rocher destructible permettant de contourner Ronflex.'
    display_name = 'Rocher Route 16'


class OpenSilphCo(Toggle):
    'Retirer le Rocket bloquant l’entrée de la Sylphe SARL sans devoir sauver M.\nFuji.'
    display_name = 'Accès Sylphe SARL'


class RemoveSaffronRockets(Toggle):
    'Retirer les membres Rocket bloquant les accès dans Safrania.'
    display_name = 'Retirer les Rocket de Safrania'


class Route23Trees(Toggle):
    'Ajouter des arbres à couper sur la Route 23.'
    display_name = 'Arbres Route 23'


class Route23Waterfall(Toggle):
    'Ajouter une cascade sur la Route 23.'
    display_name = 'Cascade Route 23'


class VictoryRoadRocks(Toggle):
    'Ajouter des rochers à briser dans la Route Victoire.'
    display_name = 'Rochers Route Victoire'


class BlockVermilionSailing(Toggle):
    'Empêcher de naviguer vers Carmin sur Mer avant d’obtenir le Passe Bateau\n(S.S. Ticket).'
    display_name = 'Navigation de Carmin sur Mer'


class EarlyGossipers(Toggle):
    'Supprimer la condition d’entrée au Panthéon de certains emplacements\nFamesanity.'
    display_name = 'Rumeurs anticipées'


class TotalDarkness(Toggle):
    'Grottes sombres entièrement noires sans Flash.'
    display_name = 'Obscurité totale'


class ElevatorsCondition(Choice):
    'Ascenseurs du Centre Commercial de Céladopole et de la Sylphe SARL. Open :\nnormaux ; Locked : Clé Ascenseur requise ; Disabled : inutilisables. Effet\nsur la logique seulement si les passages intérieurs sont mélangés.'
    display_name = 'Conditions des ascenseurs'
    default = 0
    option_open = 0
    option_locked = 1
    option_disabled = 2


class AdditionalDarkCaves(OptionSet):
    'Assombrir les grottes sélectionnées, Flash potentiellement requis : Mt.\nMoon, Diglett’s Cave, Victory Road (noms anglais).'
    display_name = 'Grottes sombres supplémentaires'
    valid_keys = ["Mt. Moon", "Diglett's Cave", "Victory Road"]


class RemoveBadgeRequirement(OptionSet):
    'Retirer le prérequis de badge des CS sélectionnées par leur nom de capacité\nanglais (Cut, Fly, Surf, etc.).'
    display_name = 'Prérequis de badges pour les CS'
    valid_keys = ["Cut", "Fly", "Surf", "Strength", "Flash", "Rock Smash", "Waterfall"]


class OaksAideRoute2(Range):
    """
    Sets the number of Pokemon that need to be registered in the Pokedex to receive the item from Professor Oak's Aide
    on Route 2. Vanilla is 10.
    """
    display_name = "Oak's Aide Route 2"
    default = 2
    range_start = 0
    range_end = 50


class OaksAideRoute10(Range):
    """
    Sets the number of Pokemon that need to be registered in the Pokedex to receive the item from Professor Oak's Aide
    on Route 10. Vanilla is 20.
    """
    display_name = "Oak's Aide Route 10"
    default = 3
    range_start = 0
    range_end = 50


class OaksAideRoute11(Range):
    """
    Sets the number of Pokemon that need to be registered in the Pokedex to receive the item from Professor Oak's Aide
    on Route 11. Vanilla is 30.
    """
    display_name = "Oak's Aide Route 11"
    default = 4
    range_start = 0
    range_end = 50


class OaksAideRoute16(Range):
    """
    Sets the number of Pokemon that need to be registered in the Pokedex to receive the item from Professor Oak's Aide
    on Route 16. Vanilla is 40.
    """
    display_name = "Oak's Aide Route 16"
    default = 5
    range_start = 0
    range_end = 50


class OaksAideRoute15(Range):
    """
    Sets the number of Pokemon that need to be registered in the Pokedex to receive the item from Professor Oak's Aide
    on Route 15. Vanilla is 50.
    """
    display_name = "Oak's Aide Route 15"
    default = 6
    range_start = 0
    range_end = 50


class PokemonLabFossilCount(Range):
    """
    Sets the number of fossils you need to revive at the Pokemon Lab in order to obtain the second fossil.
    """
    display_name = "Pokemon Lab Fossil Count"
    default = 2
    range_start = 0
    range_end = 3


class ViridianGymRequirement(Choice):
    'Badges : obtenir un nombre de badges ; Gyms : vaincre un nombre de champions\npour ouvrir l’Arène de Jadielle.'
    display_name = 'Arène de Jadielle : condition'
    default = 0
    option_badges = 0
    option_gyms = 1


class ViridianGymCount(Range):
    'Nombre de badges ou de champions requis pour ouvrir l’Arène de Jadielle.'
    display_name = 'Arène de Jadielle : nombre'
    default = 7
    range_start = 0
    range_end = 7


class Route22GateRequirement(Choice):
    'Badges : obtenir un nombre de badges ; Gyms : vaincre un nombre de champions\npour franchir le passage Route 22.'
    display_name = 'Passage Route 22 : condition'
    default = 0
    option_badges = 0
    option_gyms = 1


class Route22GateCount(Range):
    'Nombre de badges ou de champions requis pour franchir le passage Route 22.'
    display_name = 'Passage Route 22 : nombre'
    default = 7
    range_start = 0
    range_end = 8


class Route23GuardRequirement(Choice):
    'Badges : obtenir un nombre de badges ; Gyms : vaincre un nombre de champions\npour franchir le garde Route 23.'
    display_name = 'Garde Route 23 : condition'
    default = 0
    option_badges = 0
    option_gyms = 1


class Route23GuardCount(Range):
    'Nombre de badges ou de champions requis pour franchir le garde Route 23.'
    display_name = 'Garde Route 23 : nombre'
    default = 7
    range_start = 0
    range_end = 8


class EliteFourRequirement(Choice):
    'Badges : obtenir un nombre de badges ; Gyms : vaincre un nombre de champions\npour affronter le Conseil 4.'
    display_name = 'Conseil 4 : condition'
    default = 0
    option_badges = 0
    option_gyms = 1


class EliteFourCount(Range):
    'Nombre de badges ou de champions requis pour affronter le Conseil 4.'
    display_name = 'Conseil 4 : nombre'
    default = 8
    range_start = 0
    range_end = 8


class EliteFourRematchRequirement(Choice):
    'Badges : obtenir un nombre de badges ; Gyms : vaincre un nombre de champions\npour affronter de nouveau le Conseil 4.'
    display_name = 'Revanche du Conseil 4 : condition'
    default = 0
    option_badges = 0
    option_gyms = 1


class EliteFourRematchCount(Range):
    'Nombre de badges ou de champions requis pour affronter de nouveau le Conseil\n4.'
    display_name = 'Revanche du Conseil 4 : nombre'
    default = 8
    range_start = 0
    range_end = 8


class CeruleanCaveRequirement(Choice):
    'Vanilla : devenir Maître et rétablir la Machine Réseau aux îles Sevii ;\nChampion : devenir Maître ; Network Machine : rétablir la Machine Réseau ;\nBadges : nombre de badges ; Gyms : nombre de champions.'
    display_name = 'Grotte Azurée : condition'
    default = 0
    option_vanilla = 0
    option_champion = 1
    option_restore_network = 2
    option_badges = 3
    option_gyms = 4


class CeruleanCaveCount(Range):
    'Nombre de badges ou de champions requis, seulement si la condition est\nBadges ou Gyms.'
    display_name = 'Grotte Azurée : nombre'
    default = 8
    range_start = 0
    range_end = 8


class LevelScaling(Choice):
    'Off : niveaux non adaptés ; Spheres : adaptation aux sphères d’accès ;\nSpheres and Distance : adaptation aux sphères et à la distance depuis la\nville de départ.'
    display_name = 'Adaptation des niveaux'
    default = 0
    option_off = 0
    option_spheres = 1
    option_spheres_and_distance = 2


class ModifyTrainerLevels(Range):
    'Pourcentage appliqué aux niveaux des Pokémon des dresseurs. 100 % : niveaux\noriginaux si Level Scaling est désactivé. Les paliers Nuz sont recalculés\nd’après ces niveaux ; 45 % correspond à un réglage de test accéléré et non\nau réglage normal.'
    display_name = 'Niveau des dresseurs (%)'
    default = 100
    range_start = 0
    range_end = 200



class ForceFullyEvolved(NamedRange):
    'Never (0) : désactivé. Les autres valeurs déclenchent une évolution selon le\nniveau ; une évolution interdite par les filtres fait refuser la génération.'
    display_name = 'Évolutions finales forcées'
    default = 0
    range_start = -1
    range_end = 100
    special_range_names = {
        "never": 0,
        "species": -1
    }



class RandomizeWildPokemon(Choice):
    """
    Vanilla conserve les Pokémon d’origine. Match Base
    Stats recherche des statistiques de base proches.
    Match Type recherche un type commun. Match Base
    Stats And Type combine ces critères. Completely
    Random effectue un tirage aléatoire.
    Completely Random Except Legendaries exclut les
    légendaires et fabuleux.
    Tous ces modes sont disponibles avec ou sans Team
    Turn-Over. En mode Connecté, les récompenses de chaque
    zone dépendent des rencontres après randomisation.
    Les filtres incompatibles empêchent la génération.
    """
    display_name = "Pokémon sauvages"
    default = 0
    option_vanilla = 0
    option_match_base_stats = 1
    option_match_type = 2
    option_match_base_stats_and_type = 3
    option_completely_random = 4
    option_completely_random_except_legendaries = 5



class WildPokemonGroups(Choice):
    """Lorsque les Pokémon sauvages sont randomisés : None (aucun regroupement) permet des remplacements distincts par table ; Dungeons conserve le même remplacement dans un donjon ; Species conserve le même remplacement pour une espèce dans tout le jeu. Sans randomisation sauvage, aucun effet."""
    display_name = "Groupes de rencontres"
    default = 0
    option_none = 0
    option_dungeons = 1
    option_species = 2



class WildPokemonBlacklist(OptionSet):
    """
    Retire les espèces choisies des remplacements
    possibles. Ce filtre concerne uniquement cette
    catégorie lorsque son réglage diffère de Vanilla.
    Une liste vide n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Exclure · Pokémon sauvages"
    valid_keys = ["Legendaries"] + sorted([species.name for species in data.species.values()])



class WildPokemonWhitelist(OptionSet):
    """
    Limite les remplacements aux espèces choisies. Ce
    filtre concerne uniquement cette catégorie lorsque
    son réglage diffère de Vanilla. Une liste vide
    n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Autoriser · Pokémon sauvages"
    valid_keys = WildPokemonBlacklist.valid_keys
    default = frozenset()



class RandomizeStarters(Choice):
    """
    Vanilla conserve les Pokémon d’origine. Match Base
    Stats recherche des statistiques de base proches.
    Match Type recherche un type commun. Match Base
    Stats And Type combine ces critères. Completely
    Random effectue un tirage aléatoire.
    Completely Random Except Legendaries exclut les
    légendaires et fabuleux. Les filtres incompatibles
    empêchent la génération.
    """
    display_name = "Pokémon de départ"
    default = 0
    option_vanilla = 0
    option_match_base_stats = 1
    option_match_type = 2
    option_match_base_stats_and_type = 3
    option_completely_random = 4
    option_completely_random_except_legendaries = 5



class StarterBlacklist(OptionSet):
    """
    Retire les espèces choisies des remplacements
    possibles. Ce filtre concerne uniquement cette
    catégorie lorsque son réglage diffère de Vanilla.
    Une liste vide n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Exclure · Pokémon de départ"
    valid_keys = ["Legendaries"] + sorted([species.name for species in data.species.values()])



class StarterWhitelist(OptionSet):
    """
    Limite les remplacements aux espèces choisies. Ce
    filtre concerne uniquement cette catégorie lorsque
    son réglage diffère de Vanilla. Une liste vide
    n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Autoriser · Pokémon de départ"
    valid_keys = StarterBlacklist.valid_keys
    default = frozenset()



class RandomizeTrainerParties(Choice):
    """
    Vanilla conserve les Pokémon d’origine. Match Base
    Stats recherche des statistiques de base proches.
    Match Type recherche un type commun. Match Base
    Stats And Type combine ces critères. Completely
    Random effectue un tirage aléatoire.
    Completely Random Except Legendaries exclut les
    légendaires et fabuleux.
    Le rival conserve la continuité de son Pokémon de
    départ. Si ses filtres sont incompatibles, la
    génération échoue. Les filtres incompatibles
    empêchent la génération.
    """
    display_name = "Pokémon des dresseurs"
    default = 0
    option_vanilla = 0
    option_match_base_stats = 1
    option_match_type = 2
    option_match_base_stats_and_type = 3
    option_completely_random = 4
    option_completely_random_except_legendaries = 5



class TrainerPartyBlacklist(OptionSet):
    """
    Retire les espèces choisies des remplacements
    possibles. Ce filtre concerne uniquement cette
    catégorie lorsque son réglage diffère de Vanilla.
    Une liste vide n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Exclure · Pokémon des dresseurs"
    valid_keys = ["Legendaries"] + sorted([species.name for species in data.species.values()])



class TrainerPartyWhitelist(OptionSet):
    """
    Limite les remplacements aux espèces choisies. Ce
    filtre concerne uniquement cette catégorie lorsque
    son réglage diffère de Vanilla. Une liste vide
    n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Autoriser · Pokémon des dresseurs"
    valid_keys = TrainerPartyBlacklist.valid_keys
    default = frozenset()



class RandomizeLegendaryPokemon(Choice):
    """
    Vanilla conserve les Pokémon d’origine. Match Base
    Stats recherche des statistiques de base proches.
    Match Type recherche un type commun. Match Base
    Stats And Type combine ces critères. Completely
    Random effectue un tirage aléatoire.
    Legendaries limite le tirage aux légendaires et
    fabuleux. Raikou, Entei et Suicune itinérants
    restent inchangés. Les rencontres fixes gardent leur
    apparence d’origine. Les filtres incompatibles
    empêchent la génération.
    """
    display_name = "Pokémon légendaires"
    default = 0
    option_vanilla = 0
    option_legendaries = 1
    option_match_base_stats = 2
    option_match_type = 3
    option_match_base_stats_and_type = 4
    option_completely_random = 5



class LegendaryPokemonBlacklist(OptionSet):
    """
    Retire les espèces choisies des remplacements
    possibles. Ce filtre concerne uniquement cette
    catégorie lorsque son réglage diffère de Vanilla.
    Une liste vide n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Exclure · Pokémon légendaires"
    valid_keys = ["Legendaries"] + sorted([species.name for species in data.species.values()])



class LegendaryPokemonWhitelist(OptionSet):
    """
    Limite les remplacements aux espèces choisies. Ce
    filtre concerne uniquement cette catégorie lorsque
    son réglage diffère de Vanilla. Une liste vide
    n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Autoriser · Pokémon légendaires"
    valid_keys = LegendaryPokemonBlacklist.valid_keys
    default = frozenset()



class RandomizeMiscPokemon(Choice):
    """
    Vanilla conserve les Pokémon d’origine. Match Base
    Stats recherche des statistiques de base proches.
    Match Type recherche un type commun. Match Base
    Stats And Type combine ces critères. Completely
    Random effectue un tirage aléatoire.
    Completely Random Except Legendaries exclut les
    légendaires et fabuleux.
    Inclut aussi le casino, les rencontres fixes non
    légendaires et les Pokémon reçus lors des échanges
    autorisés. Le Team Turn-Over interdit les échanges
    avec les personnages du jeu. Raikou, Entei et
    Suicune itinérants restent inchangés. Les rencontres
    fixes gardent leur apparence d’origine. Les filtres
    incompatibles empêchent la génération. Par défaut :
    Match Base Stats.
    """
    display_name = "Cadeaux, fossiles et autres rencontres"
    default = 1
    option_vanilla = 0
    option_match_base_stats = 1
    option_match_type = 2
    option_match_base_stats_and_type = 3
    option_completely_random = 4
    option_completely_random_except_legendaries = 5



class MiscPokemonBlacklist(OptionSet):
    """
    Retire les espèces choisies des remplacements
    possibles. Ce filtre concerne uniquement cette
    catégorie lorsque son réglage diffère de Vanilla.
    Une liste vide n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Exclure · Cadeaux, fossiles et autres rencontres"
    valid_keys = ["Legendaries"] + sorted([species.name for species in data.species.values()])



class MiscPokemonWhitelist(OptionSet):
    """
    Limite les remplacements aux espèces choisies. Ce
    filtre concerne uniquement cette catégorie lorsque
    son réglage diffère de Vanilla. Une liste vide
    n’ajoute aucune restriction.
    Utilisez les noms anglais exacts. Legendaries
    regroupe les Pokémon légendaires et fabuleux. Les
    deux listes se combinent. Si aucun choix ne
    convient, la génération échoue.
    """
    display_name = "Autoriser · Cadeaux, fossiles et autres rencontres"
    valid_keys = MiscPokemonBlacklist.valid_keys
    default = frozenset()



class RandomizeTypes(Choice):
    'Vanilla : inchangé ; Shuffle : permutation globale ; Completely Random : par\nespèce ; Follow Evolutions : par famille. Le nombre de types est conservé.'
    display_name = 'Types des Pokémon'
    default = 0
    option_vanilla = 0
    option_shuffle = 1
    option_completely_random = 2
    option_follow_evolutions = 3


class RandomizeAbilities(Choice):
    'Vanilla : inchangé ; Completely Random : par espèce ; Follow Evolutions :\nconserve les talents normalement transmis aux évolutions. Le nombre de\ntalents est conservé.'
    display_name = 'Talents'
    default = 0
    option_vanilla = 0
    option_completely_random = 1
    option_follow_evolutions = 2


class AbilityBlacklist(OptionSet):
    'Exclure les talents sélectionnés (noms anglais). Sans effet en Vanilla.'
    display_name = 'Talents exclus'
    valid_keys = sorted(ability_name_map.keys())


class RandomizeMoves(Choice):
    'Vanilla : inchangé ; Randomized : capacités aléatoires ; Start with Four\nMoves : quatre capacités au niveau 1. Le starter possède une attaque\noffensive utilisable.'
    display_name = 'Capacités apprises'
    default = 0
    option_vanilla = 0
    option_randomized = 1
    option_start_with_four_moves = 2


class MoveMatchTypeBias(Range):
    'Probabilité de forcer une capacité apprise à correspondre à un type du\nPokémon. Sinon, tirage de la probabilité du type Normal.'
    display_name = 'Probabilité d’une capacité du même type'
    default = 0
    range_start = 0
    range_end = 100


class MoveNormalTypeBias(Range):
    'Probabilité de forcer le type Normal si le tirage précédent ne force pas un\ntype du Pokémon ; sinon complètement aléatoire.'
    display_name = 'Probabilité d’une capacité Normal'
    default = 0
    range_start = 0
    range_end = 100


class MoveBlacklist(OptionSet):
    'Exclure les capacités sélectionnées (noms anglais). Sans effet si les\ncapacités ne sont pas randomisées.'
    display_name = 'Capacités apprises exclues'
    valid_keys = sorted(move_name_map.keys())


class RandomizeBaseStats(Choice):
    'Vanilla : inchangé ; Shuffle : permutation ; Keep BST : aléatoire à total\nconstant ; Completely Random : valeurs et total aléatoires.'
    display_name = 'Statistiques de base'
    default = 0
    option_vanilla = 0
    option_shuffle = 1
    option_keep_bst = 2
    option_completely_random = 3


class PhysicalSpecialSplit(Toggle):
    'Utiliser la catégorie individuelle de chaque capacité comme depuis la 4e\ngénération, au lieu de sa catégorie définie par son type.'
    display_name = 'Séparation physique/spéciale'


class RandomizeMoveTypes(Choice):
    'Vanilla : inchangé ; Shuffle : permutation globale ; Completely Random :\ntirage par capacité.'
    display_name = 'Types des capacités'
    default = 0
    option_vanilla = 0
    option_shuffle = 1
    option_completely_random = 2


class RandomizeDamageCategories(Choice):
    'Vanilla : inchangé ; Shuffle : permutation conservant les quantités ;\nCompletely Random : tirage indépendant. Par capacité ou par type selon la\nséparation physique/spéciale.'
    display_name = 'Catégories de dégâts'
    default = 0
    option_vanilla = 0
    option_shuffle = 1
    option_completely_random = 2


class HmCompatibility(NamedRange):
    """Toutes les espèces de Pokémon peuvent apprendre les sept CS, en Nuzlocke Standard et Connecté, avec ou sans Team Turn-Over. Compatibilité imposée à 100 % ; les conditions habituelles d’obtention et d’utilisation hors combat restent inchangées."""
    display_name = "HM Compatibility"
    default = -1
    range_start = -1
    range_end = 100
    special_range_names = {
        "vanilla": -1,
        "none": 0,
        "full": 100,
    }


class TmTutorCompatibility(NamedRange):
    'Pourcentage de chance de compatibilité d’une espèce avec une CT ou un maître\ndes capacités.'
    display_name = 'Compatibilité CT et maîtres'
    default = -1
    range_start = -1
    range_end = 100
    special_range_names = {
        "vanilla": -1,
        "none": 0,
        "full": 100,
    }


class TmTutorMoves(Toggle):
    'Randomiser les capacités enseignées. Peut aussi modifier les capacités des\nadversaires autorisés à utiliser des CT.'
    display_name = 'Capacités des CT et maîtres'


class TmTutorMoveBlacklist(OptionSet):
    'Exclure les capacités sélectionnées (noms anglais). Sans effet si ces\ncapacités ne sont pas randomisées.'
    display_name = 'Capacités CT et maîtres exclues'
    valid_keys = sorted(move_name_map.keys())


class ReusableTmsTutors(DefaultOnToggle):
    'CT non détruites à l’utilisation, toujours vendables ; maîtres utilisables\nsans limite. Activé par défaut.'
    display_name = 'CT et maîtres réutilisables'


class MinCatchRate(Range):
    'Rehausser le taux de capture des espèces dont le taux normal est inférieur à\nla valeur choisie.'
    display_name = 'Taux de capture minimal'
    range_start = 3
    range_end = 255
    default = 3


class AllPokemonSeen(Toggle):
    'Toutes les espèces sont vues dès le début, permettant de consulter leurs\nhabitats. Ne signifie pas qu’elles sont obtenues.'
    display_name = 'Pokédex : toutes espèces vues'


class StartingMoney(Range):
    'Montant initial de Pokédollars.'
    display_name = 'Argent de départ'
    range_start = 0
    range_end = 999999
    default = 3000


class BetterShops(Toggle):
    """
    Most Pokemarts will sell all normal Pokemart items. The exceptions are the following:

    - Celadon Department Store 2F TM Pokemart
    - Celadon Department Store 4F Evo Stone Pokemart
    - Celadon Department Store 4F Held Items Pokemart
    - Celadon Department Store 5F Vitamin Pokemart
    - Two Island Market Stall
    """
    display_name = "Better Shops"


class CheaperCoins(Toggle):
    """
    Reduces the cost of buying coins from the Celadon Game Corner by 90%.
    """
    display_name = "Cheaper Coins"


class FreeFlyLocation(Toggle):
    """
    Enables flying to one random location (excluding cities reachable with no items).
    """
    display_name = "Free Fly Location"


class FreeFlyBlacklist(OptionSet):
    'Empêcher les villes sélectionnées (noms anglais) d’être choisies pour le Vol\ngratuit.'
    display_name = 'Vol gratuit : villes exclues'
    valid_keys = list(fly_blacklist_map.keys())


class TownMapFlyLocation(Toggle):
    """
    Enables flying to one random location once the town map has been obtained (excluding cities reachable with no
    items).
    """
    display_name = "Town Map Fly Location"


class TownMapFlyBlacklist(OptionSet):
    'Empêcher les villes sélectionnées (noms anglais) d’être choisies pour le Vol\nde la Carte.'
    display_name = 'Vol par Carte : villes exclues'
    valid_keys = list(fly_blacklist_map.keys())


class RemoteItems(Toggle):
    'Les objets AP sont reçus du serveur, même ceux trouvés pour soi-même. Permet\nde partager un slot et de récupérer davantage d’objets après perte de\nsauvegarde. Connexion requise pour recevoir ces objets.'
    display_name = 'Objets reçus du serveur'


class RandomizeMusic(Toggle):
    'Mélanger les musiques jouées en boucle.'
    display_name = 'Musiques aléatoires'


class RandomizeFanfares(Toggle):
    'Mélanger les jingles de ramassage, soins au Centre Pokémon, etc.'
    display_name = 'Jingles aléatoires'


class GameOptions(OptionDict):
    """Ancien dictionnaire YAML ; compatibilité uniquement."""
    display_name = "Réglages en jeu (ancien format)"
    visibility = Visibility.none
    schema = Schema({
        Optional("Text Speed"): And(str, lambda s: s in GAME_OPTIONS["Text Speed"].options.keys()),
        Optional("Turbo Button"): Or(And(str, lambda s: s in GAME_OPTIONS["Turbo Button"].options.keys()),
                                     And(bool, lambda s: s in GAME_OPTIONS["Turbo Button"].options.keys()),),
        Optional("Auto Run"): Or(And(str, lambda s: s in GAME_OPTIONS["Auto Run"].options.keys()),
                                 And(bool, lambda s: s in GAME_OPTIONS["Auto Run"].options.keys()),),
        Optional("Button Mode"): And(str, lambda s: s in GAME_OPTIONS["Button Mode"].options.keys()),
        Optional("Frame"): And(int, lambda i: i in GAME_OPTIONS["Frame"].options.keys()),
        Optional("Battle Scene"): Or(And(str, lambda s: s in GAME_OPTIONS["Battle Scene"].options.keys()),
                                     And(bool, lambda s: s in GAME_OPTIONS["Battle Scene"].options.keys()),),
        Optional("Battle Style"): And(str, lambda s: s in GAME_OPTIONS["Battle Style"].options.keys()),
        Optional("Show Effectiveness"): Or(And(str, lambda s: s in GAME_OPTIONS["Show Effectiveness"].options.keys()),
                                           And(bool, lambda s: s in GAME_OPTIONS["Show Effectiveness"].options.keys()),),
        Optional("Experience Multiplier"): And(int, lambda s: s in GAME_OPTIONS["Experience Multiplier"].options.keys()),
        Optional("Experience Distribution"): And(str, lambda s: s in GAME_OPTIONS["Experience Distribution"].options.keys()),
        Optional("Sound"): And(str, lambda s: s in GAME_OPTIONS["Sound"].options.keys()),
        Optional("Low HP Beep"): Or(And(str, lambda s: s in GAME_OPTIONS["Low HP Beep"].options.keys()),
                                    And(bool, lambda s: s in GAME_OPTIONS["Low HP Beep"].options.keys()),),
        Optional("Skip Fanfares"): Or(And(str, lambda s: s in GAME_OPTIONS["Skip Fanfares"].options.keys()),
                                      And(bool, lambda s: s in GAME_OPTIONS["Skip Fanfares"].options.keys()),),
        Optional("Bike Music"): Or(And(str, lambda s: s in GAME_OPTIONS["Bike Music"].options.keys()),
                                   And(bool, lambda s: s in GAME_OPTIONS["Bike Music"].options.keys()),),
        Optional("Surf Music"): Or(And(str, lambda s: s in GAME_OPTIONS["Surf Music"].options.keys()),
                                   And(bool, lambda s: s in GAME_OPTIONS["Surf Music"].options.keys()),),
        Optional("Guaranteed Catch"): Or(And(str, lambda s: s in GAME_OPTIONS["Guaranteed Catch"].options.keys()),
                                         And(bool, lambda s: s in GAME_OPTIONS["Guaranteed Catch"].options.keys()),),
        Optional("Guaranteed Run"): Or(And(str, lambda s: s in GAME_OPTIONS["Guaranteed Run"].options.keys()),
                                       And(bool, lambda s: s in GAME_OPTIONS["Guaranteed Run"].options.keys()),),
        Optional("Encounter Rates"): And(str, lambda s: s in GAME_OPTIONS["Encounter Rates"].options.keys()),
        Optional("Encounter Mode"): And(str, lambda s: s in GAME_OPTIONS["Encounter Mode"].options.keys()),
        Optional("Blind Trainers"): Or(And(str, lambda s: s in GAME_OPTIONS["Blind Trainers"].options.keys()),
                                       And(bool, lambda s: s in GAME_OPTIONS["Blind Trainers"].options.keys()),),
        Optional("Skip Nicknames"): Or(And(str, lambda s: s in GAME_OPTIONS["Skip Nicknames"].options.keys()),
                                       And(bool, lambda s: s in GAME_OPTIONS["Skip Nicknames"].options.keys()),),
        Optional("Item Messages"): And(str, lambda s: s in GAME_OPTIONS["Item Messages"].options.keys()),
    })


class NuzAutoSave(Choice):
    """Sauvegarde native automatique : disabled = manuelle uniquement ; timed = toutes les cinq minutes de jeu ; on_check = après un check local validé ; both = les deux. Reportée au prochain état sûr."""
    display_name = 'Sauvegarde automatique'
    default = 2
    option_disabled = 0
    option_timed = 1
    option_on_check = 2
    option_both = 3

class NuzGameTextSpeed(Choice):
    'Lente, moyenne, rapide ou instantanée.'
    display_name = 'Vitesse du texte'
    default = 3
    option_slow = 0
    option_mid = 1
    option_fast = 2
    option_instant = 3

class NuzGameTurboButton(Choice):
    'Off : désactivé ; A, B ou A/B : maintenir le bouton pour avancer le texte.'
    display_name = 'Bouton turbo pour le texte'
    default = 0
    option_off = 0
    option_a = 1
    option_b = 2
    option_a_b = 3

class NuzGameAutoRun(Toggle):
    'Courir automatiquement ; maintenir B pour marcher.'
    display_name = 'Course automatique'
    default = 0

class NuzGameButtonMode(Choice):
    'Help : aide ; L/R : changement de page ou de poche ; L=A : L agit comme A, R est inactif.'
    display_name = 'Fonction des boutons L/R'
    default = 0
    option_help = 0
    option_l_r = 1
    option_l_equals_a = 2

class NuzGameFrame(Range):
    'Choisir le cadre des fenêtres, de 1 à 10.'
    display_name = 'Cadre des fenêtres'
    default = 1
    range_start = 1
    range_end = 10

class NuzGameBattleScene(DefaultOnToggle):
    'Afficher les animations des capacités pendant les combats.'
    display_name = 'Animations de combat'
    default = 1

class NuzGameShowEffectiveness(DefaultOnToggle):
    'Afficher l’efficacité des capacités dans la fenêtre d’information.'
    display_name = 'Affichage de l’efficacité des capacités'
    default = 1

class NuzGameExperienceMultiplier(Range):
    'Chaque unité représente 10 % : 0 = aucune expérience, 10 = 100 %, 100 = 1 000 %. La valeur par défaut est 100 %.'
    display_name = 'Multiplicateur d’expérience (×10 %)'
    default = 10
    range_start = 0
    range_end = 100

class NuzGameExperienceDistribution(Choice):
    'Gen III : partage entre participants, et partage avec le Multi Exp. Gen VI : 100 % par participant et 50 % aux autres avec le Multi Exp. Gen VIII : 100 % par participant et aux autres avec le Multi Exp.'
    display_name = 'Distribution de l’expérience'
    default = 0
    option_gen_iii = 0
    option_gen_vi = 1
    option_gen_viii = 2

class NuzGameSound(Choice):
    'Mono : un canal ; Stereo : son stéréo.'
    display_name = 'Son'
    default = 0
    option_mono = 0
    option_stereo = 1

class NuzGameLowHPBeep(DefaultOnToggle):
    'Jouer une alerte sonore lorsque les PV sont faibles.'
    display_name = 'Alerte de PV faibles'
    default = 1

class NuzGameBikeMusic(DefaultOnToggle):
    'Jouer la musique du vélo lorsque celui-ci est utilisé.'
    display_name = 'Musique du vélo'
    default = 1

class NuzGameSurfMusic(DefaultOnToggle):
    'Jouer la musique de Surf lorsque cette capacité est utilisée.'
    display_name = 'Musique de Surf'
    default = 1

class NuzGameSkipNicknames(Toggle):
    'Ne pas demander de surnom lors de l’acquisition d’un Pokémon.'
    display_name = 'Ignorer la demande de surnom'
    default = 0

class ProvideHints(Choice):
    'Produire un indice AP après obtention de l’indice en jeu, notamment\nassistants Chen, boutique de vélo et autres PNJ concernés.'
    display_name = 'Indices Archipelago'
    default = 0
    option_off = 0
    option_progression = 1
    option_progression_and_useful = 2
    option_all = 3


class PokemonFRLGDeathLink(DeathLink):
    'Les défaites complètes sont transmises aux autres joueurs DeathLink et une\nmort reçue provoque une défaite complète.'
    display_name = 'DeathLink'


class NuzlockeGameMode(Choice):
    """
    Toutes les espèces peuvent apprendre les sept CS
    en Standard et en Connecté, avec ou sans
    Team Turn-Over. Les conditions habituelles
    d’obtention et d’utilisation hors combat
    restent inchangées.

    Nuzlocke = Standard. Pokémon obtenus en jeu.
    Nuzlocke Connected = Connecté. Les Pokémon
    de zone sont distribués par Archipelago.
    """
    display_name = "Mode de jeu"
    option_nuzlocke = 0
    option_nuzlocke_connected = 1
    default = 1



class NuzlockeAllowDuplicates(DefaultOnToggle):
    """
    Autoriser plusieurs Pokémon de la même famille
    évolutive. En Connecté sans Turn-Over, désactiver
    cette option maximise les familles inédites (hors
    starters), puis autorise uniquement les doublons
    nécessaires, en privilégiant les familles les moins
    représentées. Les filtres restent obligatoires. Les
    règles Standard et Turn-Over restent inchangées.
    """
    display_name = "Autoriser les doublons"



class NuzlockeShinyClause(DefaultOnToggle):
    """
    Autorise la capture exceptionnelle d’un Pokémon
    chromatique sans utiliser le droit de capture de la
    zone ni modifier les validations Archipelago.
    """
    display_name = "Exception pour les Pokémon chromatiques"



class NuzlockeCheckMode(Choice):
    """
    En Standard, ce réglage est sans effet. Entrer dans
    la zone ne suffit jamais.
    Exploration (YAML enter_zone). Atteignez une sortie
    de progression différente de votre entrée ou
    l’objectif terminal.
    Challenge (YAML zone_challenge). Battez tous les
    dresseurs permanents de la zone. Sans dresseur,
    gagnez cinq combats sauvages, toutes méthodes
    confondues. Votre progression persiste entre les
    visites. Dans une ville avec Arène, battez son
    Champion.
    Au Parc Safari, atteignez la Maison Secrète dans les
    deux modes.
    """
    display_name = "Validation de zone en mode Connecté"
    @classmethod
    def get_option_name(cls, value):
        return {0: 'Exploration', 1: 'Challenge'}.get(value) or super().get_option_name(value)

    option_enter_zone = 0
    alias_traversal = 0
    option_zone_challenge = 1
    default = 1



class PokemonRewardBalancing(Toggle):
    """Favorise une répartition plus régulière des récompenses Pokémon, en limitant les longues attentes et les récompenses tardives, tout en conservant leur placement aléatoire. Uniquement applicable en mode Connecté. Peut conserver le placement normal si les conditions de sécurité ne sont pas réunies."""
    display_name = 'Équilibrage des récompenses Pokémon'
    default = 0
    rich_text_doc = False


class NuzlockeWhitelist(OptionSet):
    """Mode connecté uniquement : limite les Pokémon distribués aux espèces listées. Vide = aucune restriction."""
    display_name = "Liste blanche (connecté)"
    valid_keys = sorted(species.name for species in data.species.values())
    default = frozenset()


class NuzlockeBlacklist(OptionSet):
    """Mode connecté uniquement : exclut strictement les espèces listées des Pokémon distribués."""
    display_name = "Liste noire (connecté)"
    valid_keys = sorted(species.name for species in data.species.values())
    default = frozenset()


class NuzlockeLevelCap(Toggle):
    """
    Activez cette option pour limiter la montée en
    niveau au palier en cours. Les paliers dépendent des
    niveaux des dresseurs de la partie. Une zone sans
    dresseur ne crée aucun palier. Même si la limite est
    désactivée, le niveau de référence des Pokémon reçus
    via Archipelago reste calculé.
    """
    display_name = 'Niveau Limite Actuel'



class NuzlockeNoBattleItems(Toggle):
    """
    Activez cette option pour appliquer la restriction
    Nuzlocke sur l’utilisation des objets pendant les
    combats.
    """
    display_name = "Interdire les objets en combat"



class NuzlockeSetMode(Toggle):
    """
    Le jeu ne propose plus de changer de Pokémon avant
    l’arrivée du prochain Pokémon du dresseur adverse.
    """
    display_name = "Style de combat fixe"



class NuzlockeTeamTurnover(Toggle):
    """
    Quand l’équipe est pleine, le nouveau Pokémon
    remplace le plus ancien. L’objet tenu retourne dans
    le Sac ou au PC. Si les deux sont pleins, la
    réception est différée. Les échanges avec les
    personnages du jeu sont interdits quand cette option
    est active.
    """
    display_name = "Team Turn-Over"



# C184: local subclasses; no mutation of the common option classes.
from Options import ProgressionBalancing, Accessibility, LocalItems, NonLocalItems, StartInventory, StartHints, StartLocationHints, ExcludeLocations, PriorityLocations, PlandoItems, ItemLinks

class NuzProgressionBalancing(ProgressionBalancing):
    'Déplace des objets de progression plus tôt pour limiter les blocages entre joueurs. Une valeur élevée renforce cet équilibrage.'
    display_name = 'Équilibrage de la progression'
    rich_text_doc = False

class NuzAccessibility(Accessibility):
    'Full : tous les objets et emplacements doivent être accessibles. Minimal : seuls les éléments nécessaires à l’objectif doivent être accessibles.'
    display_name = 'Accessibilité'
    rich_text_doc = False

class NuzLocalItems(LocalItems):
    'Forcer ces objets à apparaître dans leur monde d’origine. Noms anglais.'
    display_name = 'Objets locaux'
    rich_text_doc = False

class NuzNonLocalItems(NonLocalItems):
    """Forcer ces objets à apparaître dans d’autres mondes. Par défaut, Nuzlocke Zone Pokémon regroupe toutes les récompenses Pokémon des validations de zone (Exploration et Challenge). Retirer ce groupe pour autoriser les récompenses locales. En solo, la restriction non locale ne s’applique pas. Noms anglais."""
    display_name = 'Objets non locaux'
    rich_text_doc = False
    default = frozenset({'Nuzlocke Zone Pokémon'})


class NuzStartInventory(StartInventory):
    'Objets possédés dès le début, avec leurs quantités. Noms anglais.'
    display_name = 'Inventaire de départ'
    rich_text_doc = False

class NuzStartHints(StartHints):
    'Préremplir les indices Archipelago pour ces objets. Noms anglais.'
    display_name = 'Indices de départ sur les objets'
    rich_text_doc = False

class NuzStartLocationHints(StartLocationHints):
    'Préremplir les indices pour ces emplacements. Noms anglais.'
    display_name = 'Indices de départ sur les emplacements'
    rich_text_doc = False

class NuzExcludeLocations(ExcludeLocations):
    'Empêcher le placement d’objets importants sur ces emplacements. Noms anglais.'
    display_name = 'Emplacements exclus'
    rich_text_doc = False

class NuzPriorityLocations(PriorityLocations):
    'Empêcher le placement d’objets non importants sur ces emplacements. Noms anglais.'
    display_name = 'Emplacements prioritaires'
    rich_text_doc = False

class NuzPlandoItems(PlandoItems):
    'Configurer manuellement le placement d’objets lorsque le serveur de génération autorise le plando. Noms anglais.'
    display_name = 'Placement imposé des objets'
    rich_text_doc = False

class NuzItemLinks(ItemLinks):
    """Le partage d'objets est désactivé pour Nuz’."""
    visibility = Visibility.none
    default = []

    @classmethod
    def from_any(cls, data):
        if data:
            import logging
            logging.warning("Nuz C184: item_links ignored before group creation")
        return cls([])

    def verify(self, world, player_name, plando_options):
        self.value = []
        super().verify(world, player_name, plando_options)

@dataclass
class PokemonFRLGOptions(PerGameCommonOptions):
    progression_balancing: NuzProgressionBalancing
    accessibility: NuzAccessibility
    local_items: NuzLocalItems
    non_local_items: NuzNonLocalItems
    start_inventory: NuzStartInventory
    start_hints: NuzStartHints
    start_location_hints: NuzStartLocationHints
    exclude_locations: NuzExcludeLocations
    priority_locations: NuzPriorityLocations
    plando_items: NuzPlandoItems
    item_links: NuzItemLinks
    game_mode: NuzlockeGameMode
    nuzlocke_team_turnover: NuzlockeTeamTurnover
    nuzlocke_allow_duplicates: NuzlockeAllowDuplicates
    nuzlocke_shiny_clause: NuzlockeShinyClause
    nuzlocke_level_cap: NuzlockeLevelCap
    nuzlocke_no_battle_items: NuzlockeNoBattleItems
    nuzlocke_set_mode: NuzlockeSetMode
    starters: RandomizeStarters
    wild_pokemon: RandomizeWildPokemon
    trainers: RandomizeTrainerParties
    misc_pokemon: RandomizeMiscPokemon
    legendary_pokemon: RandomizeLegendaryPokemon
    nuzlocke_check_mode: NuzlockeCheckMode
    pokemon_reward_balancing: PokemonRewardBalancing
    starter_whitelist: StarterWhitelist
    wild_pokemon_whitelist: WildPokemonWhitelist
    trainer_whitelist: TrainerPartyWhitelist
    misc_pokemon_whitelist: MiscPokemonWhitelist
    legendary_pokemon_whitelist: LegendaryPokemonWhitelist
    starter_blacklist: StarterBlacklist
    wild_pokemon_blacklist: WildPokemonBlacklist
    trainer_blacklist: TrainerPartyBlacklist
    misc_pokemon_blacklist: MiscPokemonBlacklist
    legendary_pokemon_blacklist: LegendaryPokemonBlacklist
    modify_trainer_levels: ModifyTrainerLevels
    nuzlocke_whitelist: NuzlockeWhitelist
    nuzlocke_blacklist: NuzlockeBlacklist
    game_version: GameVersion
    goal: Goal
    skip_intro: SkipIntro
    skip_elite_four: SkipEliteFour
    kanto_only: KantoOnly
    random_starting_town: RandomStartingTown
    starting_town_blacklist: StartingTownBlacklist
    shuffle_pokemon_centers: ShufflePokemonCenterEntrances
    shuffle_gyms: ShuffleGymEntrances
    shuffle_marts: ShuffleMartEntrances
    shuffle_harbors: ShuffleHarborEntrances
    shuffle_buildings: ShuffleBuildingEntrances
    shuffle_dungeons: ShuffleDungeonEntrances
    shuffle_interiors: ShuffleInteriorWarps
    shuffle_warp_tiles: ShuffleWarpTiles
    shuffle_dropdowns: ShuffleDropdowns
    mix_entrance_warp_pools: MixEntranceWarpPools
    decouple_entrances_warps: DecoupleEntrancesWarps
    randomize_fly_destinations: RandomizeFlyDestinations
    fly_destination_plando: FlyDestinationPlando
    nuzlocke_item_randomization: NuzlockeItemRandomization
    item_blacklist: NuzlockeItemBlacklist
    shuffle_badges: ShuffleBadges
    shuffle_hidden: ShuffleHiddenItems
    extra_key_items: ExtraKeyItems
    shopsanity: Shopsanity
    vending_machines: VendingMachines
    prizesanity: Prizesanity
    shop_slots: ShopSlots
    shop_prices: ShopPrices
    consistent_shop_prices: ConsistentShopPrices
    kanto_trainersanity: KantoTrainersanity
    sevii_trainersanity: SeviiTrainersanity
    rematchsanity: Rematchsanity
    rematch_requirements: RematchRequirements
    dexsanity: Dexsanity
    famesanity: Famesanity
    shuffle_fly_unlocks: ShuffleFlyUnlocks
    pokemon_request_locations: PokemonRequestLocations
    shuffle_pokedex: ShufflePokedex
    shuffle_running_shoes: ShuffleRunningShoes
    shuffle_berry_pouch: ShuffleBerryPouch
    shuffle_tm_case: ShuffleTMCase
    shuffle_jumping_shoes: ShuffleJumpingShoes
    post_goal_locations: PostGoalLocations
    card_key: CardKey
    island_passes: IslandPasses
    fishing_rods: FishingRods
    split_teas: SplitTeas
    gym_keys: GymKeys
    item_appearance_matches_contents: ItemAppearanceMatchesContents
    itemfinder_required: ItemfinderRequired
    flash_required: FlashRequired
    fame_checker_required: FameCheckerRequired
    bicycle_requires_jumping_shoes: BicycleRequiresJumpingShoes
    acrobatic_bicycle: AcrobaticBicycle
    evolutions_required: EvolutionsRequired
    evolution_methods_required: EvolutionMethodsRequired
    viridian_city_roadblock: ViridianCityRoadblock
    pewter_city_roadblock: PewterCityRoadblock
    digletts_cave_roadblock: DiglettsCaveRoadblock
    remove_cerulean_city_roadblocks: RemoveCeruleanCityRoadblocks
    block_underground_paths: BlockUndergroundPaths
    route_9_roadblock: Route9Roadblock
    route_10_waterfall: Route10Waterfall
    block_pokemon_tower: BlockPokemonTower
    route_12_boulders: Route12Boulders
    route_12_rocks: Route12Rocks
    route_16_rock: Route16Rock
    open_silph_co: OpenSilphCo
    remove_saffron_rockets: RemoveSaffronRockets
    route_23_trees: Route23Trees
    route_23_waterfall: Route23Waterfall
    victory_road_rocks: VictoryRoadRocks
    block_vermilion_sailing: BlockVermilionSailing
    total_darkness: TotalDarkness
    early_gossipers: EarlyGossipers
    elevators_condition: ElevatorsCondition
    additional_dark_caves: AdditionalDarkCaves
    remove_badge_requirement: RemoveBadgeRequirement
    oaks_aide_route_2: OaksAideRoute2
    oaks_aide_route_10: OaksAideRoute10
    oaks_aide_route_11: OaksAideRoute11
    oaks_aide_route_16: OaksAideRoute16
    oaks_aide_route_15: OaksAideRoute15
    fossil_count: PokemonLabFossilCount
    viridian_gym_requirement: ViridianGymRequirement
    viridian_gym_count: ViridianGymCount
    route22_gate_requirement: Route22GateRequirement
    route22_gate_count: Route22GateCount
    route23_guard_requirement: Route23GuardRequirement
    route23_guard_count: Route23GuardCount
    elite_four_requirement: EliteFourRequirement
    elite_four_count: EliteFourCount
    elite_four_rematch_requirement: EliteFourRematchRequirement
    elite_four_rematch_count: EliteFourRematchCount
    cerulean_cave_requirement: CeruleanCaveRequirement
    cerulean_cave_count: CeruleanCaveCount
    level_scaling: LevelScaling
    force_fully_evolved: ForceFullyEvolved
    wild_pokemon_groups: WildPokemonGroups
    types: RandomizeTypes
    abilities: RandomizeAbilities
    ability_blacklist: AbilityBlacklist
    moves: RandomizeMoves
    move_match_type_bias: MoveMatchTypeBias
    move_normal_type_bias: MoveNormalTypeBias
    move_blacklist: MoveBlacklist
    base_stats: RandomizeBaseStats
    physical_special_split: PhysicalSpecialSplit
    move_types: RandomizeMoveTypes
    damage_categories: RandomizeDamageCategories
    hm_compatibility: HmCompatibility
    tm_tutor_compatibility: TmTutorCompatibility
    tm_tutor_moves: TmTutorMoves
    tm_tutor_moves_blacklist: TmTutorMoveBlacklist
    reusable_tm_tutors: ReusableTmsTutors
    min_catch_rate: MinCatchRate
    all_pokemon_seen: AllPokemonSeen
    starting_money: StartingMoney
    better_shops: BetterShops
    cheaper_coins: CheaperCoins
    free_fly_location: FreeFlyLocation
    free_fly_blacklist: FreeFlyBlacklist
    town_map_fly_location: TownMapFlyLocation
    town_map_fly_blacklist: TownMapFlyBlacklist
    remote_items: RemoteItems
    randomize_music: RandomizeMusic
    randomize_fanfares: RandomizeFanfares
    game_options: GameOptions
    auto_save: NuzAutoSave
    game_text_speed: NuzGameTextSpeed
    game_turbo_button: NuzGameTurboButton
    game_auto_run: NuzGameAutoRun
    game_button_mode: NuzGameButtonMode
    game_frame: NuzGameFrame
    game_battle_scene: NuzGameBattleScene
    game_show_effectiveness: NuzGameShowEffectiveness
    game_experience_multiplier: NuzGameExperienceMultiplier
    game_experience_distribution: NuzGameExperienceDistribution
    game_sound: NuzGameSound
    game_low_hp_beep: NuzGameLowHPBeep
    game_bike_music: NuzGameBikeMusic
    game_surf_music: NuzGameSurfMusic
    game_skip_nicknames: NuzGameSkipNicknames
    provide_hints: ProvideHints
    death_link: PokemonFRLGDeathLink


KantoOnly.default = 1
KantoOnly.visibility = Visibility.none
RemoteItems.default = 1

for _hidden in (HmCompatibility, KantoTrainersanity, SeviiTrainersanity, Rematchsanity, RematchRequirements, Dexsanity, Shopsanity, ShopSlots, ShopPrices, ConsistentShopPrices, PokemonRequestLocations, EvolutionsRequired, EvolutionMethodsRequired, NuzlockeWhitelist, NuzlockeBlacklist, OaksAideRoute2, OaksAideRoute10, OaksAideRoute11, OaksAideRoute15, OaksAideRoute16,):
    _hidden.visibility = Visibility.none

for _hidden in (ShuffleBadges, ShuffleHiddenItems, ExtraKeyItems, VendingMachines, Prizesanity, Famesanity, ShuffleFlyUnlocks, ShufflePokedex, ShuffleRunningShoes, ShuffleBerryPouch, ShuffleTMCase, ShuffleJumpingShoes, CardKey, IslandPasses, FishingRods, SplitTeas, GymKeys, BicycleRequiresJumpingShoes, AcrobaticBicycle, PokemonLabFossilCount, BetterShops, CheaperCoins, RandomizeFlyDestinations, FreeFlyLocation, TownMapFlyLocation,):
    _hidden.visibility = Visibility.none


# C181: hide and lock the six categories requested by the project owner.
# Effective defaults of C177; no new gameplay choice for default profiles.
NUZ_C181_LOCKED = {
    # C184: fixed game version and goal.
    'game_version': 1,
    'goal': 0,
    # C182: musique et jingles standards imposés.
    'randomize_music': 0,
    'randomize_fanfares': 0,
    'kanto_only': 1,
    'random_starting_town': 0,
    'starting_town_blacklist': frozenset(),
    'shuffle_pokemon_centers': 0,
    'shuffle_gyms': 0,
    'shuffle_marts': 0,
    'shuffle_harbors': 0,
    'shuffle_buildings': 0,
    'shuffle_dungeons': 0,
    'shuffle_interiors': 0,
    'shuffle_warp_tiles': 0,
    'shuffle_dropdowns': 0,
    'mix_entrance_warp_pools': frozenset(),
    'decouple_entrances_warps': 0,
    'fly_destination_plando': {},
    'post_goal_locations': 0,
    'itemfinder_required': 1,
    'flash_required': 1,
    'fame_checker_required': 1,
    'remove_badge_requirement': frozenset(),
    'viridian_city_roadblock': 1,
    'pewter_city_roadblock': 1,
    'digletts_cave_roadblock': 0,
    'remove_cerulean_city_roadblocks': 0,
    'block_underground_paths': 0,
    'route_9_roadblock': 0,
    'route_10_waterfall': 0,
    'block_pokemon_tower': 0,
    'route_12_boulders': 0,
    'route_12_rocks': 0,
    'route_16_rock': 0,
    'open_silph_co': 0,
    'remove_saffron_rockets': 0,
    'route_23_trees': 0,
    'route_23_waterfall': 0,
    'victory_road_rocks': 0,
    'block_vermilion_sailing': 0,
    'early_gossipers': 0,
    'elevators_condition': 0,
    'additional_dark_caves': frozenset(),
    'viridian_gym_requirement': 0,
    'viridian_gym_count': 7,
    'route22_gate_requirement': 0,
    'route22_gate_count': 7,
    'route23_guard_requirement': 0,
    'route23_guard_count': 7,
    'elite_four_requirement': 0,
    'elite_four_count': 8,
    'elite_four_rematch_requirement': 0,
    'elite_four_rematch_count': 8,
    'cerulean_cave_requirement': 1,
    'cerulean_cave_count': 8,
    'level_scaling': 0,
    'force_fully_evolved': 0,
    'skip_elite_four': 0,
    'item_appearance_matches_contents': 0,
    'all_pokemon_seen': 0,
    'remote_items': 1,
    'provide_hints': 0,
    'free_fly_blacklist': frozenset(),
    'town_map_fly_blacklist': frozenset(),
}
from copy import deepcopy as _nuz_copy
import logging as _nuz_logging


# C209: native AP controls and fixed legacy dictionary keys.
NUZ_C209_FIXED_GAME_OPTIONS = {'Battle Style': 'Shift', 'Skip Fanfares': 'Off', 'Guaranteed Catch': 'Off', 'Guaranteed Run': 'Off', 'Blind Trainers': 'Off', 'Encounter Rates': 'Vanilla', 'Encounter Mode': 'Random', 'Item Messages': 'Progression'}
NUZ_C209_GAME_FIELDS = [('Text Speed', 'game_text_speed', ['Slow', 'Mid', 'Fast', 'Instant'], 3, 1), ('Turbo Button', 'game_turbo_button', ['Off', 'A', 'B', 'A/B'], 0, 1), ('Auto Run', 'game_auto_run', ['Off', 'On'], 0, 1), ('Button Mode', 'game_button_mode', ['Help', 'L/R', 'L=A'], 0, 1), ('Frame', 'game_frame', None, 1, 1), ('Battle Scene', 'game_battle_scene', ['Off', 'On'], 1, 1), ('Show Effectiveness', 'game_show_effectiveness', ['Off', 'On'], 1, 1), ('Experience Multiplier', 'game_experience_multiplier', None, 10, 10), ('Experience Distribution', 'game_experience_distribution', ['Gen III', 'Gen VI', 'Gen VIII'], 0, 1), ('Sound', 'game_sound', ['Mono', 'Stereo'], 0, 1), ('Low HP Beep', 'game_low_hp_beep', ['Off', 'On'], 1, 1), ('Bike Music', 'game_bike_music', ['Off', 'On'], 1, 1), ('Surf Music', 'game_surf_music', ['Off', 'On'], 1, 1), ('Skip Nicknames', 'game_skip_nicknames', ['Off', 'On'], 0, 1)]

def enforce_c209_game_options(world):
    o = world.options
    legacy = dict(o.game_options.value)
    effective = {}
    for key, field, choices, default, factor in NUZ_C209_GAME_FIELDS:
        value = getattr(o, field).value
        if key in legacy and value == default:
            effective[key] = legacy[key]
        else:
            effective[key] = choices[value] if choices is not None else value * factor
    for key, fixed in NUZ_C209_FIXED_GAME_OPTIONS.items():
        if key == "Battle Style":
            fixed = "Set" if o.nuzlocke_set_mode.value else "Shift"
        if key in legacy and GAME_OPTIONS[key].options[legacy[key]] != GAME_OPTIONS[key].options[fixed]:
            _nuz_logging.warning("Nuz C209: %s %r -> %r", key, legacy[key], fixed)
        effective[key] = fixed
    o.game_options.value = effective

def enforce_c181_locked_options(world):
    for key, fixed in NUZ_C181_LOCKED.items():
        option = getattr(world.options, key)
        value = set(fixed) if isinstance(fixed, frozenset) else _nuz_copy(fixed)
        if option.value != value:
            _nuz_logging.warning("Nuz C181: %s %r -> %r", key, option.value, value)
            option.value = value
    enforce_c209_game_options(world)

for _locked_field in NUZ_C181_LOCKED:
    PokemonFRLGOptions.__annotations__[_locked_field].visibility = Visibility.none

OPTION_GROUPS = [
    OptionGroup('Mode de jeu', [NuzlockeGameMode, NuzlockeCheckMode, PokemonRewardBalancing]),
    OptionGroup('Règles Nuzlocke', [NuzlockeTeamTurnover, NuzlockeAllowDuplicates, NuzlockeShinyClause, NuzlockeLevelCap, NuzlockeNoBattleItems, NuzlockeSetMode, PokemonFRLGDeathLink]),
    OptionGroup('Difficulté et progression', [ModifyTrainerLevels, MinCatchRate, StartingMoney]),
    OptionGroup('Randomisation des objets', [NuzlockeItemRandomization, NuzlockeItemBlacklist]),
    OptionGroup('Paramètres des Pokémon et acquisitions', [RandomizeStarters, RandomizeWildPokemon, WildPokemonGroups, RandomizeTrainerParties, RandomizeMiscPokemon, RandomizeLegendaryPokemon]),
    OptionGroup('Liste blanche des espèces · noms anglais', [StarterWhitelist, WildPokemonWhitelist, TrainerPartyWhitelist, MiscPokemonWhitelist, LegendaryPokemonWhitelist], start_collapsed=True),
    OptionGroup('Liste noire des espèces · noms anglais', [StarterBlacklist, WildPokemonBlacklist, TrainerPartyBlacklist, MiscPokemonBlacklist, LegendaryPokemonBlacklist], start_collapsed=True),
    OptionGroup('Pokémon', [RandomizeTypes, RandomizeAbilities, AbilityBlacklist, RandomizeBaseStats]),
    OptionGroup('Capacités', [RandomizeMoves, MoveMatchTypeBias, MoveNormalTypeBias, MoveBlacklist, PhysicalSpecialSplit, RandomizeMoveTypes, RandomizeDamageCategories, TmTutorMoves, TmTutorMoveBlacklist, TmTutorCompatibility]),
    OptionGroup('Confort de jeu', [NuzAutoSave, NuzGameTextSpeed, NuzGameTurboButton, NuzGameAutoRun, NuzGameButtonMode, NuzGameFrame, NuzGameBattleScene, NuzGameShowEffectiveness, NuzGameExperienceMultiplier, NuzGameExperienceDistribution, NuzGameSound, NuzGameLowHPBeep, NuzGameBikeMusic, NuzGameSurfMusic, NuzGameSkipNicknames, SkipIntro, ReusableTmsTutors, TotalDarkness]),
    OptionGroup('Paramètres Archipelago', [NuzProgressionBalancing, NuzAccessibility, NuzLocalItems, NuzNonLocalItems, NuzStartInventory, NuzStartHints, NuzStartLocationHints, NuzExcludeLocations, NuzPriorityLocations, NuzPlandoItems]),
]
