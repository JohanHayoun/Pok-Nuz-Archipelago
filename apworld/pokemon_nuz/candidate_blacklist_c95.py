"""C95 explicit native item eligibility; groups cannot expose progression items."""
from .groups import item_groups
from .data import data
ACCESS = frozenset({"Bicycle", "Bike Voucher", "S.S. Ticket", "Oak's Parcel", "Silph Scope", "Poke Flute", "Tea", "Card Key", "Lift Key", "Secret Key", "Gold Teeth", "Meteorite", "Ruby", "Sapphire", "Tri Pass", "Rainbow Pass", "Aurora Ticket", "Mystic Ticket"})
ALL_TAGS = ("TMs", "Healing Items", "Power-Up Items", "Battle Items", "Balls", "Held Items", "Evolution Items", "Fossils", "Sellables", "Junk Items", "Field Items", "Mails")
EXTRA_ITEMS = frozenset({'Itemfinder', 'Exp. Share'})
PROTECTED = ACCESS | frozenset({"Sun Stone"}) | frozenset(item_groups['Badges']) | frozenset(item_groups['HMs'])
FULL_ITEMS = (frozenset().union(*(item_groups.get(tag,()) for tag in ALL_TAGS)) | EXTRA_ITEMS) - PROTECTED - frozenset(item_groups.get('Berries',())) - {'Link Cable','Berry Pouch','TM Case','Jumping Shoes'}
# Allow only names associated with at least one candidate native Kanto item location,
# The mandatory Sun Stone relocation is protected, not a blacklist candidate.
NATIVE_KANTO = frozenset(data.items[l.default_item].name for l in data.locations.values() if l.default_item in data.items and 'Kanto' in l.tags and not set(l.tags).intersection({'Shops','Vending Machines','Prizes','Hidden Items'}))
BLACKLIST_ITEMS = FULL_ITEMS & NATIVE_KANTO
BLACKLIST_GROUPS = {tag: frozenset(item_groups.get(tag,())) & BLACKLIST_ITEMS for tag in ALL_TAGS}
BLACKLIST_KEYS = BLACKLIST_ITEMS | frozenset(BLACKLIST_GROUPS)

def eligible(name, all_items):
    return name in PROTECTED or bool(all_items and name in FULL_ITEMS)

def expand(values):
    values=frozenset(values)
    if values - BLACKLIST_KEYS:
        raise ValueError('Nuz C95: blacklist names not allowed: '+', '.join(sorted(values-BLACKLIST_KEYS)))
    return frozenset().union(*(BLACKLIST_GROUPS.get(v,{v}) for v in values)) & BLACKLIST_ITEMS
