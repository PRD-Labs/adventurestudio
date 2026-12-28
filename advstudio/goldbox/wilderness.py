"""
Pool of Radiance wilderness (overland) maps.

Pool of Radiance travels outside Phlan on three wilderness regions, drawn side by side:
    SQRDATA04 / SQRDATA05 / SQRDATA06   the region maps
    SECSET04  / SECSET05  / SECSET06    their 192 multicolour characters (codes $40-$FF;
                                        codes below $40 come from the game font)
Each SQRDATA file is
    18 x 36 bytes   the map, one tile number per square (row by row)
    120 x 18 bytes  the tiles: 9 character codes (3x3, row by row) then 9 colour bytes
                    (colour RAM: bit 3 multicolour, bits 0-2 the cell colour)
    any bytes after that are kept as they are.

Event scripts 25, 26 and 27 drive the three regions: their start-up code runs
load_files(4/5/6, 4/5/6, 0) when the party is outdoors, and their search code finds locations
in four small tables (the rows that have locations, how many on each row, their columns, and
which handler each one runs), then 'on (code) goto' the handlers.  Moving into a square is
refused when its tile is in a list of impassable tiles kept in the same script.

Wilderness extends Overworld (which edits location handlers) with the tile map and the sparse
location list.
"""
import csv
import json
import re

from PIL import Image

from .formats import C64_PALETTE
from .overworld import Overworld, _data_tokens, HEX

MAP_W, MAP_H, TILE_BYTES = 18, 36, 18


