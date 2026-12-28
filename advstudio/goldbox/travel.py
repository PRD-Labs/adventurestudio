"""
The other three ways the C64 Gold Box games move the party around the world.

PointWorld   Champions of Krynn (script 5): the overland picture (picture 121, 38x15 squares),
             the party at ($4BC3, $4BC4), and a list of location squares: two tables of columns
             and rows, one handler per location (it names the place and sets the level that
             'new_ecl(var)' loads).  Edit: move locations, rename them, change their level, add new.

RouteWorld   Curse of the Azure Bonds (scripts 70 and 81): travel between towns over the Moonsea
             map (picture 121).  Per town up to four journeys: destination town, days on the way,
             how you can travel (wilderness / trail / boat) and the encounter met on the way.
             Each town's journey menu is rewritten to match.

PortalWorld  Secret of the Silver Blades (script 18): the outdoor area is one 3D map divided into
             sectors.  A square's event byte (low 6 bits) is an exit code; leaving through it (facing
             the right way) moves the party to the square of another exit code, in the same or another
             sector.  Edit the arrival square and facing of every exit code and where each exit leads
             in each sector.

All three keep their data in the script's data tables and are edited in its ECL-C source.
"""
import re

from .overworld import Overworld, _data_tokens, HEX

MODES = {0: "wilderness only", 1: "boat or wilderness", 2: "trail or wilderness", 3: "boat only"}


class Tables:
    """Byte tables in the data { } blocks of an ECL-C source, by label."""

    def __init__(self, src):
        self.src = src
        self._index()

    def _index(self):
        self.toks = _data_tokens(self.src)
        self.lab = {t[2][:-1]: k for k, t in enumerate(self.toks) if t[2].endswith(":")}
        # a table that starts on the last 'exit;' of the code (its byte $00) and runs on into the data
        self.lead = {}
        for m in re.finditer(r"^(\w+):\s*\nexit;\s*\n\s*data \{", self.src, re.M):
            pos = m.end()
            k = next((i for i, t in enumerate(self.toks) if t[0] >= pos), None)
            if k is not None and m.group(1) not in self.lab:
                self.lab[m.group(1)] = k - 1
                self.lead[m.group(1)] = 1

    def has(self, name):
        return name in self.lab

    def size(self, name):
        k = self.lab[name] + 1
        n = self.lead.get(name, 0)
        while k < len(self.toks) and HEX.match(self.toks[k][2]):
            n += 1
            k += 1
        return n

    def get(self, name, n=None):
        k = self.lab[name] + 1
        out = [0] * self.lead.get(name, 0)
        while k < len(self.toks) and HEX.match(self.toks[k][2]) and (n is None or len(out) < n):
            out.append(int(self.toks[k][2], 16))
            k += 1
        return out

    def put(self, name, values, start=0):
        """Overwrite bytes in place (same length)."""
        lead = self.lead.get(name, 0)
        if start < lead:
            if any(int(v) != 0 for v in values[:lead - start]):
                raise ValueError("entry %d of %s is the script's last instruction and must stay 0" % (start, name))
            values, start = values[lead - start:], lead
        k0 = self.lab[name] + 1 + start - lead
        edits = []
        for i, v in enumerate(values):
            k = k0 + i
            if k >= len(self.toks) or not HEX.match(self.toks[k][2]):
                raise ValueError("table %s is shorter than %d bytes" % (name, start + len(values)))
            edits.append((k, "%02X" % (int(v) & 255)))
        s = self.src
        for k, txt in sorted(edits, key=lambda e: -self.toks[e[0]][0]):
            a, b, _ = self.toks[k]
            s = s[:a] + txt + s[b:]
        self.src = s
        self._index()

    def replace(self, name, old_n, values):
        """Replace the first old_n bytes with values (length may change)."""
        k = self.lab[name] + 1
        if old_n:
            a, b = self.toks[k][0], self.toks[k + old_n - 1][1]
            txt = " ".join("%02X" % (int(v) & 255) for v in values)
        else:
            a = b = self.toks[k - 1][1]
            txt = " " + " ".join("%02X" % (int(v) & 255) for v in values)
        self.src = self.src[:a] + txt + self.src[b:]
        self._index()


