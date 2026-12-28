"""
Spells and the kinds of magic.

adventure.json "magic": up to 4 kinds of magic, each
    {"name": "Arcane", "classes": "M", "points": [1, 2, 4, ... 12 caster levels]}
    "points": the memorisation slots a caster of each level has.  A spell takes as many slots as
    its level; a second (third ...) copy of a spell already memorised takes half, rounded up.
    (Older adventures have "slots", a table of spells per spell level: turned into points.)
spells.json: the spells, each
    {"name", "kind", "level" 1-5, "when": combat|camp|any,
     "effect": damage|heal|sleep|bless|curse|none, "target": one enemy|area|all enemies|one friend|party|none,
     "dice": "2d4+1" (hit points, or rounds asleep), "amount": 1-4 (bless / curse),
     "flag": NAME, "flag_action": set|clear|"", "item": NAME, "item_action": give|take|"",
     "notes": "..."}
"""
import re

MAX_KINDS = 4
MAX_SPELLS = 40                   # (a spellbook holds a bit for each)
MAX_MEM = 14                      # spells a character can have memorised
LEVELS = 12                       # caster levels in the slot tables
WHEN = ["combat", "camp", "any"]
EFFECTS = ["damage", "heal", "sleep", "bless", "curse", "none"]
TARGETS = ["one enemy", "area", "all enemies", "one friend", "party", "none"]
FLAG_ACTIONS = ["", "set", "clear"]
ON_SAVE = ["half", "none"]
COLOURS = ["black", "white", "red", "cyan", "purple", "green", "blue", "yellow", "orange", "brown",
           "light red", "dark grey", "grey", "light green", "light blue", "light grey"]
EFFECT_COLOUR = {"damage": "red", "heal": "light green", "sleep": "light blue", "bless": "yellow",
                 "curse": "purple", "none": "white"}
TEXT_MAX = 38                     # letters in a spell's own words
SCRBUF_AT = 0x7110                # where the engine puts a spell's words and script (engine/spx.s)
RECORD_MAX = 496
SPX_MAX = 0x570                   # (the rest of the RAM under the I/O chips: shops, paying)
# script statements a spell may not use (fights, shops ... make no sense in the middle of casting)
NEVER = {"fight", "shop", "block", "bank", "trade", "till"}
NOT_IN_COMBAT = {"picture", "go", "goto", "teleport", "choose", "rest", "pause"}
ITEM_ACTIONS = ["", "give", "take"]

# Gold Box style: more and higher spells as the caster rises; never more than 14 in all
ARCANE_SLOTS = [[1, 0, 0, 0, 0], [2, 0, 0, 0, 0], [2, 1, 0, 0, 0], [3, 2, 0, 0, 0], [4, 2, 1, 0, 0],
                [4, 2, 2, 0, 0], [4, 3, 2, 1, 0], [4, 3, 3, 2, 0], [4, 3, 3, 2, 1], [4, 3, 3, 2, 2],
                [4, 3, 3, 3, 1], [4, 3, 3, 2, 2]]
DIVINE_SLOTS = [[1, 0, 0, 0, 0], [2, 0, 0, 0, 0], [2, 1, 0, 0, 0], [3, 2, 0, 0, 0], [3, 3, 1, 0, 0],
                [3, 3, 2, 0, 0], [3, 3, 2, 1, 0], [3, 3, 3, 2, 0], [4, 3, 3, 2, 1], [4, 3, 3, 2, 2],
                [4, 4, 3, 2, 1], [4, 3, 3, 2, 2]]

# slots (points) for caster levels 1-12
ARCANE_POINTS = [1, 2, 4, 7, 11, 14, 20, 27, 32, 37, 40, 44]
DIVINE_POINTS = [1, 2, 4, 7, 12, 15, 19, 26, 32, 37, 40, 44]
MAX_POINTS = 255

DEFAULT_KINDS = [{"name": "Arcane", "classes": "M", "points": ARCANE_POINTS},
                 {"name": "Divine", "classes": "P", "points": DIVINE_POINTS}]