class TileMap:
    def __init__(self, raw, chars, font):
        raw = bytes(raw)
        self.map = bytearray(raw[:MAP_W * MAP_H])
        rest = raw[MAP_W * MAP_H:]
        self.ntiles = len(rest) // TILE_BYTES
        self.tiles = [bytearray(rest[i * TILE_BYTES:(i + 1) * TILE_BYTES]) for i in range(self.ntiles)]
        self.tail = bytes(rest[self.ntiles * TILE_BYTES:])
        self.chars = bytearray(chars)
        self.font = bytes(font or b"")
        # $D021, $D022, $D023 while the wilderness is shown: the background comes from the graphics
        # driver's colour table (GDRIVEXX: $C058 = 9 brown), the two shared multicolours from the
        # outdoor-view set-up in DUNGEON (LDA #$0F STA $D022, LDA #$05 STA $D023)
        self.regs = [9, 15, 5]

    @staticmethod
    def detect(raw):
        n = (len(raw) - MAP_W * MAP_H) // TILE_BYTES
        return n >= 16 and max(raw[:MAP_W * MAP_H]) < n

    def to_bytes(self):
        return bytes(self.map) + b"".join(bytes(t) for t in self.tiles) + self.tail

    def get(self, x, y):
        return self.map[y * MAP_W + x]

    def set(self, x, y, t):
        self.map[y * MAP_W + x] = t & 255

    def char(self, code):
        if code >= 0x40:
            o = (code - 0x40) * 8
            src = self.chars
        else:
            o = code * 8
            src = self.font
        return src[o:o + 8] if o + 8 <= len(src) else bytes(8)

    def render_tile(self, t, scale=1):
        im = Image.new("RGB", (24, 24))
        px = im.load()
        td = self.tiles[t] if 0 <= t < self.ntiles else bytes(18)
        P = C64_PALETTE
        for k in range(9):
            code, col = td[k], td[9 + k]
            b = self.char(code)
            ox, oy = (k % 3) * 8, (k // 3) * 8
            for y in range(8):
                if col & 8:
                    for x in range(4):
                        v = (b[y] >> (6 - 2 * x)) & 3
                        c = P[[self.regs[0], self.regs[1], self.regs[2], col & 7][v]]
                        px[ox + 2 * x, oy + y] = px[ox + 2 * x + 1, oy + y] = c
                else:
                    for x in range(8):
                        px[ox + x, oy + y] = P[col & 7] if (b[y] >> (7 - x)) & 1 else P[self.regs[0]]
        return im.resize((24 * scale, 24 * scale), Image.NEAREST) if scale != 1 else im

    def render(self, scale=1):
        cache = {}
        im = Image.new("RGB", (MAP_W * 24, MAP_H * 24))
        for y in range(MAP_H):
            for x in range(MAP_W):
                t = self.get(x, y)
                if t not in cache:
                    cache[t] = self.render_tile(t)
                im.paste(cache[t], (x * 24, y * 24))
        return im.resize((im.width * scale // 2, im.height * scale // 2), Image.NEAREST) if scale != 2 else im

    # import / export of the square map
    def export(self, path):
        p = path.lower()
        grid = [[self.get(x, y) for x in range(MAP_W)] for y in range(MAP_H)]
        if p.endswith(".csv"):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerows(grid)
        elif p.endswith(".json"):
            json.dump({"format": "goldbox-wilderness/1", "width": MAP_W, "height": MAP_H, "map": grid,
                       "tiles": [bytes(t).hex() for t in self.tiles]}, open(path, "w"), indent=1)
        elif p.endswith(".png"):
            self.render(2).save(path)
        else:
            raise ValueError("export as .csv, .json or .png (picture)")

    def load(self, path):
        p = path.lower()
        if p.endswith(".csv"):
            grid = [[int(v, 0) for v in r] for r in csv.reader(open(path)) if r]
        elif p.endswith(".json"):
            j = json.load(open(path))
            grid = j["map"]
            for i, h in enumerate(j.get("tiles", [])[:self.ntiles]):
                self.tiles[i][:] = bytes.fromhex(h)[:TILE_BYTES]
        else:
            raise ValueError("import from .csv or .json")
        for y in range(min(MAP_H, len(grid))):
            for x in range(min(MAP_W, len(grid[y]))):
                if not 0 <= grid[y][x] < self.ntiles:
                    raise ValueError("square %d,%d: tile %d does not exist (0-%d)" % (x, y, grid[y][x], self.ntiles - 1))
                self.set(x, y, grid[y][x])


LOOP_RE = re.compile(r"if \((\d+) < (\w+)\) \{\s*\n\s*(\w+) = (tbl_\w+)\[\2\];\s*\n\s*(\w+) = (tbl_\w+)\[\2\];\s*\n\s*if \((\w+) != \5\)")
X_RE = re.compile(r"(\w+) = (tbl_\w+)\[(\w+)\];\s*\n\s*if \((\w+) != \1\)")
H_RE = re.compile(r"(\w+) = (tbl_\w+)\[(\w+)\];\s*\n\s*on \(\1\) goto ([\w, ]+);")
BLOCK_TBL_RE = re.compile(r"(\w+) = (tbl_\w+)\[(\w+)\];\s*\n(?:\s*if \(.*\n)?\s*if \(\1 == (var_035F|\w+)\) \w+ = 255;")


def _find_block_list(src):
    """(table, count, (start, end) of the count in the source) of the impassable-tile loop."""
    m = BLOCK_TBL_RE.search(src)
    if not m:
        return None
    tbl, idx = m.group(2), m.group(3)
    head = src[max(0, m.start() - 400):m.start()]
    off = max(0, m.start() - 400)
    c = list(re.finditer(r"if \((\d+) == %s\) return;" % re.escape(idx), head))
    if c:
        return tbl, int(c[-1].group(1)), (off + c[-1].start(1), off + c[-1].end(1))
    c = list(re.finditer(r"if \((\w+) (?:==|>|>=) %s\) return;" % re.escape(idx), head))
    if c:
        var = c[-1].group(1)
        a = list(re.finditer(r"%s = (\d+);" % re.escape(var), head[:c[-1].start()]))
        if a:
            return tbl, int(a[0].group(1)), (off + a[0].start(1), off + a[0].end(1))
    return None


class Wilderness(Overworld):
    kind = "wilderness"

    def parse(self):
        lp = LOOP_RE.search(self.src)
        if not lp:
            return False
        self.ngroups = int(lp.group(1))
        self.ngroups_span = lp.span(1)
        self.cnt_tbl, self.y_tbl, self.yvar = lp.group(4), lp.group(6), lp.group(7)
        xm = X_RE.search(self.src, lp.end())
        hm = H_RE.search(self.src, lp.end())
        if not xm or not hm:
            return False
        self.x_tbl, self.xvar = xm.group(2), xm.group(4)
        self.h_tbl = hm.group(2)
        self.dest = hm.group(1)
        self.codes = [t.strip() for t in hm.group(4).split(",")]
        self.disp_span = hm.span(4)
        self.disp_kind = "goto"
        reg = re.search(r"load_files\((\d+), \1, 0\)", self.src)
        if not reg:
            return False
        self.region = int(reg.group(1))
        self._toks = _data_tokens(self.src)
        self._lab_tok = {t[2][:-1]: k for k, t in enumerate(self._toks) if t[2].endswith(":")}
        if any(t not in self._lab_tok for t in (self.cnt_tbl, self.y_tbl, self.x_tbl, self.h_tbl)):
            return False
        bl = _find_block_list(self.src)
        self.block_tbl, self.block_n, self.block_span = bl if bl else (None, 0, None)
        self.W, self.H = MAP_W, MAP_H
        self.tables = []
        self.picture = None
        return True

    @classmethod
    def detect(cls, module):
        out = []
        if module.meta.get("ecl_format") != "c":
            return out
        for ch in module.container("ECLXX")["chunks"]:
            try:
                w = cls(module, ch["id"])
            except (ValueError, OSError):
                continue
            if w.terrain() is not None:
                out.append(w)
        return out

    # ------------------------------------------------------------------ tables in the data blocks
    def _table(self, name, n=None):
        k = self._lab_tok[name] + 1
        out = []
        while k < len(self._toks) and HEX.match(self._toks[k][2]) and (n is None or len(out) < n):
            out.append(int(self._toks[k][2], 16))
            k += 1
        return out

    def _replace_table(self, name, old_n, values):
        """Replace the first old_n bytes after label `name` with `values` (may change length)."""
        k = self._lab_tok[name] + 1
        ks = [k + i for i in range(old_n)]
        if any(not HEX.match(self._toks[j][2]) for j in ks):
            raise ValueError("table %s is not plain bytes" % name)
        a = self._toks[ks[0]][0] if ks else self._toks[k - 1][1]
        b = self._toks[ks[-1]][1] if ks else a
        txt = " ".join("%02X" % (v & 255) for v in values)
        if not ks:
            txt = " " + txt
        self.src = self.src[:a] + txt + self.src[b:]
        self._toks = _data_tokens(self.src)
        self._lab_tok = {t[2][:-1]: kk for kk, t in enumerate(self._toks) if t[2].endswith(":")}

    # ------------------------------------------------------------------ locations on squares
    def entries(self):
        ys = self._table(self.y_tbl, self.ngroups)
        cnt = self._table(self.cnt_tbl, self.ngroups)
        total = sum(cnt)
        xs = self._table(self.x_tbl, total)
        hs = self._table(self.h_tbl, total)
        out, k = [], 0
        for y, c in zip(ys, cnt):
            for _ in range(c):
                out.append({"x": xs[k], "y": y, "code": hs[k]})
                k += 1
        return out

    def set_entries(self, entries):
        old = self.entries()
        groups = {}
        order = []
        for e in entries:
            if e["y"] not in groups:
                groups[e["y"]] = []
                order.append(e["y"])
            groups[e["y"]].append(e)
        ys = order
        cnt = [len(groups[y]) for y in ys]
        xs = [e["x"] for y in ys for e in groups[y]]
        hs = [e["code"] for y in ys for e in groups[y]]
        if any(not 0 <= h < len(self.codes) for h in hs):
            raise ValueError("location code out of range")
        old_groups, old_total = self.ngroups, len(old)
        # data first (later tables first so earlier token positions stay valid), then the loop bound
        for name, n_old, vals in sorted([(self.y_tbl, old_groups, ys), (self.cnt_tbl, old_groups, cnt),
                                         (self.x_tbl, old_total, xs), (self.h_tbl, old_total, hs)],
                                        key=lambda t: -self._toks[self._lab_tok[t[0]]][0]):
            self._replace_table(name, n_old, vals)
        a, b = LOOP_RE.search(self.src).span(1)
        self.src = self.src[:a] + str(len(ys)) + self.src[b:]
        self.parse()

    def place(self, x, y, code):
        e = [d for d in self.entries() if not (d["x"] == x and d["y"] == y)]
        if code is not None:
            e.append({"x": x, "y": y, "code": code})
        self.set_entries(e)

    # ------------------------------------------------------------------ impassable tiles
    def blocked(self):
        if not self.block_tbl:
            return []
        return self._table(self.block_tbl, self.block_n)

    def set_blocked(self, tiles):
        if not self.block_tbl:
            raise ValueError("no impassable-tile list found in this script")
        tiles = sorted(set(int(t) for t in tiles))
        a, b = self.block_span
        self.src = self.src[:a] + str(len(tiles)) + self.src[b:]      # count first: it sits before the data
        self._toks = _data_tokens(self.src)
        self._lab_tok = {t[2][:-1]: k for k, t in enumerate(self._toks) if t[2].endswith(":")}
        self._replace_table(self.block_tbl, self.block_n, tiles)
        self.parse()

    # ------------------------------------------------------------------ the region map
    def terrain(self):
        m = self.m
        name = "SQRDATA%02d" % self.region
        try:
            raw = m.read_file_raw(m.entry(name))
            chars = m.read_file_raw(m.entry("SECSET%02d" % self.region))
        except Exception:
            return None
        try:
            font = m.file_bytes("CHARSET")
        except Exception:
            font = b""
        if not TileMap.detect(raw):
            return None
        return TileMap(raw, chars, font)

    def save_terrain(self, tm):
        self.m.write_file_raw(self.m.entry("SQRDATA%02d" % self.region), tm.to_bytes())

    # grid() for the generic screen code: the tile map
    def grid(self, alt=0):
        tm = self.terrain()
        return [[tm.get(x, y) for x in range(MAP_W)] for y in range(MAP_H)]


def return_code(w, x, y):
    """ECL-C lines that put the party back on wilderness square (x, y) of this region, copied from
    how the original level scripts return to it (they set the square and an area number)."""
    from collections import Counter
    seen = Counter()
    m = w.m
    for ch in m.container("ECLXX")["chunks"]:
        try:
            src = open(m.chunk_path("ECLXX", ch)).read()
        except OSError:
            continue
        for mm in re.finditer(r"(var_\w+) = (\d+);\s*\n\s*new_ecl\(%d\);" % w.ecl, src):
            if mm.group(1) not in (w.xvar, w.yvar):
                seen[(mm.group(1), int(mm.group(2)))] += 1
    lines = ["%s = %d;" % (w.xvar, x), "%s = %d;" % (w.yvar, y)]
    if seen:
        (var, val), _ = seen.most_common(1)[0]
        lines.append("%s = %d;" % (var, val))
    lines.append("new_ecl(%d);" % w.ecl)
    return "\n".join(lines)


class World:
    """The wilderness regions joined into one map.

    Neighbouring regions overlap: region k's columns 13-17 are region k+1's columns 0-4 (the
    tile numbers there are the same in both files; each region draws them with its own
    characters).  The party walks region k's columns 3-15 and changes region on reaching the
    edge (east at 15 -> next region column 3, west at 2 -> previous region column 14), so
    column x of region k is world column OFFSET*k + x.  The offset is measured from the files."""

    def __init__(self, regions):
        self.regions = sorted(regions, key=lambda w: w.region)
        self.maps = [w.terrain() for w in self.regions]
        self.offset = self.measure_offset()
        n = len(self.regions)
        self.W = MAP_W + self.offset * (n - 1)
        self.H = MAP_H

    def measure_offset(self):
        if len(self.maps) < 2:
            return MAP_W
        best = (0, MAP_W)
        for off in range(MAP_W // 2, MAP_W):
            same = tot = 0
            for a, b in zip(self.maps, self.maps[1:]):
                for y in range(MAP_H):
                    for x in range(off, MAP_W):
                        tot += 1
                        same += a.get(x, y) == b.get(x - off, y)
            if tot and same / tot > best[0]:
                best = (same / tot, off)
        return best[1] if best[0] >= 0.8 else MAP_W

    def owner(self, gx):
        """(region index, local column) that the party sees at world column gx."""
        k = min(len(self.maps) - 1, max(0, (gx - 3) // self.offset)) if self.offset < MAP_W else min(len(self.maps) - 1, gx // MAP_W)
        return k, gx - self.offset * k

    def holders(self, gx):
        """Every (region index, local column) that stores world column gx (two in an overlap)."""
        return [(k, gx - self.offset * k) for k in range(len(self.maps)) if 0 <= gx - self.offset * k < MAP_W]

    def get(self, gx, y):
        k, x = self.owner(gx)
        return self.maps[k].get(x, y)

    def set(self, gx, y, t):
        for k, x in self.holders(gx):
            self.maps[k].set(x, y, t)

    def render(self, scale=2):
        im = Image.new("RGB", (self.W * 24, self.H * 24))
        cache = {}
        for y in range(self.H):
            for gx in range(self.W):
                k, x = self.owner(gx)
                t = self.maps[k].get(x, y)
                if (k, t) not in cache:
                    cache[(k, t)] = self.maps[k].render_tile(t)
                im.paste(cache[(k, t)], (gx * 24, y * 24))
        return im if scale == 2 else im.resize((im.width * scale // 2, im.height * scale // 2), Image.NEAREST)

    def entries(self):
        out = []
        for k, w in enumerate(self.regions):
            for e in w.entries():
                out.append(dict(e, gx=self.offset * k + e["x"], region=w.region, k=k))
        return out

    def export(self, path):
        p = path.lower()
        if p.endswith(".png"):
            self.render(2).save(path)
        elif p.endswith(".csv"):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerows([[self.get(gx, y) for gx in range(self.W)] for y in range(self.H)])
        else:
            raise ValueError("export the whole wilderness as .png or .csv")

    def load(self, path):
        grid = [[int(v, 0) for v in r] for r in csv.reader(open(path)) if r]
        for y in range(min(self.H, len(grid))):
            for gx in range(min(self.W, len(grid[y]))):
                self.set(gx, y, grid[y][gx])
