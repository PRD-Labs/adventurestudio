"""
Compile a project into the C64 game: converts the PNG art, compiles the scripts, lays out the
maps and writes the files the engine loads - as an ARC 2.50 archive for a CMD HD (unpacks into
its own directory), a folder of files, a .d81 disk image (1581 / VICE) and a .zip of PRG files;
or, on request, an EasyFlash cartridge (.crt).
"""
import os
import re
import shutil
import zipfile

from PIL import Image

from . import c64gfx as G
from .project import CLASSES, ITEM_TYPES, FACINGS, TRIGGERS, item_weight, item_meals
from .script import Compiler, ScriptError, screen_codes
from . import money as M
from .shops import value_of


def party_money(doc):
    """The party's starting money in pence (older projects kept 'gold': a shilling each)."""
    if "money_d" in doc:
        return int(doc["money_d"])
    return int(doc.get("gold", 0)) * 12

ENGINE = os.path.join(os.path.dirname(__file__), "engine", "main.s")
# PRD Labs' trademark lives apart from the GPL code: the default splash is used if it is there
BRANDING = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "branding")
DEFAULT_SPLASH = os.path.join(BRANDING, "splash_default.png")


def splash_image(pr):
    """The boot splash the adventure shows: a 320 x 200 image, or None for none."""
    sp = pr.doc.get("splash", {}) or {}
    art = sp.get("art", "")
    if art == "(none)":
        return None
    if art:
        if art in pr.list_art("splash"):
            return pr.image("art/splash/%s.png" % art)
        return None
    return Image.open(DEFAULT_SPLASH) if os.path.exists(DEFAULT_SPLASH) else None
MAPBASE = 0x8000
LIMITS = {"MAP": 0x2000, "WALL": 0x2B00}         # (the wall set ends below the engine's GAME7 at $CB00)


class BuildError(Exception):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


def dice(s):
    m = re.match(r"\s*(\d+)\s*d\s*(\d+)\s*(?:\+\s*(\d+))?\s*$", s or "")
    if not m:
        return (0, 0, 0)
    return int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)


def prg(addr, data):
    return bytes([addr & 0xFF, addr >> 8]) + bytes(data)


class Names:
    """Numbers for everything the scripts can name."""

    def __init__(self, pr):
        self.pr = pr
        self.flags = {}
        self.counters = {}
        self.maps = {n.lower(): i for i, n in enumerate(pr.maps)}
        # only the pictures the adventure shows are compiled (an art library can hold hundreds)
        have = {n.lower(): n for n in pr.list_art("pictures")}
        used = []
        tp = (pr.doc.get("title_picture", "title") or "").lower()
        if tp in have:
            used.append(tp)
        st = pr.doc.get("start", {}) or {}
        sp = (st.get("tavern_picture") or "").lower()                # the start tavern's
        if st.get("tavern") and sp in have and sp not in used:
            used.append(sp)
        for m in pr.maps.values():
            for e in m.get("events", []):
                for mm in re.finditer(r"(?im)^\s*picture\s+(.+?)\s*$", e.get("script", "")):
                    k = mm.group(1).lower()
                    if k != "off" and k in have and k not in used:
                        used.append(k)
        for sh in pr.doc.get("shops", []):                    # shop keepers' pictures
            k = (sh.get("picture") or "").lower()
            if k and k in have and k not in used:
                used.append(k)
        self.pics = {k: i for i, k in enumerate(used)}
        self.pic_files = {k: have[k] for k in used}
        self.mons = {m["name"].lower(): i for i, m in enumerate(pr.monsters)}
        self.local = None
        self.curmap = None              # the map whose events are being compiled
        self.uses = {}                  # map -> the pictures and maps its events name (1541 disks)
        self.items_ = {it["name"].lower(): i + 1 for i, it in enumerate(pr.items)}
        self.taverns = []                            # tavern names the scripts open (PETSCII)

    def reputation(self):
        """(the adventure has one, the 10 levels' names)."""
        from .script import REP_NAMES
        r = self.pr.doc.get("reputation", {}) or {}
        names = [(x or "").strip() or d for x, d in zip((r.get("names") or []) + [""] * 10, REP_NAMES)]
        return bool(r.get("on", True)), names

    def rumours(self, mapname=None):
        """[(entry number, what the game says)] for a map's tavern rumours (default: this map)."""
        from . import quests as Q
        mn = mapname or getattr(self, "curmap", None)
        if mn is None:
            raise KeyError("rumour: say which map's rumours (rumour MAPNAME)")
        real = {k.lower(): k for k in self.pr.maps}
        if mn.strip().lower() not in real:
            raise KeyError("no map called %r" % mn)
        return Q.rumour_lines(self.pr.doc, real[mn.strip().lower()])

    def journal(self, name):
        from .quests import entry_number
        return entry_number(self.pr.doc, name)

    def quest_stage(self, qname, stage):
        from .quests import stage_number
        return stage_number(self.pr.doc, qname, stage)

    def price(self, name):
        from .prices import lookup
        return lookup(self.pr.doc, self.pr.items, name)

    def shop(self, name):
        """The script a `shop NAME` line stands for."""
        from .shops import shop_script, value_of
        for i, sh in enumerate(self.pr.doc.get("shops", [])[:15]):
            if sh["name"].strip().lower() == name.strip().lower():
                pawns = [s for s in self.pr.doc.get("shops", [])[:15] if s.get("kind") == "pawnbroker"]
                return shop_script(sh, {it["name"].lower(): it for it in self.pr.items}, i,
                                   pawns.index(sh) + 1 if sh in pawns else 1)
        raise KeyError(name)

    def flag(self, name):
        k = name.strip().lower()
        if k not in self.flags:
            if len(self.flags) >= 240:                # (240-255: the NPCs', set while they are with the party)
                raise KeyError(name)
            self.flags[k] = len(self.flags)
        return self.flags[k]

    def npc(self, name):
        """-> (number 0-15, the NPC) for an NPC or hireling by name."""
        k = " ".join(name.split()).lower()
        for i, c in enumerate(self.pr.doc.get("npcs", [])[:16]):
            if " ".join((c.get("name") or "").split()).lower() == k:
                return i, c
        raise KeyError(name)

    def counter(self, name):
        k = name.strip().lower()
        if k == "days":                           # 59: the engine adds 1 each midnight (to 255)
            return 59
        if k not in self.counters:
            if len(self.counters) >= 58:          # (59: days; 60: the reputation; 61-63 the engine's)
                raise KeyError(name)
            self.counters[k] = len(self.counters) + 1
        return self.counters[k]

    def item(self, name):
        return self.items_[name.strip().lower()]

    def monster(self, name):
        """While a map is being compiled the number is the monster's place in that map's own
        monster table (each map carries the monsters it uses, so an adventure may have any number)."""
        g = self.mons[name.strip().lower()]
        if self.local is None:
            return g
        if g not in self.local:
            if len(self.local) >= 40:
                raise KeyError("more than 40 kinds of monster on one map")
            self.local.append(g)
        return self.local.index(g)

    def picture(self, name):
        n = self.pics[name.strip().lower()]
        self.uses.setdefault(self.curmap, set()).add(("PIC", n))
        return n

    def map(self, name):
        n = self.maps[name.strip().lower()]
        self.uses.setdefault(self.curmap, set()).add(("MAP", n))
        return n


GRID_SHOT = 8                   # the battle map is 9 squares across


XPNEED = [0, 8, 16, 32, 64, 96, 128, 160, 192, 224]   # (engine data.s: 256s for level n+1)


def xp_for_level(level):
    """The experience a character of this level has at least (levels have no cap)."""
    xp = 0
    for n in range(1, max(1, level)):
        xp = XPNEED[n] * 256 if n < 10 else (224 + (n - 9) * 32) * 256
    return xp


def loot_pence(m):
    """A monster's money in pence (0-255); older monsters have "gold" in shillings."""
    if "loot_d" in m:
        return max(0, min(255, int(m.get("loot_d") or 0)))
    return max(0, min(255, int(m.get("gold", 0) or 0) * 12))


def engine_files():
    """The engine: GAME ($0801-$3FFF) and GAME2 ($6400-, loaded by GAME), and its symbols."""
    from .asm6502 import Assembler
    a = Assembler(None)
    a.assemble_file(ENGINE, 0x0801)
    mem, sym = a.mem, a.symbols
    out = {}
    for name, lo, hi in (("GAME", 0x0801, 0x4000), ("GAME2", 0x6400, 0x6A00), ("GAME3", 0x5444, 0x6000),
                           ("GAME4", 0x7E00, 0x8000), ("GAME5", 0x4E80, 0x5000),
                           ("GAME6", 0x0334, 0x0400), ("PAYOVL", 0x7110, 0x7700),
                           ("PAYOVL2", 0x5000, 0x5444), ("GAME7", 0xCB00, 0xD000),
                           ("SPCODE", 0x7970, 0x7A30)):        # (goes into the spells file)
        addrs = [k for k in mem if lo <= k < hi]
        if addrs:
            a0, a1 = min(addrs), max(addrs)
            data = bytearray(a1 - a0 + 1)
            for k in addrs:
                data[k - a0] = mem[k]
            out[name] = prg(a0, bytes(data))
    # the tavern: an overlay in the wall set's room, assembled on its own with these symbols
    t = Assembler(dict(sym))
    t.assemble_file(os.path.join(os.path.dirname(ENGINE), "tavernovl.s"), 0xB200)
    addrs = [k for k in t.mem if 0xB200 <= k < 0xD000]
    data = bytearray(max(addrs) - 0xB200 + 1)
    for k in addrs:
        data[k - 0xB200] = t.mem[k]
    out["TAV"] = prg(0xB200, bytes(data))
    # the second overlay (TAV2: shops buying from the party, the pawnbrokers), in the same room
    t2 = Assembler(dict(sym))
    t2.assemble_file(os.path.join(os.path.dirname(ENGINE), "tav2ovl.s"), 0xB200)
    addrs = [k for k in t2.mem if 0xB200 <= k < 0xD000]
    data = bytearray(max(addrs) - 0xB200 + 1)
    for k in addrs:
        data[k - 0xB200] = t2.mem[k]
    out["TAV2"] = prg(0xB200, bytes(data))
    sym = dict(sym)
    sym["tav_end"] = t.symbols["tav_end"]
    sym["tav2_end"] = t2.symbols["tav2_end"]
    for k, a_ in (("tav", t), ("tav2", t2)):           # (the tape build turns the disk's scratch off)
        sym[k + "_scratch"] = a_.symbols["scratch"]
        sym[k + "_savefile"] = a_.symbols["savefile"]
    return out, sym


def engine_prg():
    files, sym = engine_files()
    return files["GAME"], sym


