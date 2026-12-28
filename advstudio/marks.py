"""
Secret marks and the code wheel.

Each class has its own secret signs - a thief's chalk mark by a door, a soldier's notch on a
milestone, a priest's sign on a lintel, a mage's sigil.  A message is a PAIR of marks, and only
the printed code wheel reads it: three discs pinned together, like the old games' code wheels.

    the great disc     twelve marks round its rim; under the other discs, a ring of letters
    the middle disc    twelve marks round its rim, an arrow, letters - and holes cut in it
    the reading disc   a pointer, and a window for each class

Turn the middle disc's arrow to the first mark (on the great disc), then the reading disc's
pointer to the second mark (on the middle disc), and look through your class's window: each
letter of the word shows either on the middle disc or, through a hole in it, on the great disc.
Every word is split between the two, so neither disc alone says anything; and any other pair of
marks, or another class's window, shows a jumble of letters - no nonsense words are needed.

A mark is one character of the game's font: twelve rarely used ones are given over to them
(SLOTS: @ [ ] ^ <- # $ * ; < = >) and drawn in the font editor.

In a script:   say "Chalked by the door: {mark thief SAFE}"
If someone in the party is of that class the text shows the pair of marks that spells SAFE to
them; if nobody is, a pair that spells nothing to that class.

adventure.json "wheel": {"words": [up to 12 words, at most 11 letters], "seed": n}
Everything else - which pair spells which word, the holes, the letters - follows from the seed.
"""
import hashlib
import html
import random

from .script import screen_codes

CLASSES = ["fighter", "priest", "mage", "thief"]
SLOTS = [0, 27, 29, 30, 31, 35, 36, 42, 59, 60, 61, 62]      # screen codes given over to marks
SLOT_CHARS = "@[]^\u2190#$*;<=>"
N = len(SLOTS)
L = 11                          # letters in a window: the longest word
DEFAULT = {
    "words": ["SAFE", "DANGER", "TRAP", "TREASURE", "GUARDS", "FRIEND", "LIAR", "HIDDEN DOOR",
              "HOLY", "CURSED", "WATER", "AMBUSH"],
    "seed": 1,
}
FILL = "ABCDEFGHIKLMNOPRSTUW\u00b7\u00b7\u00b7\u00b7"   # the jumble (with dots, so no dot gives a word's end away)

# the default marks (8x8): simple scratched signs, drawn into the font's mark slots
DEFAULT_GLYPHS = [
    ["..XXXX..", ".X....X.", "X..XX..X", "X.X..X.X", "X.X..X.X", "X..XX..X", ".X....X.", "..XXXX.."],
    ["...XX...", "...XX...", "XXXXXXXX", "...XX...", "...XX...", "...XX...", "...XX...", "..XXXX.."],
    ["X......X", ".X....X.", "..X..X..", "...XX...", "...XX...", "..X..X..", ".X....X.", "X......X"],
    ["...XX...", "..X..X..", ".X....X.", "XXXXXXXX", ".X....X.", ".X....X.", ".X....X.", ".XXXXXX."],
    ["XXXXXXXX", "X......X", "X.XXXX.X", "X.X..X.X", "X.X..X.X", "X.XXXX.X", "X......X", "XXXXXXXX"],
    ["X..XX..X", "X..XX..X", "X..XX..X", "XXXXXXXX", "...XX...", "...XX...", "...XX...", "...XX..."],
    ["...X....", "..XXX...", ".X.X.X..", "...X....", "...X....", "...X....", "..X.X...", ".X...X.."],
    [".XXXXXX.", "X......X", "X......X", "X..XX..X", "X..XX..X", "X......X", "X......X", ".XXXXXX."],
    ["X.X.X.X.", ".X.X.X.X", "X.X.X.X.", "........", "........", "X.X.X.X.", ".X.X.X.X", "X.X.X.X."],
    ["XXXX....", "X..X....", "X..X....", "XXXXXXXX", "....X..X", "....X..X", "....XXXX", "........"],
    ["...XX...", "..XXXX..", ".XX..XX.", "XX....XX", "XX....XX", ".XX..XX.", "..XXXX..", "...XX..."],
    ["X.......", "XX......", "X.X.....", "X..X....", "X...X...", "X....X..", "X.....X.", "XXXXXXXX"],
]


def code(mark):
    return SLOTS[mark]