class _ScriptStructure:
    kind = "?"

    def __init__(self, module, ecl_id):
        self.m = module
        self.ecl = ecl_id
        self.ch = module.chunk_by_id("ECLXX", ecl_id)
        self.path = module.chunk_path("ECLXX", self.ch)
        self.src = module.ecl_source(ecl_id)
        if not self.parse():
            raise ValueError("not found")

    @classmethod
    def detect(cls, module):
        out = []
        if module.meta.get("ecl_format") != "c":
            return out
        for ch in module.container("ECLXX")["chunks"]:
            try:
                out.append(cls(module, ch["id"]))
            except (ValueError, OSError, KeyError, IndexError):
                pass
        return out

    def compile(self):
        from .eclc import compile_source
        dia, base = self.m.ecl_args()
        return compile_source(self.src, dia, base, self.m.ecl_names(self.ch["id"]))

    def save(self):
        n = len(self.compile())
        open(self.path, "w").write(self.m.ecl_named(self.src, self.ch["id"]))
        return n


# ----------------------------------------------------------------------------- Champions of Krynn
PT_RE = re.compile(r"(\w+) = (tbl_\w+)\[(\w+)\];\s*\n\s*if \(\1 == (\w+)\) \{\s*\n\s*\1 = (tbl_\w+)\[\3\];\s*\n\s*if \(\1 != (\w+)\)")


class PointWorld(Overworld):
    kind = "points"

    def parse(self):
        m = PT_RE.search(self.src)
        if not m:
            return False
        self.x_tbl, idx, self.xvar, self.y_tbl, self.yvar = m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        c = re.search(r"if \((\d+) >= %s\) %s = 0;" % (re.escape(idx), re.escape(idx)), self.src[m.end():m.end() + 400])
        d = re.search(r"on \(%s\) goto ([\w, ]+);" % re.escape(idx), self.src[m.end():])
        if not c or not d:
            return False
        self.count = int(c.group(1))
        cs = m.end() + c.start(1)
        self.count_span = (cs, cs + len(c.group(1)))
        self.codes = [t.strip() for t in d.group(1).split(",")]
        ds = m.end() + d.start(1)
        self.disp_span = (ds, ds + len(d.group(1)))
        self.disp_kind = "goto"
        self.dest = idx
        self.t = Tables(self.src)
        if not (self.t.has(self.x_tbl) and self.t.has(self.y_tbl)):
            return False
        pm = re.search(r"\bpicture\((\d+)\)", self.src)
        self.picture = int(pm.group(1)) if pm else None
        self.W, self.H = 38, 15
        self.tables = []
        return True

    def entries(self):
        xs, ys = self.t.get(self.x_tbl, self.count), self.t.get(self.y_tbl, self.count)
        return [{"x": xs[i], "y": ys[i], "code": i} for i in range(1, min(self.count, len(self.codes)))]

    def move(self, code, x, y):
        self.t.put(self.x_tbl, [x], start=code)
        self.t.put(self.y_tbl, [y], start=code)
        self.src = self.t.src
        self.parse()

    def place(self, x, y, code):
        if code is None or code <= 0:
            return
        self.move(code, x, y)

    def add_location(self, template, name, dest, x=0, y=0):
        n = Overworld.add_location(self, template, name, dest)      # new handler + dispatch entry
        # grow both coordinate tables by one entry and raise the count
        t = Tables(self.src)
        xs, ys = t.get(self.x_tbl, self.count), t.get(self.y_tbl, self.count)
        t.replace(self.y_tbl, self.count, ys + [y])
        t.replace(self.x_tbl, self.count, xs + [x])
        self.src = t.src
        a, b = re.search(r"if \((\d+) >= %s\) %s = 0;" % (re.escape(self.dest), re.escape(self.dest)), self.src).span(1)
        self.src = self.src[:a] + str(self.count + 1) + self.src[b:]
        self.parse()
        return n

    def set_cell(self, r, c, code, alt=0):
        if code:
            self.move(code, c, r)

    def export(self, path, alt=0):
        import csv
        import json
        rows = [{"code": e["code"], "x": e["x"], "y": e["y"], "name": self.location(e["code"])["name"],
                 "level": self.location(e["code"])["dest"]} for e in self.entries()]
        if path.lower().endswith(".json"):
            json.dump({"format": "goldbox-locations/1", "script": self.ecl, "locations": rows}, open(path, "w"), indent=1)
        else:
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["code", "x", "y", "name", "level"])
                w.writeheader()
                w.writerows(rows)

    def load(self, path, alt=0):
        import csv
        import json
        rows = json.load(open(path))["locations"] if path.lower().endswith(".json") else list(csv.DictReader(open(path, newline="")))
        for r in rows:
            code = int(r["code"])
            if 0 < code < len(self.codes):
                self.move(code, int(r["x"]), int(r["y"]))
                name = r.get("name")
                lv = r.get("level")
                loc = self.location(code)
                if (name and name != loc["name"]) or (lv not in (None, "", "None") and int(lv) != loc["dest"]):
                    self.set_location(code, name=name or None,
                                      dest=int(lv) if lv not in (None, "", "None") and loc["dest"] is not None else None)
        return rows

    def grid(self, alt=0):
        g = [[0] * self.W for _ in range(self.H)]
        for e in self.entries():
            if 0 <= e["y"] < self.H and 0 <= e["x"] < self.W:
                g[e["y"]][e["x"]] = e["code"]
        return g


