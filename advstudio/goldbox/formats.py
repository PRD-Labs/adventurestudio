"""
Decoders/encoders for the Gold Box (Krynn engine, C64) data found in the cartridge.
Everything here works on *decompressed* sub-files.
"""
import re

# ============================================================================ 6-bit text
TEXT_CHARS = "@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_ !\"#$%&'()*+,-./0123456789:;<=>?"


def text6_decode(b):
    bits = "".join(f"{x:08b}" for x in b)
    return "".join(TEXT_CHARS[int(bits[i:i + 6], 2)] for i in range(0, len(bits) - 5, 6))


def text6_encode(s):
    s = s.upper()
    vals = []
    for ch in s:
        if ch not in TEXT_CHARS:
            ch = " "
        vals.append(TEXT_CHARS.index(ch))
    bits = "".join(f"{v:06b}" for v in vals)
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


# ============================================================================ GEO maps
DIRS = ("N", "E", "S", "W")


class GeoMap:
    """16x16 level.  Per square: wall face id (0-15) on each side, door bits (0-3) on
    each side and one 'square' byte (zone / backdrop; bit7 = flag)."""
    W = H = 16

    def __init__(self, raw=None):
        raw = raw or bytes(1024)
        self.walls = {d: [[0] * 16 for _ in range(16)] for d in DIRS}
        self.doors = {d: [[0] * 16 for _ in range(16)] for d in DIRS}
        self.square = [[0] * 16 for _ in range(16)]
        for y in range(16):
            for x in range(16):
                i = y * 16 + x
                p0, p1, p2, p3 = raw[i], raw[256 + i], raw[512 + i], raw[768 + i]
                self.walls["N"][y][x], self.walls["E"][y][x] = p0 >> 4, p0 & 15
                self.walls["S"][y][x], self.walls["W"][y][x] = p1 >> 4, p1 & 15
                self.square[y][x] = p2
                for k, d in enumerate(DIRS):
                    self.doors[d][y][x] = (p3 >> (2 * k)) & 3

    def to_bytes(self):
        out = bytearray(1024)
        for y in range(16):
            for x in range(16):
                i = y * 16 + x
                out[i] = (self.walls["N"][y][x] & 15) << 4 | (self.walls["E"][y][x] & 15)
                out[256 + i] = (self.walls["S"][y][x] & 15) << 4 | (self.walls["W"][y][x] & 15)
                out[512 + i] = self.square[y][x] & 255
                out[768 + i] = sum((self.doors[d][y][x] & 3) << (2 * k) for k, d in enumerate(DIRS))
        return bytes(out)

    def to_json(self):
        return {"format": "goldbox-geo-16x16", "walls": self.walls, "doors": self.doors, "square": self.square}

    @classmethod
    def from_json(cls, j):
        m = cls()
        for d in DIRS:
            m.walls[d] = [list(r) for r in j["walls"][d]]
            m.doors[d] = [list(r) for r in j["doors"][d]]
        m.square = [list(r) for r in j["square"]]
        return m

    OPP = {"N": ("S", 0, -1), "S": ("N", 0, 1), "E": ("W", 1, 0), "W": ("E", -1, 0)}

    def set_wall(self, x, y, d, wall, door=None, both=True):
        self.walls[d][y][x] = wall
        if door is not None:
            self.doors[d][y][x] = door
        if both:
            od, dx, dy = self.OPP[d]
            nx, ny = x + dx, y + dy
            if 0 <= nx < 16 and 0 <= ny < 16:
                self.walls[od][ny][nx] = wall
                if door is not None:
                    self.doors[od][ny][nx] = door


# ============================================================================ Monsters
# (offset, length, key, label, kind)  kind: str | u8 | u16 | ac | to_hit | stat
MONSTER_FIELDS = [
    (0x00, 20, "name", "Name", "str"),
    (0x65, 1, "str", "Strength", "u8"),
    (0x6b, 1, "str_pct", "Strength %", "u8"),
    (0x66, 1, "int", "Intelligence", "u8"),
    (0x67, 1, "wis", "Wisdom", "u8"),
    (0x68, 1, "dex", "Dexterity", "u8"),
    (0x69, 1, "con", "Constitution", "u8"),
    (0x6a, 1, "cha", "Charisma", "u8"),
    (0x71, 1, "to_hit", "To hit (d20 vs AC 0)", "to_hit"),
    (0x72, 1, "race", "Race (0 monster, 7 human)", "u8"),
    (0x74, 1, "age", "Age", "u8"),
    (0x76, 1, "hp_max", "Max hit points", "u8"),
    (0x119, 1, "hp", "Current hit points", "u8"),
    (0xe1, 1, "ac", "Armour class", "ac"),
    (0xa0, 1, "hit_dice", "Hit dice / level", "u8"),
    (0x9f, 1, "move", "Movement", "u8"),
    (0x9a, 1, "save_ppd", "Save vs paralysis/poison/death", "u8"),
    (0x9b, 1, "save_rsw", "Save vs rod/staff/wand", "u8"),
    (0x9c, 1, "save_pp", "Save vs petrify/polymorph", "u8"),
    (0x9d, 1, "save_bw", "Save vs breath weapon", "u8"),
    (0x9e, 1, "save_sp", "Save vs spell", "u8"),
    (0xd6, 1, "sex", "Sex (0 male, 1 female)", "u8"),
    (0xd7, 1, "mtype", "Monster type (see below)", "u8"),
    (0xd8, 1, "align", "Alignment (0 LG .. 8 CE)", "u8"),
    (0xd9, 1, "att1_n", "Attack 1: attacks/rnd x2", "u8"),
    (0xda, 1, "att2_n", "Attack 2: attacks/rnd x2", "u8"),
    (0xdb, 1, "att1_dice", "Attack 1: number of dice", "u8"),
    (0xdd, 1, "att1_sides", "Attack 1: dice sides", "u8"),
    (0xdf, 1, "att1_plus", "Attack 1: damage bonus", "s8"),
    (0xdc, 1, "att2_dice", "Attack 2: number of dice", "u8"),
    (0xde, 1, "att2_sides", "Attack 2: dice sides", "u8"),
    (0xe0, 1, "att2_plus", "Attack 2: damage bonus", "s8"),
    (0x99, 1, "flags_99", "Flags $99 (unknown)", "u8"),
    (0xb8, 1, "flags_b8", "Flags $B8 (icon/undead?)", "u8"),
]
# Base (unmodified) stat copies kept in step with the current ones
MONSTER_MIRRORS = {"str": [0x14], "int": [0x15], "wis": [0x16], "dex": [0x17], "con": [0x18], "cha": [0x19],
                   "str_pct": [0x1a], "ac": [0x10f, 0x110], "hp_max": [0xed], "hit_dice": [0xcc]}


