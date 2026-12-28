"""
Import an Unlimited Adventures (FRUA) design (a NAME.DSN folder) as a new Adventure Studio project.

    from advstudio.fruastudio import import_design
    report = import_design("HEIRS.DSN", "my_project", frua_dir=None, log=print)

What comes across
  * Every FRUA map.  Dungeon maps bigger than 16 x 16 are cut into 16 x 16 pieces that join up:
    walking off the edge of one piece leads into the next, so the map plays as one.  Walls, doors
    and arches keep their places.  Overland maps become overworld maps (blocked squares become
    mountains, places with a way in become towns).
  * Every event, written out as an event script you can read and change: text, combat, treasure,
    damage, stairs / teleporters / transfers, yes-no and button questions, encounters, special
    items, quests, chains, conditions (special items, quests, random chance, searching) and
    "once only".  Events the studio can't do (NPCs joining, training ...) keep their text and are
    listed in the import report.
  * The monsters the combats use, with their FRUA statistics.
  * The title and the start.
FRUA's pictures are PC artwork and stay behind: the maps get the studio's wall sets, the monsters
its icons (by name).  Re-dress them in the studio afterwards.
"""
import os
import re
import struct
import zipfile
import tempfile
from collections import Counter

from .goldbox import frua as F
from . import project as P

PIECE = 16
ICON_WORDS = [("skeleton", "skeleton"), ("zombie", "zombie"), ("ghoul", "zombie"), ("undead", "skeleton"),
              ("orc", "orc"), ("goblin", "goblin"), ("kobold", "goblin"), ("hobgoblin", "orc"), ("ogre", "ogre"),
              ("troll", "ogre"), ("giant", "ogre"), ("wolf", "wolf"), ("dog", "wolf"), ("rat", "rat"),
              ("spider", "spider"), ("bandit", "bandit"), ("thief", "bandit"), ("brigand", "bandit"),
              ("guard", "bandit"), ("fighter", "bandit"), ("knight", "bandit"), ("soldier", "bandit"), ("thug", "bandit"), ("warrior", "bandit"), ("goon", "bandit"), ("archer", "bandit"), ("rogue", "bandit"),
              ("priest", "bandit"), ("mage", "bandit"), ("sorcer", "bandit"), ("magician", "bandit"), ("champion", "bandit"),
              ("golem", "boulder"), ("dragon", "ogre")]