def sp(name, kind, level, when, effect, target, dice="", amount=0, flag="", flag_action="", item="",
       item_action="", notes="", save=0, on_save="half", range=0, cast_text="", hit_text="", save_text="",
       script=""):
    return {"name": name, "kind": kind, "level": level, "when": when, "effect": effect, "target": target,
            "dice": dice, "amount": amount, "flag": flag, "flag_action": flag_action, "item": item,
            "item_action": item_action, "notes": notes, "save": save, "on_save": on_save, "range": range,
            "colour": EFFECT_COLOUR.get(effect, "white"), "cast_text": cast_text, "hit_text": hit_text,
            "save_text": save_text, "script": script}


DEFAULT_SPELLS = [
    sp("Magic Dart", "Arcane", 1, "combat", "damage", "one enemy", "2d4+1", notes="Never misses.",
       range=8, cast_text="SENDS A GLOWING DART!", hit_text="IS STRUCK FOR"),
    sp("Sleep", "Arcane", 1, "combat", "sleep", "area", "1d4+2", save=20, on_save="none", range=6,
       notes="Everyone in the 3 x 3 square nods off - friends too.", hit_text="FALLS ASLEEP.",
       save_text="SHAKES IT OFF."),
    sp("Shield", "Arcane", 1, "combat", "bless", "one friend", amount=2),
    sp("Light", "Arcane", 1, "any", "none", "none", flag="light", flag_action="set",
       notes="Sets the flag LIGHT: dark places can test it  (if flag light).",
       script='say "A soft light glows about the party."'),
    sp("Fireball", "Arcane", 3, "combat", "damage", "area", "5d6", save=25, on_save="half", range=6,
       cast_text="HURLS A BALL OF FIRE!", hit_text="IS SCORCHED FOR"),
    sp("Fetters", "Arcane", 4, "combat", "sleep", "one enemy", "1d4+3", save=25, on_save="none", range=5),
    sp("Meteor Storm", "Arcane", 5, "combat", "damage", "all enemies", "6d6"),
    sp("Healing", "Divine", 1, "any", "heal", "one friend", "1d8"),
    sp("Bless", "Divine", 1, "combat", "bless", "party", amount=1),
    sp("Curse", "Divine", 1, "combat", "curse", "all enemies", amount=1, save=20, on_save="none"),
    sp("Bind", "Divine", 2, "combat", "sleep", "one enemy", "1d4+2", save=20, on_save="none", range=5),
    sp("Create Food", "Divine", 3, "camp", "none", "none", item="Trail Rations", item_action="give",
       notes="A feast for the whole party: nobody is hungry any more, and a pack of trail rations is left over.",
       cast_text="CALLS DOWN A FEAST!", script='feed party fully\nsay "THE PARTY FEASTS. NOBODY IS HUNGRY NOW."'),
    sp("Greater Heal", "Divine", 3, "any", "heal", "one friend", "2d8+1"),
    sp("Holy Smite", "Divine", 4, "combat", "damage", "area", "3d8", save=20, on_save="half", range=5,
       cast_text="CALLS DOWN HOLY FIRE!"),
    sp("Mass Healing", "Divine", 5, "any", "heal", "party", "2d8"),
    sp("Draw Poison", "Divine", 2, "camp", "none", "none", notes="Draws the poison out of the party.",
       cast_text="PRAYS OVER THE WOUNDS.",
       script='if someone is poisoned\n    cure party poison\n    say "THE POISON IS DRAWN OUT."\nelse\n'
              '    say "NOBODY IS POISONED."\nend'),
    sp("Cure Disease", "Divine", 3, "camp", "none", "none", notes="Ends the party's sickness.",
       cast_text="LAYS ON HANDS.",
       script='if someone is diseased\n    cure party disease\n    say "THE FEVER BREAKS."\nelse\n'
              '    say "NOBODY IS SICK."\nend'),
    sp("Detect Coin", "Divine", 1, "camp", "none", "none", notes="Finds the party's forged notes.",
       cast_text="STUDIES THE PARTY'S PURSES.",
       script='detect forgeries\nif result 1\n    say "SOME OF YOUR NOTES ARE FORGED!"\nelse\n    say "YOUR NOTES ARE ALL GOOD."\nend'),
]


SCROLL_NAMES = {"Fireball": "Fire Scroll", "Create Food": "Food Scroll"}


def book_name(kind_name):
    return (kind_name + " Book")[:12]


