"""
The equipment list: the arms, armour and gear of the classic fantasy role-playing game, priced as
in England in the 1300s (pounds, shillings and pence: 12d = 1s, 20s = £1; a labourer earned
2-3d a day).  Prices are rough guides from the period's records, not exact.

Names are at most 12 letters (what the C64 shows).  Damage and armour follow the old game's
tables: armour gives `ac` (how much better than no armour), every shield 1 (a large one 2).
Who may use what (classes: F fighter, P priest, M mage, T thief): priests take blunt weapons,
mages only a dagger or staff and no armour, thieves light weapons and leather.

Bows, crossbows and slings shoot (`range`: squares; `ammo`: what they use up - arrows,
quarrels; a sling needs nothing).  The gear has no rules of its own: it is for scripts
(`if has Rope`), and it weighs what it weighs.

An adventure holds at most 64 items (and keeps some free for characters who arrive from a
tavern with things of their own), so new adventures get the items marked `default`; the rest
can be added from the studio's item editor (Add from list).
"""


def _w(name, dmg, cls, d, lb, default=True, note=""):
    return {"name": name, "type": "weapon", "damage": dmg, "hit": 0, "ac": 0, "value_d": d, "weight": lb,
            "classes": cls, "_default": default, "_note": note}


def _a(name, ac, cls, d, lb, default=True, note="", kind="armour"):
    return {"name": name, "type": kind, "damage": "", "hit": 0, "ac": ac, "value_d": d, "weight": lb,
            "classes": cls, "_default": default, "_note": note}


def _t(name, d, lb, default=True, note="", cls="FPMT"):
    return {"name": name, "type": "thing", "damage": "", "hit": 0, "ac": 0, "value_d": d, "weight": lb,
            "classes": cls, "_default": default, "_note": note}


