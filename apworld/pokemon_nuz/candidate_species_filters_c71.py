"""Strict species-domain constraints for the five existing FRLG randomizers."""
from .data import LEGENDARY_POKEMON

# (choice option, blacklist option, whitelist option, world attribute, exclude option)
CATEGORIES = (
 ('starters','starter_blacklist','starter_whitelist','blacklisted_starters',5),
 ('wild_pokemon','wild_pokemon_blacklist','wild_pokemon_whitelist','blacklisted_wild_pokemon',5),
 ('trainers','trainer_blacklist','trainer_whitelist','blacklisted_trainer_pokemon',5),
 ('misc_pokemon','misc_pokemon_blacklist','misc_pokemon_whitelist','blacklisted_misc_pokemon',5),
 ('legendary_pokemon','legendary_pokemon_blacklist','legendary_pokemon_whitelist','blacklisted_legendary_pokemon',None),
)

def configure(world):
    all_ids = set(world.modified_species)
    names = {s.name: s.species_id for s in world.modified_species.values()}
    assert len(names) == len(all_ids) == 386
    world.nz_strict = {}
    for key, bk, wk, attr, exclude in CATEGORIES:
        mode = getattr(world.options,key).value
        whitelist = getattr(world.options,wk).value
        blacklist = getattr(world.options,bk).value
        hard = set(getattr(world,attr))
        if whitelist:
            allowed = {names[n] for n in whitelist if n != 'Legendaries'}
            if 'Legendaries' in whitelist:
                allowed |= LEGENDARY_POKEMON
            hard |= all_ids - allowed
        if exclude is not None and mode == exclude:
            hard |= LEGENDARY_POKEMON
        if key == 'legendary_pokemon' and mode == 1:
            hard |= all_ids - LEGENDARY_POKEMON
        if mode == 0 and (whitelist or blacklist):
            raise ValueError(f'Nuz C71 {key}: filters require a non-Vanilla randomization mode')
        if mode and not all_ids - hard:
            raise ValueError(f'Nuz C71 {key}: empty species pool after whitelist, blacklist and legendary constraints')
        setattr(world,attr,hard)
        world.nz_strict[key] = bool(mode and (whitelist or blacklist or (exclude is not None and mode == exclude) or (key == 'legendary_pokemon' and mode == 1)))


def merge(world, category, tiers, hard):
    """Keep the old preference order; a player restriction can NEVER be peeled off.
    For filtered generation keep type and original uniqueness mandatory. A greedy
    failure is reported, not silently substituted with a prohibited species.
    """
    hard = set(hard)
    all_ids = set(world.modified_species)
    if world.nz_strict[category]:
        merged = hard.union(*(s for group in tiers.values() for s in group))
        if all_ids - merged:
            return merged
        raise ValueError(f'Nuz C71 {category}: no eligible species for a slot (filters/type/unique mapping); widen the pool or change mode')
    # Preserve legacy no-filter selection order and fallbacks exactly.
    for max_priority in reversed(sorted(tiers)):
        merged = hard.union(*(s for p, group in tiers.items() if p <= max_priority for s in group))
        if all_ids - merged:
            return merged
    raise ValueError(f'Nuz C71 {category}: empty species pool')


def require_species(world, category, species_id, context):
    if not world.nz_strict[category]:
        return
    attr = next(attr for key,_,_,attr,_ in CATEGORIES if key==category)
    if species_id in getattr(world,attr):
        raise ValueError(f'Nuz C71 {category}: prohibited final species {species_id} ({context}); incompatible options')


def verify_wild(world):
    version=world.options.game_version.current_key
    for name,m in world.modified_maps.items():
        if not m.kanto and world.options.kanto_only: continue
        if name.startswith('MAP_CERULEAN_CAVE_') and not world.cerulean_cave_included: continue
        for table in m.encounters.values():
            for slot in table.slots[version]:
                require_species(world,'wild_pokemon',slot.species_id,name)