# Classic engine (Pool of Radiance): live ability scores at $14, fewer mirrors
CLASSIC_MONSTER_FIELDS = [
    (0x00, 20, "name", "Name", "str"),
    (0x14, 1, "str", "Strength", "u8"),
    (0x1a, 1, "str_pct", "Strength %", "u8"),
    (0x15, 1, "int", "Intelligence", "u8"),
    (0x16, 1, "wis", "Wisdom", "u8"),
    (0x17, 1, "dex", "Dexterity", "u8"),
    (0x18, 1, "con", "Constitution", "u8"),
    (0x19, 1, "cha", "Charisma", "u8"),
    (0x71, 1, "to_hit", "To hit (d20 vs AC 0)", "to_hit"),
    (0x72, 1, "race", "Race (0 monster, 7 human)", "u8"),
    (0x73, 1, "class", "Class (2 ftr 5 MU 6 thief)", "u8"),
    (0x74, 1, "age", "Age", "u8"),
    (0x76, 1, "hp_max", "Max hit points", "u8"),
    (0x119, 1, "hp", "Current hit points", "u8"),
    (0xe1, 1, "ac", "Armour class", "ac"),
    (0xa0, 1, "hit_dice", "Hit dice / level", "u8"),
    (0x9f, 1, "move", "Movement", "u8"),
    (0x9a, 1, "save_ppd", "Save vs paralysis/poison/death", "u8"),
    (0x9b, 1, "save_rsw", "Save vs rod/staff/wand", "u8"),
    (0x9c, 1, "save_pp", "Save vs petrify/polymorph", "u8"),
    (0x9d, 1, "save_bw", "Save vs breath weapon", "u8"),
    (0x9e, 1, "save_sp", "Save vs spell", "u8"),
    (0xd6, 1, "sex", "Sex (0 male, 1 female)", "u8"),
    (0xd7, 1, "mtype", "Monster type (see below)", "u8"),
    (0xd8, 1, "align", "Alignment (0 LG .. 8 CE)", "u8"),
    (0xd9, 1, "att1_n", "Attack 1: attacks/rnd x2", "u8"),
    (0xda, 1, "att2_n", "Attack 2: attacks/rnd x2", "u8"),
    (0xdb, 1, "att1_dice", "Attack 1: number of dice", "u8"),
    (0xdd, 1, "att1_sides", "Attack 1: dice sides", "u8"),
    (0xdf, 1, "att1_plus", "Attack 1: damage bonus", "s8"),
    (0xdc, 1, "att2_dice", "Attack 2: number of dice", "u8"),
    (0xde, 1, "att2_sides", "Attack 2: dice sides", "u8"),
    (0xe0, 1, "att2_plus", "Attack 2: damage bonus", "s8"),
]
CLASSIC_MONSTER_MIRRORS = {"ac": [0x10f], "hit_dice": [0xcc]}
# combat copies of the attack values (filled in Pool of Radiance / Azure Bonds records; zero in
# the others, where the engine fills them): kept in step only where they matched before
ATTACK_MIRRORS = {"att1_n": [0x111], "att2_n": [0x112], "att1_dice": [0x113], "att2_dice": [0x114],
                  "att1_sides": [0x115], "att2_sides": [0x116], "att1_plus": [0x117], "att2_plus": [0x118]}
MONSTER_MIRRORS.update(ATTACK_MIRRORS)
CLASSIC_MONSTER_MIRRORS.update(ATTACK_MIRRORS)
# Buck Rogers (sci-fi engine): 202/544-byte records; only the name is certain
BUCK_MONSTER_FIELDS = [
    (0x00, 16, "name", "Name", "str"),
    (0x2e, 1, "hp_max", "Max hit points (?)", "u8"),
    (0x2f, 1, "hp", "Current hit points (?)", "u8"),
]
MONSTER_LAYOUTS = {"buck": (BUCK_MONSTER_FIELDS, {}),
                   "krynn": (MONSTER_FIELDS, MONSTER_MIRRORS),
                   "classic": (CLASSIC_MONSTER_FIELDS, CLASSIC_MONSTER_MIRRORS)}


