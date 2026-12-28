"""
Overworld (overland) maps.

Several C64 Gold Box games keep their overland map inside an event script: the background is a
full-screen picture (one map square per 8x8 character cell, usually 38x15) and the squares are
a table of codes, one row table per map row, looked up as

    on (row) goto R0, R1, ...;          R0: code = tbl_9965[col];  ...
    on (code) goto C0, C1, C2, ...;     one handler per code

Codes are locations (a handler that prints a description and loads another level with new_ecl)
or terrain (handlers that print a message saying the party can't go that way).  Found in Death Knights of Krynn
(scripts 17 and 18) and Buck Rogers (53 and 68); Overworld.detect() finds any script built this way.

Everything is edited in the script's ECL-C source, so it builds like any other edit:
  * set_cell() changes a table byte,
  * set_location() changes a location's description or destination level,
  * add_location() clones an existing location's handler as a new code.
Import/export: CSV, JSON and an indexed PNG (pixel value = code).
"""
import csv
import json
import re

from PIL import Image

LABEL_LINE = re.compile(r"^\s*([A-Za-z_]\w*):\s*$")
ON_RE = re.compile(r"^\s*on \((\w+)\) (goto|call) ([\w, +]+);", re.M)
GET_RE = re.compile(r"(\w+) = (\w+)\[(\w+)\];")
HEX = re.compile(r"^[0-9A-Fa-f]{2}$")


def _data_tokens(src):
    """[(start, end, text)] of every token inside data { } blocks."""
    out = []
    for m in re.finditer(r"^[ \t]*data \{(.*?)\}", src, re.M | re.S):
        base = m.start(1)
        for t in re.finditer(r"\S+", m.group(1)):
            out.append((base + t.start(), base + t.end(), t.group()))
    return out


def _label_lines(lines):
    return {m.group(1): i for i, l in enumerate(lines) for m in [LABEL_LINE.match(l)] if m}


