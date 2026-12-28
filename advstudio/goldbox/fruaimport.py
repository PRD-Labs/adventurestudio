"""
Import a whole Unlimited Adventures (FRUA) adventure into a C64 Gold Box game.

    plan = plan_adventure(dsn_dir, frua_dir)          # what will happen, in plain words
    m = import_adventure(dsn_dir, frua_dir, engine, out_dir, log=print)

How a FRUA design becomes a C64 adventure
-----------------------------------------
* The C64 engine is one of the six games (Curse of the Azure Bonds is the closest relative of
  FRUA and the default).  A new adventure is made from it with every map emptied, and the FRUA
  content is placed into it.
* C64 maps are 16 x 16 squares; FRUA maps are up to 50 x 50.  Each FRUA map is cut into 16 x 16
  areas that overlap by one row / column.  Walking onto the shared row or column while heading
  out of an area moves the party into the next area on the same square, so the map plays as
  one piece.  Areas with no walls and no events are left out.
* Walls keep their FRUA layout and wall numbers (both engines number the walls of the three wall
  sets 1-15); the pictures are the C64 game's own wall sets.  Doors stay doors, blocked walls
  stay blocked.
* Events become Design events (the same ones the DESIGN screen edits), so every one can be
  looked at and changed afterwards.  Event chains, yes/no answers, button choices, encounter
  choices, conditions (special items, quests, day / night, random chance, facing, searching)
  and "once only" all come across.  Transfers and teleports go to the right area of the right
  map, including entry points.
* Monsters are converted from the FRUA monster files with their stats; each one uses the picture
  and combat icon of the C64 monster with the closest name (else the closest strength).
* Special items, keys and quests become named flags (special_the_sword, quest_3 ...).
* Anything the C64 engine cannot do (NPCs joining, experience awards, item lists ...) becomes a
  text event where it was, and is listed in the import report with what to do about it.
* The game starts where the FRUA adventure starts.

Everything is written as an ordinary module, so the result can be edited, saved as a project
file and built into a cartridge like any other.
"""
import json
import os
import re
import struct
from collections import Counter, defaultdict

from . import frua as F
from .design import Design
from .formats import GeoMap, monster_decode
from .module import Module

STRIDE = 15          # areas overlap by one square
SIZE = 16

# FRUA event types (number -> what we do)
TEXT_LIKE = {2, 14}
SKIP = {0, 17}                       # empty page / sounds
ATTENTION = {13: "an NPC joins the party", 32: "an NPC leaves the party", 26: "the party gains experience",
             16: "a utilities event (rest / end game / ...)", 37: "tavern tales", 12: "a guided tour",
             27: "time passes", 24: "a vault", 7: "a tavern"}
FRIENDLY = {1: "combat", 2: "text", 3: "treasure", 4: "damage", 5: "stairs", 6: "training hall",
            7: "tavern", 8: "shop", 9: "temple", 10: "button question", 11: "transfer", 12: "guided tour",
            13: "NPC joins", 14: "NPC speaks", 15: "encounter", 16: "utilities", 17: "sound", 22: "small town",
            23: "chain", 24: "vault", 25: "combat treasure", 26: "experience", 27: "pass time",
            32: "NPC leaves", 33: "random combat", 34: "teleporter", 35: "quest", 36: "yes/no question",
            37: "tavern tales", 38: "special item"}