def draw_default_glyphs(font_png):
    """Put the default marks into the font's mark slots (an RGB 128x32 image)."""
    px = font_png.load()
    for i, g in enumerate(DEFAULT_GLYPHS):
        c = SLOTS[i]
        cx, cy = (c % 16) * 8, (c // 16) * 8
        for y in range(8):
            for x in range(8):
                px[cx + x, cy + y] = (255, 255, 255) if g[y][x] == "X" else (0, 0, 0)
    return font_png


def glyph_rows(font_png, mark):
    """The 8 rows of a mark as strings of X and . (from the adventure's font)."""
    im = font_png.convert("RGB")
    px = im.load()
    c = SLOTS[mark]
    cx, cy = (c % 16) * 8, (c // 16) * 8
    return ["".join("X" if sum(px[cx + x, cy + y]) > 200 else "." for x in range(8)) for y in range(8)]


# ---------------------------------------------------------------- the cipher
# 48 columns round the wheel: 12 sectors x 4 classes (column g = sector * 4 + class).  Each
# column has L cells, inner to outer.  The middle disc has a hole or a printed letter in each
# cell; the great disc a letter in each.  A class's window shows one column of the middle disc,
# and through its holes the great disc's column beneath.
#   middle disc turned to first mark i:   its sector m lies over the great disc's sector m + i
#   reading disc turned to second mark j: its pointer lies over the middle disc's sector j
#   class c's window lies K[c] sectors round from the pointer, in the c-th quarter of the sector
#   -> it shows middle sector s = j + K[c], and great-disc sector t = s + i
# Each word a class can read owns one middle sector s and one great sector t: the middle disc's
# letters there are the word's, and so are the great disc's letters under its holes.
K = {"fighter": 2, "priest": 5, "mage": 7, "thief": 10}


def words_of(doc):
    w = doc.get("wheel") or {}
    out = []
    for x in (w.get("words") if w.get("words") is not None else DEFAULT["words"]):
        x = " ".join(str(x).upper().split())[:L]
        if x and x not in out:
            out.append(x)
    return out[:N]


def _split_ok(hole, g, word):
    """A word's letters, in column g of the middle disc: some on it, some through its holes -
    neither disc alone spells much of it."""
    n = len(word.replace(" ", ""))
    h = sum(1 for p, ch in enumerate(word) if ch != " " and hole[p][g])
    if n < 2:
        return True
    return 1 <= h <= n - 1 and 0.3 * n <= h <= 0.7 * n


def layout(doc):
    """Everything the wheel is, worked out from its words and seed: the holes (runs of cells round
    each ring, to keep the cutting down), which sectors each word owns for each class (chosen so
    every word is split between the two discs), and the letters.  A layout in which some other
    pair of marks happens to spell a word is thrown away and the next one tried."""
    w = doc.get("wheel") or {}
    words = words_of(doc)
    for attempt in range(200):
        lay = _layout(words, "wheel-%s-%d" % (w.get("seed", DEFAULT["seed"]), attempt), attempt < 150)
        if lay and not _accidents(lay):
            return lay
    return _layout(words, "wheel-%s-x" % w.get("seed", DEFAULT["seed"]), False)


def _layout(words, seed, strict):
    rnd = random.Random(seed)
    hole = []                                   # hole[p][g]: runs of holes round each ring of cells
    for p in range(L):
        row = []
        state = rnd.random() < 0.5
        while len(row) < 4 * N:
            row += [state] * rnd.choice((3, 4, 4, 5, 6, 7))
            state = not state
        k = rnd.randrange(4 * N)
        hole.append((row[k:] + row[:k])[:4 * N])
    own_s, own_t = {}, {}                       # [class][word] -> middle sector, great sector
    for c in CLASSES:
        q = CLASSES.index(c)
        ss = _match(words, lambda wd, sec: _split_ok(hole, sec * 4 + q, wd.ljust(L)), rnd)
        if ss is None:                          # (each word its own middle sector: its own second mark)
            if strict:
                return None
            ss = rnd.sample(range(N), N)
        tt = rnd.sample(range(N), N)
        own_s[c] = {wd: ss[k] for k, wd in enumerate(words)}
        own_t[c] = {wd: tt[k] for k, wd in enumerate(words)}
    mid = [[None if hole[p][g] else rnd.choice(FILL) for p in range(L)] for g in range(4 * N)]
    great = [[rnd.choice(FILL) for _ in range(L)] for _ in range(4 * N)]
    for c in CLASSES:
        q = CLASSES.index(c)
        for wd in words:
            text = wd.ljust(L, "\u00b7")
            gs, gt = own_s[c][wd] * 4 + q, own_t[c][wd] * 4 + q
            for p in range(L):
                if hole[p][gs]:
                    great[gt][p] = text[p]
                else:
                    mid[gs][p] = text[p]
    return {"words": words, "hole": hole, "mid": mid, "great": great, "own_s": own_s, "own_t": own_t}


def _match(words, ok, rnd):
    """Each word a sector of its own where ok(word, sector) - a matching (Kuhn's), in random
    order; the sectors no word takes are dealt out after.  None if there is none."""
    secs = list(range(N))
    rnd.shuffle(secs)
    owner = {}

    def take(k, seen):
        for sec in secs:
            if sec not in seen and ok(words[k], sec):
                seen.add(sec)
                if sec not in owner or take(owner[sec], seen):
                    owner[sec] = k
                    return True
        return False
    for k in rnd.sample(range(len(words)), len(words)):
        if not take(k, set()):
            return None
    ss = [None] * N
    for sec, k in owner.items():
        ss[k] = sec
    rest = [sec for sec in secs if sec not in owner]
    for k in range(N):
        if ss[k] is None:
            ss[k] = rest.pop()
    return ss


def _accidents(lay):
    """Pairs of marks that spell one of the words to a class without being its pair."""
    out = []
    for c in CLASSES:
        mine = {}
        for wd in lay["words"]:
            s, t = lay["own_s"][c][wd], lay["own_t"][c][wd]
            mine[((t - s) % N, (s - K[c]) % N)] = wd
        for i in range(N):
            for j in range(N):
                r = read(lay, i, j, c).rstrip("\u00b7").strip()
                if r in lay["words"] and mine.get((i, j)) != r:
                    out.append((c, i, j, r))
    return out


def read(lay, i, j, cls):
    """What class cls's window shows with the first mark i and the second mark j."""
    q = CLASSES.index(cls)
    s = (j + K[cls]) % N
    t = (s + i) % N
    gs, gt = s * 4 + q, t * 4 + q
    return "".join(lay["great"][gt][p] if lay["hole"][p][gs] else lay["mid"][gs][p] for p in range(L))


def pair_for(doc, cls, word, lay=None):
    """The pair of marks (first, second) that spells `word` to `cls`; KeyError if it isn't a word
    on the wheel."""
    lay = lay or layout(doc)
    word = " ".join(word.upper().split())
    if word not in lay["words"]:
        raise KeyError("%r isn't one of the code wheel's words (%s)" % (word, ", ".join(lay["words"])))
    s, t = lay["own_s"][cls][word], lay["own_t"][cls][word]
    return (t - s) % N, (s - K[cls]) % N


def decoy(doc, cls, word, salt="", lay=None):
    """A pair of marks that spells nothing to cls (the same one for the same message)."""
    lay = lay or layout(doc)
    used = {pair_for(doc, cls, w, lay) for w in lay["words"]}
    free = [(i, j) for i in range(N) for j in range(N) if (i, j) not in used]
    h = int(hashlib.md5((cls + word + salt).encode()).hexdigest(), 16)
    return free[h % len(free)]


def shuffle_seed():
    return random.randrange(1, 1 << 30)


# ---------------------------------------------------------------- the printed wheel
SIGIL = {
    "fighter": "M0,-9 L1.6,-6 L1.6,4 L5,4 L5,6 L1.6,6 L1.6,9 L-1.6,9 L-1.6,6 L-5,6 L-5,4 L-1.6,4 L-1.6,-6 Z",
    "priest": "M-1.6,-9 L1.6,-9 L1.6,-3 L7,-3 L7,0.4 L1.6,0.4 L1.6,9 L-1.6,9 L-1.6,0.4 L-7,0.4 L-7,-3 "
              "L-1.6,-3 Z",
    "mage": "M0,-9 L2.2,-3.2 L8.6,-2.8 L3.6,1.2 L5.3,7.3 L0,3.8 L-5.3,7.3 L-3.6,1.2 L-8.6,-2.8 L-2.2,-3.2 Z",
    "thief": "M-6,-4 A4,4 0 1,1 -6,4 A4,4 0 1,1 -6,-4 Z M-2,-1.2 L9,-1.2 L9,4 L7,4 L7,1.2 L5,1.2 L5,3.4 "
             "L3,3.4 L3,1.2 L-2,1.2 Z",
}
SERIF = "'Palatino Linotype','Book Antiqua',Palatino,Georgia,serif"
INK, BROWN, RED = "#1d140c", "#6b4a26", "#7a1a10"
R_GREAT, R_MID, R_READ = 205, 168, 131      # the three discs
R0, DR = 44, 7.4                            # the cells: ring p from R0 + p*DR to R0 + (p+1)*DR
HOLE_IN = 1.4                               # (holes stop short of their ring's edges: card between)


def col_angle(g):
    """The middle of column g, in degrees clockwise from sector 0 (each disc's own top)."""
    return g * 7.5 - 15 + 3.75


def window_angle(cls):
    return col_angle(K[cls] * 4 + CLASSES.index(cls))


def _pt(r, a):
    import math
    t = math.radians(a)
    return r * math.sin(t), -r * math.cos(t)


def _sector(r0, r1, a0, a1):
    """An annular sector, angles clockwise from the top."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = _pt(r1, a0), _pt(r1, a1), _pt(r0, a1), _pt(r0, a0)
    big = 1 if (a1 - a0) % 360 > 180 else 0
    return "M%.2f,%.2f A%g,%g 0 %d,1 %.2f,%.2f L%.2f,%.2f A%g,%g 0 %d,0 %.2f,%.2f Z" % (
        x0, y0, r1, r1, big, x1, y1, x2, y2, r0, r0, big, x3, y3)


def _glyph(rows, x, y, size, rot, fill="#1d140c"):
    p = size / 8.0
    cells = "".join('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>' % (
        cx * p - size / 2, cy * p - size / 2, p + .06, p + .06)
        for cy, r in enumerate(rows) for cx, ch in enumerate(r) if ch == "X")
    return '<g transform="translate(%.2f %.2f) rotate(%.1f)" fill="%s">%s</g>' % (x, y, rot, fill, cells)


def _ring_text(rid, r, text, size, top=True, spacing=1.5, weight="normal"):
    """Text set round a circle: along the top (reading clockwise) or the bottom."""
    if top:
        d = "M%.2f,0 A%g,%g 0 1,1 %.2f,0" % (-r, r, r, r)
    else:
        d = "M%.2f,0 A%g,%g 0 1,0 %.2f,0" % (-r, r, r, r)
    return ('<path id="%s" d="%s" fill="none"/><text font-family="%s" font-size="%g" letter-spacing="%g" '
            'font-weight="%s" fill="#3a2614"><textPath href="#%s" startOffset="50%%" text-anchor="middle">'
            '%s</textPath></text>' % (rid, d, SERIF, size, spacing, weight, rid, html.escape(text)))


def _roman(n):
    return ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"][n]


def _defs():
    return ('<defs><radialGradient id="parch" cx="50%" cy="45%" r="60%"><stop offset="0" stop-color="#fbf3df"/>'
            '<stop offset="0.75" stop-color="#f1e2bf"/><stop offset="1" stop-color="#e2cb98"/></radialGradient>'
            '<pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<line x1="0" y1="0" x2="0" y2="4" stroke="#b9a178" stroke-width="0.6"/></pattern></defs>')


def _beads(r, n, size, shape="dot"):
    out = []
    for k in range(n):
        x, y = _pt(r, 360.0 * k / n)
        if shape == "dot":
            out.append('<circle cx="%.2f" cy="%.2f" r="%g" fill="#6b4a26"/>' % (x, y, size))
        else:
            out.append('<rect x="%.2f" y="%.2f" width="%g" height="%g" fill="#6b4a26" transform="rotate(%.1f %.2f %.2f)"/>'
                       % (x - size / 2, y - size / 2, size, size, 360.0 * k / n + 45, x, y))
    return "".join(out)


def _letter(ch, r, a, size=4.9, fill=INK):
    x, y = _pt(r, a)
    return ('<text x="%.2f" y="%.2f" font-family="%s" font-size="%g" font-weight="bold" text-anchor="middle" '
            'fill="%s" transform="rotate(%.2f %.2f %.2f)" dy="1.75">%s</text>' % (
                x, y, SERIF, size, fill, a, x, y, html.escape(ch)))


def _marks_ring(font_png, r, size, num_r=None):
    o = []
    for i in range(N):
        a = i * 30
        x, y = _pt(r, a)
        o.append(_glyph(glyph_rows(font_png, i), x, y, size, a))
        if num_r:
            x, y = _pt(num_r, a)
            o.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="4.6" text-anchor="middle" fill="%s" '
                     'transform="rotate(%.1f %.2f %.2f)" dy="1.6">%s</text>' % (x, y, SERIF, BROWN, a, x, y, _roman(i)))
    return "".join(o)


def _spokes(r0, r1, every=30, offset=-15, w=0.7):
    o = []
    a = offset
    while a < 360 + offset - 0.01:
        (x0, y0), (x1, y1) = _pt(r0, a), _pt(r1, a)
        o.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%g"/>' % (x0, y0, x1, y1, INK, w))
        a += every
    return "".join(o)


def _tab(r, tip, half):
    (x0, y0), (x1, y1) = _pt(r - 1, -half), _pt(r - 1, half)
    return '<path d="M%.2f,%.2f L0,%.2f L%.2f,%.2f Z" fill="url(#parch)" stroke="%s" stroke-width="1.1"/>' % (
        x0, y0, -tip, x1, y1, INK)


def _cells_letters(rows, skip=None):
    """Letters in the 48 columns x L rings (rows[g][p]; None: nothing printed)."""
    o = []
    for g in range(4 * N):
        a = col_angle(g)
        for p in range(L):
            ch = rows[g][p]
            if ch is None or (skip and skip(g, p)):
                continue
            o.append(_letter(ch, R0 + (p + .5) * DR, a))
    return "".join(o)


def great_svg(doc, font_png, title, lay):
    R = R_GREAT
    o = [_defs(), '<circle r="%d" fill="url(#parch)" stroke="%s" stroke-width="1.6"/>' % (R, INK),
         '<circle r="%d" fill="none" stroke="%s" stroke-width="0.7"/>' % (R - 10, INK),
         _ring_text("gt", R - 6.2, "\u2726  %s  \u2726  THE SECRET MARKS OF THE FOUR CALLINGS  \u2726" % title.upper(),
                    6.2, True, 1.2),
         _ring_text("gb", R - 2.6, "\u2726  THE GREAT DISC  \u2726  THE FIRST MARK  \u2726", 5.2, False, 1.2),
         '<circle r="%d" fill="none" stroke="%s" stroke-width="0.8"/>' % (R_MID + 4, INK),
         _spokes(R_MID + 4, R - 10), _marks_ring(font_png, 188, 19, 175.5),
         '<circle r="%g" fill="none" stroke="%s" stroke-width="0.5"/>' % (R0, INK),
         '<circle r="%g" fill="none" stroke="%s" stroke-width="0.5"/>' % (R0 + L * DR, INK),
         _spokes(R0, R0 + L * DR, 7.5, -15, 0.2), _spokes(R0, R0 + L * DR, 30, -15, 0.6),
         _cells_letters(lay["great"]), _beads(R0 - 6, 30, 0.9), '<circle r="2.2" fill="%s"/>' % INK]
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-210 -210 420 420">%s</svg>' % "".join(o)


def _hole_runs(lay):
    """The middle disc's holes as runs of adjacent cells round each ring: (p, g0, g1)."""
    runs = []
    for p in range(L):
        row = lay["hole"][p]
        n = len(row)
        if all(row):
            runs.append((p, 0, n))
            continue
        start = next(g for g in range(n) if not row[g])      # begin after a solid cell
        g = 0
        while g < n:
            k = (start + g) % n
            if row[k]:
                e = g
                while e < n and row[(start + e) % n]:
                    e += 1
                runs.append((p, k, k + (e - g)))
                g = e
            else:
                g += 1
    return runs


def _run_path(p, g0, g1):
    a0 = col_angle(g0) - 3.75 + 0.35
    a1 = col_angle(g1 - 1) + 3.75 - 0.35
    return _sector(R0 + p * DR + HOLE_IN, R0 + (p + 1) * DR - HOLE_IN, a0, a1)


def mid_svg(doc, font_png, lay, windows="hatch"):
    R = R_MID
    runs = _hole_runs(lay)
    holes = " ".join(_run_path(*r) for r in runs)
    o = [_defs(), _tab(R, R + 13, 4.5),
         '<path d="M0,-%d A%d,%d 0 1,1 0,%d A%d,%d 0 1,1 0,-%d Z %s" fill="url(#parch)" fill-rule="evenodd" '
         'stroke="%s" stroke-width="1.3"/>' % (R, R, R, R, R, R, R, holes, INK),
         '<path d="M%.2f,%.2f L0,%.2f L%.2f,%.2f Z" fill="%s"/>' % (_pt(R - 3, -2.8) + (-(R + 10),) + _pt(R - 3, 2.8) + (RED,)),
         '<circle r="%d" fill="none" stroke="%s" stroke-width="0.7"/>' % (R_READ + 4, INK),
         _spokes(R_READ + 4, R - 2), _marks_ring(font_png, 152, 18, 139),
         '<circle r="%g" fill="none" stroke="%s" stroke-width="0.4"/>' % (R0 + L * DR, INK),
         _cells_letters(lay["mid"])]
    o += ['<path d="%s" fill="%s" stroke="%s" stroke-width="0.5" stroke-dasharray="1.4 0.9"/>'
          % (_run_path(*r), "url(#hatch)" if windows == "hatch" else "none", INK) for r in runs]
    o += [_ring_text("mb", R - 3.5, "THE MIDDLE DISC \u2726 THE SECOND MARK", 4.4, False, 1.0),
          '<circle r="2" fill="%s"/>' % INK]
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-210 -210 420 420">%s</svg>' % "".join(o)


def read_svg(title, windows="hatch"):
    R = R_READ
    slots = {c: _sector(R0, R0 + L * DR, window_angle(c) - 3.3, window_angle(c) + 3.3) for c in CLASSES}
    o = [_defs(), _tab(R, R + 12, 4.5),
         '<path d="M0,-%d A%d,%d 0 1,1 0,%d A%d,%d 0 1,1 0,-%d Z %s" fill="url(#parch)" fill-rule="evenodd" '
         'stroke="%s" stroke-width="1.3"/>' % (R, R, R, R, R, R, R, " ".join(slots.values()), INK),
         '<path d="M%.2f,%.2f L0,%.2f L%.2f,%.2f Z" fill="%s"/>' % (_pt(R - 3, -2.8) + (-(R + 9),) + _pt(R - 3, 2.8) + (RED,)),
         '<circle r="%d" fill="none" stroke="%s" stroke-width="0.6"/>' % (R - 5, INK), _beads(R - 9, 50, 0.8)]
    for c in CLASSES:
        a = window_angle(c)
        o.append('<path d="%s" fill="%s" stroke="%s" stroke-width="0.8" stroke-dasharray="2.2 1.4"/>'
                 % (slots[c], "url(#hatch)" if windows == "hatch" else "none", INK))
        la = a + 7.6
        rot = la - 90 if la % 360 < 180 else la + 90
        x, y = _pt(88, la)
        o.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="8" letter-spacing="2" font-weight="bold" '
                 'text-anchor="middle" fill="%s" transform="rotate(%.2f %.2f %.2f)" dy="3">%s</text>'
                 % (x, y, SERIF, RED, rot, x, y, c.upper()))
        x, y = _pt(117, la)
        o.append('<g transform="translate(%.2f %.2f) rotate(%.1f) scale(0.62)" fill="%s"><path d="%s" '
                 'fill-rule="evenodd"/></g>' % (x, y, la, RED, SIGIL[c]))
    pts = []
    for k in range(16):
        r = 26 if k % 2 == 0 else 9
        if k % 4 == 2:
            r = 17
        pts.append("%.2f,%.2f" % _pt(r, k * 22.5))
    o += ['<circle r="%g" fill="none" stroke="%s" stroke-width="0.5"/>' % (R0 - 3, INK),
          '<polygon points="%s" fill="#f8eed6" stroke="%s" stroke-width="0.6"/>' % (" ".join(pts), INK),
          '<circle r="4" fill="#f8eed6" stroke="%s" stroke-width="0.6"/><circle r="1.4" fill="%s"/>' % (INK, INK),
          _ring_text("rt", 34, "THE READING DISC", 4.4, True, 1.0),
          _ring_text("rb", 38, "READ OUTWARD", 4.4, False, 1.0)]
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-210 -210 420 420">%s</svg>' % "".join(o)


def assembled_svg(doc, font_png, i, j, lay=None):
    """The three discs put together at the pair (i, j) - to check the wheel by eye."""
    lay = lay or layout(doc)
    t = doc.get("title", "")

    def inner(svg, tag):
        body = svg[svg.index(">") + 1:-6]
        for k in ("parch", "hatch", "gt", "gb", "mb", "rt", "rb"):
            body = body.replace('id="%s"' % k, 'id="%s%s"' % (tag, k)).replace("#%s)" % k, "#%s%s)" % (tag, k)) \
                       .replace('href="#%s"' % k, 'href="#%s%s"' % (tag, k))
        return body
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-210 -210 420 420">%s<g transform="rotate(%d)">%s'
            '<g transform="rotate(%d)">%s</g></g></svg>' % (
                inner(great_svg(doc, font_png, t, lay), "g"), i * 30, inner(mid_svg(doc, font_png, lay, "open"), "m"),
                j * 30, inner(read_svg(t, "open"), "r")))