def add_books(doc, items, spells):
    """Spellbooks for an adventure that has none: one for each kind of magic holding its level 1
    and 2 spells, given to the characters whose class casts that kind; and a scroll of the first
    level 3+ spell of each kind."""
    have = {it["name"].lower() for it in items}
    for kd in kinds(doc):
        name = book_name(kd.get("name", "Magic"))
        if name.lower() not in have:
            items.append({"name": name, "type": "book", "magic": kd.get("name", ""), "damage": "", "hit": 0,
                          "ac": 0, "value_d": 240 * 5, "weight": 3, "classes": "FPMT",
                          "spells": [s["name"] for s in spells if s.get("kind") == kd.get("name")
                                     and int(s.get("level", 1)) <= 2]})
            have.add(name.lower())
        for c in doc.get("party", []):
            if not c.get("spellbook") and (c.get("class", "fighter")[0].upper() in (kd.get("classes") or "").upper()):
                c["spellbook"] = name
        hi = [s for s in spells if s.get("kind") == kd.get("name") and int(s.get("level", 1)) >= 3]
        if hi:
            sc = SCROLL_NAMES.get(hi[0]["name"]) or ("Scroll " + hi[0]["name"])[:12]
            if sc.lower() not in have:
                items.append({"name": sc, "type": "scroll", "spell": hi[0]["name"], "chance": "", "damage": "",
                              "hit": 0, "ac": 0, "value_d": 240 * 2, "weight": 0, "classes": "FPMT"})
                have.add(sc.lower())
    doc["books"] = 1


def book_bits(names, spells):
    """The 5 bytes of a book holding the spells named."""
    want = {n.lower() for n in names or []}
    b = bytearray(5)
    for i, s in enumerate(spells[:MAX_SPELLS]):
        if s["name"].lower() in want:
            b[i >> 3] |= 1 << (i & 7)
    return bytes(b)


def dice(text):
    m = re.match(r"^\s*(\d+)\s*d\s*(\d+)\s*(?:\+\s*(\d+))?\s*$", text or "")
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    m = re.match(r"^\s*(\d+)\s*$", text or "")
    if m:
        return 0, 0, int(m.group(1))
    return None


def kinds(doc):
    return doc.get("magic", [])[:MAX_KINDS]


def class_kinds(doc, classes):
    """Which kind of magic each class casts (255 none): the first kind that names the class."""
    out = []
    for c in classes:
        k = 255
        for i, kd in enumerate(kinds(doc)):
            if c[0].upper() in (kd.get("classes") or "").upper().replace("C", "P"):
                k = i
                break
        out.append(k)
    return out


def slot_table(kd):
    rows = [list(r)[:5] + [0] * (5 - len(r)) for r in (kd.get("slots") or ARCANE_SLOTS)][:LEVELS]
    while len(rows) < LEVELS:
        rows.append(rows[-1] if rows else [0] * 5)
    return [[max(0, min(MAX_MEM, int(v))) for v in r] for r in rows]


def point_table(kd):
    """The slots a caster of each level 1-12 has (from "points", or an old "slots" table)."""
    if kd.get("points"):
        pts = [int(v) for v in kd["points"]][:LEVELS]
    else:
        pts = []
        for r in slot_table(kd):                   # (never fewer than the level below)
            pts.append(max([sum((n + 1) * c for n, c in enumerate(r))] + pts[-1:]))
    while len(pts) < LEVELS:
        pts.append(pts[-1] if pts else 1)
    return [max(0, min(MAX_POINTS, v)) for v in pts]


def cost(level, copy=False):
    """Slots a spell of this level takes: its level, or half rounded up for another copy."""
    level = max(1, min(5, int(level)))
    return (level + 1) // 2 if copy else level


def used(levels_by_spell):
    """Slots taken by memorised spells, given as a list of (spell name, level)."""
    seen, n = set(), 0
    for name, lv in levels_by_spell:
        n += cost(lv, name in seen)
        seen.add(name)
    return n


def check_slots(kd):
    """Problems with a kind's slots (a list of sentences)."""
    out = []
    pts = point_table(kd)
    for lv in range(1, LEVELS):
        if pts[lv] < pts[lv - 1]:
            out.append("level %d has fewer slots than level %d" % (lv + 1, lv))
            break
    return out


