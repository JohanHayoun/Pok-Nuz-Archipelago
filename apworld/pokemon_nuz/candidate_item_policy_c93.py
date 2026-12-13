"""C93 native item scope. Nuzlocke virtual locations are built separately."""
from .data import data, LocationCategory
from .groups import item_groups
from BaseClasses import ItemClassification, LocationProgressType
import json, logging
from .candidate_blacklist_c95 import ACCESS, ALL_TAGS, eligible, expand, EXTRA_ITEMS, BLACKLIST_ITEMS

FORCED = dict(kanto_only=1, shuffle_badges=1, shuffle_hidden=0, shopsanity=0, vending_machines=0, prizesanity=0, shop_prices=0, better_shops=0, cheaper_coins=0, shuffle_fly_unlocks=0, shuffle_pokedex=2, shuffle_running_shoes=2, shuffle_berry_pouch=0, shuffle_tm_case=0, shuffle_jumping_shoes=0, bicycle_requires_jumping_shoes=0, acrobatic_bicycle=0, extra_key_items=0, gym_keys=0, card_key=0, island_passes=0, fishing_rods=0, split_teas=0, randomize_fly_destinations=0, free_fly_location=0, town_map_fly_location=0, famesanity=0, pokemon_request_locations=0)

def normalize(world):
    effective = dict(FORCED)
    # User-confirmed: preserve AP third-fossil reward, require two in both modes.
    effective["fossil_count"] = 2
    for key,value in effective.items():
        option=getattr(world.options,key)
        if option.value != value:
            logging.warning('Nuz C93: %s %s -> %s',key,option.value,value)
            option.value=value

def lock_native(world):
    candidates=[l for l in world.get_locations() if l.item is None and l.category != LocationCategory.NUZLOCKE_ZONE and l.location_id in data.locations]
    mode=world.options.nuzlocke_item_randomization.value
    all_items=mode==1
    pokemon_only=mode==2  # every native item stays in place; only the Kanto relocations below are shuffled
    excluded=expand(world.options.item_blacklist.value) if all_items else frozenset()
    preserve=[]; pool=[]
    for l in candidates:
        item=world.create_item_by_id(l.default_item_id)
        if not pokemon_only and eligible(item.name,all_items) and item.name not in excluded: pool.append(l)
        else: preserve.append(l)
    # C90 already relocates 2 HMs (+ Sun Stone) into the Kanto-only pool.
    replacements=['HM06 Rock Smash','HM07 Waterfall'] if world.options.kanto_only else []
    if world.options.kanto_only: replacements.append('Sun Stone')
    reserve=[]
    if replacements:
        slots=[l for l in pool if world.create_item_by_id(l.default_item_id).classification==ItemClassification.filler and world.create_item_by_id(l.default_item_id).name not in item_groups['Unique Items']]
        if len(slots)<len(replacements):
            available=[l for l in preserve if world.create_item_by_id(l.default_item_id).classification==ItemClassification.filler and world.create_item_by_id(l.default_item_id).name not in item_groups['Unique Items'] and l.name != "Player's PC - Item"]
            world.random.shuffle(available)
            available.sort(key=lambda l: world.create_item_by_id(l.default_item_id).name in BLACKLIST_ITEMS)
            reserve=available[:len(replacements)-len(slots)]
            for l in reserve: preserve.remove(l);pool.append(l);slots.append(l)
        if len(slots)<len(replacements): raise ValueError('Nuz C93: insufficient Kanto HM slots')
    world.nuz_native_locked={}
    for l in preserve:
        item=world.create_item_by_id(l.default_item_id)
        world.itempool.remove(item)
        world.nuz_native_locked[l.name]=l.default_item_id
        item.code=None;l.address=None;l.show_in_spoiler=False;l.progress_type=LocationProgressType.DEFAULT;l.place_locked_item(item)
    logging.info('NUZ_C95_POLICY %s',json.dumps({'player':world.player,'mode':mode,'excluded':sorted(excluded),'relocations':replacements,'reserved_excluded':[l.name for l in reserve if world.create_item_by_id(l.default_item_id).name in excluded],'locked':{l.name:world.create_item_by_id(l.default_item_id).name for l in preserve},'pool':{l.name:world.create_item_by_id(l.default_item_id).name for l in pool},'replacement_slots':len(replacements),'reserved':[l.name for l in reserve]},sort_keys=True))
    return replacements
