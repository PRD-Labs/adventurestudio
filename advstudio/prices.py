"""
Prices of the period: England in the 1300s, in pounds, shillings and pence (12d = 1s, 20s = £1).

Rough guides from the period (they varied by year, place and quality): a labourer earned 2-3d
a day, about £2-3 a year; a night's bed at an inn cost a penny or two, a meal about the same;
a padded gambeson a few shillings, a spear a few pence; a mail shirt a couple of pounds, and a
knight's full harness of plate several pounds more.

adventure.json "prices": the adventure's own price list of services, {"name": pence, ...}, used
in scripts as  take money price Bed at the inn  (and  price of Plate Mail  is an item's value).
"""

# items: name -> (pence, a note for the price list)
ITEMS = {
    "dagger": (6, "a long knife: everyone carried one"),
    "staff": (2, "a quarterstaff: a length of ash"),
    "spear": (8, "the common man's weapon"),
    "hatchet": (10, "a woodsman's axe"),
    "bill": (18, "a hedging tool made a weapon"),
    "mace": (24, "a flanged iron mace"),
    "short sword": (36, "a plain sword"),
    "long sword": (80, "half a mark: a good sword"),
    "magic sword": (6000, "beyond price: £25"),
    "gambeson": (48, "padded linen: an archer's armour"),
    "leather armour": (80, "boiled leather"),
    "chain mail": (480, "a mail hauberk: weeks of a smith's work"),
    "plate mail": (1920, "a full harness of plate"),
    "shield": (24, "a wooden shield, leather faced"),
    "shovel": (6, "an iron-shod spade"),
    "iron key": (0, ""),
    "trail rations": (6, "a week of bread, cheese and bacon"),
    "golden crown": (12000, "a king's ransom: £50"),
    "arcane book": (1200, "a written book: £5"),
    "divine book": (1200, "a written book: £5"),
    "fire scroll": (240, ""),
    "food scroll": (240, ""),
}

# and everything in the equipment list
from .equipment import CATALOGUE as _CAT
for _r in _CAT:
    ITEMS.setdefault(_r["name"].lower(), (_r["value_d"], _r["_note"]))
NEW_ITEMS = []                 # (the equipment list's defaults are in every new adventure)

# services: name -> pence
SERVICES = {
    "Bed at the inn": 2,
    "Supper at the inn": 2,
    "Healing at the temple": 12,
    "Raise the dead": 1200,
    "Curing the sick": 60,
    "Bath": 1,
    "Stabling a horse": 2,
}

# money the party and new characters start with, and a new shop's till
START_PARTY = 120            # 10s: the sample's party already has their gear
START_TAVERN = 180           # 15s: a gambeson, a spear and food, with a little over
SHOP_TILL = 480              # £2


def item_price(name):
    v = ITEMS.get(name.strip().lower())
    return None if v is None else v[0]


def note(name):
    v = ITEMS.get(name.strip().lower())
    return v[1] if v else ""


def apply(doc, items):
    """Period prices for every item of a known name, and the period services, starting money and
    tills.  -> how many item prices changed."""
    n = 0
    for it in items:
        p = item_price(it.get("name", ""))
        if p is not None and int(it.get("value_d", -1)) != p:
            it["value_d"] = p
            it.pop("value", None)
            n += 1
    services(doc).update({k: v for k, v in SERVICES.items() if k not in services(doc)})
    doc["money_d"] = START_PARTY
    doc.setdefault("tavern", {})["money_d"] = START_TAVERN
    doc["shop_till_d"] = SHOP_TILL
    for sh in doc.get("shops", []):
        sh["cash_d"] = SHOP_TILL
        sh.pop("cash_coins", None)
    return n


def services(doc):
    return doc.setdefault("prices", {})


def lookup(doc, items, name):
    """`price NAME` (a service) or `price of ITEM` -> pence; KeyError if there's none."""
    t = name.strip().strip('"')
    m = t.lower()
    if m.startswith("of "):
        m = m[3:].strip()
    for k, v in (doc.get("prices") or {}).items():
        if k.lower() == m:
            return int(v)
    for it in items:
        if it.get("name", "").lower() == m:
            from .shops import value_of
            return value_of(it)
    raise KeyError(name)
