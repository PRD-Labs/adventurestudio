"""
Import / export of dungeon maps (GEOXX, 16x16) in plain formats.

  .txt   exact text form you can edit in any text editor:
           16 rows of 16 tokens  NESW.dddd.SS   (wall graphic per side as hex digits,
           door type per side 0-3, square byte as 2 hex digits), then an ASCII drawing
           of the map as comment lines ('#') that is ignored when the file is read back.
  .json  the module's own format (walls / doors / square arrays)
  .png   picture of the map (export only)
  .csv   the square bytes only, 16x16 numbers (import changes only the square bytes)
"""
import csv
import json

from .formats import GeoMap, DIRS

HEADER = "# goldbox-geo-text/1  token per square: NESW wall graphics (hex) . NESW doors (0-3) . square byte (hex)"


def to_text(g):
    out = [HEADER]
    for y in range(16):
        out.append(" ".join("%s.%s.%02X" % ("".join("%X" % g.walls[d][y][x] for d in DIRS),
                                             "".join(str(g.doors[d][y][x]) for d in DIRS), g.square[y][x])
                            for x in range(16)))
    out.append("#")
    out += ["# " + l for l in ascii_drawing(g)]
    return "\n".join(out) + "\n"


def ascii_drawing(g):
    lines = []
    for y in range(16):
        top, mid = "", ""
        for x in range(16):
            n = g.walls["N"][y][x]
            top += "+" + ("==" if g.doors["N"][y][x] else ("--" if n else "  "))
            w = g.walls["W"][y][x]
            mid += ("[" if g.doors["W"][y][x] else ("|" if w else " ")) + "  "
        top += "+"
        mid += "|" if g.walls["E"][y][15] else " "
        lines += [top, mid]
    lines.append("+" + "+".join("--" if g.walls["S"][15][x] else "  " for x in range(16)) + "+")
    return lines


def from_text(text):
    g = GeoMap()
    rows = [l.split() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    if len(rows) < 16 or any(len(r) < 16 for r in rows[:16]):
        raise ValueError("expected 16 rows of 16 squares")
    for y in range(16):
        for x in range(16):
            try:
                w, d, sq = rows[y][x].split(".")
                for k, dd in enumerate(DIRS):
                    g.walls[dd][y][x] = int(w[k], 16)
                    g.doors[dd][y][x] = int(d[k]) & 3
                g.square[y][x] = int(sq, 16) & 255
            except (ValueError, IndexError):
                raise ValueError("row %d, square %d: %r is not NESW.dddd.SS" % (y, x, rows[y][x]))
    return g


def export_map(g, path):
    p = path.lower()
    if p.endswith(".txt"):
        open(path, "w").write(to_text(g))
    elif p.endswith(".json"):
        json.dump(g.to_json(), open(path, "w"), indent=1)
    elif p.endswith(".png"):
        from .module import render_map_png
        render_map_png(g, path)
    elif p.endswith(".csv"):
        with open(path, "w", newline="") as f:
            csv.writer(f).writerows(g.square)
    else:
        raise ValueError("export as .txt, .json, .png or .csv")


def import_map(path, g=None):
    p = path.lower()
    if p.endswith(".txt"):
        return from_text(open(path).read())
    if p.endswith(".json"):
        return GeoMap.from_json(json.load(open(path)))
    if p.endswith(".csv"):
        g = g or GeoMap()
        rows = [[int(v, 0) for v in r] for r in csv.reader(open(path)) if r]
        for y in range(min(16, len(rows))):
            for x in range(min(16, len(rows[y]))):
                g.square[y][x] = rows[y][x] & 255
        return g
    raise ValueError("import from .txt, .json or .csv")