def spell_record(s, kind_index, flag_no, item_no):
    """The 24 bytes of a spell (see engine/magic.s)."""
    from .script import screen_codes
    r = bytearray(24)
    r[0:12] = screen_codes(s["name"].ljust(12)[:12])
    r[12] = kind_index
    r[13] = max(1, min(5, int(s.get("level", 1))))
    w = s.get("when", "any")
    r[14] = {"combat": 1, "camp": 2}.get(w, 3) | (4 if s.get("on_save") == "none" else 0)
    eff = s.get("effect", "none")
    col = s.get("colour") or EFFECT_COLOUR.get(eff, "white")
    r[15] = (EFFECTS.index(eff) if eff in EFFECTS else 5) | (COLOURS.index(col) if col in COLOURS else 1) << 4
    r[16] = (TARGETS.index(s.get("target", "none")) if s.get("target") in TARGETS else 5) | \
        (max(0, min(15, int(s.get("range", 0) or 0))) << 3)
    d = dice(s.get("dice", "")) or (0, 0, 1)
    r[17:20] = bytes([min(255, d[0]), min(255, d[1]), min(255, d[2])])
    r[20] = max(0, min(7, int(s.get("amount", 0) or 0))) | (max(0, min(100, int(s.get("save", 0) or 0))) // 5) << 3
    fa = s.get("flag_action", "")
    if s.get("flag") and fa in ("set", "clear"):
        r[21] = flag_no
        r[22] = 1 if fa == "set" else 2
    ia = s.get("item_action", "")
    if s.get("item") and ia in ("give", "take") and item_no:
        r[23] = item_no | (0x40 if ia == "take" else 0)
    return bytes(r)


def script_problem(sp_, names):
    """(line, message) of the first problem in a spell's script, or None."""
    from .script import check
    when = sp_.get("when", "any")
    for n, line in enumerate((sp_.get("script") or "").splitlines(), 1):
        w = (line.strip().split() or [""])[0].lower()
        if w in NEVER:
            return n, "a spell can't %s" % w
        if re.match(r"\s*take\s+(money|gold)\b", line, re.I):
            return n, "a spell can't take money"
        if when != "camp" and w in NOT_IN_COMBAT:
            return n, "'%s' only works in a spell cast out of combat (Cast when: camp)" % w
    p = check(sp_.get("script") or "", names)
    return p[0] if p else None


def spx_file(spells, names, problem):
    """The SPX file: each spell's own words and compiled script (see engine/spx.s)."""
    from .script import screen_codes, Compiler, ScriptError
    table = bytearray(8 * MAX_SPELLS)
    body = bytearray()
    for i, s in enumerate(spells[:MAX_SPELLS]):
        where = "spell %s" % s.get("name")
        rec = bytearray()
        offs = []
        for k in ("cast_text", "hit_text", "save_text"):
            offs.append(len(rec))
            t = (s.get(k) or "").strip()
            if len(t) > TEXT_MAX:
                problem(where, "its words are cut to %d letters" % TEXT_MAX)
            if t and k == "hit_text" and s.get("effect") == "damage":
                t = t[:TEXT_MAX] + " "                  # the number follows
            rec += screen_codes(t[:TEXT_MAX + 1]) + b"\xff"
        p = script_problem(s, names)
        code = b"\0"
        if p:
            problem(where, "script line %d: %s" % p)
        else:
            try:
                code = Compiler(names).compile(s.get("script") or "", SCRBUF_AT + len(rec))
            except ScriptError as ex:
                problem(where, "script line %d: %s" % (ex.line, ex.msg))
        offs.append(len(rec))
        rec += code
        if len(rec) > RECORD_MAX:
            problem(where, "its words and script take %d bytes; at most %d" % (len(rec), RECORD_MAX))
            rec = rec[:offs[3]] + b"\0"
        at = 8 * MAX_SPELLS + len(body)
        table[8 * i:8 * i + 8] = bytes([at & 0xFF, at >> 8, len(rec) & 0xFF, len(rec) >> 8,
                                        offs[1], offs[2], offs[3], 0])
        body += rec
    # spells a tavern brings in later have no words or script: an empty record for them
    empty = 8 * MAX_SPELLS + len(body)
    body += b"\xff\xff\xff\0"
    for i in range(len(spells[:MAX_SPELLS]), MAX_SPELLS):
        table[8 * i:8 * i + 8] = bytes([empty & 0xFF, empty >> 8, 4, 0, 1, 2, 3, 0])
    data = bytes(table) + bytes(body)
    if len(data) > SPX_MAX:
        problem("spells", "the spells' words and scripts take %d bytes; at most %d" % (len(data), SPX_MAX))
        data = data[:SPX_MAX]
    return data


def relevant(sp_):
    """The spell editor's fields that mean something for this spell."""
    eff, tgt, when = sp_.get("effect", "none"), sp_.get("target", "none"), sp_.get("when", "any")
    keys = {"name", "kind", "level", "when", "effect", "target", "cast_text", "flag_action", "item_action",
            "notes"}
    if eff in ("damage", "heal", "sleep"):
        keys.add("dice")
    if eff in ("bless", "curse"):
        keys.add("amount")
    if eff in ("damage", "sleep", "curse"):
        keys |= {"save", "save_text"}
    if eff == "damage":
        keys.add("on_save")
    if eff != "none":
        keys.add("hit_text")
    if when != "camp":
        keys.add("colour")
        if tgt in ("one enemy", "area", "one friend"):
            keys.add("range")
    if sp_.get("flag_action") in ("set", "clear"):
        keys.add("flag")
    if sp_.get("item_action") in ("give", "take"):
        keys.add("item")
    return keys


def describe(sp_):
    """What a spell does, in a sentence or two."""
    eff, tgt, when = sp_.get("effect", "none"), sp_.get("target", "none"), sp_.get("when", "any")
    who = {"one enemy": "one enemy", "area": "everyone in a 3 x 3 area (friends too)",
           "all enemies": "every enemy", "one friend": "one of the party", "party": "the whole party",
           "none": ""}.get(tgt, "")
    d = sp_.get("dice") or "?"
    try:
        amt = int(sp_.get("amount") or 0)
    except ValueError:
        amt = 0
    act = {"damage": "%s damage to %s" % (d, who), "heal": "heals %s %s hit points" % (who, d),
           "sleep": "%s can't act for %s rounds" % (who.capitalize() if who else "The target", d),
           "bless": "%s fights better: +%d to hit and armour" % (who.capitalize() or "The party", amt),
           "curse": "%s fights worse: -%d to hit and armour" % (who.capitalize() or "The enemy", amt),
           "none": ""}.get(eff, "")
    parts = []
    head = "%s magic, level %s, cast %s." % (sp_.get("kind") or "?", sp_.get("level", 1),
                                             {"combat": "in combat", "camp": "out of combat"}.get(when, "any time"))
    parts.append(head)
    if act:
        parts.append(act[0].upper() + act[1:] + ".")
    try:
        rng = int(sp_.get("range") or 0)
    except ValueError:
        rng = 0
    if when != "camp" and tgt in ("one enemy", "area", "one friend"):
        parts.append("Aimed up to %d squares away." % rng if rng else "Aimed anywhere on the field.")
    try:
        sv = int(sp_.get("save") or 0)
    except ValueError:
        sv = 0
    if eff in ("damage", "sleep", "curse") and sv:
        parts.append("Each target has a %d%% chance to save (%s)." % (
            sv, "half damage" if eff == "damage" and sp_.get("on_save", "half") == "half" else "no effect"))
    if eff == "sleep":
        parts.append("Monsters with more hardiness than %d resist." % (2 * int(sp_.get("level", 1) or 1)))
    fa, ia = sp_.get("flag_action"), sp_.get("item_action")
    if fa in ("set", "clear") and sp_.get("flag"):
        parts.append("%s the flag %s." % (fa.capitalize() + "s", sp_["flag"]))
    if ia in ("give", "take") and sp_.get("item"):
        parts.append("%s %s." % ("Gives the party" if ia == "give" else "Takes away", sp_["item"]))
    if (sp_.get("script") or "").strip():
        parts.append("Then runs its script.")
    if eff == "none" and not any(p.startswith(("Sets", "Clears", "Gives", "Takes", "Then")) for p in parts):
        parts.append("It does nothing yet: give it an extra or a script.")
    return " ".join(parts)