def _bit(rec, b):
    return (rec[b // 8] >> (b % 8)) & 1


def _bits(rec, bits):
    return sum(_bit(rec, b) << k for k, b in enumerate(bits))


def _w(rec, o):
    return rec[o] | rec[o + 1] << 8


def _slug(s):
    s = re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")
    return s[:24] or "item"


# ----------------------------------------------------------------------------- areas
class Area:
    def __init__(self, level, ox, oy, size=SIZE):
        self.level, self.ox, self.oy, self.size = level, ox, oy, size
        self.slot = None
        self.name = ""

    def contains(self, x, y):
        return self.ox <= x < self.ox + self.size and self.oy <= y < self.oy + self.size

    def local(self, x, y):
        return x - self.ox, y - self.oy

    def __repr__(self):
        return "Area(L%d %d,%d -> %s)" % (self.level, self.ox, self.oy, self.slot)


def cut_level(lv, size=SIZE):
    """size x size areas of a FRUA level (16 normally; smaller when a part of the map has more
    events than one C64 script holds).  Neighbours share one row / column; empty ones left out."""
    stride = size - 1
    xs = list(range(0, max(1, lv.width - 1), stride)) if lv.width > size else [0]
    ys = list(range(0, max(1, lv.height - 1), stride)) if lv.height > size else [0]
    xs = [x for x in xs if x == 0 or x + 1 < lv.width]
    ys = [y for y in ys if y == 0 or y + 1 < lv.height]
    sq = lv.event_squares()
    evcells = {c for cells in sq.values() for c in cells}
    out = []
    for oy in ys:
        for ox in xs:
            a = Area(lv.number, ox, oy, size)
            busy = False
            for y in range(oy, min(lv.height, oy + size)):
                for x in range(ox, min(lv.width, ox + size)):
                    if (x, y) in evcells or any(lv.raw_map[(y * lv.width + x) * 6 + k] for k in range(4)):
                        busy = True
                        break
                if busy:
                    break
            if busy:
                out.append(a)
    return out


def area_for(areas, x, y):
    """The area that shows square (x, y), preferring one where it is not on the shared edge."""
    best, score = None, None
    for a in areas:
        if a.contains(x, y):
            lx, ly = a.local(x, y)
            s = min(lx, ly, a.size - 1 - lx, a.size - 1 - ly)
            if score is None or s > score:
                best, score = a, s
    return best


# ----------------------------------------------------------------------------- plan
def plan_adventure(dsn, frua_dir):
    """Look at a FRUA design without changing anything: maps, areas, events, monsters."""
    d = F.Design(dsn, frua_dir)
    gs = F.game_settings(dsn)
    levels = []
    types = Counter()
    mons = set()
    for n in d.level_numbers():
        lv = d.level(n)
        areas = cut_level(lv)
        evs = lv.events()
        for r in evs.values():
            types[r[0]] += 1
            if r[0] in (1, 33):
                mons.update(mid for mid, _c in F.combat_monsters(r))
        levels.append({"level": n, "name": lv.title(), "size": (lv.width, lv.height), "areas": len(areas),
                       "events": len([r for r in evs.values() if r[0] not in SKIP]), "overland": lv.overland()})
    return {"title": gs["title"] or os.path.basename(os.path.normpath(dsn)), "levels": levels,
            "areas": sum(l["areas"] for l in levels), "event_types": dict(types), "monsters": sorted(mons),
            "start": (gs["start_level"], gs["start_entry"]), "specials": [s for s in gs["specials"] if s],
            "keys": [k for k in gs["keys"] if k]}


def describe_plan(p):
    lines = ["%s" % p["title"],
             "%d maps, cut into %d C64 areas (16 x 16 squares each)." % (len(p["levels"]), p["areas"]),
             "%d events, %d different monsters, %d special items, %d keys." % (
                 sum(l["events"] for l in p["levels"]), len(p["monsters"]), len(p["specials"]), len(p["keys"]))]
    for l in p["levels"]:
        lines.append("  map %-3d %-22s %2dx%-2d -> %d area%s, %d events%s" % (
            l["level"], l["name"][:22], l["size"][0], l["size"][1], l["areas"], "" if l["areas"] == 1 else "s",
            l["events"], "  (overland map: becomes walkable squares)" if l["overland"] else ""))
    return "\n".join(lines)


# ----------------------------------------------------------------------------- monsters
def _words(s):
    return set(w for w in re.findall(r"[a-z]+", (s or "").lower()) if len(w) > 2)


def import_monsters(module, mons, log=print):
    """FRUA monsters -> new C64 monster slots.  Each copies the C64 monster with the most similar
    name (else similar hit dice) so it has a picture and combat icon.  Returns {frua id: (slot, icon)}."""
    from .formats import monster_encode
    eng = module.meta.get("monster_layout", module.meta.get("ecl_dialect"))
    base = []
    for ch in module.container("MONXX")["chunks"]:
        try:
            raw = module.read_chunk_raw("MONXX", ch)
            f = monster_decode(raw, eng)
        except Exception:
            continue
        base.append((ch, raw, f))
    if not base:
        raise ValueError("the C64 game has no monsters to copy")
    icons = {c["id"] for c in module.container("COMPICXX")["chunks"]} if "COMPICXX" in module.meta["containers"] else set()
    out = {}
    for fid, m in sorted(mons.items()):
        want = _words(m["name"])
        hd = max(m["levels"]) or max(1, m["hp"] // 5)

        def score(b):
            name_hit = len(want & _words(b[2].get("name", "")))
            return (name_hit, -abs(int(b[2].get("hit_dice", 1) or 1) - hd))
        ch, raw, f = max(base, key=score)
        free = module.free_slots("MONXX") or module.grow_container("MONXX", 1)
        slot = free[0]
        fields = F.c64_fields(m)
        try:
            new = monster_encode(fields, raw, eng)
        except Exception:
            new = monster_encode({k: v for k, v in fields.items() if k in ("name", "hp_max", "hp")}, raw, eng)
        module.add_chunk("MONXX", slot, new, ch.get("header", "4000"))
        icon = ch["id"] if ch["id"] in icons else (min(icons) if icons else ch["id"])
        out[fid] = (slot, icon, f.get("name", ""))
        log("monster %s -> slot %d (looks like the C64 %s)" % (m["name"], slot, f.get("name", "?")))
    return out


# ----------------------------------------------------------------------------- lean area scripts
_KEEP_INIT = re.compile(r"^\s*(load_files\(|load_pieces\(|var_[0-9A-F]{4} = \d+;)")


def make_lean(module, slot):
    """Cut an area script made from a template level down to what an area needs: the template's
    map / wall-set loading and colour settings, then the Design events.  Everything else the
    template level did (its story, its rest rules ...) is dropped, so the events get the room."""
    from .design import BEGIN, END, parse_entries, compile_source
    ch = module.chunk_by_id("ECLXX", slot)
    path = module.chunk_path("ECLXX", ch)
    src = open(path).read()
    entries = parse_entries(src)
    init_label = entries.get("init")
    keep = []
    if init_label:
        lines = src.split("\n")
        try:
            i = next(k for k, l in enumerate(lines) if l.strip() == init_label + ":")
        except StopIteration:
            i = None
        if i is not None:
            for l in lines[i + 1:]:
                st = l.strip()
                if not st or st.startswith("//"):
                    continue
                if re.match(r"^\w+:$", st) or st.startswith(("goto", "exit", "return", "if", "}", "new_ecl")):
                    break
                if _KEEP_INIT.match(st) and not re.match(r"var_C04[B-F]", st):
                    m = re.match(r"load_files\((\d+),", st)
                    if m and int(m.group(1)) not in (127, 255):
                        st = re.sub(r"load_files\(\d+,", "load_files(%d," % slot, st, count=1)
                    keep.append(st)
    head = [l for l in src.split("\n") if l.startswith("//")][:3]
    out = head + [""]
    for k, v in entries.items():
        out.append("entry %s = %s;" % (k, {"main": "dsn_main", "search": "dsn_search", "init": "area_init"}.get(k, "area_idle")))
    out += ["", "area_init:"] + keep + ["exit;", "", "area_idle:", "exit;", "", "",
            BEGIN, "// original entries: main = None; search = None;", "dsn_main:", "exit;", "dsn_search:", "exit;", END, ""]
    text = "\n".join(out)
    dia, base = module.ecl_args()
    code = compile_source(text, dia, base, module.ecl_names(slot))
    open(path, "w").write(text)
    return len(code)


# ----------------------------------------------------------------------------- the importer
class Importer:
    def __init__(self, dsn, frua_dir, module, log=print, sizes=None):
        self.dsn, self.m, self.log = dsn, module, log
        self.fd = F.Design(dsn, frua_dir)
        self.gs = F.game_settings(dsn)
        self.d = Design(module)
        self.levels = {n: self.fd.level(n) for n in self.fd.level_numbers()}
        self.sizes = dict(sizes or {})
        self.areas = {n: cut_level(lv, self.sizes.get(n, SIZE)) for n, lv in self.levels.items()}
        self.report = []           # (where, what, how to fix)
        self.stats = Counter()
        self.monsters = {}
        self.frua_dir = frua_dir
        self._later = []
        self.start_info = None
        self.fits, self.size = None, (None, None)

    def note(self, area, xy, what, fix, todo=True):
        lv = self.levels[area.level]
        where = "%s (FRUA map %d)" % (lv.title(), area.level)
        if xy:
            where += ", square %d,%d" % xy
        self.report.append({"where": where, "area": area.slot, "what": what, "fix": fix, "todo": todo})

    # ---------------------------------------------------------------- slots
    def donors(self):
        """Emptied levels of the engine that have a map: used as templates (their wall sets)."""
        m = self.m
        geo = {c["id"] for c in m.container("GEOXX")["chunks"]}
        out = []
        for k, lv in sorted(self.d.levels().items(), key=lambda kv: int(kv[0])):
            i = int(k)
            if lv.get("replace_original") and i in geo and m.chunk_by_id("ECLXX", i) is not None:
                src = open(m.chunk_path("ECLXX", m.chunk_by_id("ECLXX", i))).read()
                if "load_files(" in src:
                    out.append(i)
        if not out:
            raise ValueError("the C64 game has no empty level to use as a template")
        return out

    def allocate(self, n):
        m = self.m
        geo_n = len(m.container("GEOXX")["index_map"])
        need_geo = 0
        free = [s for s in m.free_slots("ECLXX") if s in set(m.free_slots("GEOXX"))]
        if len(free) < n:
            extra = [s for s in m.free_slots("ECLXX") if s >= geo_n]
            need_geo = (max(extra[:n - len(free)]) + 1 - geo_n) if extra else 0
            if need_geo > 0:
                m.grow_container("GEOXX", need_geo)
            free = [s for s in m.free_slots("ECLXX") if s in set(m.free_slots("GEOXX"))]
        free = [s for s in free if s < 255]
        if len(free) < n:
            raise ValueError("the adventure needs %d areas but the C64 game has room for %d" % (n, len(free)))
        return free[:n]

    # ---------------------------------------------------------------- run
    def run(self):
        log = self.log
        all_areas = [a for n in sorted(self.areas) for a in self.areas[n]]
        log("%d FRUA maps -> %d C64 areas" % (len(self.levels), len(all_areas)))
        donors = self.donors()
        slots = self.allocate(len(all_areas))
        styles = {}
        for a, s in zip(all_areas, slots):
            a.slot = s
            lv = self.levels[a.level]
            key = tuple(lv.wall_art_slots())
            styles.setdefault(key, donors[len(styles) % len(donors)])
            a.donor = styles[key]
            parts = len(self.areas[a.level])
            a.name = (lv.title() + ("" if parts == 1 else " %d" % (self.areas[a.level].index(a) + 1)))[:20].upper()
        # engine variables the generated code needs
        from . import varnames
        from .eclc import decompile
        dia, base = self.m.ecl_args()
        srcs = {}
        for ch in self.m.container("ECLXX")["chunks"]:
            try:
                srcs[ch["id"]] = decompile(self.m.read_chunk_raw("ECLXX", ch), dia, base, {})
            except Exception:
                pass
        a1, _a2 = varnames.layout(self.m, srcs)
        self.d.doc["engine_vars"] = {"hour": a1 + 0x192 // 2}
        self.a2 = _a2
        # monsters
        used = set()
        for n, lv in self.levels.items():
            for r in lv.events().values():
                if r[0] in (1, 33):
                    used.update(mid for mid, _c in F.combat_monsters(r))
        stock = F.stock_monsters(self.frua_dir)
        mine = F.design_monsters(self.dsn)
        mons = {}
        for mid in sorted(used):
            if mid in mine:
                mons[mid] = mine[mid]
            elif mid in stock:
                mons[mid] = stock[mid]
        self.monsters = import_monsters(self.m, mons, log=log) if mons else {}
        missing = sorted(used - set(mons))
        if missing:
            self.report.append({"where": "whole adventure", "area": None,
                                "what": "monsters %s were not found in the FRUA files" % missing,
                                "fix": "open the combats named in the DESIGN screen and pick monsters"})
        # areas
        for a in all_areas:
            self.d.new_level(a.slot, a.donor, "copy", log=lambda *x: None)
            make_lean(self.m, a.slot)
            lvd = self.d.level(a.slot)
            lvd["name"] = a.name
            lvd["frua"] = {"level": a.level, "x": a.ox, "y": a.oy}
            self.write_map(a)
            self.events(a)
            self.stats["areas"] += 1
        self.start(all_areas)
        self.d.doc["title"] = self.gs["title"] or self.d.doc.get("title", "")
        self.d.save()
        # compile every area
        big = []
        for a in all_areas:
            try:
                res = self.d.apply(a.slot, log=lambda *x: None)
                size = res[1] if isinstance(res, tuple) and len(res) > 1 else 0
                limit = res[2] if isinstance(res, tuple) and len(res) > 2 else 0
                if size and limit and size > limit:
                    big.append((a, size, limit))
            except Exception as ex:
                self.report.append({"where": "%s (area %d)" % (a.name, a.slot), "area": a.slot,
                                    "what": "the area's events could not be compiled: %s" % ex,
                                    "fix": "open the area in the DESIGN screen and shorten or remove events"})
                log("area %d: %s" % (a.slot, ex))
        self.big = big
        for a, size, limit in big:
            self.report.append({"where": "%s (area %d)" % (a.name, a.slot), "area": a.slot,
                                "what": "the area's script is %d bytes, more than the %d the engine loads" % (size, limit),
                                "fix": "shorten texts or move events to a neighbouring area"})
        if self.gs["title"]:
            self.m.meta["title"] = self.gs["title"].upper()[:40]
            self.m.save_meta()
        return self

    # ---------------------------------------------------------------- maps
    def write_map(self, a):
        m = self.m
        lv = self.levels[a.level]
        ch = m.chunk_by_id("GEOXX", a.slot)
        if ch is None:
            self.note(a, None, "this area has no map slot", "the map shows the template map")
            return
        g = GeoMap(m.read_chunk_raw("GEOXX", ch))
        walls = [g.walls[d][y][x] for d in "NESW" for y in range(16) for x in range(16) if g.walls[d][y][x]]
        default_wall = max(set(walls), key=walls.count) if walls else 1
        sq0 = Counter(g.square[y][x] for y in range(16) for x in range(16)).most_common(1)[0][0]
        ng = GeoMap()
        for y in range(16):
            for x in range(16):
                ng.square[y][x] = sq0
                fx, fy = x + a.ox, y + a.oy
                if not (0 <= fx < lv.width and 0 <= fy < lv.height) or x >= a.size or y >= a.size:
                    for d in "NESW":                 # outside the FRUA map: closed off
                        ng.walls[d][y][x] = default_wall
                    continue
                c = lv.cell(fx, fy)
                for d in "NESW":
                    w = c["walls"][d]
                    if not w["art"] and not w["obstruction"]:
                        continue
                    ng.walls[d][y][x] = w["art"] or default_wall
                    if w["obstruction"] in (14, 15):
                        ng.doors[d][y][x] = 0            # solid
                    elif w["obstruction"] == 0:
                        ng.doors[d][y][x] = 1            # open door / arch
                    else:
                        ng.doors[d][y][x] = 2            # locked / special door
        m.write_chunk_raw("GEOXX", ch, ng.to_bytes())

    # ---------------------------------------------------------------- events
    def closure(self, a):
        lv = self.levels[a.level]
        sq = lv.event_squares()
        allev = lv.events()
        keep, work = set(), []
        for i, cells in sq.items():
            if any(a.contains(x, y) for x, y in cells):
                work.append(i)
        while work:
            i = work.pop()
            if i in keep or i not in allev:
                continue
            keep.add(i)
            work += [j for j in self.refs(allev[i]) if j]
        return keep, sq, allev

    @staticmethod
    def refs(r):
        t = r[0]
        out = [r[3]]
        if t == 36:
            out += [r[8], r[9]]
        elif t == 10:
            out += list(r[10:15])
        elif t == 15:
            out += list(r[17:20])
        elif t == 35:
            out += [r[10], r[11]]
        return out

    def text(self, lv, rec, *offs):
        parts = []
        for o in offs:
            n = _w(rec, o)
            if n:
                s = lv.strings.get(n)
                if s:
                    parts.append(s)
        return " ".join(parts).strip()

    def events(self, a):
        lv = self.levels[a.level]
        keep, sq, allev = self.closure(a)
        lvd = self.d.level(a.slot)
        lvd["events"] = []
        lvd["step_code"] = self.edge_code(a)
        idmap = {}
        pending = []
        self._later = []
        for i in sorted(keep):
            rec = allev[i]
            if rec[0] in SKIP:
                self.stats["skipped"] += 1
                continue
            ev, links = self.convert(a, lv, i, rec)
            if ev is None:
                continue
            idmap[i] = ev["id"]
            pending.append((ev, links, rec))
            cells = [a.local(x, y) for x, y in sq.get(i, []) if a.contains(x, y)]
            for lx, ly in cells[:1]:
                ev["trigger"] = {"x": lx, "y": ly, "facing": "ANY",
                                 "on": "search" if (rec[1] >> 3) == 6 else "step"}
            extra = [c for c in cells[1:]]
            for lx, ly in extra:                      # the same event on several squares
                ch = self.d.add_event(a.slot, "chain")
                ch["name"] = "%s (also here)" % ev["name"][:30]
                ch["events"] = [ev["id"]]
                ch["trigger"] = {"x": lx, "y": ly, "facing": "ANY", "on": ev["trigger"]["on"]}
        for ev, links, rec in pending:
            for key, target in links.items():
                if isinstance(target, list):
                    ev[key] = [idmap[t] for t in target if t in idmap]
                elif key == "buttons":
                    pass
                else:
                    ev[key] = idmap.get(target, 0)
            if "buttons_src" in ev:
                ev["buttons"] = [[lab, idmap.get(t, 0)] for lab, t in ev.pop("buttons_src")]
            chain = rec[3]
            if chain and chain in idmap and rec[0] not in (23,) and not ev.get("next"):
                ev["next"] = idmap[chain]
        for ev, key, frua_id in self._later:
            if frua_id and frua_id in idmap:
                ev[key] = idmap[frua_id]
        self._later = []
        self.stats["events"] += len(pending)

    def condition(self, rec):
        c, p = rec[1] >> 3, rec[2]
        name = F.CONDITIONS[c] if c < len(F.CONDITIONS) else ""
        specials = self.gs["specials"]
        if name == "party has special item":
            return [{"flag": self.special(p), "op": "==", "value": 1}]
        if name == "party doesn't have special item":
            return [{"flag": self.special(p), "op": "==", "value": 0}]
        if name == "day time":
            return [{"time": "day"}]
        if name == "night time":
            return [{"time": "night"}]
        if name == "random percent chance" and p:
            return [{"chance": p}]
        if name == "facing correct direction" and p:
            return [{"facing": "".join(d for k, d in enumerate("NESW") if p & (1 << k))}]
        if name == "quest complete":
            return [{"flag": "quest_%d" % p, "op": "==", "value": 255}]
        if name == "quest failed":
            return [{"flag": "quest_%d" % p, "op": "==", "value": 254}]
        if name == "quest in progress":
            return [{"flag": "quest_%d" % p, "op": ">", "value": 0}, {"flag": "quest_%d" % p, "op": "<", "value": 254}]
        return []

    def special(self, n):
        sp = self.gs["specials"]
        if 1 <= n <= len(sp) and sp[n - 1]:
            return "special_" + _slug(sp[n - 1])
        return "special_%d" % n

    def where(self, n, rec, place_bit=96):
        """Destination of a stairs / teleport / transfer in FRUA map n -> (area, x, y)."""
        lv = self.levels.get(n)
        if lv is None:
            return None
        if _bit(rec, place_bit):
            k = max(1, min(8, rec[13])) - 1
            x, y, _f = lv.entry_points()[k]
        else:
            x, y = rec[9], rec[8]
        a = area_for(self.areas[n], x, y)
        if a is None:
            return None
        lx, ly = a.local(x, y)
        return a, lx, ly

    def convert(self, a, lv, i, rec):
        """One FRUA event -> a Design event (+ links to resolve).  Returns (event, links)."""
        t = rec[0]
        name = "%s (FRUA %d)" % (FRIENDLY.get(t, "event %d" % t), i)
        links = {}
        main_text = self.text(lv, rec, 4)

        def new(kind):
            ev = self.d.add_event(a.slot, kind)
            ev["name"] = name[:40]
            ev["when"] = self.condition(rec)
            if rec[1] & 1:
                ev["once"] = True
                ev["once_key"] = "once_m%d_e%d" % (a.level, i)
            return ev

        if t in TEXT_LIKE:
            ev = new("text")
            ev["text"] = self.text(lv, rec, 4) if t == 2 else self.text(lv, rec, 8, 10, 12, 14, 16)
            if t == 2:
                ev["text"] = self.text(lv, rec, 4, 8, 10, 12, 14) or ev["text"]
            return ev, links
        if t in (1, 33):
            groups = F.combat_monsters(rec)
            mons = [[self.monsters[mid][0], c, self.monsters[mid][1]] for mid, c in groups if mid in self.monsters]
            if t == 33 and len(mons) > 1:
                ev = new("random")
                subs = []
                for k, row in enumerate(mons):
                    sub = self.d.add_event(a.slot, "combat")
                    sub["name"] = ("%s group %d" % (name, k + 1))[:40]
                    sub["text"] = main_text
                    sub["monsters"] = [row]
                    subs.append(sub["id"])
                ev["events"] = subs
                return ev, links
            ev = new("combat")
            ev["text"] = main_text
            ev["monsters"] = mons
            if not mons:
                self.note(a, None, "a combat with no monsters the C64 game knows", "pick monsters for '%s' in the DESIGN screen" % name)
            return ev, links
        if t in (3, 25):
            ev = new("custom")
            plat = struct.unpack("<I", bytes(rec[4:8]))[0] & 0x7FFFFFFF
            gems, jew = _w(rec, 8), _w(rec, 10)
            val = lambda v: ("w(0x%04X)" % min(v, 65535)) if v > 255 else str(v)
            ev["code"] = "treasure(0, 0, 0, 0, %s, %s, %s, 0);" % (val(plat), val(gems), val(jew))
            if any(rec[12:20]):
                self.note(a, None, "treasure with items", "the coins, gems and jewellery come across; add the items by hand")
            return ev, links
        if t == 4:
            ev = new("damage")
            ev["text"] = main_text
            who = (rec[7] >> 2) & 3
            save = (rec[7] >> 4) & 3
            bonus, stype = rec[13] & 15, (rec[13] >> 4) & 7
            dice, sides, plus = max(1, rec[9]), max(1, rec[10]), rec[11]
            if who in (0, 3):                                  # whole party
                f1 = 0x80 | 0x40 | (0x20 if save == 0 else 0) | bonus
                f6 = stype
            elif who == 1:                                     # active character
                f1 = 0x80 | bonus
                f6 = 0x80 | (0 if save == 0 else stype + 1)
            else:                                              # random member
                f1 = 0x80 | bonus
                f6 = stype
            ev["args"] = [f1, dice, sides, plus, f6]
            times = max(1, min(5, rec[8] or 1))
            if times > 1:                                      # several attacks: repeat the roll
                ev["type"] = "custom"
                ev["code"] = (("printclear(\"%s\");\n" % _q(main_text)) if main_text else "") + \
                    "\n".join("damage(%d, %d, %d, %d, %d);" % (f1, dice, sides, plus, f6) for _ in range(times))
            return ev, links
        if t in (5, 34, 11):
            target_level = rec[14] if t == 11 else a.level
            dest = self.where(target_level, rec)
            ask = bool(_bit(rec, 61))
            after = self.text(lv, rec, 10)
            if dest is None:
                ev = new("text")
                ev["text"] = main_text or after
                self.note(a, None, "a %s to a place that is not in the adventure (map %d)" % (FRIENDLY[t], target_level),
                          "set its destination in the DESIGN screen")
                return ev, links
            da, lx, ly = dest
            facing = "NESW"[(rec[7] >> 2) & 3]
            if da is a:
                ev = new("teleport")
                ev["text"] = (main_text + " " + after).strip() if not ask else after
                ev["x"], ev["y"], ev["to_facing"] = lx, ly, facing
                if ask:
                    q = new("question_yesno")
                    q["text"] = main_text or "GO ON?"
                    q["yes"] = ev["id"]
                    ev["when"] = []
                    ev["once"] = False
                    return q, links
                return ev, links
            ev = new("transfer")
            ev["ask"] = ask
            ev["text"] = main_text if ask else (main_text + " " + after).strip()
            ev["level"], ev["x"], ev["y"], ev["to_facing"] = da.slot, lx, ly, facing
            return ev, links
        if t == 36:
            ev = new("question_yesno")
            ev["text"] = main_text
            yes_t, no_t = self.text(lv, rec, 10), self.text(lv, rec, 12)
            for key, txt, tgt in (("yes", yes_t, rec[8]), ("no", no_t, rec[9])):
                if txt:
                    say = self.d.add_event(a.slot, "text")
                    say["name"] = ("%s %s" % (name, key))[:40]
                    say["text"] = txt
                    ev[key] = say["id"]
                    if tgt:
                        links_say = say
                        self._later.append((links_say, "next", tgt))
                elif tgt:
                    links[key] = tgt
            return ev, links
        if t == 10:
            ev = new("question_buttons")
            ev["text"] = main_text
            ev["buttons_src"] = [["CHOICE %d" % (k + 1), rec[10 + k]] for k in range(5) if rec[10 + k]]
            if ev["buttons_src"]:
                self.note(a, None, "a question with buttons", "type the button names in the DESIGN screen (FRUA keeps them where the importer can't read them yet)")
            return ev, links
        if t == 15:
            ev = new("encounter")
            ev["text"] = main_text
            links.update({"fight": rec[17], "talk": rec[18], "leave": rec[19]})
            return ev, links
        if t == 23:
            ev = new("chain")
            links["events"] = [rec[3]] if rec[3] else []
            return ev, links
        if t == 38:
            ev = new("set_flag")
            ev["flag"] = self.special(rec[8])
            ev["value"] = 0 if _bit(rec, 58) else 1
            ev["text"] = main_text
            return ev, links
        if t == 35:
            quest, stage = rec[8], rec[9]
            mode = (rec[7] >> 3) & 7
            done = _bit(rec, 62)
            setter = self.d.add_event(a.slot, "set_flag")
            setter["name"] = ("quest %d stage %d" % (quest, stage))[:40]
            setter["flag"] = "quest_%d" % quest
            setter["value"] = 255 if done else stage
            self._later.append((setter, "next", rec[10]))
            if mode == 5 or mode == 4:                         # automatic
                ev = new("chain")
                ev["events"] = [setter["id"]]
                if main_text:
                    say = self.d.add_event(a.slot, "text")
                    say["name"] = (name + " text")[:40]
                    say["text"] = main_text
                    ev["events"] = [say["id"], setter["id"]]
                return ev, links
            ev = new("question_yesno")
            ev["text"] = main_text or "ACCEPT?"
            on_yes = mode in (1, 3)
            on_no = mode in (2, 3)
            if on_yes:
                ev["yes"] = setter["id"]
            if on_no:
                ev["no"] = setter["id"]
            if rec[11]:
                links["no" if not on_no else "yes"] = rec[11]
            if _bit(rec, 58):
                fail = self.d.add_event(a.slot, "set_flag")
                fail["name"] = ("quest %d failed" % quest)[:40]
                fail["flag"] = "quest_%d" % quest
                fail["value"] = 254
                if not on_no:
                    ev["no"] = fail["id"]
            return ev, links
        if t in (8, 9, 6, 22):
            return self.town(a, lv, i, rec, t, name, main_text, new), links
        # everything else: keep the text where it was and list it
        ev = new("text")
        ev["text"] = main_text
        what = ATTENTION.get(t, "a FRUA '%s' event" % self.fd.event_name(t))
        self.note(a, None, what, "the C64 engine has no direct equivalent: the text is kept; add what it should do in the DESIGN screen")
        self.stats["attention"] += 1
        return ev, links

    def town(self, a, lv, i, rec, t, name, text, new):
        """Shop / temple / training hall / small town via the engine's own town services."""
        shop = self.a2 + 0x6D8 // 2
        temple = self.a2 + 0x5C4 // 2
        train = self.a2 + 0x550 // 2

        def custom(label, code):
            ev = self.d.add_event(a.slot, "custom")
            ev["name"] = label
            ev["code"] = code
            return ev
        services = {
            8: ("SHOP", "var_%04X = 1;" % shop),
            9: ("TEMPLE", "var_%04X = 1;" % temple),
            6: ("TRAINING HALL", "var_%04X = 255;\nprogram(0);" % train),
        }
        if t in services:
            ev = new("custom")
            ev["code"] = ((("printclear(\"%s\");\n" % _q(text)) if text else "") + services[t][1])
            self.note(a, None, "a %s" % FRIENDLY[t], "works through the C64 game's own %s (its prices and stock)" % services[t][0].lower(), todo=False)
            return ev
        ev = new("question_buttons")
        ev["text"] = text or "WELCOME."
        rows = []
        for k in (8, 9, 6):
            lab, code = services[k]
            c = custom(lab.title(), code)
            rows.append([lab, c["id"]])
        rest = custom("Rest", "program(9);")
        rows.append(["REST", rest["id"]])
        rows.append(["LEAVE", 0])
        ev["buttons"] = rows
        self.note(a, None, "a small town", "a menu with the C64 game's shop, temple, training hall and rest", todo=False)
        return ev

    def edge_code(self, a):
        """Walking off this area's edge into the next area of the same map."""
        code = []
        same = self.areas[a.level]
        st, e = a.size - 1, a.size - 1
        for dx, dy, col, val, face, newval, axis in ((st, 0, "x", e, 1, 0, 0), (-st, 0, "x", 0, 3, e, 0),
                                                     (0, st, "y", e, 2, 0, 1), (0, -st, "y", 0, 0, e, 1)):
            nb = next((b for b in same if b.ox == a.ox + dx and b.oy == a.oy + dy), None)
            if nb is None:
                continue
            var = "var_C04B" if col == "x" else "var_C04C"
            code += ["if (%s == %d) {" % (var, val),
                     "    if (var_C04D == %d) {" % face,
                     "        %s = %d;" % (var, newval),
                     "        new_ecl(%d);" % nb.slot,
                     "    }",
                     "}"]
        return code

    def start(self, all_areas):
        n, entry = self.gs["start_level"], self.gs["start_entry"]
        if n not in self.levels:
            n = min(self.levels)
            entry = 1
        x, y, f = self.levels[n].entry_points()[max(1, min(8, entry)) - 1]
        a = area_for(self.areas[n], x, y) or self.areas[n][0]
        lx, ly = a.local(x, y)
        used = {ar.slot for ar in all_areas}
        first = [int(k) for k, lv in self.d.levels().items() if lv.get("replace_original") and int(k) not in used]
        if not first:
            self.report.append({"where": "start", "area": a.slot, "what": "no start level found",
                                "fix": "make the game's first area send the party to area %d" % a.slot})
            return
        s = min(first)
        lvd = self.d.level(s)
        lvd["events"] = []
        flag = self.d.flag_addr("adventure_started")
        lvd["step_code"] = ["if (var_%04X == 0) {" % flag,
                            "    var_%04X = 1;" % flag,
                            "    var_C04B = %d;" % lx, "    var_C04C = %d;" % ly, "    var_C04D = %d;" % f,
                            "    new_ecl(%d);" % a.slot,
                            "}"]
        self.d.save()
        try:
            self.d.apply(s, log=lambda *x: None)
        except Exception as ex:
            self.report.append({"where": "start", "area": s, "what": "could not set the start: %s" % ex, "fix": ""})
        self.start_info = (s, a.slot, lx, ly)
        self.log("the game's first area (%d) sends the party to the FRUA start: area %d, square %d,%d" % (s, a.slot, lx, ly))



def _q(s):
    from .design import _txt
    return _txt(s)


# ----------------------------------------------------------------------------- top level
SMALLER = {16: 12, 12: 10, 10: 8, 8: 6}


def import_adventure(dsn, frua_dir, engine, out_dir, title=None, log=print):
    """Make a new adventure from `engine` (a .crt or a module folder) holding the FRUA design.
    Maps whose events don't fit one C64 script per 16x16 area are cut into smaller areas, and the
    import is redone, until every area fits."""
    import shutil
    from .newmod import new_adventure
    gs = F.game_settings(dsn)
    title = title or (gs["title"] or "FRUA ADVENTURE").upper()
    sizes = {}
    for attempt in range(6):
        if os.path.exists(out_dir) and attempt:
            shutil.rmtree(out_dir)
        log("making a new adventure on %s ..." % os.path.basename(os.path.normpath(engine)))
        m = new_adventure(engine, out_dir, title=title, log=log if not attempt else (lambda *a: None))
        imp = Importer(dsn, frua_dir, m, log=log, sizes=sizes)
        imp.run()
        retry = {}
        for a, size, limit in getattr(imp, "big", []):
            cur = sizes.get(a.level, SIZE)
            if cur in SMALLER:
                retry[a.level] = SMALLER[cur]
        if not retry:
            break
        for n, sz in retry.items():
            log("map %d has too many events for %dx%d areas: cutting it into %dx%d areas" % (n, sizes.get(n, SIZE), sizes.get(n, SIZE), sz, sz))
        sizes.update(retry)
    write_report(imp, out_dir)
    used, limit = m.usage()
    imp.fits = used is not None and isinstance(limit, int) and used <= limit
    imp.size = (used, limit)
    if used is None:
        log("the adventure does not fit on an EasyFlash cartridge: %s" % limit)
    else:
        log("the adventure uses %d of %d bytes of the cartridge" % (used, limit))
    return m, imp


def write_report(imp, out_dir):
    """import_report.txt / .json in the module: what came across and what needs a look."""
    st = imp.stats
    todo = [r for r in imp.report if r.get("todo", True)]
    info = [r for r in imp.report if not r.get("todo", True)]

    def grouped(rows):
        out, groups, last = [], {}, None
        for r in rows:
            key = (r["where"], r.get("area"), r["what"], r.get("fix", ""))
            groups[key] = groups.get(key, 0) + 1
        for (where, area, what, fix), n in groups.items():
            head = "- %s%s" % (where, (" -> C64 area %s" % area) if area is not None else "")
            if head != last:
                out.append(head)
                last = head
            out.append("    %s%s" % ("%d x " % n if n > 1 else "", what))
            if fix:
                out.append("      %s" % fix)
        return out, len(groups)
    todo_lines, n_todo = grouped(todo)
    info_lines, _n = grouped(info)
    lines = ["IMPORT REPORT - %s" % (imp.gs["title"] or "FRUA adventure"), "",
             "%d FRUA maps became %d C64 areas." % (len(imp.levels), st["areas"]),
             "%d events came across. %d things need a look (TO DO, below)." % (st["events"], n_todo),
             "%d monsters were converted." % len(imp.monsters), ""]
    if getattr(imp, "start_info", None):
        s, area, x, y = imp.start_info
        lines.append("The game starts in area %d at square %d,%d (as in FRUA)." % (area, x, y))
        lines.append("")
    sizes = {n: sz for n, sz in getattr(imp, "sizes", {}).items() if sz != SIZE}
    if sizes:
        lines.append("Maps with many events were cut into smaller areas so each fits the C64: %s." % ", ".join(
            "map %d (%dx%d)" % (n, sz, sz) for n, sz in sorted(sizes.items())))
        lines.append("")
    lines.append("TO DO")
    lines += todo_lines or ["  nothing - everything had a C64 equivalent"]
    if info_lines:
        lines += ["", "GOOD TO KNOW"] + info_lines
    lines += ["", "WHAT IS ALWAYS DIFFERENT",
              "- Walls, pictures and monster icons are the C64 game's artwork (FRUA's art is not converted).",
              "- Big FRUA maps are cut into 16x16 areas; walking across the cut lines moves you between them.",
              "- Shops, temples and training halls use the C64 game's own stock and prices.",
              "- Text is shown in capitals (the C64 font)."]
    open(os.path.join(out_dir, "import_report.txt"), "w").write("\n".join(lines) + "\n")
    json.dump({"title": imp.gs["title"], "stats": dict(st), "attention": imp.report,
               "monsters": {str(k): v for k, v in imp.monsters.items()}},
              open(os.path.join(out_dir, "import_report.json"), "w"), indent=1)
    return "\n".join(lines)