class Builder:
    def __init__(self, pr, log=print):
        self.pr = pr
        self.log = log
        self.files = {}
        self.problems = []
        self.names = Names(pr)

    def problem(self, where, msg):
        self.problems.append("%s: %s" % (where, msg))

    def build(self):
        pr = self.pr
        if not pr.maps:
            raise BuildError(["the adventure has no maps"])
        if len(pr.items) > 63:
            self.problem("items", "at most 63 items")
        eng, self.symbols = engine_files()
        self.payovl = eng.pop("PAYOVL")[2:]          # (kept in the SPX file, under the I/O chips)
        self.payovl2 = eng.pop("PAYOVL2")[2:]
        self.spcode = eng.pop("SPCODE", None)          # (goes into the spells file's header)
        self.files.update(eng)
        # the adventure's colours: the frame and its lines, the headings and the key lines
        cols = pr.doc.get("colours", {}) or {}
        game = bytearray(self.files["GAME"])
        for key, sym in (("frame", "zf_imm"), ("heading", "zh_imm")):
            c = cols.get(key, "cyan")
            c = G.NAMES.index(c) if c in G.NAMES[1:8] else 3      # (multicolour text: colours 1-7)
            game[self.symbols[sym] - 0x0801 + 2] = c
        # after a file that isn't there: read the drive's error channel (its light stops flashing)
        game[self.symbols["ec_on"] - 0x0801 + 2] = 1 if pr.doc.get("clear_drive_errors", True) else 0
        # hirelings' pay day: every so many days (the counter days); none -> the step's call is a BIT
        npcs = pr.doc.get("npcs", [])[:16]
        wdays = max(0, min(254, int(pr.doc.get("wage_days", 7) or 0)))
        paid = [c for c in npcs if (c.get("kind") == "hireling" and int(c.get("wage_d", 0) or 0))
                or (c.get("kind") == "employer" and int(c.get("pay_d", 0) or 0))]
        if not (paid and wdays):
            game[self.symbols["pchk_at"] - 0x0801 + 2] = 0x2C
        g7 = bytearray(self.files["GAME7"])
        g7[self.symbols["pd_imm"] - 0xCB00 + 2] = max(1, wdays)
        self.files["GAME7"] = bytes(g7)
        w = bytearray(256)                   # wages (pence), pay on leaving (coins), flags (1 paid while dead,
                                             # 2 an employer), eye or honesty (%), an employer's pay (coins)
        for k, c in enumerate(npcs):
            if c.get("kind") == "hireling":
                v = min(65535, int(c.get("wage_d", 0) or 0))
                w[2 * k], w[2 * k + 1] = v & 0xFF, v >> 8
            for j, n in enumerate(M.coins(int(c.get("leave_d", 0) or 0))):
                n = min(65535, n)
                w[32 + 6 * k + 2 * j], w[33 + 6 * k + 2 * j] = n & 0xFF, n >> 8
            w[128 + k] = (1 if c.get("paid_dead") else 0) | (2 if c.get("kind") == "employer" else 0)
            if c.get("kind") == "employer":
                for j, n in enumerate(M.coins(int(c.get("pay_d", 0) or 0))):
                    n = min(65535, n)
                    w[160 + 6 * k + 2 * j], w[161 + 6 * k + 2 * j] = n & 0xFF, n >> 8
            w[144 + k] = max(0, min(100, int(c.get("spot", 100) if c.get("spot", 100) != "" else 100)))
        self.files["WAGES"] = prg(0xA000, bytes(w))
        self.files["GAME"] = bytes(game)
        fnt = pr.image("art/font.png").convert("RGB")
        try:
            mcf = G.font(pr.image("art/font_mc.png").convert("RGB"))
        except Exception:
            mcf = G.mc_font(fnt)
        self.files["FONT"] = prg(0x4000, G.font(fnt) + mcf)
        self.walls = {n: i for i, n in enumerate(pr.list_art("walls"))}
        # only the icons something uses are compiled
        have = set(pr.list_art("icons"))
        want = []
        cmb = pr.doc.get("combat", {})
        for n in ([cmb.get("floor", "floor"), cmb.get("obstacle", "rock"), cmb.get("outdoor_floor", "grass")] +
                  [m.get("icon", "") for m in pr.monsters] +
                  [c.get("icon") or c.get("class", "fighter") for c in pr.doc.get("party", [])] +
                  [m.get("combat_floor", "") for m in pr.maps.values()] +
                  [m.get("combat_obstacle") or "" for m in pr.maps.values()]):
            if n and n in have and n not in want:
                want.append(n)
        # floors are not figures: the figures are drawn standing on each floor in use
        floors = []
        dfl, ofl = cmb.get("floor", "floor"), cmb.get("outdoor_floor", "grass")
        if any(m.get("type", "dungeon") == "dungeon" for m in pr.maps.values()) and dfl in have:
            floors.append(dfl)
        if any(m.get("type") == "overworld" for m in pr.maps.values()) and ofl in have and ofl not in floors:
            floors.append(ofl)
        for m in pr.maps.values():
            cf = m.get("combat_floor", "")
            if cf and cf in have and cf not in floors:
                floors.append(cf)
        if not floors:
            floors = [dfl if dfl in have else (sorted(have)[0] if have else "")]
        self.floors = floors
        want = [n for n in want if n not in floors]
        self.icon_names = want
        self.icons = {n: i for i, n in enumerate(want)}
        self.build_icons()
        self.build_tiles()
        self.build_monsters()
        self.build_items()
        for key, name in self.names.pic_files.items():
            i = self.names.pics[key]
            pin = pr.doc.get("shared_colours", {}).get("pictures/%s" % name)
            png = pr.image("art/pictures/%s.png" % name)
            cols = None
            if pin:
                _a, _b, cell = G.pick_colours([G._grid(png, (88, 88))])
                cols = (0, pin[0], pin[1], cell)
            data, _ = G.picture(png, cols)
            self.files["PIC%02d" % i] = prg(0x5000, data)
        # wall sets (their colours fit the backdrops used with them), then the maps
        self.backs = {}                  # (backdrop, wall set) -> number
        uses = {}
        for name, m in pr.maps.items():
            if m.get("type", "dungeon") == "dungeon":
                ws = m.get("wallset", "stone")
                uses.setdefault(ws, set())
                if m.get("backdrop"):
                    uses[ws].add(m["backdrop"])
                    self.backs.setdefault((m["backdrop"], ws), len(self.backs))
        self.wall_cols = {}
        for wname in sorted(uses):
            if wname not in self.walls:
                continue
            i = self.walls[wname]
            from .cartart import wall_pack, wallset_from_pack
            pack = wall_pack(pr, wname)
            if pack:
                try:
                    data, cols = wallset_from_pack(pack)
                except ValueError as ex:
                    self.problem("wall set %s" % wname, str(ex))
                    continue
                self.wall_cols[wname] = cols
                self.files["WALL%02d" % i] = prg(0xA000, data)
                continue
            bds = [pr.image("art/backdrops/%s.png" % b) for b in sorted(uses[wname]) if b in pr.list_art("backdrops")]
            try:
                grids = [G._grid(pr.image("art/walls/%s/%s.png" % (wname, part)), (88, 88)) for part in ("wall", "door")]
                grids += [G._grid(b, (88, 88)) for b in bds]
                mc1, mc2, cell = G.pick_colours(grids)
                pin = pr.doc.get("shared_colours", {}).get("walls/%s" % wname)
                if pin:
                    mc1, mc2 = pin
                cols = (0, mc1, mc2, cell)
                data, cols = G.wallset(grids[0], grids[1], colours=cols,
                                       behind=G.own_colour_use(grids[2:], cols))
            except ValueError as ex:
                self.problem("wall set %s" % wname, str(ex))
                continue
            self.wall_cols[wname] = cols
            self.files["WALL%02d" % i] = prg(0xA000, data)
        for k_, v_ in list(self.files.items()):
            if k_.startswith("WALL") and len(v_) - 2 > LIMITS["WALL"]:
                self.problem("wall set", "%s takes %d bytes; at most %d" % (k_, len(v_) - 2, LIMITS["WALL"]))
        for (bname, wname), k in self.backs.items():
            if bname not in pr.list_art("backdrops"):
                self.problem("backdrop", "no backdrop picture called %r" % bname)
                continue
            if wname in self.wall_cols:
                self.files["BACK%02d" % k] = prg(0xE000, G.backdrop(pr.image("art/backdrops/%s.png" % bname),
                                                                     self.wall_cols[wname]))
        for i, (name, m) in enumerate(pr.maps.items()):
            self.build_map(i, name, m, set())
        self.names.curmap = None
        self.build_start()
        self.build_splash()
        self.build_spells()
        self.problems = list(dict.fromkeys(self.problems))
        if self.problems:
            raise BuildError(self.problems)
        return self.files

    # ---------------------------------------------------------------- art
    def build_icons(self):
        """ICONS, for the 3/4 view combat screen (multicolour bitmap, 90 bytes a picture: 72 pixels,
        9 screen colours, 9 colour-RAM colours):
            +0 n figures, +1 floors, +2 obstacle (figure number, 255 none), +3 dungeon floor,
            +4 outdoor floor, then for each floor: the floor, the floor in a wall's shadow and the n
            figures standing on it; then two pictures (top, front) for the walls of each wall set."""
        from . import oblique as O
        pr = self.pr
        names = self.icon_names
        combat = pr.doc.get("combat", {})
        obst = combat.get("obstacle", "rock")
        obst = self.icons.get(obst, 255) if obst else 255
        floors = self.floors
        dfl = floors.index(combat.get("floor", "floor")) if combat.get("floor", "floor") in floors else 0
        ofl = floors.index(combat.get("outdoor_floor", "grass")) if combat.get("outdoor_floor", "grass") in floors else 0
        self.floor_group = {f: i for i, f in enumerate(floors)}
        out = bytearray([len(names), len(floors), obst, dfl, ofl])
        enc = lambda im: G.icon(G.convert(im, (24, 24), "bitmap", dither=0.25, sharpen=False, contrast=1)[0])
        figs = [pr.image("art/icons/%s.png" % n) for n in names]
        for f in floors:
            fl = pr.image("art/icons/%s.png" % f) if f else Image.new("RGBA", (24, 24), (0, 0, 0, 255))
            out += enc(fl) + enc(O.floor_shadow(fl))
            for im in figs:
                out += enc(O.figure_on(fl, im))
        self.cwall = {}
        base = len(floors) * (len(names) + 2)
        for m in pr.maps.values():
            ws = m.get("wallset", "stone")
            if m.get("type", "dungeon") != "dungeon" or ws in self.cwall or ws not in self.walls:
                continue
            try:
                src = pr.image("art/walls/%s/wall.png" % ws)
                from .cartart import wall_pack, front_wall_texture
                pack = wall_pack(pr, ws)
                if pack:                                       # the game's own wall, close up
                    src = front_wall_texture(pack) or src.crop((24, 8, 64, 48)).resize((88, 88))
                top, front = O.wall_pieces(src)
            except Exception as ex:
                self.problem("wall set %s" % ws, "combat wall: %s" % ex)
                continue
            self.cwall[ws] = base + 2 * len(self.cwall)
            out += enc(top) + enc(front)
        if len(out) > 0x2000:
            self.problem("icons", "the combat pictures take %d bytes, at most 8192: use fewer kinds of "
                         "monster icon or fewer combat floors" % len(out))
        self.files["ICONS"] = prg(0xA000, out)

    def build_tiles(self):
        tiles = {i: v for i, v in self.pr.tiles().items() if v[0] != "party"}
        party = next((rel for i, (n, rel) in self.pr.tiles().items() if n == "party"), None)
        if any(i >= 46 for i in tiles):
            self.problem("tiles", "tile numbers go from 0 to 45")
        grids = {i: G._grid(self.pr.image(rel), (16, 16)) for i, (n, rel) in tiles.items() if i < 46}
        mc1, mc2, _c = G.pick_colours(list(grids.values()) or [[[0] * 16] * 16])
        pin = self.pr.doc.get("shared_colours", {}).get("tiles")
        if pin:
            mc1, mc2 = pin
        shared = (0, mc1, mc2)
        head = bytearray(52)
        for i in grids:
            head[i] = 1 if self.pr.tile_blocked(i) else 0
        head[46], head[47] = mc1, mc2
        spr = bytes(64)
        if party:
            sg = G._grid(self.pr.image(party), (16, 16))
            sg = [row + [None] * 8 for row in sg] + [[None] * 24] * 5
            sd = G.sprite(sg, (0, 1, 12))
            spr = sd[:63] + b"\0"
            head[48], head[49], head[50] = sd[63], 1, 12
        body = bytearray()
        for i in range(46):
            if i in grids:
                data, cols = G.tile(grids[i], shared)
            else:
                data, cols = bytes(32), bytes(4)
            body += data + cols
        self.files["TILES"] = prg(0xF800, bytes(head) + spr + bytes(body))

    # ---------------------------------------------------------------- tables
    def monster_record(self, m):
        r = bytearray(32)
        r[0:12] = screen_codes(m["name"].ljust(12)[:12])
        n, s, p = dice(m.get("damage", "1d6"))
        if not n:
            self.problem("monster %s" % m["name"], "damage should look like 1d6 or 2d4+1")
        ac = int(m.get("ac", 7))
        icon = m.get("icon", "")
        if icon not in self.icons:
            self.problem("monster %s" % m["name"], "no icon called %r" % icon)
        xp = int(m.get("xp", 10))
        r[12:24] = bytes([max(1, int(m.get("hd", 1))), ac & 0xFF, int(m.get("to_hit", 19)), int(m.get("attacks", 1)),
                          n, s, p, int(m.get("move", 3)), self.icons.get(icon, 0), xp & 0xFF, (xp >> 8) & 0xFF,
                          loot_pence(m)])
        rng = max(0, min(GRID_SHOT, int(m.get("range", 0) or 0)))        # a monster that shoots
        if rng:
            sn, ss, sp = dice(m.get("shot", "") or m.get("damage", "1d6"))
            if not sn:
                self.problem("monster %s" % m["name"], "its shot's damage should look like 1d6")
            r[24:29] = bytes([rng, sn, ss, sp, max(0, min(255, int(m.get("shots", 0) or 0)))])
        return bytes(r)

    def build_monsters(self):
        for m in self.pr.monsters:                    # checked once here; the maps carry the records
            self.monster_record(m)

    def build_items(self):
        out = bytearray(24)                      # item 0 = nothing
        # the pawnbrokers' shelves as the adventure starts (file PAWNS: 6 x 16 items; the game
        # keeps the shelves as they are now in PW+id on the drive, and a copy in each saved game)
        names = [x["name"].lower() for x in self.pr.items[:63]]
        pawns = [s for s in self.pr.doc.get("shops", []) if s.get("kind") == "pawnbroker"]
        if len(pawns) > 6:
            self.problem("shops", "%d pawnbrokers: an adventure has 6 at most" % len(pawns))
        pw = bytearray(96)
        for k, s in enumerate(pawns[:6]):
            shelf = [w.get("item", "").lower() for w in s.get("items", [])]
            if len(shelf) > 16:
                self.problem("shop %s" % s["name"], "his shelf holds 16 things: %d to start with" % len(shelf))
            for j, nm in enumerate(shelf[:16]):
                if nm in names:
                    pw[16 * k + j] = names.index(nm) + 1
        self.files["PAWNS"] = prg(0xB190, bytes(pw))
        for it in self.pr.items[:63]:
            r = bytearray(24)
            r[0:12] = screen_codes(it["name"].ljust(12)[:12])
            t = ITEM_TYPES.index(it.get("type", "thing")) if it.get("type", "thing") in ITEM_TYPES else 0
            n, s, p = dice(it.get("damage", ""))
            cls = 0
            for k, ch in enumerate("FPMT"):
                if ch in (it.get("classes") or "FPMT").upper().replace("C", "P"):
                    cls |= 1 << k
            r[12:21] = bytes([t, n, s, p, int(it.get("ac", 0)) & 0xFF, int(it.get("hit", 0)) & 0xFF,
                              *divmod(min(65535, value_of(it)), 256)[::-1], cls])
            r[21] = item_weight(it)
            r[22] = item_meals(it)
            if it.get("type") == "weapon" and int(it.get("range", 0) or 0):
                r[22] = max(1, min(GRID_SHOT, int(it["range"])))     # how far it shoots
                am = (it.get("ammo") or "").strip().lower()
                if am:
                    names = [x["name"].lower() for x in self.pr.items[:63]]
                    if am not in names:
                        self.problem("item %s" % it["name"], "it shoots %r, which isn't an item" % it["ammo"])
                    else:
                        r[23] = names.index(am) + 1
            if it.get("type") in ("book", "scroll"):
                self.book_record(it, r)
            out += r
        out = out.ljust(64 * 24, b"\0")          # (free places: a tavern may bring items in)
        self.files["ITEMS"] = prg(0x6A00, out)

    def book_record(self, it, r):
        """A spellbook: its kind of magic (+22) and spells (+13..17).  A scroll: its spell (+22) and
        the chance of scribing it (+23)."""
        from . import magic as MG
        pr = self.pr
        where = "item %s" % it["name"]
        spells = pr.spells[:MG.MAX_SPELLS]
        names = [s["name"].lower() for s in spells]
        kinds = [k.get("name", "").lower() for k in MG.kinds(pr.doc)]
        if it["type"] == "book":
            k = (it.get("magic") or "").lower()
            if k not in kinds:
                self.problem(where, "a spellbook needs a kind of magic")
            r[22] = kinds.index(k) if k in kinds else 0
            for n in it.get("spells", []):
                if n.lower() not in names:
                    self.problem(where, "no spell called %r" % n)
            r[13:18] = MG.book_bits(it.get("spells", []), spells)
        else:
            n = (it.get("spell") or "").lower()
            if n not in names:
                self.problem(where, "a scroll needs a spell")
            r[22] = names.index(n) + 1 if n in names else 0
            ch = it.get("chance", "")
            r[23] = max(0, min(100, int(ch))) if str(ch).strip() not in ("", "None") else \
                max(0, min(100, int(pr.doc.get("scribe_chance", 75))))
            r[13:18] = bytes(5)

    def build_spells(self):
        from . import magic as MG
        pr = self.pr
        kinds = MG.kinds(pr.doc)
        if len(pr.doc.get("magic", [])) > MG.MAX_KINDS:
            self.problem("magic", "at most %d kinds of magic" % MG.MAX_KINDS)
        head = bytearray(0x130)
        code = getattr(self, "spcode", None)            # engine code in the header's spare bytes
        if code:
            a0 = code[0] | code[1] << 8
            head[a0 - 0x7900:a0 - 0x7900 + len(code) - 2] = code[2:]
        spells = pr.spells[:MG.MAX_SPELLS]
        if len(pr.spells) > MG.MAX_SPELLS:
            self.problem("spells", "at most %d spells; the rest are left out" % MG.MAX_SPELLS)
        head[0] = len(spells)
        head[1:5] = bytes(MG.class_kinds(pr.doc, CLASSES))
        for i, kd in enumerate(kinds):
            head[9 + 12 * i:21 + 12 * i] = screen_codes((kd.get("name", "") + " MAGIC").ljust(12)[:12])
            for p in MG.check_slots(kd):
                self.problem("magic %s" % kd.get("name"), p)
            head[0x40 + 12 * i:0x40 + 12 * i + 12] = bytes(MG.point_table(kd))
        names = [kd.get("name", "").lower() for kd in kinds]
        body = bytearray()
        for s in spells:
            where = "spell %s" % s.get("name")
            k = (s.get("kind") or "").lower()
            if k not in names:
                self.problem(where, "no kind of magic called %r" % s.get("kind"))
                k = names[0] if names else ""
            if s.get("effect") in ("damage", "heal", "sleep") and not MG.dice(s.get("dice", "")):
                self.problem(where, "the dice should look like 2d4+1")
            fl = 0
            if s.get("flag") and s.get("flag_action") in ("set", "clear"):
                try:
                    fl = self.names.flag(s["flag"])
                except KeyError:
                    self.problem(where, "too many flags")
            it = 0
            if s.get("item") and s.get("item_action") in ("give", "take"):
                try:
                    it = self.names.item(s["item"])
                except KeyError:
                    self.problem(where, "no item called %r" % s["item"])
            body += MG.spell_record(s, names.index(k) if k in names else 0, fl, it)
        self.files["SPELLS"] = prg(0x7900, bytes(head) + bytes(body))
        # SPX, copied under the I/O chips at $D000: the spells' words and scripts ($D000-$D5FF),
        # the shops ($D570: till targets, takes notes, dishonest %) and the paying overlay ($D5F0,
        # and its second part at $DBE0)
        spx = MG.spx_file(spells, self.names, self.problem).ljust(MG.SPX_MAX, b"\0")
        shops = bytearray(128)
        for i, sh in enumerate(pr.doc.get("shops", [])[:15]):
            p_, s_, d_ = M.shop_till(sh)
            if sh.get("notes", True) and sh.get("till_notes") is None:
                p_ -= p_ // 2
            shops[8 * i:8 * i + 8] = bytes([p_ & 255, p_ >> 8, s_ & 255, s_ >> 8, d_ & 255, d_ >> 8,
                                            (1 if sh.get("notes", True) else 0) |
                                            max(0, min(100, int(sh.get("spot", 100) or 0))) << 1,
                                            max(0, min(100, int(sh.get("dishonest", 0) or 0)))])
        self.files["SPX"] = prg(0x8000, spx + bytes(shops) + self.payovl.ljust(0x5F0, b"\0")[:0x5F0]
                                + self.payovl2.ljust(0x420, b"\0")[:0x420])

    def build_splash(self):
        """SPLASH ($c000: screen colours, colour RAM, the code) and SPLASHB (the bitmap at $e000)."""
        from .asm6502 import Assembler
        a = Assembler(dict(self.symbols))
        a.assemble_file(os.path.join(os.path.dirname(ENGINE), "splash.s"), 0xC7D0)
        code = bytearray(a.mem[k] for k in range(0xC7D0, a.symbols["spl_end"]))
        sym = a.symbols
        img = splash_image(self.pr)
        secs = max(0, min(20, int((self.pr.doc.get("splash", {}) or {}).get("seconds", 3))))
        if img is None:
            code[sym["spl_on"] - 0xC7D0] = 0
            scr = col = bytes(1000)
        else:
            cells = G.bm_cells(G._grid(img.convert("RGBA"), (320, 200)), 40, 25, 0)
            scr = bytes(c[1] for c in cells)
            col = bytes(c[2] for c in cells)
            self.files["SPLASHB"] = prg(0xE000, b"".join(c[0] for c in cells))
        t = secs * 60
        code[sym["spl_time"] - 0xC7D0] = t & 255
        code[sym["spl_time"] - 0xC7D0 + 1] = t >> 8
        self.files["SPLASH"] = prg(0xC000, (scr + col).ljust(0x7D0, b"\0") + bytes(code))

    def build_start(self):
        pr = self.pr
        st = bytearray(1024)
        st[0] = ord("G")
        start = pr.doc.get("start", {})
        try:
            st[1] = self.names.map(start.get("map", ""))
        except KeyError:
            self.problem("start", "the start map %r does not exist" % start.get("map"))
        st[2], st[3] = int(start.get("x", 1)), int(start.get("y", 1))
        st[4] = FACINGS.index(start.get("facing", "N")) if start.get("facing", "N") in FACINGS else 0
        party = pr.doc.get("party", [])[:6]
        if not party:
            self.problem("party", "the adventure needs at least one character")
        st[7] = len(party)
        st[9], st[10] = st[2], st[3]
        # coins: the party's money shared out coin by coin
        purses = [[0, 0, 0] for _ in range(max(1, len(party)))]
        for kind, n in enumerate(M.coins(party_money(pr.doc))):
            for k in range(n):
                purses[k % len(purses)][kind] += 1
        for i, pu in enumerate(purses[:6]):
            for kind in range(3):
                v = min(65535, pu[kind])
                st[512 + 6 * i + 2 * kind], st[513 + 6 * i + 2 * kind] = v & 0xFF, v >> 8
        # each caster's spellbook first, then the party's pack shared out round the party
        from . import magic as MG
        npc = len(purses)
        packs = [[] for _ in range(npc)]
        books = {}
        for i, c in enumerate(party):
            b = c.get("spellbook") or ""
            if b:
                it = pr.item(b)
                if not it or it.get("type") != "book":
                    self.problem("character %s" % c["name"], "%r is not a spellbook" % b)
                else:
                    packs[i].append(it)
                    books[i] = it
        k = 0
        for name in pr.doc.get("pack", []):
            it = pr.item(name)
            if not it:
                self.problem("party pack", "no item called %r" % name)
                continue
            for _t in range(npc):
                if len(packs[k % npc]) < 8:
                    break
                k += 1
            if len(packs[k % npc]) >= 8:
                self.problem("party pack", "the packs are full; %r is left out" % name)
                break
            packs[k % npc].append(it)
            k += 1
        for i, pk in enumerate(packs[:6]):
            for j, it in enumerate(pk):
                st[548 + 8 * i + j] = self.names.item(it["name"])
                st[822 + 8 * i + j] = item_meals(it)
            if i in books:
                st[988 + 5 * i:993 + 5 * i] = MG.book_bits(books[i].get("spells", []), pr.spells)
        # shop tills
        shops = pr.doc.get("shops", [])
        if len(shops) > 15:
            self.problem("shops", "at most 15 shops; the rest have no till")
        for i, sh in enumerate(shops[:15]):
            coins = list(M.shop_till(sh))
            tn = sh.get("till_notes")
            if sh.get("notes", True) and tn is not None:   # the notes the writer put in it
                st[752 + 2 * i], st[753 + 2 * i] = min(255, int(tn[0])), min(255, int(tn[1]))
            elif sh.get("notes", True):                   # half its pounds as £1 notes
                st[752 + 2 * i] = min(255, coins[0] // 2)
                coins[0] -= coins[0] // 2
            for kind, n in enumerate(coins):
                n = min(65535, n)
                st[620 + 6 * i + 2 * kind], st[620 + 6 * i + 2 * kind + 1] = n & 0xFF, n >> 8
        # taverns: rolling up new characters
        tv = pr.doc.get("tavern", {})
        st[784] = {"3d6": 0, "4d6": 1, "points": 2}.get(tv.get("method", "4d6"), 1)
        st[785] = max(0, min(60, int(tv.get("points", 20))))
        lv = max(1, min(255, int(tv.get("start_level", 1) or 1)))     # new characters may start at this level
        if lv > 1:
            xp = xp_for_level(lv)
            st[807:811] = bytes([lv, xp & 0xFF, (xp >> 8) & 0xFF, xp >> 16])
        for kind, n in enumerate(M.coins(int(tv.get("money_d", 240)))):
            n = min(65535, n)
            st[786 + 2 * kind], st[787 + 2 * kind] = n & 0xFF, n >> 8
        for k, cls in enumerate(CLASSES):
            st[792 + k] = self.icons.get(cls, self.icons.get("cleric", 0) if cls == "priest" else 0)
        st[796] = max(1, min(12, int(tv.get("move", 3))))
        st[797:801] = bytes.fromhex(pr.adventure_id())
        mo = pr.doc.get("money_opts", {})
        st[5] = max(1, min(255, int(round(float(mo.get("coin_lb", 1)) * 4))))
        st[6] = max(0, min(255, int(mo.get("bank_fee", 2))))
        st[812] = min(15, len(shops))
        rp = pr.doc.get("reputation", {}) or {}                       # counter 60: the reputation
        st[48 + 60] = max(1, min(10, int(rp.get("start", 5)))) if rp.get("on", True) else 0
        st[813] = 255
        # casters start with their slots filled (their book's spells in turn) and ready
        kinds = MG.kinds(pr.doc)
        spells = pr.spells[:MG.MAX_SPELLS]
        for i, c in enumerate(party):
            if i not in books:
                continue
            mem = self.caster_mem(c, books[i])
            if mem is None:
                continue
            st[880 + 16 * i:880 + 16 * i + len(mem)] = bytes(mem)
            st[976 + 2 * i], st[977 + 2 * i] = 0xFF, 0xFF
        # the clock and hunger
        tm = pr.doc.get("time", {})
        st[870] = 0
        st[871] = max(0, min(23, int(tm.get("start_hour", 8))))
        st[872], st[873] = 1, 0
        st[874] = max(0, min(255, int(tm.get("dungeon", 1))))
        st[875] = max(0, min(255, int(tm.get("overworld", 60))))
        st[876] = 1 if pr.doc.get("hunger", True) else 0
        for i, c in enumerate(party):
            r, cha, intl, xp3 = self.char_record(c)
            st[112 + i], st[118 + i] = cha, intl                        # (S_CHA, S_INT)
            st[596 + 4 * i + 3] = xp3                                   # (the third byte: with their load)
            st[128 + 32 * i:160 + 32 * i] = r
        t = screen_codes(pr.doc.get("title", "")[:40].center(40))
        st[448:488] = t
        tp = pr.doc.get("title_picture", "title")
        st[488] = self.names.pics.get(tp.lower(), 255) if tp else 255
        sp = (pr.doc.get("start", {}) or {}).get("tavern_picture")      # the start tavern's picture
        st[495] = 255
        if sp and (pr.doc.get("start", {}) or {}).get("tavern"):
            if sp.lower() in self.names.pics:
                st[495] = self.names.pics[sp.lower()]
            else:
                self.problem("start", "the start tavern's picture %r isn't one of the pictures" % sp)
        self.files["START"] = prg(0x6000, st)
        self.npc_files()
        # a new game can start in a tavern (TAVSTART: its name as TVNAME holds it, and its kind)
        stv = (pr.doc.get("start", {}).get("tavern") or "").strip()
        if stv:
            from .script import tavern_id
            nm = tavern_id(stv)
            if not nm:
                self.problem("start", "the start tavern needs a name (letters A-Z, 0-9 and spaces)")
            else:
                if nm not in self.names.taverns:
                    self.names.taverns.append(nm)
                t = bytearray(16)
                t[0] = len(nm)
                t[1:1 + len(nm)] = nm.encode("ascii")
                self.files["TAVSTART"] = prg(0xB110, bytes(t))
        # the win tavern: where the party is left when the adventure is won (TAVWIN, as TAVSTART)
        wtv = pr.doc.get("win_tavern", "Heroes Rest")
        if (wtv or "").strip():
            from .script import tavern_id
            nm = tavern_id(wtv)
            if not nm:
                self.problem("settings", "the win tavern needs a name (letters A-Z, 0-9 and spaces)")
            else:
                if nm not in self.names.taverns:
                    self.names.taverns.append(nm)
                t = bytearray(16)
                t[0] = len(nm)
                t[1:1 + len(nm)] = nm.encode("ascii")
                self.files["TAVWIN"] = prg(0xB110, bytes(t))
                self.win_tavern = nm
        # the taverns, so that loading a game can find the files of the party's characters
        tv = bytes([min(30, len(self.names.taverns))])
        for t in self.names.taverns[:30]:
            tv += bytes([len(t)]) + t.encode("ascii")
        self.files["TAVERNS"] = prg(0xAE40, tv)
        # the words on the gravestones
        from . import stones as ST
        for msg in ST.check(pr.doc):
            self.problem("gravestones", msg)
        self.files["STONES"] = prg(ST.AT, ST.file_bytes(pr.doc))

    # ---------------------------------------------------------------- maps
    def build_map(self, idx, name, m, used_walls):
        pr = self.pr
        where = "map %s" % name
        dungeon = m.get("type", "dungeon") == "dungeon"
        w, h = (16, 16) if dungeon else (int(m["width"]), int(m["height"]))
        head = bytearray(48)
        head[0] = 0 if dungeon else 1
        head[1], head[2] = w, h
        if dungeon:
            ws = m.get("wallset", "stone")
            if ws not in self.walls:
                self.problem(where, "no wall set called %r" % ws)
            else:
                used_walls.add(ws)
            head[3] = self.walls.get(ws, 0)
        self.names.local = []
        self.names.curmap = name
        enc = m.get("encounters", {}) or {}
        groups = enc.get("groups", [])[:4]
        head[8] = int(enc.get("chance", 0)) if groups else 0
        head[9] = len(groups) | (0x80 if dungeon and m.get("dark") else 0)   # pitch black: needs a light
        for k, g in enumerate(groups):
            try:
                mid = self.names.monster(g["monster"])
            except KeyError:
                self.problem(where, "random encounter: no monster called %r" % g["monster"])
                mid = 0
            head[10 + 4 * k:14 + 4 * k] = bytes([mid, max(1, int(g.get("min", 1))), max(1, int(g.get("max", 1))), 0])
        # neighbouring maps: walking off an edge leads into them (big imported maps are cut up)
        nb = m.get("neighbours", {}) or {}
        for k, d in enumerate("NESW"):
            head[13 + 4 * k] = 255
            if nb.get(d):
                try:
                    head[13 + 4 * k] = self.names.map(nb[d])
                except KeyError:
                    self.problem(where, "next map %s: no map called %r" % (d, nb[d]))
        head[26:42] = screen_codes(name.upper()[:16].ljust(16))
        head[47] = 255
        cf = m.get("combat_floor") or (pr.doc.get("combat", {}).get("outdoor_floor", "grass") if not dungeon else "")
        head[6] = self.floor_group.get(m.get("combat_floor") or "", 255)
        head[7] = self.cwall.get(m.get("wallset", "stone"), 255) if dungeon else 255
        for key, what in (("combat_floor", "combat floor"), ("combat_obstacle", "combat obstacles")):
            if m.get(key) and m[key] not in self.icons and m[key] not in self.floor_group:
                self.problem(where, "its %s %r isn't one of the icons" % (what, m[key]))
        if head[7] == 255 and m.get("combat_obstacle") is not None:
            # open ground: this map's own obstacles ($80 + the figure; $fe none; $ff the adventure's)
            ob = m.get("combat_obstacle") or ""
            head[7] = 0xFE if not ob else (0x80 | self.icons[ob]) if ob in self.icons and self.icons[ob] < 0x7E else 0xFF
        if dungeon and m.get("backdrop"):
            head[47] = self.backs.get((m["backdrop"], m.get("wallset", "stone")), 255)
        evs = m.get("events", [])
        sq_at = MAPBASE + 48
        squares = bytearray()
        if dungeon:
            for y in range(16):
                for x in range(16):
                    squares.append(m["walls"][y][x] & 0xFF)
        else:
            for y in range(h):
                for x in range(w):
                    t = m["tiles"][y][x]
                    if t >= 46:
                        self.problem(where, "tile %d at %d,%d: tiles go from 0 to 45" % (t, x, y))
                    squares.append(t % 46)
        ev_at = sq_at + len(squares)
        table = bytearray()
        code = bytearray()
        code_at = ev_at + 6 * len(evs)
        comp = Compiler(self.names)
        from . import quests as Q
        from .script import common_scripts, common_needed
        srcs = [Q.wrap(self.pr.doc, name, e) for e in evs]      # (the quests' stage changes and gates)
        # the common scripts this map's events call: once each, before the events' own
        commons = common_scripts(self.pr.doc)
        need = common_needed([src for src, _b in srcs], commons)
        dummy = {"sub " + k: 0 for k in commons}
        sizes = {}
        for k in need:
            try:
                sizes[k] = len(comp.compile(commons[k], 0, dummy, last="ret"))
            except ScriptError as ex:
                self.problem("common script %s" % k.upper(), ex.msg + " (line %d)" % ex.line)
                sizes[k] = 1
        caddr, a = {}, code_at
        for k in need:
            caddr["sub " + k] = a
            a += sizes[k]
        for k in need:
            try:
                c = comp.compile(commons[k], caddr["sub " + k], caddr, last="ret")
            except ScriptError:
                c = b"\0"
            code += c.ljust(sizes[k], b"\0")
        for e, (src, before) in zip(evs, srcs):
            try:
                c = comp.compile(src, code_at + len(code), caddr)
            except ScriptError as ex:
                ln = ex.line - before if ex.line > before else ex.line
                self.problem("%s, event '%s'" % (where, e.get("name", e.get("id"))),
                             ex.msg + (" (line %d)" % ln if ex.line > before else " (in what a quest adds)"))
                c = b"\0"
            once = self.names.flag("__once_%d_%d" % (idx, e["id"])) if e.get("once") else 255
            trig = TRIGGERS.index(e.get("trigger", "step")) if e.get("trigger", "step") in TRIGGERS else 0
            a = code_at + len(code)
            table += bytes([int(e["x"]), int(e["y"]), trig, once, a & 0xFF, a >> 8])
            code += c
        # the monsters this map's fights use
        mon_at = code_at + len(code)
        for g in self.names.local:
            code += self.monster_record(pr.monsters[g])
        self.names.local = None
        head[4], head[5] = mon_at & 0xFF, mon_at >> 8
        head[42], head[43] = sq_at & 0xFF, sq_at >> 8
        head[44], head[45] = ev_at & 0xFF, ev_at >> 8
        head[46] = len(evs)
        data = bytes(head) + bytes(squares) + bytes(table) + bytes(code)
        if len(data) > LIMITS["MAP"]:
            self.problem(where, "the map and its events take %d bytes; a map holds at most %d - move some events to another map or shorten texts" % (len(data), LIMITS["MAP"]))
        self.files["MAP%02d" % idx] = prg(MAPBASE, data)

    # ---------------------------------------------------------------- output
    def reu_boot(self, order=None, screen_at=None, tape=False):
        """The REU start (file REU), for the disk and ARC builds: the same game, with a RAM
        Expansion Unit keeping copies of its files (engine/reuboot.s).  Not on the cartridge:
        an EasyFlash and an REU can't share the expansion port."""
        from .asm6502 import Assembler
        files = self.files
        names = order or sorted(files)             # (1541 disks: each disk's files together)
        sym = self.symbols
        base = {"FNAME": sym["fname"], "FNLEN": sym["fnlen"], "LDF": sym["loadfile"],
                "LDFDISK": sym["ldf_disk"], "START": sym["start"], "DIRN": len(names), "TAPE": 1 if tape else 0}
        path = os.path.join(os.path.dirname(ENGINE), "reuboot.s")
        probe = dict(base, IMG1=0x900, IMG1N=1, IMG2=0x900, IMG2N=1, IMG3=0x900, IMG3N=1,
                     LASTIMG=0x900, LASTN=1, RDIR=0x900)
        a = Assembler(probe)
        a.assemble_file(path, 0x0801)
        pieces = [("IMG1", 0x0200, a.symbols["part1_end"]), ("IMG2", 0x02A7, a.symbols["part2_end"]),
                  ("IMG3", 0x0118, a.symbols["part3_end"]), ("LASTIMG", 0xC000, a.symbols["last_end"])]
        at = a.symbols["boot_end"]
        place = {}
        for nm, lo, hi in pieces:
            place[nm] = (at, lo, hi)
            at += hi - lo
        rdir = at
        a = Assembler(dict(base, RDIR=rdir, **{nm: p[0] for nm, p in place.items()},
                           **{nm[:-3] + "N" if nm == "LASTIMG" else nm + "N": p[2] - p[1] for nm, p in place.items()}))
        a.assemble_file(path, 0x0801)
        mem = a.mem
        out = bytearray(mem.get(k, 0) for k in range(0x0801, a.symbols["boot_end"]))
        for nm, (dst, lo, hi) in place.items():
            out += bytes(mem.get(k, 0) for k in range(lo, hi))
        d = bytearray()
        for n in names:                        # name[16] cached REU address[3] length[2] -[2]
            d += n.encode("latin-1")[:16].ljust(16, b"\0") + bytes(8)
        out += d + bytes(24)
        if 0x0801 + len(out) > (screen_at or 0x8000):
            raise BuildError(["too many files for the REU start's directory"])
        big = [n for n in names if len(files[n]) - 2 > 0x5000]
        if big:                                # ("load everything now" reads each to $8000-$CFFF)
            raise BuildError(["%s is too big for the REU start (20K at most)" % ", ".join(big)])
        return prg(0x0801, bytes(out))

    def char_record(self, c):
        """A character from the studio (the party's, an NPC's) -> (32-byte record, charisma,
        intelligence, the experience's third byte)."""
        r = bytearray(32)
        r[0:10] = screen_codes(c["name"].ljust(10)[:10])
        cls = CLASSES.index(c.get("class", "fighter")) if c.get("class", "fighter") in CLASSES else 0
        lvl = max(1, min(255, int(c.get("level", 1))))
        hp = max(1, int(c.get("hp", 8)))
        r[10], r[11], r[12], r[13], r[14] = cls, lvl, hp, hp, 0
        r[15], r[16], r[17] = int(c.get("str", 12)), int(c.get("dex", 12)), int(c.get("con", 12))
        r[18] = max(1, 21 - lvl if cls == 0 else 20 - (lvl - 1) // 2)
        r[19] = 10
        for k, key in enumerate(("weapon", "armour", "shield")):
            nm = c.get(key) or ""
            if nm:
                try:
                    r[20 + k] = self.names.item(nm)
                except KeyError:
                    self.problem("character %s" % c["name"], "no item called %r" % nm)
        xp = max(int(c.get("xp", 0) or 0), xp_for_level(lvl))     # (at least what their level took)
        xp = min(xp, 0xFFFFFF)
        r[23], r[24] = xp & 0xFF, (xp >> 8) & 0xFF
        icon = c.get("icon") or CLASSES[cls]
        if icon not in self.icons:
            self.problem("character %s" % c["name"], "no icon called %r" % icon)
        r[25] = self.icons.get(icon, 0)
        r[26] = max(1, min(12, int(c.get("move", 3) or 3)))
        return (r, max(3, min(18, int(c.get("cha", 10)))), max(3, min(18, int(c.get("int", 10)))), xp >> 16)

    def caster_mem(self, c, book):
        """The spells a caster starts with memorised: each of their book's spells in turn (cheapest
        first) while they fit their level's slots; None if the book's magic isn't one of ours."""
        from . import magic as MG
        pr = self.pr
        kinds = MG.kinds(pr.doc)
        spells = pr.spells[:MG.MAX_SPELLS]
        kname = (book.get("magic") or "").lower()
        k = next((n for n, kd in enumerate(kinds) if kd.get("name", "").lower() == kname), None)
        if k is None:
            return None
        inbook = {n.lower() for n in book.get("spells", [])}
        room = MG.point_table(kinds[k])[min(12, max(1, int(c.get("level", 1)))) - 1]
        ids = sorted((n + 1 for n, sp in enumerate(spells)
                      if (sp.get("kind") or "").lower() == kname and sp["name"].lower() in inbook),
                     key=lambda n: (int(spells[n - 1].get("level", 1)), n))
        mem, took = [], 0
        added = True
        while added and len(mem) < MG.MAX_MEM:
            added = False
            for n in ids:
                c_ = MG.cost(spells[n - 1].get("level", 1), n in mem)
                if took + c_ <= room and len(mem) < MG.MAX_MEM:
                    mem.append(n)
                    took += c_
                    added = True
        return mem

    def npc_files(self):
        """NPCA..NPCP: the studio's NPCs and hirelings, each the character's arrays in the engine's
        order (tavern.s arr_lo): record 32, purse 6, notes 6, pack 8, uses 8, load 4, fed 1, mem 16,
        ready 2, book 5, hunger 1, id 2 ($FF + their number), afflictions 1, charisma 1, intelligence 1."""
        from . import magic as MG
        pr = self.pr
        for k, c in enumerate(pr.doc.get("npcs", [])[:16]):
            who = "NPC %s" % c.get("name", "")
            r, cha, intl, xp3 = self.char_record(c)
            purse = bytearray(6)
            for kind, n in enumerate(M.coins(int(c.get("money_d", 0) or 0))):
                n = min(65535, n)
                purse[2 * kind], purse[2 * kind + 1] = n & 0xFF, n >> 8
            pack, uses = bytearray(8), bytearray(8)
            items, book = [], None
            if c.get("spellbook"):
                it = pr.item(c["spellbook"])
                if not it or it.get("type") != "book":
                    self.problem(who, "%r is not a spellbook" % c["spellbook"])
                else:
                    items.append(it)
                    book = it
            for nm in c.get("items", []) or []:
                it = pr.item(nm)
                if not it:
                    self.problem(who, "no item called %r" % nm)
                else:
                    items.append(it)
            if len(items) > 8:
                self.problem(who, "carries more than 8 things; the rest are left out")
            for j, it in enumerate(items[:8]):
                pack[j] = self.names.item(it["name"])
                uses[j] = item_meals(it)
            mem, rdy, bk = bytearray(16), bytearray(2), bytearray(5)
            if book:
                bk[:] = MG.book_bits(book.get("spells", []), pr.spells)
                m = self.caster_mem(c, book) or []
                mem[:len(m)] = bytes(m)
                rdy[:] = b"\xff\xff"
            load = bytes([0, 0, 0, xp3])
            data = (bytes(r) + purse + bytes(6) + pack + uses + load + b"\0" + mem + rdy + bk + b"\0"
                    + bytes([k, 0xFF, 0, cha, intl]))
            self.files["NPC" + chr(65 + k)] = prg(0xA000, data)
        if len(pr.doc.get("npcs", [])) > 16:
            self.problem("NPCs", "at most 16 NPCs and hirelings; the rest are left out")

    def tavern_kinds(self):
        """[(tavern id, kind)]: 0 an ordinary tavern, 1 transfer out, 2 transfer in and out (where
        an adventure says it both ways, the more open); the win tavern is at least out."""
        from .script import find_taverns
        out = []
        for tid, t in find_taverns(self.pr).items():
            out.append([tid, max([pl[5] for pl in t["places"]] + [0])])
        w = getattr(self, "win_tavern", None)
        if w:
            for t in out:
                if t[0] == w:
                    t[1] = max(t[1], 1)
                    break
            else:
                out.append([w, 1])
        return [tuple(t) for t in out][:31]

    @staticmethod
    def _asm_text(t):
        """Text for the helper programs' .text: capitals, no quotes."""
        return re.sub(r"[^A-Z0-9 .,!?:;()/-]", "", (t or "").upper())

    def restart_prg(self, cart=False):
        """RESTART (the disk and the ARC): clears what the player picks of what this adventure
        keeps on its drive between plays (tools/restart.s), and none of other adventures'."""
        from .asm6502 import Assembler
        tools = os.path.join(os.path.dirname(ENGINE), "tools")
        aid = self.pr.adventure_id().upper()
        w = getattr(self, "win_tavern", None)
        tavs = [t for t, k in self.tavern_kinds() if t != w]
        src = open(os.path.join(tools, "restart.s")).read()
        src += '\ntitle:  .text "%s"\n        .byte 0\n' % self._asm_text(self.pr.doc.get("title", ""))[:30]
        src += "advid:  .byte %s\n" % ", ".join("$" + aid[i:i + 2] for i in range(0, 8, 2))
        src += 'hexid:  .text "%s"\n        .byte 0\n' % aid
        src += "ntav:   .byte %d\ntavs:\n" % len(tavs)
        for t in tavs:
            src += '        .text "%s"\n        .byte 0\n' % t
        src += ("winn:   .text \"%s\"\n        .byte 0\n" % w) if w else "winn:   .byte 0\n"
        src += "oncart: .byte %d\n" % (1 if cart else 0)
        return self._tool_prg(src, "restart.s")

    @staticmethod
    def _tool_prg(src, name):
        from .asm6502 import Assembler
        tools = os.path.join(os.path.dirname(ENGINE), "tools")
        src = src.replace('.include "lib.s"', open(os.path.join(tools, "lib.s")).read())
        a = Assembler(None)
        a.assemble_text(src, 0x0801, name)
        hi = max(a.mem)
        return prg(0x0801, bytes(a.mem.get(k, 0) for k in range(0x0801, hi + 1)))

    def tavxfer(self):
        """TAVXFER, for XFER on a CMD drive: the adventure's id, title and its taverns with
        their kinds.  id[4] title[16] n, then n x (kind, name[15] with 0s after it)."""
        d = bytearray(bytes.fromhex(self.pr.adventure_id()))
        d += self._asm_text(self.pr.doc.get("title", "")).encode("ascii")[:16].ljust(16, b" ")
        tk = self.tavern_kinds()
        d.append(len(tk))
        for t, k in tk:
            d += bytes([k]) + t.encode("ascii")[:14].ljust(15, b"\0")
        return prg(0xC000, bytes(d))

    def write(self, out_dir):
        """Every release from the compiled files: the folder, the .d81 (or a set), the zip, the
        CMD HD ARC, the 1541 and 1571 disk sets, and the EasyFlash's fit.  Each is made on its
        own: one that fails is reported (result["failed"]) and the others are still made."""
        files = self.build() if not self.files else self.files
        files = dict(files)
        failed = {}
        title = self.pr.doc.get("title", "ADVENTURE")
        base = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_") or "adventure"

        def attempt(what, fn, default=None):
            try:
                return fn()
            except BuildError as ex:
                failed[what] = "; ".join(ex.problems)
            except Exception as ex:                     # (a fault in the studio: still only this one)
                failed[what] = "%s: %s" % (type(ex).__name__, ex)
            self.log("NO %s: %s" % (what.upper(), failed[what]))
            return default

        # last time's releases go first, so one that fails now leaves nothing old behind
        os.makedirs(out_dir, exist_ok=True)
        for f in os.listdir(out_dir):
            if f.lower().endswith((".d64", ".d71", ".d81", ".arc", ".tap")) or f in ("XFER", base + "_files.zip"):
                os.remove(os.path.join(out_dir, f))
        for d in ("disk1541", "disk1571", "disk1581"):
            if os.path.isdir(os.path.join(out_dir, d)):
                shutil.rmtree(os.path.join(out_dir, d))
        self.disk1541_folders, self.disk1571_folders, self.disk1581_folders = [], [], []
        # the programs beside the game (each on its own as well)
        for k, fn in (("REU", self.reu_boot), ("RESTART", self.restart_prg), ("TAVXFER", self.tavxfer)):
            v = attempt(k + " program", fn)
            if v is not None:
                files[k] = v
        order = (["GAME"] + (["REU"] if "REU" in files else []) +
                 sorted(k for k in files if k not in ("GAME", "REU")))

        def folder_():
            disk = os.path.join(out_dir, "disk")
            os.makedirs(disk, exist_ok=True)
            for f in os.listdir(disk):
                os.remove(os.path.join(disk, f))
            for name, data in files.items():
                open(os.path.join(disk, name), "wb").write(data)
            return disk
        disk = attempt("folder of files", folder_)

        d81s = attempt("1581 disk", lambda: self.write_1581(out_dir, files, base, title), [])

        def zip_():
            z = os.path.join(out_dir, base + "_files.zip")
            with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
                for k in order:
                    zf.writestr(k.lower() + ".prg", files[k])
            return z
        z = attempt("zip", zip_)

        from . import arc250
        folder = arc250.petscii_name(title)

        def arc_():                     # the CMD HD package: an ARC 2.50 archive that unpacks into its own directory
            arcname = (re.sub(r"[^A-Za-z0-9]+", "", title).upper() or "GAME")[:12]   # + ".ARC": a 16-letter CBM name
            arc = os.path.join(out_dir, arcname + ".ARC")
            xf = self._tool_prg(open(os.path.join(os.path.dirname(ENGINE), "tools", "xfer.s")).read(), "xfer.s")
            data = arc250.make_archive([(k, files[k]) for k in order] + [("XFER", xf)], folder)
            open(arc, "wb").write(data)                        # (written only once it's all made)
            open(os.path.join(out_dir, "XFER"), "wb").write(xf)     # (for CMD drives: in the ARC)
            return arc
        arc = attempt("CMD HD archive", arc_)
        size = sum(len(v) for v in files.values())
        self.log("%d files, %d KB" % (len(files), size // 1024))
        d64s = attempt("1541 disks", lambda: self.write_set(out_dir, files, base, title, "1541"), [])
        d71s = attempt("1571 disks", lambda: self.write_set(out_dir, files, base, title, "1571"), [])
        taps = attempt("datasette tape", lambda: self.write_tape(out_dir, files, base, title), [])

        def ef_():
            from . import easyflash as EF
            used, cap, n, nmax = EF.fit(files)
            note = "EasyFlash: %d KB of %d KB (%d%%), %d of %d files" % (used // 1024, cap // 1024,
                                                                       100 * used // cap, n, nmax)
            if used > cap or n > nmax:
                note = "TOO BIG FOR AN EASYFLASH: " + note
            elif used > cap * 9 // 10:
                note = "NEARLY FULL - " + note
            return note, used <= cap and n <= nmax
        ef_note, ef_fits = attempt("EasyFlash check", ef_, ("EasyFlash: not checked", False))
        return {"disk": disk, "d81": d81s[0] if d81s else None, "d81s": d81s,
                "disks1581": self.disk1581_folders, "d64": d64s, "disks1541": self.disk1541_folders,
                "d71": d71s, "disks1571": self.disk1571_folders, "tap": taps,
                "tape": getattr(self, "tape_info", None), "zip": z, "arc": arc, "folder": folder,
                "files": len(files), "bytes": size, "easyflash": ef_note, "ef_fits": ef_fits,
                "failed": failed}

    # ---------------------------------------------------------------- 1541 disks
    BOOT_ONLY = ("BOOT", "GAME", "SPLASH", "SPLASHB", "REU", "RESTART", "TAVXFER")
    START_ONLY = ("GAME2", "GAME3", "GAME4", "GAME5", "GAME6", "GAME7", "FONT", "ITEMS", "SPELLS")
    RUNTIME = ("TAV", "TAV2", "ICONS", "TILES", "SPX", "WAGES", "STONES", "PAWNS", "START", "TAVSTART",
               "TAVERNS", "TAVWIN")                 # (loaded while playing: on every disk, if they fit)

    def disks_1541(self, files, cap=None, entries=None, reserve=True):
        """Spread the files over 1541 disks (or 1581 disks: cap and entries, their blocks and
        directory) -> [[names on disk 1], [disk 2], ...].
        Disk 1: every file that isn't a map's own (the engine's, the start, the taverns') and room
        for what the game writes; then the maps, nearest the start first, each with its wall set,
        backdrop and pictures, on the first disk they fit on with the maps before them; each
        other disk also gets the engine's files that fit (fewer swaps: a tavern, a spell, a save
        game's loading).  BuildError if it can't be done."""
        from .d64 import blocks, CAPACITY, DIR_ENTRIES
        CAPACITY = cap or getattr(self, "d64_capacity", CAPACITY)   # (tests: smaller disks, more of them)
        DIR_ENTRIES = entries or DIR_ENTRIES
        pr = self.pr
        maps = list(pr.maps)
        idx = {n: i for i, n in enumerate(maps)}
        uses = self.names.uses
        own = {}                                  # map number -> its own files
        for name, m in pr.maps.items():
            i = idx[name]
            fs = ["MAP%02d" % i]             # (in the order the engine loads them: map, backdrop, walls)
            if m.get("type", "dungeon") == "dungeon":
                ws = m.get("wallset", "stone")
                b = self.backs.get((m.get("backdrop"), ws)) if m.get("backdrop") else None
                if b is not None and "BACK%02d" % b in files:
                    fs.append("BACK%02d" % b)
                if ws in self.walls and "WALL%02d" % self.walls[ws] in files:
                    fs.append("WALL%02d" % self.walls[ws])
            for kind, n in sorted(uses.get(name, ())):
                if kind == "PIC" and "PIC%02d" % n in files:
                    fs.append("PIC%02d" % n)
            own[i] = fs
        # pictures shown away from a map's events (the title, the start tavern, shops): disk 1's
        glob_pics = set()
        st = pr.doc.get("start", {}) or {}
        for k in [pr.doc.get("title_picture", "title"), st.get("tavern_picture")] + \
                 [sh.get("picture") for sh in pr.doc.get("shops", [])]:
            if k and k.lower() in self.names.pics:
                glob_pics.add("PIC%02d" % self.names.pics[k.lower()])
        numbered = re.compile(r"^(MAP|WALL|BACK|PIC)\d\d$")
        mapart = {f for fs in own.values() for f in fs}
        engine = [k for k in files if not numbered.match(k) and k not in self.BOOT_ONLY]
        engine += sorted(glob_pics)
        runtime = [k for k in self.RUNTIME if k in files]
        runtime += [k for k in engine if k not in runtime and k not in self.START_ONLY]
        res_blocks, res_entries = self.write_reserve() if reserve else (0, 0)   # (what the game writes, on disk 1)
        disks = [{"names": [], "blocks": 0}]

        def add(d, k):
            if k not in d["names"]:
                d["names"].append(k)
                d["blocks"] += blocks(files[k])

        def room(d, ks, extra_b=0, extra_e=0):
            new = [k for k in dict.fromkeys(ks) if k not in d["names"]]
            return (d["blocks"] + sum(blocks(files[k]) for k in new) + extra_b + 1 <= CAPACITY and
                    len(d["names"]) + len(new) + extra_e + 1 <= DIR_ENTRIES)   # (+1: its file DISKn)
        d1 = disks[0]
        for k in ["BOOT"] + [k for k in self.BOOT_ONLY if k in files] + engine:
            add(d1, k)
        d1["reserve"] = (res_blocks, res_entries)
        if not room(d1, [], res_blocks, res_entries):
            raise BuildError(["the engine's files and room for saved games, the graveyard and the "
                              "taverns don't fit on one disk (%d blocks)" % (d1["blocks"] + res_blocks)])
        # the maps, nearest the start first (next maps and the maps their events go to)
        smap = (st.get("map") or maps[0]).strip().lower()
        start = next((i for n, i in idx.items() if n.lower() == smap), 0)
        links = {i: [] for i in own}
        for name, m in pr.maps.items():
            for d_ in "NESW":
                t = (m.get("neighbours", {}) or {}).get(d_)
                if t and t.lower() in self.names.maps:
                    links[idx[name]].append(self.names.maps[t.lower()])
            links[idx[name]] += sorted(n for kind, n in uses.get(name, ()) if kind == "MAP")
        order, seen = [], set()
        for root in [start] + sorted(own):
            q = [root]
            while q:
                i = q.pop(0)
                if i in seen:
                    continue
                seen.add(i)
                order.append(i)
                q += links.get(i, [])
        for i in order:
            fs = own[i]
            for d in disks:
                rb, re_ = d.get("reserve", (0, 0))
                if room(d, fs, rb, re_):
                    break
            else:
                d = {"names": [], "blocks": 0}
                if room(d, runtime + fs):                 # the files loaded while playing first
                    for k in runtime:
                        add(d, k)
                elif not room(d, fs):
                    raise BuildError(["map %s, with its wall set, backdrop and pictures, takes %d blocks: "
                                      "more than a disk holds" % (maps[i], sum(blocks(files[k]) for k in fs))])
                disks.append(d)
            for k in fs:
                add(d, k)
        # numbered files no map's events name (on the first disk with room)
        for k in sorted(files):
            if numbered.match(k) and k not in mapart and k not in glob_pics:
                for d in disks:
                    rb, re_ = d.get("reserve", (0, 0))
                    if room(d, [k], rb, re_):
                        add(d, k)
                        break
                else:
                    raise BuildError(["%s doesn't fit on the disks" % k])
        # the files loaded while playing on each other disk, as many as fit (the most used first)
        for d in disks[1:]:
            for k in runtime:
                if room(d, [k]):
                    add(d, k)
        if len(disks) > 8:
            raise BuildError(["the adventure needs %d disks: 8 at most" % len(disks)])
        return [d["names"] for d in disks]

    def boot_1541(self, disks, files, m1571=False):
        """BOOT: the 1541 start (engine/boot1541.s) with this set of disks' tables."""
        from .asm6502 import Assembler
        aid = self.pr.adventure_id().upper()
        mname = "DISK1-" + aid
        mapd = {}
        for d, names in enumerate(disks):
            for k in names:
                if re.match(r"^MAP\d\d$", k):
                    mapd[int(k[3:])] = d + 1
        nmap = max(mapd) + 1 if mapd else 0
        src = open(os.path.join(os.path.dirname(ENGINE), "boot1541.s")).read()
        src += "mexp:   .byte %s, 0\n" % ", ".join("$" + aid[i:i + 2] for i in range(0, 8, 2))
        src += 'mname:  .text "%s"\n' % mname
        src += "pfx:\n"
        for p in ("MAP", "WALL", "BACK", "PIC"):
            src += '        .byte %d\n        .text "%s"\n' % (len(p), p.ljust(4, "_"))
        src += "        .byte 0\ntab_MAP:\n"
        if nmap:
            src += "        .byte %s\n" % ", ".join(str(mapd.get(i, 1)) for i in range(nmap))
        src += "hook_end:\n        .assert hook_end <= $0800, \"the 1541 start's resident part is too big\"\n"
        a = Assembler({"NDISK": len(disks), "MNAMEN": len(mname), "NMAP": nmap, "M1571": 1 if m1571 else 0,
                       "LASTWALL": self.symbols["lastwall"], "LASTBACK": self.symbols["lastback"]})
        a.assemble_text(src, 0x0801, "boot1541.s")
        mem = a.mem
        out = bytes(mem.get(k, 0) for k in range(0x0801, a.symbols["boot_end"]))
        out += bytes(mem.get(k, 0) for k in range(0x0400, a.symbols["hook_end"]))
        self.boot1541_symbols = a.symbols
        return prg(0x0801, out)

    def write_set(self, out_dir, files, base, title, kind="1541", disks=None):
        """The adventure on a set of disks: base_1.d64 ... (kind "1541") or base_1.d81 ...
        ("1581"), BOOT on disk 1 asking for the others; and a folder of each disk's files
        (disk1541/N, disk1581/N) for an emulator that takes folders.  -> [paths]"""
        from .d64 import make_d64, make_d71, CAPACITY71, DIR_ENTRIES as E71
        from .d81 import make_d81, CAPACITY as C81, DIR_ENTRIES as E81
        ext, make = {"1541": (".d64", make_d64), "1571": (".d71", make_d71), "1581": (".d81", make_d81)}[kind]
        files = dict(files)
        files.pop("TAVXFER", None)                 # (XFER is for CMD drives)
        files["BOOT"] = b"\x01\x08"                 # (its size: about the same - made below)
        m71 = kind == "1571"
        files["BOOT"] = self.boot_1541([["BOOT"]], files, m71)
        if disks is None:
            disks = (self.disks_1541(files) if kind == "1541" else
                     self.disks_1541(files, getattr(self, "d71_capacity", CAPACITY71), E71) if m71 else
                     self.disks_1541(files, getattr(self, "d81_capacity", C81), E81))
        files["BOOT"] = self.boot_1541(disks, files, m71)
        order = [k for d in disks for k in d]
        try:                                        # (without it, BOOT starts GAME itself)
            files["REU"] = self.reu_boot(order=list(dict.fromkeys(k for k in order if k in self.files)),
                                         screen_at=0x3C00)
        except Exception as ex:
            files.pop("REU", None)
            disks = [[k for k in d if k != "REU"] for d in disks]
            self.log("%s disks without the REU start: %s" % (kind, ex))
        aid = self.pr.adventure_id().upper()
        for p in os.listdir(out_dir):
            if p.lower().endswith(ext):
                os.remove(os.path.join(out_dir, p))
        fold = os.path.join(out_dir, "disk" + kind)
        if os.path.isdir(fold):
            shutil.rmtree(fold)
        paths, folders = [], []
        try:
            self._write_disks(disks, files, aid, title, base, ext, make, fold, paths, folders, kind)
        except Exception:                           # (half a set is no set: nothing of it is left)
            for p in paths:
                if os.path.exists(p):
                    os.remove(p)
            if os.path.isdir(fold):
                shutil.rmtree(fold)
            raise
        setattr(self, "disk%s_folders" % kind, folders)
        return paths

    def _write_disks(self, disks, files, aid, title, base, ext, make, fold, paths, folders, kind):
        for n, names in enumerate(disks, 1):
            mk = "DISK%d-%s" % (n, aid)
            fl = [(k, files[k]) for k in names] + [(mk, prg(0x0400, bytes.fromhex(aid) + bytes([n])))]
            nm = ("%s %d" % (title.upper()[:14].rstrip(), n))[:16] if len(disks) > 1 else title.upper()[:16]
            path = os.path.join(os.path.dirname(fold), "%s_%d%s" % (base, n, ext) if len(disks) > 1 else base + ext)
            paths.append(path)
            free = make(path, fl, nm, "A%d" % n)
            sub = os.path.join(fold, str(n))
            os.makedirs(sub)
            folders.append(sub)
            for k, v in fl:
                open(os.path.join(sub, k), "wb").write(v)
            self.log("%s disk %d of %d: %d files, %d blocks free" % (kind, n, len(disks), len(fl), free))

    def write_1581(self, out_dir, files, base, title):
        """The .d81: one disk (GAME and REU first, as always) when the files fit with room for
        what the game writes; otherwise a set of 1581 disks, as the 1541's.  -> [paths]"""
        from .d81 import make_d81, CAPACITY, DIR_ENTRIES
        from .d64 import blocks
        cap = getattr(self, "d81_capacity", CAPACITY)
        res_b, res_e = self.write_reserve()
        need = sum(blocks(v) for v in files.values())
        self.disk1581_folders = []
        if need + res_b <= cap and len(files) + res_e <= DIR_ENTRIES:
            d81 = os.path.join(out_dir, base + ".d81")
            order = ["GAME"] + (["REU"] if "REU" in files else []) + sorted(k for k in files if k not in ("GAME", "REU"))
            make_d81(d81, [(k, files[k]) for k in order], title[:16], "AS")
            return [d81]
        self.log("the adventure (%d blocks, %d files, and room for saved games) is too big for one "
                 "1581 disk: a set of them" % (need, len(files)))
        return self.write_set(out_dir, files, base, title, "1581")

    def write_reserve(self):
        """Blocks and directory entries kept free on disk 1 for what the game writes: two saved
        games, the graveyard, ten places in each tavern (at most 120)."""
        from .d64 import blocks
        ntav = len(self.tavern_kinds()) + (1 if self.pr.doc.get("start", {}).get("tavern") else 0)
        sg = blocks(bytes(1024)) + blocks(bytes(64 * 24)) + blocks(bytes(0x4f0)) + 2
        return (2 * sg + 1 + 2 + 20 + min(120, 10 * max(1, ntav)),
                2 * 4 + 1 + 1 + 20 + min(100, 10 * max(1, ntav)))

    def write_1541(self, out_dir, files, base, title):
        return self.write_set(out_dir, files, base, title, "1541")

    # ---------------------------------------------------------------- the datasette
    TAPE_FIRST = ("SPLASH", "SPLASHB", "GAME2", "GAME3", "GAME4", "GAME5", "SPELLS", "GAME6", "GAME7", "SPX",
                  "FONT", "ITEMS", "TILES", "TAV", "START")      # (the order the game first loads them)
    TAPE_NEXT = ("PAWNS", "TAVSTART", "TAVERNS")
    TAPE_CBUF = 0xCA30          # the KERNAL's cassette buffer on a tape: in the overlays' room (192 + a
                                # marker's name 16, to $CB00; a marker's byte at $CA24)

    def char_max(self):
        """The longest a character's file can be in this adventure (tavern.s's export): 102 bytes,
        then each kind of magic, spell and item they could carry, 25 bytes each, with a count."""
        from . import magic as MG
        kinds = len(self.pr.doc.get("magic", [])[:MG.MAX_KINDS])
        return 102 + 1 + 25 * kinds + 1 + 25 * min(MG.MAX_SPELLS, len(self.pr.spells)) + \
            1 + 25 * min(11, len(self.pr.items))

    def save_tape(self):
        """The save tape, in its order: [(name, size, kind)] (kind 1: the shelves' first contents),
        and the full size of each of the 9 kinds of file on it (boottape.s's classify)."""
        aid = self.pr.adventure_id().upper()
        cm = self.char_max()
        gsz = 2 + 20 * 14
        sizes = [1024, 64 * 24, 0x4F0, 96, 1, 96, gsz, cm, cm]
        out = []
        for n in (1, 2):                          # (each saved game: the state first, as saveload does)
            out += [("S%s%d" % (aid, n), 1024, 0), ("S%s%dP" % (aid, n), 96, 0),
                    ("S%s%dS" % (aid, n), 0x4F0, 0), ("S%s%dI" % (aid, n), 64 * 24, 0)]
        out += [("D" + aid, 1, 0), ("PW" + aid, 96, 1), ("GY" + aid, gsz, 0)]
        out += [("G%s%02d" % (aid, k), cm, 0) for k in range(20)]
        for tid, _ in self.tavern_kinds():
            out += [("T%s%d" % (tid, k), cm, 0) for k in range(10)]
        return out, sizes

    def boot_tape(self, tapes, files):
        """BOOT for the game tape (engine/boottape.s) with this adventure's tables."""
        from .asm6502 import Assembler
        aid = self.pr.adventure_id().upper()
        stab, sizes = self.save_tape()
        mapt = {}
        for t, names in enumerate(tapes):
            for k in names:
                if re.match(r"^MAP\d\d$", k):
                    mapt.setdefault(int(k[3:]), t + 1)
        nmap = max(mapt) + 1 if mapt and len(tapes) > 1 else 0
        src = open(os.path.join(os.path.dirname(ENGINE), "boottape.s")).read()
        pw = (files.get("PAWNS") or bytes(98))[2:98].ljust(96, b"\0")
        boot = "pwdef:  .byte %s\nstab:\n" % ", ".join(str(b) for b in pw)
        for name, size, kind in stab:
            boot += '        .byte %d\n        .text "%s"\n        .word %d\n        .byte %d\n' % (len(name), name, size, kind)
        boot += "        .byte 0\n"
        src = src.replace("boot_end:\n", boot + "boot_end:\n", 1)
        src += 'hexid:  .text "%s"\n' % aid
        src += "sizes:  .word %s\n" % ", ".join(str(v) for v in sizes)
        src += "tab_MAP:\n"
        if nmap:
            src += "        .byte %s\n" % ", ".join(str(mapt.get(i, 1)) for i in range(nmap))
        src += "hook_end:\n        .assert hook_end <= $0800, \"the tape start's resident part is too big\"\n"
        a = Assembler({"NTAPE": len(tapes), "NMAP": nmap, "CBUFAT": self.TAPE_CBUF, "PWDEFN": 96,
                       "FNAME": self.symbols["fname"], "FNLEN": self.symbols["fnlen"]})
        a.assemble_text(src, 0x0801, "boottape.s")
        mem = a.mem
        out = bytearray(mem.get(k, 0) for k in range(0x0801, a.symbols["boot_end"]))
        c0, cn = a.symbols["chain0"], a.symbols["CHAINN"]     # (assembled for $0340, kept in BOOT)
        out[c0 - 0x0801:c0 - 0x0801 + cn] = bytes(mem.get(0x0340 + k, 0) for k in range(cn))
        out += bytes(mem.get(k, 0) for k in range(0x0400, a.symbols["hook_end"]))
        self.boottape_symbols = a.symbols
        return prg(0x0801, out)

    def write_tape(self, out_dir, files, base, title):
        """The datasette release: the game tape (NAME.tap, or NAME_1.tap ... when the adventure's
        tape length is reached), BOOT recorded the KERNAL's way and the rest in the turbo; the
        save tape is the player's own blank tape, made by BOOT.  -> [paths]"""
        from . import tape as T
        from .d64 import blocks
        tav = len(files["TAV"]) - 2
        if 0xB200 + tav > self.TAPE_CBUF - 12:
            raise BuildError(["the TAV overlay leaves no room for the cassette buffer (tape)"])
        files = dict(files)
        for k in ("RESTART", "TAVXFER", "REU"):
            files.pop(k, None)
        g = bytearray(files["GAME"])               # (no drive error channel to read on a tape)
        g[self.symbols["ec_on"] - 0x0801 + 2] = 0
        files["GAME"] = bytes(g)
        files["BOOT"] = self.boot_tape([list(files)], files)
        files["REU"] = files["GAME"]               # (sizes, for now)
        minutes = float(self.pr.doc.get("tape_minutes", 0) or 0)
        st = self.pr.doc.get("start", {}) or {}
        tp = (self.pr.doc.get("title_picture", "title") or "").lower()
        title_pic = ["PIC%02d" % self.names.pics[tp]] if tp in self.names.pics else []

        def order(names, first):
            if not first:
                return [k for k in names if k != "BOOT"]
            head = ["REU", "GAME"] + [k for k in self.TAPE_FIRST if k in names] + \
                [k for k in title_pic if k in names] + [k for k in self.TAPE_NEXT if k in names]
            return head + [k for k in names if k not in head and k != "BOOT"]
        cap = None
        if minutes > 0:
            rate = T.turbo_bytes_per_second()
            cap = int(minutes * 60 * rate / 254 * 0.9)
        def untape_scratch(boot_sym):
            """TAV and TAV2 for the tape: savefile's scratch is nothing (a place is recorded over),
            and scratch itself records an empty file over the place (boottape.s's tscratch)."""
            for k in ("TAV", "TAV2"):
                ov = bytearray(self.files[k])
                sc, sf = self.symbols[k.lower() + "_scratch"], self.symbols[k.lower() + "_savefile"]
                o = sf - 0xB200 + 2
                j = bytes([0x20, sc & 255, sc >> 8])
                at = ov.find(j, o, o + 24)
                if at < 0:
                    raise BuildError(["%s: savefile's scratch not found (tape)" % k])
                ov[at] = 0x2C
                tsc = boot_sym["tscratch"]
                ov[sc - 0xB200 + 2:sc - 0xB200 + 5] = bytes([0x4C, tsc & 255, tsc >> 8])
                files[k] = bytes(ov)
        for _ in range(40):
            tapes = self.disks_1541(files, cap or 10 ** 9, 100000, reserve=False)   # (the maps' order)
            tapes = [order(names, i == 0) for i, names in enumerate(tapes)]
            files["BOOT"] = self.boot_tape(tapes, files)
            untape_scratch(self.boottape_symbols)
            rdir = list(dict.fromkeys(k for names in tapes for k in names if k in self.files and k != "REU"))
            files["REU"] = self.reu_boot(order=rdir, screen_at=0x3C00, tape=True)
            recs = []
            for i, names in enumerate(tapes):
                t = T.Tape()
                if i == 0:
                    t.rom_file("BOOT", files["BOOT"])
                for k in names:
                    t.turbo_file(k, files[k])
                t.turbo_end()
                recs.append(t)
            long_ = [t.seconds() for t in recs if minutes > 0 and t.seconds() > minutes * 60]
            if not long_:
                break
            cap = int(cap * 0.93)
            if cap < 50:
                raise BuildError(["a %g-minute tape side is too short for the game's first files" % minutes])
        else:
            raise BuildError(["the game doesn't go onto %g-minute tape sides" % minutes])
        paths = []
        for i, t in enumerate(recs, 1):
            path = os.path.join(out_dir, "%s_%d.tap" % (base, i) if len(recs) > 1 else base + ".tap")
            t.write(path)
            paths.append(path)
            self.log("game tape %d of %d: %d files, %d:%02d" % (i, len(recs), len(tapes[i - 1]) + (i == 1),
                                                               int(t.seconds()) // 60, int(t.seconds()) % 60))
            if len(recs) > 1:                        # (the tape map: which files are on which tape)
                self.log("    " + " ".join(tapes[i - 1]))
        stab, _ = self.save_tape()
        rec = T.Tape()                              # (as the KERNAL records it: markers and files)
        for name, sz, _ in stab:
            rec.rom_file("_" + name[1:], bytes([0, 0xC0, 0]))
            rec.rom_file(name, bytes([0, 0xC0]) + bytes(sz))
        secs = rec.seconds()
        self.log("save tape (the player's blank tape, made by BOOT): %d files, about %d minutes"
                 % (len(stab), secs // 60))
        self.tape_info = {"taps": paths, "tapes": tapes, "boot": files["BOOT"], "save_tape": stab}
        return paths

    def write_crt(self, out_dir):
        """The EasyFlash cartridge (.crt) -> its path; raises easyflash.TooBig."""
        from . import easyflash as EF
        files = self.build() if not self.files else self.files
        title = self.pr.doc.get("title", "ADVENTURE")
        files = dict(files)
        files["RESTART"] = self.restart_prg(cart=True)      # (R at the drive question)
        crt, info = EF.make_crt(files, title, self.symbols)
        base = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_") or "adventure"
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, base + ".crt")
        open(path, "wb").write(crt)
        self.log("EasyFlash cartridge: %s (%d KB of %d KB, %d banks)" % (path, info["used"] // 1024,
                                                                        info["capacity"] // 1024, info["banks"]))
        info["crt"] = path
        return info


def build(pr, out_dir=None, log=print):
    out_dir = out_dir or pr.p("build")
    b = Builder(pr, log)
    b.build()
    return b.write(out_dir), b