def _q(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s.replace("\\", "/").replace('"', "'")


def _w(rec, o):
    return rec[o] | rec[o + 1] << 8


def _bit(rec, b):
    return (rec[b // 8] >> (b % 8)) & 1


def _name(s):
    s = re.sub(r"[^A-Za-z0-9 '\-]+", " ", s).strip()
    return re.sub(r"\s+", " ", s).title() or "Monster"


def find_frua_dir(dsn):
    """The FRUA program folder: the folder above the design that holds MONST.GLB / CKIT.EXE."""
    d = os.path.dirname(os.path.normpath(dsn))
    for _ in range(4):
        for root, _ds, files in os.walk(d):
            if any(f.upper() in ("MONST.GLB", "CKIT.EXE") for f in files):
                return d
            break
        d = os.path.dirname(d)
    return None


def find_designs(path, tmp=None):
    """A .DSN folder, a folder holding .DSN folders, or a .zip of either -> [dsn folders]."""
    if path.lower().endswith(".zip"):
        tmp = tmp or tempfile.mkdtemp(prefix="frua")
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        path = tmp
    out = []
    if re.search(r"\.dsn$", path, re.I) and os.path.isdir(path):
        return [path]
    for root, ds, files in os.walk(path):
        for d in ds:
            if d.upper().endswith(".DSN"):
                out.append(os.path.join(root, d))
        if any(re.match(r"GEO\d+\.DAT$", f, re.I) for f in files) and root not in out:
            out.append(root)
    return sorted(set(out))


class Importer:
    def __init__(self, dsn, frua_dir=None, log=print):
        self.dsn = dsn
        self.frua_dir = frua_dir or find_frua_dir(dsn) or os.path.dirname(os.path.normpath(dsn))
        self.log = log
        self.d = F.Design(dsn, self.frua_dir)
        self.gs = F.game_settings(dsn)
        self.levels = {}
        for n in self.d.level_numbers():
            try:
                self.levels[n] = self.d.level(n)
            except Exception as ex:
                log("map %d can't be read: %s" % (n, ex))
        self.report = []
        self.pieces = {}          # level -> {(px, py): map name}
        self.names = {}
        self.monsters = {}        # frua id -> studio name
        self.flags = set()

    def note(self, where, what):
        self.report.append("%s: %s" % (where, what))

    # ---------------------------------------------------------------- maps
    def plan_pieces(self):
        """Map names: the FRUA map's name, then A, B, C ... for the pieces of a big map (no number
        at the end, so `go to map NAME X Y` reads clearly); the same name twice gets -2, -3."""
        used = set()
        for n, lv in sorted(self.levels.items()):
            base = re.sub(r"[^A-Za-z '\-]+", " ", lv.title().strip().title())
            base = re.sub(r"\s+", " ", base).strip()[:14].strip() or "Map"
            k = 2
            b0 = base
            while base.lower() in used:
                base = "%s-%s" % (b0[:9], chr(64 + k) if k < 27 else k)
                k += 1
            used.add(base.lower())
            if lv.overland():
                nx = ny = 1
            else:
                nx, ny = (lv.width + PIECE - 1) // PIECE, (lv.height + PIECE - 1) // PIECE
            self.pieces[n] = {}
            for py in range(ny):
                for px in range(nx):
                    name = base if nx * ny == 1 else "%s %s" % (base, chr(65 + py * nx + px))
                    used.add(name.lower())
                    self.pieces[n][(px, py)] = name

    def place(self, n, x, y):
        """FRUA map n square x,y -> (map name, local x, local y)."""
        lv = self.levels[n]
        if lv.overland():
            return self.pieces[n][(0, 0)], x, y
        return self.pieces[n][(x // PIECE, y // PIECE)], x % PIECE, y % PIECE

    def wallset_for(self, lv):
        t = lv.title().lower()
        for words, ws in ((("town", "village", "city", "inn", "street", "hamlet"), "town"),
                          (("cave", "cavern", "mine", "pass", "tunnel"), "cave"),
                          (("forest", "wood", "grove", "swamp"), "forest"),
                          (("tavern", "house", "hall"), "wood")):
            if any(w in t for w in words):
                return ws
        return "stone"

    def dungeon_piece(self, n, px, py):
        lv = self.levels[n]
        ws = self.wallset_for(lv)
        m = P.new_dungeon(self.pieces[n][(px, py)], ws)
        walls = [[0] * 16 for _ in range(16)]
        bit = {"N": 0, "E": 2, "S": 4, "W": 6}
        for y in range(16):
            for x in range(16):
                fx, fy = px * PIECE + x, py * PIECE + y
                if not (0 <= fx < lv.width and 0 <= fy < lv.height):
                    continue
                c = lv.cell(fx, fy)
                v = 0
                for d, w in c["walls"].items():
                    art, ob = w["art"], w["obstruction"]
                    if not art and not ob:
                        k = 0
                    elif ob in (14, 15) or (not art and ob):
                        k = 1                                  # solid
                    else:
                        k = 2                                  # a door or an arch: passable
                    v |= k << bit[d]
                # the edge of the FRUA map is solid
                if fx == lv.width - 1 and not (v >> 2) & 3:
                    v |= 1 << 2
                if fy == lv.height - 1 and not (v >> 4) & 3:
                    v |= 1 << 4
                if fx == 0 and not (v >> 6) & 3:
                    v |= 1 << 6
                if fy == 0 and not v & 3:
                    v |= 1
                walls[y][x] = v
        # squares outside the FRUA map: solid all round
        for y in range(16):
            for x in range(16):
                fx, fy = px * PIECE + x, py * PIECE + y
                if not (0 <= fx < lv.width and 0 <= fy < lv.height):
                    walls[y][x] = 0x55
        m["walls"] = walls
        nb = {}
        for d, (dx, dy) in {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}.items():
            k = (px + dx, py + dy)
            if k in self.pieces[n]:
                nb[d] = self.pieces[n][k]
        m["neighbours"] = nb
        return m

    def overland_map(self, n):
        lv = self.levels[n]
        w, h = min(lv.width, 64), min(lv.height, 64)
        m = P.new_overworld(self.pieces[n][(0, 0)], w, h, fill=1)
        ways = {xy for i, rec in lv.events().items() if rec[0] in (5, 11, 34, 22, 6, 7, 8, 9)
                for xy in lv.event_squares().get(i, [])}
        for y in range(h):
            for x in range(w):
                c = lv.cell(x, y)
                shut = sum(1 for wv in c["walls"].values() if wv["obstruction"])
                if (x, y) in ways:
                    m["tiles"][y][x] = 7                       # town
                elif shut >= 3:
                    m["tiles"][y][x] = 4                       # mountain (blocked)
                elif shut:
                    m["tiles"][y][x] = 3                       # hills
        return m

    # ---------------------------------------------------------------- monsters
    def import_monsters(self, pr):
        used = Counter()
        for lv in self.levels.values():
            for r in lv.events().values():
                if r[0] in (1, 33):
                    for mid, c in F.combat_monsters(r):
                        used[mid] += 1
        stock = F.stock_monsters(self.frua_dir)
        mine = F.design_monsters(self.dsn)
        icons = set(pr.list_art("icons"))
        have = {m["name"].lower() for m in pr.monsters}
        for mid in sorted(used):
            fm = mine.get(mid) or stock.get(mid)
            if not fm:
                self.note("monsters", "monster %d is not in the FRUA files: its combats were left out" % mid)
                continue
            name = _name(fm["name"])[:15]
            if name.lower() in have:                       # the same monster used again
                self.monsters[mid] = next(m["name"] for m in pr.monsters if m["name"].lower() == name.lower())
                continue
            have.add(name.lower())
            hd = max(fm["levels"]) or max(1, fm["hp"] // 5)
            a = fm["attacks"][0]
            dmg = "%dd%d" % (max(1, a["dice"]), max(1, a["sides"])) + ("+%d" % a["plus"] if a["plus"] > 0 else "")
            low = fm["name"].lower()
            icon = next((ic for w, ic in ICON_WORDS if w in low and ic in icons), None) or \
                ("ogre" if hd >= 5 and "ogre" in icons else "orc" if "orc" in icons else sorted(icons)[0])
            pr.monsters.append({"name": name, "hd": max(1, min(20, hd)), "ac": max(-10, min(10, fm["ac"])),
                                "to_hit": max(1, min(20, fm["to_hit"] or 20)), "attacks": max(1, min(4, a["n"] or 1)),
                                "damage": dmg, "move": max(1, min(12, fm["move"] or 6)), "icon": icon,
                                "xp": min(65535, fm["xp"] or hd * 15),
                                "loot_d": min(255, fm["treasure"]["platinum"] * 5 * 12)})
            self.monsters[mid] = name

    # ---------------------------------------------------------------- events -> scripts
    def text(self, lv, rec, *offs):
        out = []
        for o in offs:
            n = _w(rec, o)
            if n:
                s = lv.strings.get(n)
                if s:
                    out.append(s)
        return _q(" ".join(out))

    def special(self, k):
        sp = self.gs["specials"]
        nm = sp[k - 1] if 1 <= k <= len(sp) and sp[k - 1] else "item %d" % k
        f = "special " + re.sub(r"[^a-z0-9]+", " ", nm.lower()).strip()
        self.flags.add(f)
        return f.replace(" ", "_")

    def condition(self, rec):
        """FRUA event condition -> (script condition or None, trigger)."""
        c, p = rec[1] >> 3, rec[2]
        name = F.CONDITIONS[c] if c < len(F.CONDITIONS) else ""
        if name == "party has special item":
            return "flag %s" % self.special(p), None
        if name == "party doesn't have special item":
            return "not flag %s" % self.special(p), None
        if name == "random percent chance" and p:
            return "chance %d" % p, None
        if name == "quest complete":
            return "counter quest_%d >= 255" % p, None
        if name == "quest failed":
            return "counter quest_%d = 254" % p, None
        if name == "quest in progress":
            return "counter quest_%d >= 1" % p, None
        if name == "party is searching":
            return None, "search"
        return None, None

    def lines(self, n, i, depth=0, seen=None):
        """Script lines for FRUA event i of map n, with the events it leads to written in."""
        lv = self.levels[n]
        seen = set() if seen is None else seen
        evs = lv.events()
        if i not in evs or i in seen or depth > 6:
            return []
        seen = seen | {i}
        rec = evs[i]
        t = rec[0]
        out = []
        body = self.body(n, lv, i, rec, depth, seen)
        cond, _trig = self.condition(rec)
        chain = rec[3] if t != 23 else 0
        if cond:
            out.append("if %s" % cond)
            out += ["    " + l for l in body]
            if chain:
                out += ["    " + l for l in self.lines(n, chain, depth + 1, seen)]
            out.append("end")
        else:
            out += body
            if chain:
                nxt = self.lines(n, chain, depth + 1, seen)
                if nxt and body and body[-1].startswith("say") and nxt[0].startswith("say"):
                    out.append("pause")                        # let the player read before the next page
                out += nxt
        return out

    def branch(self, n, target, depth, seen, pre=None):
        ls = ([pre] if pre else []) + (self.lines(n, target, depth + 1, seen) if target else [])
        return ["    " + l for l in ls]

    def go(self, n, lv, rec, target_level, where_lv):
        """Stairs / teleport / transfer destination -> a script line (or None)."""
        tl = self.levels.get(target_level)
        if tl is None:
            return None
        if _bit(rec, 96):
            k = max(1, min(8, rec[13])) - 1
            x, y, _f = tl.entry_points()[k]
        else:
            x, y = rec[9], rec[8]
        x, y = min(x, tl.width - 1), min(y, tl.height - 1)
        name, lx, ly = self.place(target_level, x, y)
        face = "NESW"[(rec[7] >> 2) & 3]
        if name == where_lv:
            return "teleport %d %d facing %s" % (lx, ly, face)
        return "go to map %s %d %d facing %s" % (name, lx, ly, face)

    def offsets(self, t):
        """(main text offset, [all text offsets]) of a FRUA event type, from the editor's own form."""
        _title, fields = self.d.forms.get(t, ("", []))
        main = F.main_text_field(fields)
        texts = [f["at"] for f in fields if f["kind"] == "word" and f["at"] < 20 and
                 re.search(r"text|read|ask|says|hear", (f["label"] or "").lower()) and "hear:" not in (f["label"] or "").lower()]
        return (main if main is not None else 4), sorted(set(texts)) or [4]

    def body(self, n, lv, i, rec, depth, seen):
        t = rec[0]
        moff, toffs = self.offsets(t)
        main = self.text(lv, rec, moff)
        say = (lambda s: ['say "%s"' % s] if s else [])
        here = None
        sq = lv.event_squares().get(i)
        if sq:
            here = self.place(n, *sq[0])[0]
        where = "%s, FRUA map %d event %d" % (lv.title(), n, i)
        if t in (2, 14):
            out = []
            for o in toffs:                                   # each text of the page, one after the other
                s = self.text(lv, rec, o)
                if s:
                    out += ['say "%s"' % s, "pause"] if out else ['say "%s"' % s]
            return out
        if t in (1, 33):
            groups = [(self.monsters[mid], c) for mid, c in F.combat_monsters(rec) if mid in self.monsters]
            if not groups:
                self.note(where, "a combat with monsters that weren't found: left out")
                return say(main)
            if t == 33 and len(groups) > 1:                    # random combat: one of the groups
                out = say(main)
                for k, (nm, c) in enumerate(groups[:-1]):
                    out += ["if chance %d" % (100 // (len(groups) - k)), "    fight %d %s" % (c, nm), "else"]
                out += ["    fight %d %s" % (groups[-1][1], groups[-1][0])] + ["end"] * (len(groups) - 1)
                return out
            return say(main) + ["fight " + ", ".join("%d %s" % (min(c, 9), nm) for nm, c in groups[:4])]
        if t in (3, 25):
            plat = struct.unpack("<I", bytes(rec[4:8]))[0] & 0x7FFFFFFF if t == 3 else 0
            gems, jew = _w(rec, 8), _w(rec, 10)
            gold = min(60000, plat * 5 + gems * 50 + jew * 100)
            out = []
            if gold:
                out += ['say "You find treasure worth %d shillings."' % gold, "give money %ds" % gold]
            if any(rec[12:20]):
                self.note(where, "treasure with items: only its value came across (as shillings)")
            return out or ['say "You find nothing of value."']
        if t == 4:
            dice, sides, plus = max(1, rec[9]), max(1, rec[10]), rec[11]
            who = (rec[7] >> 2) & 3
            roll = "%dd%d" % (dice, sides) + ("+%d" % plus if plus else "")
            times = max(1, min(5, rec[8] or 1))
            return say(main) + ["damage %s %s" % ("party" if who in (0, 3) else "someone", roll)] * times
        if t in (5, 34, 11):
            line = self.go(n, lv, rec, rec[14] if t == 11 else n, here)
            after = self.text(lv, rec, 10)
            if line is None:
                self.note(where, "a way to FRUA map %d, which isn't in the design: left as text" % (rec[14] if t == 11 else n))
                return say(main or after)
            if _bit(rec, 61):                                  # asks first
                return say(main or "Go on?") + ['choose "Yes" "No"', "if choice 1"] + \
                    ["    " + l for l in say(after)] + ["    " + line, "end"]
            return say((main + " " + after).strip()) + [line]
        if t == 36:
            yes_t, no_t = self.text(lv, rec, 10), self.text(lv, rec, 12)
            out = say(main or "Yes or no?") + ['choose "Yes" "No"', "if choice 1"]
            out += self.branch(n, rec[8], depth, seen, ('say "%s"' % yes_t) if yes_t else None)
            out += ["else"] + self.branch(n, rec[9], depth, seen, ('say "%s"' % no_t) if no_t else None) + ["end"]
            return out
        if t == 10:
            targets = [rec[10 + k] for k in range(5) if rec[10 + k]]
            if not targets:
                return say(main)
            out = say(main) + ["choose " + " ".join('"Choice %d"' % (k + 1) for k in range(len(targets)))]
            for k, tg in enumerate(targets):
                out += ["if choice %d" % (k + 1)] + self.branch(n, tg, depth, seen) + ["end"]
            self.note(where, "a question with buttons: the buttons are called Choice 1, 2 ... - rename them in the script")
            return out
        if t == 15:
            out = say(main) + ['choose "Fight" "Talk" "Leave"']
            for k, tg in enumerate((rec[17], rec[18], rec[19])):
                if tg:
                    out += ["if choice %d" % (k + 1)] + self.branch(n, tg, depth, seen) + ["end"]
            return out
        if t == 23:
            out = []
            for tg in (rec[3],):
                out += self.lines(n, tg, depth + 1, seen)
            return out
        if t == 38:
            f = self.special(rec[8])
            return say(main) + [("clear flag %s" if _bit(rec, 58) else "set flag %s") % f]
        if t == 35:
            quest, stage = rec[8], rec[9]
            mode = (rec[7] >> 3) & 7
            val = 255 if _bit(rec, 62) else stage
            setq = "counter quest_%d = %d" % (quest, val)
            if mode in (4, 5):
                return say(main) + [setq] + self.lines(n, rec[10], depth + 1, seen)
            out = say(main or "Will you do it?") + ['choose "Accept" "Refuse"', "if choice 1", "    " + setq]
            out += ["    " + l for l in self.lines(n, rec[10], depth + 1, seen)]
            out += ["else"] + self.branch(n, rec[11], depth, seen)
            if _bit(rec, 58):
                out.append("    counter quest_%d = 254" % quest)
            return out + ["end"]
        if t == 9:                                             # temple
            return say(main or "Welcome to the temple.") + ['choose "Healing (20 shillings)" "Leave"', "if choice 1",
                                                            "    take money 20s", "    if paid", "        heal party",
                                                            '        say "You are healed."', "    else",
                                                            '        say "You have not got the money."', "    end", "end"]
        if t == 7:                                             # tavern / inn
            return say(main or "A warm tavern.") + ['choose "Rest (5 shillings)" "Leave"', "if choice 1", "    take money 5s",
                                                    "    if paid", "        rest", '        say "You rest well."',
                                                    "    end", "end"]
        if t in (8, 6, 22):
            self.note(where, "a %s: the studio has no shops or training - the text is kept" %
                      {8: "shop", 6: "training hall", 22: "small town"}[t])
            return say(main)
        if t == 26:
            xp = _w(rec, 8)
            return say(main) + (["give xp %d" % min(xp, 60000)] if xp else [])
        if t in (0, 17):
            return []
        self.note(where, "a FRUA '%s' event: the studio can't do it, its text is kept" % self.d.event_name(t))
        return say(main)

    def events_for(self, n, pr):
        lv = self.levels[n]
        sq = lv.event_squares()
        evs = lv.events()
        for i, cells in sorted(sq.items()):
            if i not in evs:
                continue
            rec = evs[i]
            script = self.lines(n, i)
            if not script:
                continue
            _c, trig = self.condition(rec)
            for (x, y) in cells:
                name, lx, ly = self.place(n, x, y)
                m = pr.maps[name]
                if m["type"] == "overworld" and (lx >= m["width"] or ly >= m["height"]):
                    continue
                m["events"].append({"id": len(m["events"]) + 1, "name": "FRUA %d" % i, "x": lx, "y": ly,
                                    "trigger": trig or "step", "once": bool(rec[1] & 1),
                                    "script": "\n".join(script)})

    # ---------------------------------------------------------------- all
    def run(self, out_dir):
        title = (self.gs["title"] or os.path.basename(os.path.normpath(self.dsn)).split(".")[0]).upper()[:40]
        P.create(out_dir, title, False)
        pr = P.Project(out_dir)
        pr.maps.clear()
        pr.monsters.clear()                 # only the design's own monsters
        self.plan_pieces()
        for n, lv in sorted(self.levels.items()):
            if lv.overland():
                pr.maps[self.pieces[n][(0, 0)]] = self.overland_map(n)
            else:
                for (px, py) in self.pieces[n]:
                    pr.maps[self.pieces[n][(px, py)]] = self.dungeon_piece(n, px, py)
        self.import_monsters(pr)
        for n in sorted(self.levels):
            self.events_for(n, pr)
        # the start
        n, entry = self.gs["start_level"], self.gs["start_entry"]
        if n not in self.levels:
            n, entry = min(self.levels), 1
        x, y, f = self.levels[n].entry_points()[max(1, min(8, entry)) - 1]
        name, lx, ly = self.place(n, x, y)
        pr.doc["start"] = {"map": name, "x": lx, "y": ly, "facing": "NESW"[f]}
        pr.doc["title"] = title
        pr.doc["imported_from"] = os.path.basename(os.path.normpath(self.dsn))
        pr.doc["hunger"] = False         # FRUA adventures were written without food in mind
        pr.dirty = True
        pr.save()
        text = ["Imported from the FRUA design %s" % os.path.basename(os.path.normpath(self.dsn)),
                "%d FRUA maps -> %d studio maps, %d monsters, %d events" % (
                    len(self.levels), len(pr.maps), len(pr.monsters),
                    sum(len(m["events"]) for m in pr.maps.values())), ""]
        if self.report:
            text += ["To look at:"] + ["  - " + r for r in self.report]
        open(os.path.join(out_dir, "import_report.txt"), "w").write("\n".join(text) + "\n")
        self.log(text[1])
        return pr


def import_design(dsn, out_dir, frua_dir=None, log=print):
    imp = Importer(dsn, frua_dir, log)
    pr = imp.run(out_dir)
    return pr, imp.report