def wheel_html(doc, font_png, path, title=None):
    """The printable code wheel: three A4 pages, one disc each, printed at actual size."""
    t = title or doc.get("title", "The Adventure")
    lay = layout(doc)
    page = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>%(t)s - the code wheel</title>
<style>
@page { size: A4 portrait; margin: 10mm; }
body { margin: 0; font-family: %(serif)s; color: #2b1d10; background: #fff; }
.page { width: 190mm; margin: 0 auto; page-break-after: always; }
.page:last-child { page-break-after: auto; }
h1 { font-size: 16pt; text-align: center; letter-spacing: 3pt; font-variant: small-caps; margin: 3mm 0 1mm; }
h2 { font-size: 10.5pt; text-align: center; letter-spacing: 2pt; font-variant: small-caps; margin: 0 0 3mm; color: #7a1a10; font-weight: normal; }
svg { display: block; margin: 0 auto; width: 190mm; height: 190mm; }
ol { font-size: 10pt; line-height: 1.4; margin: 3mm 8mm 0 13mm; padding: 0; }
li { margin-bottom: 1.2mm; }
.note { font-size: 8.8pt; margin: 2mm 8mm 0; color: #5a4330; font-style: italic; text-align: center; }
.scale { margin: 2mm auto 0; width: 50mm; border-top: 1px solid #2b1d10; text-align: center; font-size: 7.5pt; padding-top: 1mm; }
</style></head><body>
<div class="page"><h1>%(t)s</h1><h2>The Secret Marks &middot; I &middot; the great disc</h2>%(great)s
<p class="note">Print all three pages at actual size (100%%) - check the bar below is 50 mm - on thin card if you can.
Cut along the outer edge.</p>
<div class="scale">50 mm</div></div>
<div class="page"><h1>%(t)s</h1><h2>The Secret Marks &middot; II &middot; the middle disc</h2>%(mid)s
<p class="note">Cut along the outer edge and round the arrow, then cut out every hatched hole with a craft knife.</p></div>
<div class="page"><h1>%(t)s</h1><h2>The Secret Marks &middot; III &middot; the reading disc</h2>%(read)s
<ol>
<li>Cut out the three discs, the arrow and the pointer, the holes in the middle disc and the four windows in the reading disc.</li>
<li>Stack them - great disc, middle disc, reading disc on top - and pin them through their centres so that each turns.</li>
<li>Secret marks come in pairs. Turn the middle disc until its arrow touches the <b>first</b> mark on the great disc's rim.</li>
<li>Turn the reading disc until its pointer touches the <b>second</b> mark on the middle disc's rim.</li>
<li>Look through the window of your calling and read outward from the centre. Some letters lie on the middle disc, some
show through its holes from the great disc beneath; together they spell what the marks say to one of your kind.</li>
</ol>
<p class="note">Each calling keeps its own signs: through another's window the same marks are a jumble of letters,
and a pair left for a calling none of you follows spells nothing at all.</p></div>
</body></html>"""
    page = page % {"t": html.escape(t), "serif": SERIF, "great": great_svg(doc, font_png, t, lay),
                   "mid": mid_svg(doc, font_png, lay), "read": read_svg(t)}
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def check_text_chars(text):
    """Characters of a text that the marks have taken over (they would show as marks)."""
    return sorted({ch for ch in text if ch in "@[]^#$*;<=>"})