# ----------------------------------------------------------------------------- Azure Bonds
class RouteWorld(_ScriptStructure):
    kind = "routes"

    def parse(self):
        s = self.src
        m = re.search(r"(\w+) = (\w+) \* 4;\s*\n\s*(\w+) = \1;\s*\n\s*(\w+) = (tbl_\w+)\[\1\];", s)
        if not m:
            return False
        self.town_var, self.route_var, self.dest_tbl = m.group(2), m.group(3), m.group(5)
        tm = re.search(r"(\w+) = (tbl_\w+)\[%s\];\s*\n\s*(\w+) = (tbl_\w+)\[%s\];" % (re.escape(self.route_var), re.escape(self.route_var)), s)
        if not tm:
            return False
        self.days_tbl, self.mode_tbl = tm.group(2), tm.group(4)
        em = re.search(r"\w+ = (tbl_\w+)\[%s\];\s*\n\s*\w+ = (tbl_\w+)\[%s\];\s*\n\s*on \(" % (re.escape(self.route_var), re.escape(self.route_var)), s)
        self.enc_tbl = em.group(2) if em else None
        # town names: the 'on (town)' whose handlers set text(...) = "NAME"
        lines = s.split("\n")
        labs = {mm.group(1): i for i, l in enumerate(lines) for mm in [re.match(r"^\s*(\w+):\s*$", l)] if mm}
        self.names, self.name_labels = None, None
        for om in re.finditer(r"on \(%s\) goto ([\w, ]+);" % re.escape(self.town_var), s):
            labels = [x.strip() for x in om.group(1).split(",")]
            names = []
            for lb in labels:
                i = labs.get(lb)
                nm = None
                if i is not None:
                    for l in lines[i + 1:i + 3]:
                        q = re.search(r'text\(\w+\) = "([^"]*)"', l)
                        if q:
                            nm = q.group(1)
                            break
                names.append(nm)
            if sum(1 for x in names if x) >= len(names) // 2:
                self.names, self.name_labels = names, labels
                break
        if not self.names:
            return False
        # the journey menus: on (current town) goto ...  ->  vmenu(...)
        self.menu_of, self.menu_ro = {}, {}
        for om in re.finditer(r"on \((\w+)\) goto ([\w, ]+);", s):
            labels = [x.strip() for x in om.group(2).split(",")]
            found, ro = {}, {}
            for k, lb in enumerate(labels):
                if labels.index(lb) != k:          # a shared label is the 'can't travel from here' default
                    continue
                if labels.count(lb) > 1 and k == 0 and lb == max(set(labels), key=labels.count):
                    pass                           # first user of the default keeps it: it is a real menu too
                i = labs.get(lb)
                if i is None:
                    continue
                if i + 1 < len(lines) and "vmenu(" in lines[i + 1]:
                    found[k] = lb
                elif any("vmenu(" in l for l in lines[i + 1:i + 4]):
                    ro[k] = lb                     # menu behind a condition: shown, not rewritten
            if len(found) >= 2:
                self.cur_var = om.group(1)
                self.menu_of, self.menu_ro = found, ro
                break
        self.t = Tables(s)
        if not all(self.t.has(x) for x in (self.dest_tbl, self.days_tbl, self.mode_tbl)):
            return False
        pm = re.search(r"\bpicture\((\d+)\)", s)
        self.picture = int(pm.group(1)) if pm else None
        self.ntowns = min(len(self.names), self.t.size(self.dest_tbl) // 4)
        return True

    def town_name(self, k):
        return (self.names[k] if 0 <= k < len(self.names) and self.names[k] else "TOWN %d" % k)

    def _menu_items(self, town):
        lb = self.menu_of.get(town) or self.menu_ro.get(town)
        if lb is None:
            return None
        m = re.search(r"^\s*%s:\s*\n(?:.*\n){0,3}?\s*\w+ = vmenu\(([^\n]*)\);" % re.escape(lb), self.src, re.M)
        return re.findall(r'"([^"]*)"', m.group(1)) if m else None

    def routes(self, town):
        items = self._menu_items(town)
        n = len(items) if items is not None else 0
        b = town * 4
        dests = self.t.get(self.dest_tbl)[b:b + 4]
        days = self.t.get(self.days_tbl)[b:b + 4]
        modes = self.t.get(self.mode_tbl)[b:b + 4]
        enc = self.t.get(self.enc_tbl)[b:b + 4] if self.enc_tbl else [0] * 4
        return [{"dest": dests[i], "days": days[i], "mode": modes[i], "encounter": enc[i] if i < len(enc) else 0,
                 "label": items[i] if items and i < len(items) else ""} for i in range(n)]

    def set_routes(self, town, routes):
        if town in self.menu_ro:
            raise ValueError("%s's journey menu depends on the story (two menus behind a condition); edit it in EDIT EVENTS"
                             % self.town_name(town))
        if town not in self.menu_of:
            raise ValueError("%s has no journey menu in this script (the game never lets you travel from it)" % self.town_name(town))
        if not 1 <= len(routes) <= 4:
            raise ValueError("a town has 1 to 4 journeys")
        b = town * 4
        pad = lambda key: [int(r[key]) for r in routes] + [0] * (4 - len(routes))
        self.t.put(self.dest_tbl, pad("dest"), start=b)
        self.t.put(self.days_tbl, pad("days"), start=b)
        self.t.put(self.mode_tbl, pad("mode"), start=b)
        if self.enc_tbl:
            self.t.put(self.enc_tbl, pad("encounter"), start=b)
        self.src = self.t.src
        lb = self.menu_of[town]
        from .design import _txt
        labels = [_txt(r.get("label") or self.town_name(int(r["dest"]))) for r in routes]

        def fix(m):
            first = re.match(r'\s*(text\([^)]*\)|"[^"]*")', m.group(2))
            head = first.group(1) if first else '"WHERE WILL YOU TRAVEL?"'
            return m.group(1) + head + ", " + ", ".join('"%s"' % x for x in labels) + ");"
        self.src = re.sub(r"(^\s*%s:\s*\n\s*\w+ = vmenu\()([^\n]*)\);" % re.escape(lb), fix, self.src, count=1, flags=re.M)
        self.parse()

    def menu_heads(self):
        """The headings of the journey menus (the first text of each vmenu), never renamed."""
        return {m.group(1) for m in re.finditer(r'vmenu\(\s*"([^"]*)"', self.src)}

    def rename_town(self, k, name):
        from .design import _txt
        old = self.names[k]
        lb = self.name_labels[k]
        self.src = re.sub(r'(^\s*%s:\s*\n\s*text\(\w+\) = ")[^"]*(")' % re.escape(lb), lambda m: m.group(1) + _txt(name) + m.group(2),
                          self.src, count=1, flags=re.M)
        if old:       # menu items that showed the old name
            self.src = self.src.replace('"%s"' % old, '"%s"' % _txt(name)) if old not in self.menu_heads() else self.src
        self.parse()


# ----------------------------------------------------------------------------- Silver Blades
class PortalWorld(_ScriptStructure):
    kind = "portals"

    def parse(self):
        s = self.src
        m = re.search(r"(\w+) = (\w+) & 63;", s)
        if not m:
            return False
        self.code_var = m.group(1)
        om = re.search(r"on \((\w+)\) goto ([\w, ]+);\s*\n\s*(\w+):\s*\n\s*(\w+) = (tbl_\w+)\[%s\];" % re.escape(self.code_var), s)
        if not om:
            return False
        self.sector_var = om.group(1)
        labels = [x.strip() for x in om.group(2).split(",")]
        lines = s.split("\n")
        labs = {mm.group(1): i for i, l in enumerate(lines) for mm in [re.match(r"^\s*(\w+):\s*$", l)] if mm}
        self.sector_tbl, self.sector_alt = [], []
        for lb in labels:
            i = labs.get(lb)
            a = b = None
            if i is not None:
                for l in lines[i + 1:i + 3]:
                    q = re.search(r"= (tbl_\w+)\[%s\];" % re.escape(self.code_var), l)
                    if q and a is None:
                        a = q.group(1)
                    elif q:
                        b = q.group(1)
            self.sector_tbl.append(a)
            self.sector_alt.append(b)
        if sum(1 for x in self.sector_tbl if x) < 2:
            return False
        ams = list(re.finditer(r"var_C04B = (tbl_\w+)\[(\w+)\];\s*\n\s*var_C04C = (tbl_\w+)\[\2\];", s))
        am = max(ams, key=lambda x: Tables(s).size(x.group(1)) if Tables(s).has(x.group(1)) else 0) if ams else None
        fm = re.search(r"(\w+) = (tbl_\w+)\[%s\];\s*\n\s*if \(\1 == var_C04D\)" % re.escape(self.code_var), s)
        if not am or not fm:
            return False
        self.ax_tbl, self.ay_tbl, self.face_tbl = am.group(1), am.group(3), fm.group(2)
        self.t = Tables(s)
        self.ncodes = self.t.size(self.ax_tbl)
        lm = re.search(r"load_files\((\d+),", s)
        self.geo = int(lm.group(1)) if lm else None
        return True

    @property
    def nsectors(self):
        return len(self.sector_tbl)

    def exits(self):
        ax, ay, f = self.t.get(self.ax_tbl), self.t.get(self.ay_tbl), self.t.get(self.face_tbl)
        return [{"code": k, "x": ax[k], "y": ay[k], "facing": f[k]} for k in range(self.ncodes)]

    def set_exit(self, code, x, y, facing):
        for tbl, v in ((self.ax_tbl, x), (self.ay_tbl, y), (self.face_tbl, facing)):
            self.t.put(tbl, [v], start=code)
        self.src = self.t.src

    def links(self, sector):
        """exit code -> (destination code, changes sector?) for one sector; 255 = no exit."""
        tbl = self.sector_tbl[sector]
        if not tbl:
            return []
        return self.t.get(tbl, self.ncodes)

    def set_link(self, sector, code, value):
        tbl = self.sector_tbl[sector]
        if not tbl:
            raise ValueError("sector %d has no exit table" % sector)
        self.t.put(tbl, [value], start=code)
        self.src = self.t.src

    def find_all(self, module):
        return module