CATALOGUE = [
    # weapons
    _w("Club", "1d6", "FCT", 1, 3, note="a cudgel: anyone can cut one"),
    _w("Staff", "1d6", "FPMT", 2, 4, note="a quarterstaff: a length of ash"),
    _w("Dagger", "1d4", "FPMT", 6, 1, note="a long knife: everyone carried one"),
    _w("Sickle", "1d4+1", "FT", 4, 3, False, "a reaping hook"),
    _w("Hatchet", "1d6", "FT", 10, 3, note="a woodsman's axe"),
    _w("Spear", "1d6", "FT", 8, 5, note="the common man's weapon"),
    _w("Pike", "1d6", "F", 12, 12, False, "a long spear for the battle line"),
    _w("Short Sword", "1d6", "FT", 36, 3, note="a plain sword"),
    _w("Long Sword", "1d8", "FT", 80, 4, note="half a mark: a good sword"),
    _w("Broad Sword", "2d4", "FT", 96, 4, note="a heavy cutting sword"),
    _w("Falchion", "1d8", "FT", 60, 5, note="a cleaver of a sword"),
    _w("War Sword", "2d4", "F", 160, 10, note="a hand-and-a-half sword: a mark"),
    _w("Great Sword", "1d10", "F", 240, 15, note="a two-handed sword: £1"),
    _w("Battle Axe", "1d8", "F", 24, 7, note="a long-hafted axe"),
    _w("Mace", "1d6+1", "FC", 24, 6, note="a flanged iron mace"),
    _w("Morning Star", "2d4", "FC", 30, 12, note="a spiked club of iron"),
    _w("Flail", "1d6+1", "FC", 24, 15, note="a threshing flail made for war"),
    _w("War Hammer", "1d4+1", "FC", 24, 6, note="a hammer to crack plate"),
    _w("War Pick", "1d6+1", "F", 24, 6, False, "a horseman's pick"),
    _w("Bill", "2d4", "F", 18, 15, note="a hedging tool made a weapon"),
    _w("Glaive", "1d6", "F", 36, 8, False, "a blade on a pole"),
    _w("Halberd", "1d10", "F", 60, 15, note="an axe, a spike and a hook on a pole"),
    # missile weapons: they shoot (combat: R), as far as their range, using their ammunition
    dict(_w("Sling", "1d4", "FPMT", 2, 0, note="a shepherd's sling: stones lie everywhere"), range=4),
    dict(_w("Short Bow", "1d6", "FT", 12, 2, note="a hunting bow"), range=5, ammo="Arrows"),
    dict(_w("Long Bow", "1d6", "F", 18, 3, note="a yeoman's war bow"), range=7, ammo="Arrows"),
    dict(_w("Crossbow", "1d4+1", "F", 60, 7, note="a heavy crossbow"), range=6, ammo="Quarrels"),
    {"name": "Arrows", "type": "ammo", "damage": "", "hit": 0, "ac": 0, "value_d": 12, "weight": 2, "meals": 24,
     "classes": "FPMT", "_default": True, "_note": "a sheaf of 24"},
    {"name": "Quarrels", "type": "ammo", "damage": "", "hit": 0, "ac": 0, "value_d": 12, "weight": 1, "meals": 12,
     "classes": "FPMT", "_default": True, "_note": "a dozen crossbow bolts"},
    # armour
    _a("Gambeson", 2, "FCT", 48, 10, note="padded linen: an archer's armour"),
    _a("Leather", 2, "FCT", 80, 15, note="boiled leather"),
    _a("Studded Jack", 3, "FCT", 160, 25, note="leather set with iron studs"),
    _a("Ring Mail", 3, "FC", 180, 25, note="rings sewn on leather"),
    _a("Scale Mail", 4, "FC", 300, 40, note="overlapping iron scales"),
    _a("Brigandine", 4, "FC", 360, 35, False, "plates riveted inside cloth"),
    _a("Chain Mail", 5, "FC", 480, 40, note="a mail hauberk: weeks of a smith's work"),
    _a("Splint Mail", 6, "FC", 720, 40, False, "mail with splints of iron"),
    _a("Banded Mail", 6, "FC", 960, 35, False, "bands of iron over mail"),
    _a("Plate Mail", 7, "FC", 1920, 50, note="a harness of plate over mail"),
    _a("Field Plate", 8, "FC", 3360, 60, False, "a knight's harness: £14"),
    _a("Full Plate", 9, "FC", 6000, 70, note="the finest harness: £25"),
    _a("Buckler", 1, "FC", 12, 3, note="a fist-sized round shield", kind="shield"),
    _a("Shield", 1, "FC", 24, 10, note="a wooden shield, leather faced", kind="shield"),
    _a("Large Shield", 2, "FC", 36, 15, note="a long kite shield", kind="shield"),
    # gear
    _t("Backpack", 12, 2, note="a leather pack"),
    _t("Rope", 4, 10, note="50 feet of hemp"),
    dict(_t("Torch", 1, 1, note="pitch-soaked: lights the dark"), type="light"),
    dict(_t("Lantern", 12, 3, note="horn-paned: lights the dark"), type="light"),
    _t("Lamp Oil", 1, 1, note="a flask"),
    _t("Tinderbox", 2, 0, note="flint, steel and tinder"),
    _t("Crowbar", 12, 5, note="an iron bar"),
    _t("Grapnel", 18, 4, note="a grappling hook"),
    _t("Iron Spikes", 4, 5, note="a dozen"),
    _t("Lock Picks", 60, 1, note="a thief's tools", cls="T"),
    _t("Holy Symbol", 12, 0, note="a wooden cross or pyx"),
    _t("Holy Water", 24, 1, note="a phial, blessed"),
    _t("Bedroll", 6, 5, False),
    _t("Blanket", 8, 3, False),
    _t("Candle", 1, 0, False, "tallow"),
    _t("Hammer", 6, 2, False),
    _t("Mirror", 24, 0, False, "polished steel"),
    _t("Pole", 2, 8, False, "ten feet of ash"),
    _t("Sack", 2, 0, False),
    _t("Waterskin", 4, 1, False),
    _t("Whetstone", 1, 1, False),
    _t("Quill & Ink", 6, 0, False),
    _t("Parchment", 2, 0, False, "a few sheets"),
    _t("Manacles", 24, 2, False),
    _t("Bell", 3, 0, False),
    _t("Tent", 60, 20, False),
    _t("Cloak", 24, 2, False, "a woollen cloak"),
]
assert all(len(i["name"]) <= 12 for i in CATALOGUE)


def item(rec):
    """An item for items.json (without the list's own notes)."""
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def defaults():
    return [item(r) for r in CATALOGUE if r["_default"]]


def by_name(name):
    n = name.strip().lower()
    for r in CATALOGUE:
        if r["name"].lower() == n:
            return r
    return None