def monster_layout(engine):
    return MONSTER_LAYOUTS.get(engine or "krynn", MONSTER_LAYOUTS["krynn"])


def monster_decode(raw, engine=None):
    out = {}
    for off, ln, key, label, kind in monster_layout(engine)[0]:
        if off >= len(raw):
            continue
        if kind == "str":
            out[key] = raw[off:off + ln].split(b"\0")[0].decode("latin1")
        elif kind in ("ac", "to_hit"):
            out[key] = 60 - raw[off]
        elif kind == "s8":
            out[key] = raw[off] - 256 if raw[off] > 127 else raw[off]
        else:
            out[key] = raw[off]
    return out


def monster_encode(fields, raw, engine=None):
    raw = bytearray(raw)
    flds, mirrors = monster_layout(engine)
    if "to_hit" not in fields and "thac0" in fields:      # (bestiaries saved before the rename)
        fields = dict(fields, to_hit=fields["thac0"])
    for off, ln, key, label, kind in flds:
        if key not in fields or off >= len(raw):
            continue
        v = fields[key]
        if kind == "str":
            old = raw[off:off + ln].split(b"\0")[0].decode("latin1")
            if str(v).upper() != old:
                raw[off:off + ln] = str(v).upper().encode("latin1")[:ln - 1].ljust(ln, b"\0")
            continue
        if kind in ("ac", "to_hit"):
            v = 60 - int(v)
        v = int(v) & 0xff
        if raw[off] != v:
            old = raw[off]
            raw[off] = v
            for m in mirrors.get(key, []):
                if m < len(raw) and raw[m] == old:
                    raw[m] = v
    return bytes(raw)


# ============================================================================ Items
ITEM_FIELDS = [  # offset, key, label, size
    (0, "type", "Item type (ITEMS table)", 1),
    (3, "name1", "Name word 1", 1),
    (2, "name2", "Name word 2", 1),
    (1, "name3", "Name word 3", 1),
    (4, "plus", "Plus (magic bonus)", 1),
    (5, "plus_save", "Save bonus", 1),
    (6, "hidden", "Hidden-name flags", 1),
    (7, "cursed", "Cursed", 1),
    (8, "weight", "Weight (coins)", 2),
    (10, "count", "Count / charges", 1),
    (11, "value", "Value (gp)", 2),
    (13, "byte13", "Unknown $0D", 1),
    (14, "affect1", "Special effect 1", 1),
    (15, "affect2", "Special effect 2", 1),
]


def item_decode(r):
    out = {}
    for off, key, label, sz in ITEM_FIELDS:
        out[key] = r[off] | (r[off + 1] << 8 if sz == 2 else 0)
    return out


def item_encode(f):
    r = bytearray(16)
    for off, key, label, sz in ITEM_FIELDS:
        v = int(f.get(key, 0))
        r[off] = v & 0xff
        if sz == 2:
            r[off + 1] = (v >> 8) & 0xff
    return bytes(r)


class ItemWords:
    """ITEMNAMES: N lo pointers, N hi pointers (N is 256 in most games, 239 in Buck Rogers),
    then 0-terminated words.  N and the load address are detected.  Pointers may be shared
    and other data may follow the words, so edits are applied to the original image: in
    place when the new word fits, otherwise appended at the end."""

    def __init__(self, raw, base_addr=None, count=None):
        self.base = bytes(raw)
        if count is None or base_addr is None:
            count, base_addr = self.detect(self.base)
        self.N, self.BASE = count, base_addr
        self.pointers = [raw[i] | raw[self.N + i] << 8 for i in range(self.N)]
        self.words = [self._word_at(self.base, p) for p in self.pointers]
        self.original = list(self.words)

    @staticmethod
    def detect(raw):
        best = (-1, 256, 0x9E00)
        for n in range(64, 257):
            if 2 * n >= len(raw):
                break
            ptr = [raw[i] | raw[n + i] << 8 for i in range(n)]
            nz = [p for p in ptr if p]
            if not nz:
                continue
            lo = min(nz)
            for b in (lo - 2 * n, lo - 2 * n - 1):
                score = 0
                for p in ptr:
                    o = p - b
                    if 2 * n <= o < len(raw) and raw[o - 1] == 0 and raw.find(0, o) >= 0:
                        score += 1
                if score > best[0]:
                    best = (score, n, b)
        return best[1], best[2]

    def _word_at(self, raw, a):
        off = a - self.BASE
        if 2 * self.N <= off < len(raw):
            end = raw.find(0, off)
            if end < 0:
                return None
            return raw[off:end].decode("latin1")
        return None

    def to_bytes(self):
        out = bytearray(self.base)
        ptr = list(self.pointers)
        shared = {}
        for p in ptr:
            shared[p] = shared.get(p, 0) + 1
        for i, w in enumerate(self.words):
            if w is None or w == self.original[i]:
                continue
            enc = w.upper().encode("latin1", "replace")
            off = ptr[i] - self.BASE
            old = self.original[i]
            if old is not None and shared[ptr[i]] == 1 and len(enc) <= len(old):
                out[off:off + len(old) + 1] = enc + b"\0" * (len(old) + 1 - len(enc))
            else:
                ptr[i] = self.BASE + len(out)
                out += enc + b"\0"
        for i in range(self.N):
            out[i], out[self.N + i] = ptr[i] & 0xff, ptr[i] >> 8
        return bytes(out)

    def to_json(self):
        return {"words": self.words, "load_address": self.BASE, "count": self.N, "base_hex": self.base.hex()}

    @classmethod
    def from_json(cls, j):
        w = cls(bytes.fromhex(j["base_hex"]), j.get("load_address"), j.get("count"))
        w.words = list(j["words"]) + [None] * (w.N - len(j["words"]))
        return w

    def label(self, i):
        w = self.words[i] if 0 <= i < self.N else None
        return w if w else ""