class Overworld:
    kind = "grid"
    def __init__(self, module, ecl_id, src=None):
        self.m = module
        self.ecl = ecl_id
        self.ch = module.chunk_by_id("ECLXX", ecl_id)
        self.path = module.chunk_path("ECLXX", self.ch)
        self.src = src if src is not None else module.ecl_source(ecl_id)
        if not self.parse():
            raise ValueError("script %d has no overland table" % ecl_id)

    # ------------------------------------------------------------------ structure
    @classmethod
    def detect(cls, module):
        out = []
        if module.meta.get("ecl_format") != "c":
            return out
        for ch in module.container("ECLXX")["chunks"]:
            try:
                ow = cls(module, ch["id"])
                out.append(ow)
            except (ValueError, OSError):
                pass
        return out

    def parse(self):
        lines = self.src.split("\n")
        labs = _label_lines(lines)
        best = None
        for m in ON_RE.finditer(self.src):
            targets = [t.strip() for t in m.group(3).split(",")]
            if len(targets) < 6:
                continue
            rows = []
            for t in targets:
                i = labs.get(t)
                gets = []
                if i is not None:
                    for l in lines[i + 1:i + 5]:
                        for g in GET_RE.finditer(l):
                            gets.append(g.groups())
                        if LABEL_LINE.match(l) or l.strip().startswith(("return;", "goto")):
                            break
                rows.append(gets)
            if sum(1 for r in rows if r) < len(rows) * 0.7:
                continue
            first = next(r for r in rows if r)
            dest, _tbl, colvar = first[0]
            if best is None or len(targets) > len(best[1]):
                best = (m.group(1), targets, rows, dest, colvar)
        if not best:
            return False
        self.rowvar, row_targets, rows, self.dest, self.colvar = best
        if {self.rowvar, self.colvar} & {"var_C04B", "var_C04C"}:
            return False          # a table over a 3D level's squares, not an overland map
        self.H = len(rows)
        nalt = max(len(r) for r in rows)
        self.tables = [[(r[a][1] if a < len(r) else None) for r in rows] for a in range(nalt)]
        # dispatch on the code variable: the 'on' with most targets
        disp = [m for m in ON_RE.finditer(self.src) if m.group(1) == self.dest]
        toks = _data_tokens(self.src)
        if disp:
            d = max(disp, key=lambda m: len(m.group(3).split(",")))
            self.disp_span = d.span(3)
            self.disp_kind = d.group(2)
            self.codes = [t.strip() for t in d.group(3).split(",")]
        else:                     # a terrain-only grid (the engine reads the code; no handlers in the script)
            self.disp_span, self.disp_kind = None, None
            self.codes = []
        self._toks = toks
        self._lab_tok = {t[2][:-1]: k for k, t in enumerate(toks) if t[2].endswith(":")}
        # width: hex bytes from a row label to the next label
        widths = []
        for name in self.tables[0]:
            if name in self._lab_tok:
                k = self._lab_tok[name] + 1
                n = 0
                while k < len(toks) and HEX.match(toks[k][2]):
                    n += 1
                    k += 1
                widths.append(n)
        if not widths:
            return False
        widths.sort()
        self.W = widths[len(widths) // 2] if widths[len(widths) // 2] > 0 else max(widths)
        if self.W > 40 and not self.codes:
            return False          # per-sector exit tables (Silver Blades), edited in TRAVEL
        self.picture = None
        for pm in re.finditer(r"\bpicture\((\d+)\)", self.src):
            pid = int(pm.group(1))
            try:
                c = self.m.container("PICXX")
                g = self.m.graphic("PICXX", c["chunks"][c["index_map"][pid]])
                if (getattr(g, "w", 0), getattr(g, "h", 0)) == (self.W, self.H):
                    self.picture = pid
                    break
            except Exception:
                continue
        return True

    # ------------------------------------------------------------------ grid
    def _cell_tok(self, alt, r, c):
        name = self.tables[alt][r]
        if name not in self._lab_tok:
            return None
        k = self._lab_tok[name] + 1
        n = 0
        while k < len(self._toks):
            if HEX.match(self._toks[k][2]):
                if n == c:
                    return k
                n += 1
            k += 1
        return None

    def grid(self, alt=0):
        out = []
        for r in range(self.H):
            row = []
            for c in range(self.W):
                k = self._cell_tok(alt, r, c)
                row.append(int(self._toks[k][2], 16) if k is not None else 0)
            out.append(row)
        return out

    def set_grid(self, grid, alt=0):
        edits = []
        for r in range(min(self.H, len(grid))):
            for c in range(min(self.W, len(grid[r]))):
                k = self._cell_tok(alt, r, c)
                if k is not None and int(self._toks[k][2], 16) != grid[r][c] & 255:
                    edits.append((k, "%02X" % (grid[r][c] & 255)))
        self._apply_tok_edits(edits)

    def set_cell(self, r, c, code, alt=0):
        k = self._cell_tok(alt, r, c)
        if k is not None:
            self._apply_tok_edits([(k, "%02X" % (code & 255))])

    def _apply_tok_edits(self, edits):
        s = self.src
        for k, txt in sorted(edits, key=lambda e: -self._toks[e[0]][0]):
            a, b, _ = self._toks[k]
            s = s[:a] + txt + s[b:]
        self.src = s
        self.parse()

    # ------------------------------------------------------------------ locations
    def _block(self, code):
        """(start_line, end_line) of the handler for a code."""
        if not 0 <= code < len(self.codes):
            return None
        lines = self.src.split("\n")
        labs = _label_lines(lines)
        lab = self.codes[code]
        i = labs.get(lab)
        if i is None:
            return None
        others = {labs[l] for l in self.codes if l in labs and labs[l] > i}
        j = min(others) if others else len(lines)
        for k in range(i + 1, j):           # a top-level label that isn't nested ends the block
            if LABEL_LINE.match(lines[k]) and not lines[k].startswith((" ", "\t")) and not lines[i].startswith((" ", "\t")):
                j = k
                break
        return i, min(j, i + 60)

    def location(self, code):
        b = self._block(code)
        lines = self.src.split("\n")
        text = "\n".join(lines[b[0]:b[1]]) if b else ""
        name = re.search(r'(?:print(?:clear)?\(|text\(\w+\) = )"((?:[^"\\]|\\.)*)"', text)
        dest = re.search(r"\bnew_ecl\((\d+)\)", text)
        if not dest:
            dv = self._dest_var()
            if dv:
                dest = re.search(r"\b%s = (\d+);" % re.escape(dv), text)
        blocked = None
        for m in re.finditer(r"if \(%s == %d\) printclear\(\"([^\"]*)\"\)" % (re.escape(self.dest), code), self.src):
            blocked = m.group(1)
        if not 0 <= code < len(self.codes):
            return {"code": code, "label": None, "name": "", "dest": None, "blocked": None, "shared_with": []}
        same = [k for k, l in enumerate(self.codes) if l == self.codes[code]]
        return {"code": code, "label": self.codes[code], "name": name.group(1) if name else "",
                "dest": int(dest.group(1)) if dest else None, "blocked": blocked,
                "shared_with": [k for k in same if k != code]}

    def _dest_var(self):
        """A variable the script hands to new_ecl() (CoK: new_ecl(var_4C25) after the handler set it)."""
        m = re.search(r"\bnew_ecl\((var_\w+)\)", self.src)
        return m.group(1) if m else None

    def locations(self):
        n = len(self.codes)
        if not n:                 # terrain-only grid: list the codes that occur
            n = max([v for row in self.grid() for v in row] + [0]) + 1
        return [self.location(k) for k in range(n)]

    def set_location(self, code, name=None, dest=None):
        b = self._block(code)
        if not b:
            raise ValueError("no handler for code %d" % code)
        if self.location(code)["shared_with"]:
            raise ValueError("code %d shares its handler with codes %s; add a new location instead" %
                             (code, self.location(code)["shared_with"]))
        lines = self.src.split("\n")
        seg = "\n".join(lines[b[0]:b[1]])
        if name is not None:
            from .design import _txt
            seg, n = re.subn(r'((?:print(?:clear)?\(|text\(\w+\) = )")((?:[^"\\]|\\.)*)(")', lambda m: m.group(1) + _txt(name) + m.group(3), seg, count=1)
            if not n and name.strip():
                sl = seg.split("\n")
                ind = re.match(r"\s*", sl[1] if len(sl) > 1 else "").group()
                sl.insert(1, '%sprintclear("%s");' % (ind, _txt(name)))
                seg = "\n".join(sl)
        if dest is not None:
            seg, n = re.subn(r"\bnew_ecl\(\d+\)", "new_ecl(%d)" % int(dest), seg, count=1)
            dv = self._dest_var()
            if not n and dv:
                seg, n = re.subn(r"\b%s = \d+;" % re.escape(dv), "%s = %d;" % (dv, int(dest)), seg, count=1)
            if not n:
                sl = seg.rstrip("\n").split("\n")
                last = max(i for i, l in enumerate(sl) if l.strip())
                ind = re.match(r"\s*", sl[last]).group()
                pos = last if sl[last].strip() in ("exit;", "return;") or sl[last].strip().startswith("goto ") else last + 1
                sl.insert(pos, "%snew_ecl(%d);" % (ind, int(dest)))
                seg = "\n".join(sl)
        lines[b[0]:b[1]] = seg.split("\n")
        self.src = "\n".join(lines)
        self.parse()

    def add_location(self, template, name, dest):
        """Clone the handler of code `template` as a new code; returns the new code."""
        if self.disp_span is None:
            raise ValueError("this map has terrain codes only; the engine reads them, there are no location handlers")
        b = self._block(template)
        if not b:
            raise ValueError("no handler for code %d" % template)
        lines = self.src.split("\n")
        body = []
        depth = 0
        for l in lines[b[0]:b[1]]:
            code = re.sub(r'"(?:[^"\\]|\\.)*"', "", l.split("//")[0])
            if code.strip().startswith("}") and depth == 0:
                break
            depth += code.count("{") - code.count("}")
            body.append(l)
        body += ["}"] * max(0, depth)
        indent = len(body[0]) - len(body[0].lstrip())
        body = [l[indent:] if l[:indent].strip() == "" else l for l in body]
        defined = [LABEL_LINE.match(l).group(1) for l in body if LABEL_LINE.match(l)]
        n = len(self.codes)
        ren = {d: "%s_loc%d" % (d, n) for d in defined}
        txt = "\n".join(body)
        for a, b2 in sorted(ren.items(), key=lambda kv: -len(kv[0])):
            txt = re.sub(r"\b%s\b" % re.escape(a), b2, txt)
        txt += "\nexit;"
        newlab = ren[self.codes[template]]
        a, z = self.disp_span
        self.src = self.src[:z] + ", " + newlab + self.src[z:]
        from .design import BEGIN
        i = self.src.find(BEGIN)
        block = "\n// overland location %d (copied from location %d)\n%s\n" % (n, template, txt)
        self.src = (self.src[:i].rstrip() + "\n" + block + "\n" + self.src[i:]) if i >= 0 else self.src.rstrip() + "\n" + block
        self.parse()
        self.set_location(n, name=name, dest=dest)
        return n

    # ------------------------------------------------------------------ save / check
    def compile(self):
        from .eclc import compile_source
        dia, base = self.m.ecl_args()
        return compile_source(self.src, dia, base, self.m.ecl_names(self.ch["id"]))

    def save(self):
        code = self.compile()
        open(self.path, "w").write(self.m.ecl_named(self.src, self.ch["id"]))
        return len(code)

    # ------------------------------------------------------------------ import / export
    def to_json(self, alt=0):
        return {"format": "goldbox-overland/1", "script": self.ecl, "width": self.W, "height": self.H,
                "picture": self.picture, "grid": self.grid(alt),
                "locations": [l for l in self.locations()]}

    def export(self, path, alt=0):
        p = path.lower()
        if p.endswith(".csv"):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerows(self.grid(alt))
        elif p.endswith(".json"):
            json.dump(self.to_json(alt), open(path, "w"), indent=1)
        elif p.endswith(".png"):
            im = Image.new("P", (self.W, self.H))
            im.putpalette(code_palette())
            im.putdata([v for row in self.grid(alt) for v in row])
            im.save(path)
        else:
            raise ValueError("export as .csv, .json or .png")

    def load(self, path, alt=0):
        p = path.lower()
        if p.endswith(".csv"):
            grid = [[int(v, 0) for v in row] for row in csv.reader(open(path)) if row]
        elif p.endswith(".json"):
            grid = json.load(open(path))["grid"]
        elif p.endswith(".png"):
            im = Image.open(path)
            if im.mode != "P":
                raise ValueError("use an indexed PNG whose pixel values are the codes")
            px = list(im.getdata())
            grid = [px[r * im.width:(r + 1) * im.width] for r in range(im.height)]
        else:
            raise ValueError("import from .csv, .json or .png")
        self.set_grid(grid, alt)
        return grid


def code_palette():
    import colorsys
    pal = [0, 0, 0]
    for i in range(1, 256):
        r, g, b = colorsys.hsv_to_rgb((i * 0.618) % 1, 0.65, 1.0 if i < 20 else 0.6)
        pal += [int(r * 255), int(g * 255), int(b * 255)]
    return pal


def guess_picture(ow):
    """The full-screen picture that best matches the grid: cells with the same code should look alike.
    Used when the script itself shows no picture of the grid's size."""
    import math
    from collections import Counter, defaultdict
    m = ow.m
    c = m.container("PICXX")
    grid = ow.grid()
    best = None
    for ch in c["chunks"]:
        try:
            g = m.graphic("PICXX", ch)
        except Exception:
            continue
        if type(g).__name__ != "BigPicture" or (g.w, g.h) != (ow.W, ow.H):
            continue
        im = g.render(0, 1).convert("RGB")
        px = im.load()
        by = defaultdict(Counter)
        for r in range(ow.H):
            for col in range(ow.W):
                cc = Counter(px[col * 8 + x, r * 8 + y] for y in range(8) for x in range(8)).most_common(2)
                key = tuple(sorted(k for k, _ in cc))
                by[key][grid[r][col]] += 1
        n = ow.W * ow.H
        h = 0.0
        for cnt in by.values():
            t = sum(cnt.values())
            h += sum(-(v / n) * math.log(v / t) for v in cnt.values())
        if best is None or h < best[0]:
            best = (h, ch["id"])
    return best[1] if best else None
