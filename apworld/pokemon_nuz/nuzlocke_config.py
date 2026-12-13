"""Nuz beta option normalization and supported-scope validation."""
import logging

COMMON = {
    "hm_compatibility": 100, "kanto_trainersanity": 0, "sevii_trainersanity": 0, "rematchsanity": 0, "dexsanity": 0, "pokemon_request_locations": 0,
    "evolutions_required": frozenset(), "evolution_methods_required": frozenset(),
    "oaks_aide_route_2": 2, "oaks_aide_route_10": 3, "oaks_aide_route_11": 4, "oaks_aide_route_16": 5, "oaks_aide_route_15": 6,
}


def apply_nuzlocke_options(world):
    options = world.options
    effective = dict(COMMON)
    if options.game_mode.value == 1:
        effective["remote_items"] = 1
    changes = []
    for key, value in effective.items():
        option = getattr(options, key)
        if option.value != value:
            old = option.value
            option.value = set(value) if isinstance(value, frozenset) else value
            changes.append((key, old, option.value))
            logging.warning("Nuzlocke joueur %s : %s ajusté de %s à %s", world.player, key, old, option.value)
    # Every selected zone must stay reachable (see the forward audit in candidate_zone_access_c68):
    # "minimal" lets Archipelago leave locations unreachable, which made ~5% of such seeds fail.
    accessibility = options.accessibility
    if accessibility.value != accessibility.option_full:
        old = accessibility.value
        accessibility.value = accessibility.option_full
        changes.append(("accessibility", old, accessibility.value))
        logging.warning("Nuzlocke joueur %s : accessibility ajusté de %s à %s (toutes les zones doivent rester accessibles)",
                        world.player, old, accessibility.value)
    return changes

def validate_alpha_options(world):
    o = world.options
    if not o.nuzlocke_team_turnover.value and o.skip_intro.value:
        raise ValueError("Nuz beta requires normal intro")
    if o.game_mode.value == 0:
        if (o.game_version.current_key != "leafgreen" or not o.kanto_only.value
                or not o.remote_items.value
                or o.level_scaling.value != 0 or o.shopsanity.value or o.skip_intro.value
                or o.nuzlocke_whitelist.value or o.nuzlocke_blacklist.value):
            raise ValueError("Nuz beta Standard: LeafGreen Rev1, Kanto, remote items, normal intro; unsupported options remain blocked")
        for key in ("start_inventory", "start_inventory_from_pool"):
            option = getattr(o, key, None)
            if option is not None and any(name.startswith("Pokémon: ") for name in option.value):
                raise ValueError("Nuz beta Standard: no connected Pokémon in starting inventory")
        # Zone validation is explicitly irrelevant in Standard. Normalize it
        # before any generation/metadata work; do not alter connected rules.
        if o.nuzlocke_check_mode.value != 0:
            logging.info("Nuzlocke joueur %s : validation de zone ignorée en Standard", world.player)
            o.nuzlocke_check_mode.value = 0
        return
    if o.nuzlocke_team_turnover.value and o.skip_intro.value:
        raise ValueError("Nuz candidate requires normal intro")
    # Report the actual incompatible settings; preserve the exact C142 predicate.
    incompatible = []
    if o.game_version.current_key != "leafgreen":
        incompatible.append("version LeafGreen Rev1 requise")
    if o.game_mode.value != 1:
        incompatible.append("mode de jeu Connecté requis")
    if not o.kanto_only.value:
        incompatible.append("Kanto uniquement requis")
    if o.level_scaling.value != 0:
        incompatible.append("ajustement dynamique des niveaux incompatible")
    if o.shopsanity.value:
        incompatible.append("randomisation des boutiques incompatible")
    if incompatible:
        raise ValueError(f"Nuzlocke joueur {world.player} : " + "; ".join(incompatible))
    for key in ("start_inventory", "start_inventory_from_pool"):
        option = getattr(o, key, None)
        if option is not None and any(name.startswith("Pokémon: ") for name in option.value):
            raise ValueError("Nuzlocke Connecté : aucun Pokémon connecté dans l'inventaire de départ")