def item_name(item, words):
    parts = [words.label(item["name1"]), words.label(item["name2"]), words.label(item["name3"])]
    return " ".join(p for p in parts if p)


# ============================================================================ Combat icons
C64_PALETTE = [(0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189), (139, 63, 150), (85, 160, 73),
               (64, 49, 141), (191, 206, 114), (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
               (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159)]
C64_NAMES = ["black", "white", "red", "cyan", "purple", "green", "blue", "yellow", "orange", "brown",
             "light red", "dark grey", "grey", "light green", "light blue", "light grey"]


class CombatIcon:
    """A combat picture: 1, 2 or 4 blocks of 3x3 multicolor cells, two frames each
    (ready / attack).  Block = bitmap0[72] bitmap1[72] colours0[9] colours1[9].
    Blocks are laid out two per row.  Pixels are 12x24 per block (double-wide)."""

    def __init__(self, raw):
        n = len(raw) // 162
        self.extra = bytes(raw[n * 162:])
        self.blocks = []
        for b in range(n):
            s = raw[b * 162:(b + 1) * 162]
            blk = {"pixels": [], "colors": [list(s[144:153]), list(s[153:162])]}
            for f in range(2):
                bm = s[f * 72:(f + 1) * 72]
                rows = [[0] * 12 for _ in range(24)]
                for cell in range(9):
                    cx, cy = cell % 3, cell // 3
                    for r in range(8):
                        v = bm[cell * 8 + r]
                        for k in range(4):
                            rows[cy * 8 + r][cx * 4 + k] = (v >> (6 - 2 * k)) & 3
                blk["pixels"].append(rows)
            self.blocks.append(blk)

    @property
    def blocks_wide(self):
        return 1 if len(self.blocks) == 1 else 2

    @property
    def size(self):  # in 12x24 pixel blocks (w, h)
        n = len(self.blocks)
        return (1, 1) if n == 1 else (2, (n + 1) // 2)

    def to_bytes(self):
        out = bytearray()
        for blk in self.blocks:
            bms = []
            for f in range(2):
                bm = bytearray(72)
                rows = blk["pixels"][f]
                for cell in range(9):
                    cx, cy = cell % 3, cell // 3
                    for r in range(8):
                        v = 0
                        for k in range(4):
                            v |= (rows[cy * 8 + r][cx * 4 + k] & 3) << (6 - 2 * k)
                        bm[cell * 8 + r] = v
                bms.append(bm)
            out += bms[0] + bms[1] + bytes(blk["colors"][0]) + bytes(blk["colors"][1])
        return bytes(out) + self.extra

    def pixel_rgb(self, blk, frame, x, y, bg=0, c11=1):
        v = self.blocks[blk]["pixels"][frame][y][x]
        col = self.blocks[blk]["colors"][frame][(y // 8) * 3 + x // 4]
        idx = (bg, col >> 4, col & 15, c11)[v]
        return C64_PALETTE[idx]

    def to_json(self):
        return {"format": "goldbox-combat-icon", "extra": self.extra.hex(),
                "blocks": [{"colors": b["colors"],
                            "frames": [["".join(str(v) for v in row) for row in fr] for fr in b["pixels"]]}
                           for b in self.blocks]}

    @classmethod
    def from_json(cls, j):
        ic = cls.__new__(cls)
        ic.extra = bytes.fromhex(j.get("extra", ""))
        ic.blocks = [{"colors": [list(c) for c in b["colors"]],
                      "pixels": [[[int(ch) for ch in row] for row in fr] for fr in b["frames"]]}
                     for b in j["blocks"]]
        return ic

    def render(self, frame=0, bg=0, c11=1, scale=1):
        from PIL import Image
        bw, bh = self.size
        im = Image.new("RGB", (bw * 24, bh * 24))
        for b in range(len(self.blocks)):
            ox, oy = (b % bw) * 24, (b // bw) * 24
            for y in range(24):
                for x in range(12):
                    c = self.pixel_rgb(b, frame, x, y, bg, c11)
                    im.putpixel((ox + 2 * x, oy + y), c)
                    im.putpixel((ox + 2 * x + 1, oy + y), c)
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    def import_image(self, im, frame=0, bg=0, c11=1):
        """Quantise an RGB image (24*bw x 24*bh, or double that) into this icon's frame."""
        from collections import Counter
        bw, bh = self.size
        im = im.convert("RGB")
        if im.size != (bw * 24, bh * 24):
            im = im.resize((bw * 24, bh * 24))

        def nearest(rgb):
            return min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb, C64_PALETTE[i])))
        for b in range(len(self.blocks)):
            ox, oy = (b % bw) * 24, (b // bw) * 24
            for cell in range(9):
                cx, cy = cell % 3, cell // 3
                px = [[nearest(im.getpixel((ox + cx * 8 + 2 * k, oy + cy * 8 + r))) for k in range(4)] for r in range(8)]
                cnt = Counter(v for row in px for v in row if v not in (bg, c11))
                top = [c for c, _ in cnt.most_common(2)] + [bg, bg]
                hi, lo = top[0], top[1]
                self.blocks[b]["colors"][frame][cell] = hi << 4 | lo
                pal = [bg, hi, lo, c11]
                for r in range(8):
                    for k in range(4):
                        v = px[r][k]
                        if v in pal:
                            idx = pal.index(v)
                        else:
                            idx = min(range(4), key=lambda i: sum((a - c) ** 2 for a, c in zip(C64_PALETTE[v], C64_PALETTE[pal[i]])))
                        self.blocks[b]["pixels"][frame][cy * 8 + r][cx * 4 + k] = idx


# ============================================================================ ECL
# opcode: (mnemonic, arity) ; arity int, or (fixed, index_of_count_arg) for list ops
# Arity table fitted against all 24 Death Knights of Krynn scripts; mnemonics follow the
# Gold Box ECL naming where the arity matches the classic engine, otherwise OP_xx.
ECL_OPS = {
    0x00: ("EXIT", 0), 0x01: ("GOTO", 1), 0x02: ("GOSUB", 1), 0x03: ("COMPARE", 2),
    0x04: ("ADD", 3), 0x05: ("SUBTRACT", 3), 0x06: ("DIVIDE", 3), 0x07: ("MULTIPLY", 3),
    0x08: ("RANDOM", 2), 0x09: ("SAVE", 2), 0x0A: ("LOAD_CHARACTER", 1), 0x0B: ("LOAD_MONSTER", 3),
    0x0C: ("SETUP_MONSTER", 4), 0x0D: ("APPROACH", 0), 0x0E: ("PICTURE", 1), 0x0F: ("INPUT_NUMBER", 2),
    0x10: ("INPUT_STRING", 2), 0x11: ("PRINT", 1), 0x12: ("PRINTCLEAR", 1), 0x13: ("RETURN", 0),
    0x14: ("COMPARE_AND", 4), 0x15: ("VERTICAL_MENU", (3, 2)), 0x16: ("IF_EQ", 0), 0x17: ("IF_NE", 0),
    0x18: ("IF_LT", 0), 0x19: ("IF_GT", 0), 0x1A: ("IF_LE", 0), 0x1B: ("IF_GE", 0),
    0x1C: ("CLEAR_MONSTERS", 0), 0x1D: ("OP_1D", 0), 0x1E: ("CHECK_PARTY", 6), 0x1F: ("OP_1F", 1),
    0x20: ("NEW_ECL", 1), 0x21: ("LOAD_FILES", 3), 0x22: ("OP_22", 0), 0x23: ("OP_23", 0),
    0x24: ("COMBAT", 0), 0x25: ("ON_GOTO", (2, 1)), 0x26: ("ON_GOSUB", (2, 1)), 0x27: ("TREASURE", (4, 3)),
    0x28: ("ROB", 3), 0x29: ("OP_29", 0), 0x2A: ("GET_TABLE", 3), 0x2B: ("HORIZONTAL_MENU", (2, 1)),
    0x2C: ("OP_2C", 1), 0x2D: ("CALL", 1), 0x2E: ("DAMAGE", 5), 0x2F: ("AND", 3), 0x30: ("OR", 3),
    0x31: ("OP_31", (2, 1)), 0x32: ("FIND_ITEM", 1), 0x33: ("PRINT_RETURN", 0), 0x34: ("ECL_CLOCK", 2),
    0x35: ("SAVE_TABLE", 3), 0x36: ("ADD_NPC", 2), 0x37: ("LOAD_PIECES", 3), 0x38: ("PROGRAM", 1),
    0x39: ("WHO", 1), 0x3A: ("DELAY", 0), 0x3B: ("SPELL", 3), 0x3C: ("PROTECTION", 1),
    0x3D: ("CLEAR_BOX", 0), 0x3E: ("DUMP", 0), 0x3F: ("FIND_SPECIAL", 1), 0x40: ("DESTROY_ITEMS", 1),
    0x41: ("OP_41", 2),
}
ECL_BY_NAME = {v[0]: k for k, v in ECL_OPS.items()}
ECL_BASE = 0x8000
ECL_MAX = 0x4000           # hard cap; the editor warns above the largest original script
ECL_HELP = {
    "EXIT": "End the event", "GOTO": "Jump to label", "GOSUB": "Call label, RETURN comes back",
    "COMPARE": "Compare A with B (sets IF flags)", "SAVE": "Store value A into variable B",
    "PRINT": "Show text", "PRINTCLEAR": "Clear text window and show text",
    "PICTURE": "Show picture number", "LOAD_MONSTER": "Load monster file entry for combat",
    "COMBAT": "Start combat", "NEW_ECL": "Switch to another event script", "LOAD_FILES": "Load ECL/GEO/area set",
    "VERTICAL_MENU": "Menu: result var, prompt, count, items...", "HORIZONTAL_MENU": "Menu: result var, count, items...",
    "ON_GOTO": "Jump table on a variable", "ON_GOSUB": "Call table on a variable", "TREASURE": "Give treasure",
    "RANDOM": "Random number", "IF_EQ": "Execute next instruction if equal",
    "OP_1D": "Krynn engine: almost always follows text - probably waits for a key press",
    "OP_22": "Krynn engine: followed by a flags test - probably asks a yes/no question",
}

OPERAND_RE = re.compile(r'"(?:[^"\\]|\\.)*"|[^,\s][^,]*')


class EclError(Exception):
    pass


# Classic engine (Pool of Radiance / Curse of the Azure Bonds) opcode table; arities
# fitted against the PoR EasyFlash scripts.
CLASSIC_OPS = {
    0x00: ("EXIT", 0), 0x01: ("GOTO", 1), 0x02: ("GOSUB", 1), 0x03: ("COMPARE", 2),
    0x04: ("ADD", 3), 0x05: ("SUBTRACT", 3), 0x06: ("DIVIDE", 3), 0x07: ("MULTIPLY", 3),
    0x08: ("RANDOM", 2), 0x09: ("SAVE", 2), 0x0A: ("LOAD_CHARACTER", 1), 0x0B: ("LOAD_MONSTER", 3),
    0x0C: ("SETUP_MONSTER", 3), 0x0D: ("APPROACH", 0), 0x0E: ("PICTURE", 1), 0x0F: ("INPUT_NUMBER", 2),
    0x10: ("INPUT_STRING", 2), 0x11: ("PRINT", 1), 0x12: ("PRINTCLEAR", 1), 0x13: ("RETURN", 0),
    0x14: ("COMPARE_AND", 4), 0x15: ("VERTICAL_MENU", (3, 2)), 0x16: ("IF_EQ", 0), 0x17: ("IF_NE", 0),
    0x18: ("IF_LT", 0), 0x19: ("IF_GT", 0), 0x1A: ("IF_LE", 0), 0x1B: ("IF_GE", 0),
    0x1C: ("CLEAR_MONSTERS", 0), 0x1D: ("PARTY_STRENGTH", 1), 0x1E: ("CHECK_PARTY", 6), 0x1F: ("OP_1F", 2),
    0x20: ("NEW_ECL", 1), 0x21: ("LOAD_FILES", 3), 0x22: ("PARTY_SURPRISE", 2), 0x23: ("SURPRISE", 4),
    0x24: ("COMBAT", 0), 0x25: ("ON_GOTO", (2, 1)), 0x26: ("ON_GOSUB", (2, 1)), 0x27: ("TREASURE", 8),
    0x28: ("ROB", 3), 0x29: ("ENCOUNTER_MENU", 14), 0x2A: ("GET_TABLE", 3), 0x2B: ("HORIZONTAL_MENU", (2, 1)),
    0x2C: ("PARLAY", 6), 0x2D: ("CALL", 1), 0x2E: ("DAMAGE", 5), 0x2F: ("AND", 3), 0x30: ("OR", 3),
    0x31: ("SPRITE_OFF", 0), 0x32: ("FIND_ITEM", 1), 0x33: ("PRINT_RETURN", 0), 0x34: ("ECL_CLOCK", 1),
    0x35: ("SAVE_TABLE", 3), 0x36: ("ADD_NPC", 2), 0x37: ("LOAD_PIECES", 3), 0x38: ("PROGRAM", 1),
    0x39: ("WHO", 1), 0x3A: ("DELAY", 0), 0x3B: ("SPELL", 3), 0x3C: ("PROTECTION", 1),
    0x3D: ("CLEAR_BOX", 0), 0x3E: ("DUMP", 0), 0x3F: ("FIND_SPECIAL", 1), 0x40: ("DESTROY_ITEMS", 1),
    0x41: ("OP_41", 2),
}
# Buck Rogers (Countdown to Doomsday): Krynn-style table with changes and opcodes $42-$4C;
# arities fitted against its 26 scripts.  New opcodes keep OP_xx names.
BUCK_OPS = dict(ECL_OPS)
BUCK_OPS.update({0x1F: ("OP_1F", 4), 0x22: ("OP_22", 3), 0x23: ("OP_23", 3), 0x27: ("TREASURE", (2, 1)),
                 0x2C: ("OP_2C", 0), 0x3F: ("FIND_SPECIAL", 2), 0x40: ("DESTROY_ITEMS", 2),
                 0x42: ("OP_42", 0), 0x43: ("OP_43", 1), 0x44: ("OP_44", 0), 0x45: ("OP_45", 2),
                 0x46: ("OP_46", 2), 0x47: ("OP_47", 0), 0x48: ("OP_48", 1), 0x49: ("OP_49", 6),
                 0x4A: ("OP_4A", 0), 0x4B: ("OP_4B", 1), 0x4C: ("OP_4C", 2)})
ECL_DIALECTS = {"krynn": ECL_OPS, "classic": CLASSIC_OPS, "buck": BUCK_OPS}
_JUMPS = {"GOTO", "GOSUB", "ON_GOTO", "ON_GOSUB"}
_STOP = {"EXIT", "GOTO", "RETURN"}


def _ops(dialect):
    if isinstance(dialect, dict):
        return dialect
    return ECL_DIALECTS.get(dialect or "krynn", ECL_OPS)


def _operand_len(d, j):
    t = d[j]
    if t == 0x80:
        return 2 + d[j + 1]
    if t == 0:
        return 2
    if t in (1, 2, 3, 0x81):
        return 3
    return None


def _decode_at(d, k, ops):
    """Decode one instruction at k -> (op, args, length) or None."""
    n = len(d)
    if k >= n or d[k] not in ops:
        return None
    op = d[k]
    name, ar = ops[op]
    j, args = k + 1, []

    def take():
        nonlocal j
        if j >= n:
            return False
        L = _operand_len(d, j)
        if L is None or j + L > n:
            return False
        t = d[j]
        if t == 0x80:
            val = text6_decode(d[j + 2:j + L])
        elif t == 0:
            val = d[j + 1]
        else:
            val = d[j + 1] | d[j + 2] << 8
        args.append((t, val, bytes(d[j:j + L])))
        j += L
        return True
    if isinstance(ar, tuple):
        for _ in range(ar[0]):
            if not take():
                return None
        cnt = args[ar[1]][1]
        if not isinstance(cnt, int):
            return None
        for _ in range(cnt):
            if not take():
                return None
    else:
        for _ in range(ar):
            if not take():
                return None
    return op, args, j - k


def ecl_scan(d, dialect=None, base=None):
    base = ECL_BASE if base is None else base
    """Control-flow decode.  Returns (instructions sorted by offset, decoded_byte_count).
    instruction = (offset, op, [(type, value, raw)], length)"""
    ops = _ops(dialect)
    n = len(d)
    covered = bytearray(n)
    ins = {}
    work = []
    k = 0
    while k + 3 < n and d[k] == 1 and d[k + 1] == 1:   # entry vector table
        work.append((k, True))
        k += 4
    if not work:
        work.append((0, False))
    while work:
        k, after_if = work.pop()
        while 0 <= k < n and k not in ins:
            r = _decode_at(d, k, ops)
            if r is None:
                break
            op, args, L = r
            if any(covered[k:k + L]):
                break
            ins[k] = (k, op, args, L)
            for i in range(k, k + L):
                covered[i] = 1
            name = ops[op][0]
            if name in _JUMPS:
                for t, v, raw in args:
                    if t == 1 and base <= v < base + n:
                        work.append((v - base, False))
            if name in _STOP and not after_if:
                break
            after_if = name.startswith("IF_")
            k += L
    return [ins[o] for o in sorted(ins)], sum(covered)


def ecl_disassemble(d, title="", dialect=None, base=None):
    base = ECL_BASE if base is None else base
    ops = _ops(dialect)
    ins, used = ecl_scan(d, ops, base)
    n = len(d)
    at = {o: x for o, *x in ins}
    owner = {}
    for o, op, args, L in ins:
        for i in range(o + 1, o + L):
            owner[i] = o
    targets = set()
    for o, op, args, L in ins:
        for t, v, raw in args:
            if t in (1, 2, 3, 0x81) and base <= v < base + n:
                targets.add(v - base)

    def anchor(off):
        if off in owner:
            return owner[off], off - owner[off]
        return off, 0
    labels = {}
    for t in sorted(targets):
        a, _ = anchor(t)
        labels[a] = "L%04X" % (base + a)

    def fmt_arg(t, v, raw):
        if t == 0x80:
            s = v.rstrip("@")
            if text6_encode(s) != raw[2:]:
                s = v
                if text6_encode(s) != raw[2:]:
                    return "str:" + raw[2:].hex().upper()
            return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
        if t == 0:
            return "#%d" % v
        pre = {1: "", 2: "w2:", 3: "w3:", 0x81: "s:"}[t]
        if base <= v < base + n:
            a, plus = anchor(v - base)
            return pre + "@" + labels[a] + ("+%d" % plus if plus else "")
        return pre + "$%04X" % v

    dname = [k for k, v in ECL_DIALECTS.items() if v is ops]
    lines = ["; Gold Box ECL event script %s   (dialect: %s)" % (title, dname[0] if dname else "custom"),
             "; base $%04X, %d bytes, %d%% decoded as instructions." % (base, n, 100 * used // max(n, 1)),
             "; Operands: #n byte, $hhhh word/variable, @label, \"TEXT\", w2:/w3: typed words,",
             ";   s:$hhhh string variable, str:HEX raw packed text.  DATA = bytes not reached as code.", ""]
    off = 0
    while off < n:
        if off in labels:
            lines.append(labels[off] + ":")
        if off in at:
            op, args, L = at[off]
            name = ops[op][0]
            lines.append("    %-16s %s" % (name, ", ".join(fmt_arg(*a) for a in args)) if args else "    " + name)
            off += L
            continue
        nxt = off + 1
        while nxt < n and nxt not in at and nxt not in labels and nxt - off < 16:
            nxt += 1
        lines.append("    DATA             " + " ".join("%02X" % b for b in d[off:nxt]))
        off = nxt
    return "\n".join(lines) + "\n"


def _split_operands(s):
    out, cur, q, esc = [], "", False, False
    for ch in s:
        if q:
            cur += ch
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                q = False
            continue
        if ch == '"':
            q = True
            cur += ch
        elif ch == ",":
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def ecl_assemble(text, dialect=None, base=None):
    base = ECL_BASE if base is None else base
    ops = _ops(dialect)
    by_name = {v[0]: k for k, v in ops.items()}
    """Two-pass assembler for the listing produced by ecl_disassemble."""
    items = []          # (kind, payload, lineno)
    for ln, line in enumerate(text.splitlines(), 1):
        s = line.split(";", 1)[0] if '"' not in line else _strip_comment(line)
        s = s.strip()
        if not s:
            continue
        while re.match(r"^[A-Za-z_][\w]*:", s):
            lab, s = s.split(":", 1)
            items.append(("label", lab.strip(), ln))
            s = s.strip()
        if not s:
            continue
        parts = s.split(None, 1)
        mnem = parts[0].upper()
        rest = parts[1] if len(parts) > 1 else ""
        if mnem == "DATA":
            try:
                items.append(("data", bytes(int(x, 16) for x in rest.replace(",", " ").split()), ln))
            except ValueError:
                raise EclError("line %d: bad DATA bytes" % ln)
            continue
        if mnem in by_name:
            op = by_name[mnem]
        elif re.match(r"^OP_[0-9A-F]{2}$", mnem):
            op = int(mnem[3:], 16)
        else:
            raise EclError("line %d: unknown instruction %r" % (ln, mnem))
        items.append(("ins", (op, _split_operands(rest)), ln))

    def enc_operand(a, labels, ln, size_only):
        if a.lower().startswith("str:"):
            b = bytes.fromhex(a[4:].strip())
            return bytes([0x80, len(b)]) + b
        if a.startswith('"'):
            body = a[1:-1].encode().decode("unicode_escape") if a.endswith('"') else a[1:]
            b = text6_encode(body)
            if len(b) > 255:
                raise EclError("line %d: string too long" % ln)
            return bytes([0x80, len(b)]) + b
        if a.startswith("#"):
            v = _num(a[1:], ln)
            if not 0 <= v <= 255:
                raise EclError("line %d: byte operand out of range" % ln)
            return bytes([0, v])
        t = 1
        for pre, tt in (("w2:", 2), ("w3:", 3), ("s:", 0x81)):
            if a.lower().startswith(pre):
                t, a = tt, a[len(pre):]
        if a.startswith("@"):
            name, plus = a[1:], 0
            if "+" in name:
                name, p = name.split("+", 1)
                plus = _num(p, ln)
            if size_only:
                v = 0
            elif name not in labels:
                raise EclError("line %d: undefined label %s" % (ln, name))
            else:
                v = base + labels[name] + plus
        else:
            v = _num(a, ln)
        return bytes([t, v & 0xff, (v >> 8) & 0xff])

    def build(labels, size_only):
        out = bytearray()
        new_labels = {}
        for kind, p, ln in items:
            if kind == "label":
                new_labels[p] = len(out)
            elif kind == "data":
                out += p
            else:
                op, args = p
                name, ar = ops.get(op, ("OP_%02X" % op, None))
                encs = [enc_operand(a, labels, ln, size_only) for a in args]
                if isinstance(ar, int) and len(encs) != ar:
                    raise EclError("line %d: %s takes %d operand(s), got %d" % (ln, name, ar, len(encs)))
                if isinstance(ar, tuple):
                    if len(encs) < ar[0]:
                        raise EclError("line %d: %s needs at least %d operands" % (ln, name, ar[0]))
                    cnt = encs[ar[1]]
                    if cnt[0] != 0 or len(encs) != ar[0] + cnt[1]:
                        raise EclError("line %d: %s count operand (#n) must match number of list items" % (ln, name))
                out.append(op)
                for e in encs:
                    out += e
        return bytes(out), new_labels
    _, labels = build({}, True)
    code, _ = build(labels, False)
    if len(code) > ECL_MAX:
        raise EclError("script is %d bytes; the engine loads at most %d" % (len(code), ECL_MAX))
    return code


def _strip_comment(line):
    q, esc = False, False
    for i, ch in enumerate(line):
        if q:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                q = False
        elif ch == '"':
            q = True
        elif ch == ";":
            return line[:i]
    return line


def _num(s, ln):
    s = s.strip()
    try:
        if s.startswith("$"):
            return int(s[1:], 16)
        if s.lower().startswith("0x"):
            return int(s, 16)
        return int(s)
    except ValueError:
        raise EclError("line %d: bad number %r" % (ln, s))


def ecl_strings(d, dialect=None, base=None):
    """[(offset_of_0x80, decoded_text, nbytes)] for every string operand."""
    ins, _ = ecl_scan(d, dialect, base)
    out = []
    for o, op, args, L in ins:
        p = o + 1
        for t, v, raw in args:
            if t == 0x80:
                out.append((p, v, len(raw) - 2))
            p += len(raw)
    return out


def ecl_pick_dialect(scripts):
    """Find (dialect, load address) that decode the most script bytes."""
    probe = sorted(scripts, key=len, reverse=True)[:3]
    sample = sorted(scripts, key=len, reverse=True)[:10]
    best = (-1, "krynn", ECL_BASE)
    for nm in ECL_DIALECTS:
        base = max(range(0x4000, 0xC000, 0x100), key=lambda b: sum(ecl_scan(d, nm, b)[1] for d in probe))
        sc = sum(ecl_scan(d, nm, base)[1] for d in sample)
        if sc > best[0]:
            best = (sc, nm, base)
    return best[1], best[2]
