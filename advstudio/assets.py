"""
The studio's starter artwork, drawn by code so a new adventure has something to show at once:
a font, wall sets, overworld tiles, combat icons and a few pictures.  Everything is written as PNG
into the project; artists replace or redraw any of it in the art editor.
"""
import os
import random

from PIL import Image, ImageDraw

from .c64gfx import PALETTE
from . import c64gfx as G

P = PALETTE

# ----------------------------------------------------------------------------- font (5 x 7 glyphs)
GLYPHS = {
    "@": [".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "[": [".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."],
    "£": ["..##.", ".#..#", ".#...", "###..", ".#...", ".#..#", "####."],
    "]": [".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."],
    "^": ["..#..", ".###.", "#.#.#", "..#..", "..#..", "..#..", "..#.."],
    "~": [".....", "..#..", ".#...", "#####", ".#...", "..#..", "....."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    '"': [".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."],
    "#": [".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "%": ["##...", "##..#", "...#.", "..#..", ".#...", "#..##", "...##"],
    "&": [".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "*": [".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    ",": [".....", ".....", ".....", ".....", ".##..", "..#..", ".#..."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "/": [".....", "....#", "...#.", "..#..", ".#...", "#....", "....."],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ":": [".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."],
    ";": [".....", ".##..", ".##..", ".....", ".##..", "..#..", ".#..."],
    "<": ["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    ">": [".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
}
ORDER = "@ABCDEFGHIJKLMNOPQRSTUVWXYZ[£]^~ !\"#$%&'()*+,-./0123456789:;<=>?"


def font_png(path):
    """The Gold Box style bold font: every glyph stroke two pixels wide."""
    im = Image.new("RGB", (128, 32), (0, 0, 0))
    px = im.load()
    for i, ch in enumerate(ORDER):
        g = GLYPHS[ch]
        ox, oy = (i % 16) * 8, (i // 16) * 8
        for y, row in enumerate(g):
            for x, c in enumerate(row):
                if c == "#":
                    px[ox + x + 1, oy + y] = (255, 255, 255)
                    px[ox + x + 2, oy + y] = (255, 255, 255)
    im.save(path)


# ----------------------------------------------------------------------------- bitmap font (3 x 5, drawn 3 x 7)
# For the multicolour bitmap screen (combat): every pixel is two screen pixels wide, so the letters
# are three pixels wide with a gap.  Rows 1 and 3 are doubled to make them 7 rows tall.
MC5 = {
    "@": [".#.", "#.#", "###", "#..", ".##"], "A": [".#.", "#.#", "###", "#.#", "#.#"],
    "B": ["##.", "#.#", "##.", "#.#", "##."], "C": [".##", "#..", "#..", "#..", ".##"],
    "D": ["##.", "#.#", "#.#", "#.#", "##."], "E": ["###", "#..", "##.", "#..", "###"],
    "F": ["###", "#..", "##.", "#..", "#.."], "G": [".##", "#..", "#.#", "#.#", ".##"],
    "H": ["#.#", "#.#", "###", "#.#", "#.#"], "I": ["###", ".#.", ".#.", ".#.", "###"],
    "J": ["..#", "..#", "..#", "#.#", ".#."], "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"], "M": ["#.#", "###", "###", "#.#", "#.#"],
    "N": ["##.", "#.#", "#.#", "#.#", "#.#"], "O": [".#.", "#.#", "#.#", "#.#", ".#."],
    "P": ["##.", "#.#", "##.", "#..", "#.."], "Q": [".#.", "#.#", "#.#", "##.", ".##"],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"], "S": [".##", "#..", ".#.", "..#", "##."],
    "T": ["###", ".#.", ".#.", ".#.", ".#."], "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "V": ["#.#", "#.#", "#.#", "#.#", ".#."], "W": ["#.#", "#.#", "###", "###", "#.#"],
    "X": ["#.#", "#.#", ".#.", "#.#", "#.#"], "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
    "Z": ["###", "..#", ".#.", "#..", "###"], "[": ["##.", "#..", "#..", "#..", "##."],
    "£": [".#.", "#..", "##.", "#..", "###"], "]": [".##", "..#", "..#", "..#", ".##"],
    "^": [".#.", "###", ".#.", ".#.", ".#."], "~": ["...", "#..", "###", "#..", "..."],
    " ": ["...", "...", "...", "...", "..."], "!": [".#.", ".#.", ".#.", "...", ".#."],
    '"': ["#.#", "#.#", "...", "...", "..."], "#": ["#.#", "###", "#.#", "###", "#.#"],
    "$": [".##", "##.", ".#.", ".##", "##."], "%": ["#.#", "..#", ".#.", "#..", "#.#"],
    "&": [".#.", "#.#", ".#.", "#.#", ".##"], "'": [".#.", ".#.", "...", "...", "..."],
    "(": ["..#", ".#.", ".#.", ".#.", "..#"], ")": ["#..", ".#.", ".#.", ".#.", "#.."],
    "*": ["...", "#.#", ".#.", "#.#", "..."], "+": ["...", ".#.", "###", ".#.", "..."],
    ",": ["...", "...", "...", ".#.", "#.."], "-": ["...", "...", "###", "...", "..."],
    ".": ["...", "...", "...", "...", ".#."], "/": ["..#", "..#", ".#.", "#..", "#.."],
    "0": ["###", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["##.", "..#", ".#.", "#..", "###"], "3": ["##.", "..#", ".#.", "..#", "##."],
    "4": ["#.#", "#.#", "###", "..#", "..#"], "5": ["###", "#..", "##.", "..#", "##."],
    "6": [".##", "#..", "###", "#.#", "###"], "7": ["###", "..#", ".#.", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"], "9": ["###", "#.#", "###", "..#", "##."],
    ":": ["...", ".#.", "...", ".#.", "..."], ";": ["...", ".#.", "...", ".#.", "#.."],
    "<": ["..#", ".#.", "#..", ".#.", "..#"], "=": ["...", "###", "...", "###", "..."],
    ">": ["#..", ".#.", "..#", ".#.", "#.."], "?": ["##.", "..#", ".#.", "...", ".#."],
}


def font_mc_png(path):
    """The bitmap-screen font as a 128 x 32 PNG (each font pixel two screen pixels wide)."""
    im = Image.new("RGB", (128, 32), (0, 0, 0))
    px = im.load()
    for i, ch in enumerate(ORDER):
        g = MC5[ch]
        rows = [g[0], g[1], g[1], g[2], g[3], g[3], g[4]]
        ox, oy = (i % 16) * 8, (i // 16) * 8
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c == "#":
                    px[ox + 2 * x, oy + y] = px[ox + 2 * x + 1, oy + y] = (255, 255, 255)
    im.save(path)


# ----------------------------------------------------------------------------- helpers
def mc(im):
    """Make an image multicolour-friendly: every pixel pair the same colour."""
    px = im.load()
    for y in range(im.height):
        for x in range(0, im.width - 1, 2):
            px[x + 1, y] = px[x, y]
    return im


def noise(draw, box, cols, n, rnd, size=2):
    x0, y0, x1, y1 = box
    for _ in range(n):
        x = rnd.randrange(x0, x1) & ~1
        y = rnd.randrange(y0, y1)
        draw.rectangle((x, y, x + size - 1, y), fill=P[rnd.choice(cols)])


# ----------------------------------------------------------------------------- drawing at C64 resolution
class MC:
    """A canvas in multicolour pixels (each one two screen pixels wide).  None = transparent."""
    BAYER = ((0, 2), (3, 1))

    def __init__(self, w, h, fill=0):
        self.w, self.h = w // 2, h
        self.px = [[fill] * self.w for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                self.px[y][x] = c

    def dith(self, x0, y0, x1, y1, c1, c2, level):
        """Fill with c1, mixing in c2 at level 0 (none) .. 4 (all) on a 2x2 ordered pattern."""
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                self.px[y][x] = c2 if self.BAYER[y & 1][x & 1] < level else c1

    def hline(self, x0, x1, y, c):
        self.rect(min(x0, x1), y, max(x0, x1), y, c)

    def vline(self, x, y0, y1, c):
        self.rect(x, min(y0, y1), x, max(y0, y1), c)

    def line(self, x0, y0, x1, y1, c):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            self.set(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), c)

    def _mask(self, fn):
        m = Image.new("L", (self.w, self.h), 0)
        fn(ImageDraw.Draw(m))
        return m.load()

    def fill_mask(self, fn, c, keep=None):
        m = self._mask(fn)
        for y in range(self.h):
            for x in range(self.w):
                if m[x, y] and (keep is None or keep(x, y)):
                    self.px[y][x] = c(x, y) if callable(c) else c

    def ellipse(self, x0, y0, x1, y1, c):
        self.fill_mask(lambda d: d.ellipse((x0, y0, x1, y1), fill=255), c)

    def poly(self, pts, c):
        self.fill_mask(lambda d: d.polygon(pts, fill=255), c)

    def speckle(self, x0, y0, x1, y1, c, n, rnd, only=None):
        for _ in range(n):
            x, y = rnd.randint(x0, x1), rnd.randint(y0, y1)
            if only is None or self.get(x, y) in only:
                self.set(x, y, c)

    def image(self):
        im = Image.new("RGBA", (self.w * 2, self.h), (0, 0, 0, 0))
        px = im.load()
        for y in range(self.h):
            for x in range(self.w):
                c = self.px[y][x]
                if c is not None:
                    px[2 * x, y] = px[2 * x + 1, y] = P[c] + (255,)
        return im

    def rgb(self):
        im = self.image()
        bg = Image.new("RGB", im.size, P[0])
        bg.paste(im, (0, 0), im)
        return bg


def bricks(cv, x0, y0, x1, y1, rnd, h=11, w=11, face=12, hi=1, lo=11, mortar=0, rough=11):
    """Dressed stone blocks with lit top-left and shadowed bottom-right edges."""
    for row, y in enumerate(range(y0, y1 + 1, h)):
        off = 0 if row % 2 else w // 2
        for x in range(x0 - off, x1 + 1, w):
            bx0, bx1, by0, by1 = max(x, x0), min(x + w - 2, x1), y, min(y + h - 2, y1)
            if bx1 < bx0:
                continue
            cv.rect(bx0, by0, bx1, by1, face)
            cv.speckle(bx0, by0, bx1, by1, rough, (bx1 - bx0 + 1) * (by1 - by0 + 1) // 9, rnd)
            if hi is not None:
                cv.hline(bx0, bx1 - 1, by0, hi)
            cv.hline(bx0 + 1, bx1, by1, lo)
            cv.vline(bx1, by0 + 1, by1, lo)
            cv.rect(bx1 + 1, by0, bx1 + 1, by1 + 1, mortar)
            cv.hline(bx0, bx1 + 1, by1 + 1, mortar)


HORIZON = 44      # the view's eye height: the horizon line in the 88-line view


def perspective_floor(cv, rnd, base, line, far, stripes=7, rows=(48, 52, 58, 66, 78), top=HORIZON):
    """A floor of flagstones / boards running away to the horizon."""
    cx = cv.w // 2
    for y in range(top, cv.h):
        k = (y - top) / (cv.h - top)
        cv.dith(0, y, cv.w - 1, y, far, base, min(4, int(k * 10)))
    for i in range(-stripes, stripes + 1):
        x_bottom = cx + i * cv.w / stripes
        cv.line(cx + i * 0.6, top, x_bottom, cv.h - 1, line)
    for y in rows:
        cv.hline(0, cv.w - 1, y, line)


def perspective_ceiling(cv, rnd, base, line, far, stripes=5, rows=(40, 36, 30, 22, 10)):
    cx = cv.w // 2
    for y in range(0, HORIZON):
        k = (HORIZON - y) / HORIZON
        cv.dith(0, y, cv.w - 1, y, far, base, min(4, int(k * 8)))
    for i in range(-stripes, stripes + 1):
        cv.line(cx + i * 0.6, HORIZON - 1, cx + i * cv.w / stripes, 0, line)
    for y in rows:
        cv.hline(0, cv.w - 1, y, line)


def sky(cv, y1, top=6, low=3, rnd=None, hills=None):
    """Sky: deep blue above, paler toward the horizon (one colour per character row)."""
    for y in range(0, y1 + 1):
        cv.rect(0, y, cv.w - 1, y, top if y < 24 else low)
    if hills is not None:
        c, base = hills
        for x in range(cv.w):
            hgt = 3 + int(2.5 * (1 + __import__("math").sin(x * 0.45))) + (x * 7 % 3)
            cv.vline(x, base - hgt, base, c)


# ----------------------------------------------------------------------------- wall sets (88 x 88)
def wall_stone(rnd):
    cv = MC(88, 88)
    bricks(cv, 0, 0, 43, 87, rnd)
    for _ in range(3):                                        # a few cracks
        x, y = rnd.randrange(2, 40), rnd.randrange(4, 80)
        for k in range(5):
            cv.set(x + k // 2, y + k, 0)
    return cv


def door_stone(rnd):
    cv = wall_stone(rnd)
    cv.rect(8, 12, 35, 87, 0)                                 # opening
    cv.ellipse(8, 4, 35, 24, 0)
    cv.fill_mask(lambda d: d.ellipse((10, 6, 33, 26), fill=255), 2)
    cv.rect(10, 16, 33, 87, 2)                                # red-brown planks
    for x in range(14, 33, 4):
        cv.vline(x, 8 if 14 < x < 30 else 12, 87, 0)
    for y in (30, 64):                                        # iron bands with rivets
        cv.rect(10, y, 33, y + 2, 11)
        cv.hline(10, 33, y, 12)
        for x in range(12, 33, 4):
            cv.set(x, y + 1, 12)
    cv.ellipse(27, 46, 30, 51, 12)                            # ring handle
    cv.ellipse(28, 47, 29, 50, 2)
    for y in range(12, 88, 6):                                # dressed frame
        cv.vline(7, y, y + 4, 12)
        cv.vline(36, y, y + 4, 11)
    return cv


def wall_wood(rnd):
    cv = MC(88, 88, 8)
    for x in range(0, 44, 5):                                 # planks
        cv.vline(x, 0, 87, 0)
        cv.vline(x + 1, 0, 87, 9)
        for _ in range(4):
            y = rnd.randrange(0, 80)
            cv.vline(x + rnd.choice((2, 3)), y, y + rnd.randrange(3, 9), 9)
        if rnd.random() < .5:
            k = rnd.randrange(10, 76)
            cv.ellipse(x + 2, k, x + 3, k + 2, 9)
    for y0 in (0, 78):                                        # beams
        cv.rect(0, y0, 43, y0 + 9, 9)
        cv.hline(0, 43, y0, 8)
        cv.hline(0, 43, y0 + 9, 0)
        cv.speckle(0, y0 + 1, 43, y0 + 8, 0, 25, rnd)
    cv.rect(19, 30, 24, 33, 0)                                # lantern on a bracket
    cv.vline(21, 26, 30, 0)
    cv.ellipse(18, 34, 25, 46, 0)
    cv.ellipse(19, 35, 24, 45, 7)
    cv.ellipse(20, 38, 23, 44, 1)
    cv.rect(18, 46, 25, 47, 0)
    return cv


def door_wood(rnd):
    cv = wall_wood(rnd)
    cv.rect(9, 10, 34, 77, 0)
    cv.rect(11, 12, 32, 77, 9)
    for x in range(15, 32, 5):
        cv.vline(x, 12, 77, 0)
    for y in (20, 64):
        cv.rect(11, y, 32, y + 1, 0)
    cv.line(12, 62, 31, 22, 0)
    cv.ellipse(28, 42, 30, 46, 7)
    return cv


def wall_cave(rnd):
    cv = MC(88, 88, 9)
    for _ in range(26):                                       # boulders, lit from the top left
        x, y = rnd.randrange(-4, 44), rnd.randrange(-4, 88)
        rx, ry = rnd.randrange(3, 8), rnd.randrange(5, 12)
        cv.ellipse(x - rx, y - ry, x + rx, y + ry, 0)
        cv.ellipse(x - rx + 1, y - ry + 1, x + rx - 1, y + ry - 1, 9)
        cv.ellipse(x - rx + 1, y - ry + 1, x + rx // 3, y - ry // 3, 8)
        cv.ellipse(x - rx // 2, y + ry // 3, x + rx - 1, y + ry - 1, 2)
    cv.speckle(0, 0, 43, 87, 0, 160, rnd)
    for _ in range(4):                                        # drips of water
        x = rnd.randrange(2, 42)
        cv.vline(x, rnd.randrange(0, 40), rnd.randrange(44, 87), 0)
    return cv


def door_cave(rnd):
    cv = wall_cave(rnd)
    cv.ellipse(8, 8, 35, 40, 0)
    cv.rect(8, 24, 35, 87, 0)
    for x in (8, 9, 34, 35):                                  # timber props
        cv.vline(x, 20, 87, 8 if x in (8, 34) else 9)
    cv.rect(6, 18, 37, 21, 9)
    cv.hline(6, 37, 18, 8)
    cv.ellipse(12, 60, 31, 87, 0)
    return cv


def tree(cv, x, y, r, rnd, trunk=9, leaf=5, shade=0):
    cv.rect(x - 1, y, x + 1, cv.h - 1, trunk)
    cv.vline(x + 1, y, cv.h - 1, 0)
    for _ in range(9):
        cx, cy = x + rnd.randint(-r, r), y - rnd.randint(0, 2 * r)
        q = rnd.randint(r // 2, r)
        cv.ellipse(cx - q, cy - q * 2, cx + q, cy + q, leaf)
    cv.speckle(x - 2 * r, y - 4 * r, x + 2 * r, y + r, shade, 12 * r, rnd, only=(leaf,))


def wall_forest(rnd):
    cv = MC(88, 88, 0)
    cv.dith(0, 0, 43, 87, 0, 5, 1)
    for x in (4, 16, 28, 40):
        tree(cv, x + rnd.randint(-2, 2), 30 + rnd.randint(-4, 8), 7, rnd)
    for x in (10, 22, 34):
        tree(cv, x, 56 + rnd.randint(-4, 4), 6, rnd)
    cv.rect(0, 80, 43, 87, 5)
    cv.speckle(0, 78, 43, 87, 0, 60, rnd)
    return cv


def door_forest(rnd):
    cv = wall_forest(rnd)
    cv.rect(10, 26, 33, 87, 0)                                # a path into the trees
    cv.poly([(10, 87), (33, 87), (25, 52), (18, 52)], 9)
    cv.dith(18, 40, 25, 52, 0, 9, 1)
    for x in (9, 34):                                         # gate posts and lintel
        cv.rect(x - 1, 22, x + 1, 87, 9)
        cv.vline(x + 1, 22, 87, 0)
    cv.rect(7, 22, 36, 25, 9)
    cv.hline(7, 36, 25, 0)
    return cv


def brace(cv, x0, y0, x1, y1, c, soft=None, thick=2.6):
    """A diagonal timber from (x0, y0) to (x1, y1) (multicolour pixels): the same thickness all the
    way, and where it only partly covers a pixel, the softening colour (if given) instead of a
    hard step."""
    n = x1 - x0
    for i in range(n + 1):
        x = x0 + i
        yc = y0 + (y1 - y0) * i / n
        top, bot = yc - thick / 2, yc + thick / 2
        for y in range(int(top) - 1, int(bot) + 2):
            cover = max(0.0, min(bot, y + 1) - max(top, y))
            if cover >= 0.7:
                cv.set(x, y, c)
            elif cover >= 0.3 and soft is not None and cv.get(x, y) != c:
                cv.set(x, y, soft)


def wall_town(rnd):
    cv = MC(88, 88, 1)
    cv.speckle(0, 0, 43, 62, 12, 120, rnd)                    # weathered plaster
    for y0, y1 in ((0, 3), (30, 32), (60, 62)):               # timber frame
        cv.rect(0, y0, 43, y1, 9)
        cv.hline(0, 43, y1, 0)
    for x in (0, 21, 42):
        cv.rect(x, 0, x + 1, 62, 9)
    brace(cv, 2, 30, 20, 3, 9)                                # the braces: an even slope (3 rows
    brace(cv, 23, 3, 41, 30, 9)                               #   every 2 pixels), even thickness
    for x0 in (6, 28):                                        # windows
        cv.rect(x0, 38, x0 + 9, 54, 9)
        cv.rect(x0 + 1, 39, x0 + 8, 53, 0)
        cv.vline(x0 + 4, 39, 53, 9)
        cv.hline(x0 + 1, x0 + 8, 46, 9)
        cv.hline(x0, x0 + 9, 55, 0)
    bricks(cv, 0, 63, 43, 87, rnd, h=6, w=9, face=12, hi=None, lo=0, mortar=0, rough=9)
    return cv


def door_town(rnd):
    cv = wall_town(rnd)
    cv.rect(10, 34, 33, 87, 9)
    cv.rect(12, 36, 31, 87, 0)
    cv.rect(13, 37, 30, 87, 9)
    for x in range(17, 30, 4):
        cv.vline(x, 37, 87, 0)
    for y in (44, 74):
        cv.rect(13, y, 22, y + 1, 12)
    cv.ellipse(27, 58, 28, 61, 12)
    cv.rect(10, 30, 33, 33, 2)                                # sign board over the door
    cv.hline(10, 33, 33, 0)
    return cv


WALLSETS = {"stone": (wall_stone, door_stone), "wood": (wall_wood, door_wood), "cave": (wall_cave, door_cave),
            "forest": (wall_forest, door_forest), "town": (wall_town, door_town)}


# ----------------------------------------------------------------------------- backdrops (88 x 88)
def back_dungeon(rnd):
    cv = MC(88, 88, 0)
    perspective_ceiling(cv, rnd, 11, 0, 0)
    perspective_floor(cv, rnd, 11, 0, 0)
    cv.speckle(0, 66, 43, 87, 12, 40, rnd, only=(11,))
    return cv


def back_inn(rnd):
    cv = MC(88, 88, 0)
    perspective_ceiling(cv, rnd, 9, 0, 0, stripes=4, rows=(38, 30, 18))
    perspective_floor(cv, rnd, 8, 9, 9, stripes=9, rows=())
    return cv


def back_cavern(rnd):
    cv = MC(88, 88, 0)
    for _ in range(14):                                       # stalactites
        x = rnd.randrange(0, 44)
        ln = rnd.randrange(6, 30)
        cv.poly([(x - 2, 0), (x + 2, 0), (x, ln)], 9)
        cv.vline(x - 1, 0, ln // 2, 8)
    for y in range(HORIZON, 88):
        k = (y - HORIZON) / 44
        cv.dith(0, y, 43, y, 0, 9, min(4, int(k * 9)))
    cv.speckle(0, 60, 43, 87, 8, 50, rnd, only=(9,))
    cv.speckle(0, 50, 43, 87, 2, 30, rnd, only=(9,))
    return cv


def back_woods(rnd):
    cv = MC(88, 88, 0)
    sky(cv, HORIZON - 1)
    for x in range(44):                                       # far tree line
        h = 4 + (x * 5 % 7) // 2 + (2 if x % 6 in (2, 3) else 0)
        cv.vline(x, HORIZON - h, HORIZON - 1, 5)
    for y in range(HORIZON, 88):
        k = (y - HORIZON) / 44
        cv.dith(0, y, 43, y, 0, 5, min(4, 1 + int(k * 8)))
    cv.speckle(0, 56, 43, 87, 9, 60, rnd)
    return cv


def back_street(rnd):
    cv = MC(88, 88, 0)
    sky(cv, HORIZON - 1)
    for x0 in range(-2, 44, 9):                               # far roof line
        h = rnd.randrange(5, 11)
        cv.poly([(x0, HORIZON), (x0 + 4, HORIZON - h - 3), (x0 + 8, HORIZON)], 9)
        cv.rect(x0 + 1, HORIZON - 4, x0 + 7, HORIZON - 1, 12)
    perspective_floor(cv, rnd, 12, 0, 0, stripes=9, rows=(47, 51, 56, 63, 72, 84))
    cv.speckle(0, 60, 43, 87, 9, 40, rnd, only=(12,))
    return cv


BACKDROPS = {"dungeon": back_dungeon, "inn": back_inn, "cavern": back_cavern, "woods": back_woods, "street": back_street}
DEFAULT_BACKDROP = {"stone": "dungeon", "wood": "inn", "cave": "cavern", "forest": "woods", "town": "street"}


# ----------------------------------------------------------------------------- overworld tiles (16 x 16)
def conifer(cv, x, y, h):
    """A fir tree: tip at x,y, h lines tall (multicolour pixels), dark on its right side."""
    for k in range(h):
        half = (k + 1) // 3
        cv.hline(x - half - 1, x + half + 1, y + k, 0)
    for k in range(h - 1):
        half = (k + 1) // 3
        cv.hline(x - half, x + half, y + k, 5)
        cv.dith(x + 1, y + k, x + half, y + k, 5, 0, 2)
    cv.vline(x, y + h, y + h + 1, 9)


PAT = {"g": 5, "d": 0, "b": 9, "w": 1, "y": 7, "r": 2, "u": 6}
TREE = [" ddd ", "dgdgd", "ddgdg", "dgdgd", "ddgdd", " dbd ", "  b  "]
MOUNTAIN = ["        ", "   dd   ", "   wd   ", "  wwdd  ", "  wbdd  ", " wbbbdd ", " bbbbdd ",
            " bbbdbdd", "dbbbbbdd", "bbbdbbdd", "bbbbbdbd", "bbdbbbdd", "bbbbbbdd", "bbbbdbdd",
            "dbbbbbdd", "dddddddd"]


def pattern(cv, x0, y0, rows):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in PAT:
                cv.set(x0 + x, y0 + y, PAT[ch])


def road_h(cv, rnd, x0=0, x1=7):
    cv.rect(x0, 5, x1, 10, 9)
    cv.hline(x0, x1, 4, 0)
    cv.hline(x0, x1, 11, 0)
    cv.speckle(x0, 5, x1, 10, 0, 4, rnd)


def road_v(cv, rnd, y0=0, y1=15):
    cv.rect(2, y0, 5, y1, 9)
    cv.vline(1, y0, y1, 0)
    cv.vline(6, y0, y1, 0)
    cv.speckle(2, y0, 5, y1, 0, 4, rnd)


def tile_img(name, rnd):
    cv = MC(16, 16, 5)
    if name not in ("void", "water", "sand"):
        cv.speckle(0, 0, 7, 15, 0, 5, rnd)                    # tufts of grass
    if name == "void":
        cv.rect(0, 0, 7, 15, 0)
    elif name == "grass":
        cv.speckle(0, 0, 7, 15, 9, 2, rnd)
    elif name == "forest":
        for x0, y0 in ((0, 0), (4, 1), (2, 7), (-2, 8), (5, 9)):
            pattern(cv, x0, y0, TREE)
    elif name == "hills":
        for x0, y0 in ((0, 3), (3, 9)):
            cv.ellipse(x0, y0, x0 + 5, y0 + 10, 0)
            cv.ellipse(x0, y0 + 1, x0 + 4, y0 + 10, 9)
            cv.hline(x0 + 1, x0 + 2, y0 + 2, 5)
            cv.set(x0 + 1, y0 + 3, 5)
    elif name == "mountain":
        pattern(cv, 0, 0, MOUNTAIN)
    elif name == "water":
        cv.rect(0, 0, 7, 15, 6)
        for y in (1, 5, 9, 13):
            o = (y // 4) % 2 * 4
            cv.hline(o, o + 1, y, 0)
            cv.hline(o + 1, o + 2, y + 1, 1)
    elif name == "road":
        road_h(cv, rnd)
    elif name == "road_ns":
        road_v(cv, rnd)
    elif name == "crossroads":
        road_h(cv, rnd)
        road_v(cv, rnd, 0, 4)
        cv.rect(2, 4, 5, 11, 9)
    elif name == "bridge":
        cv.rect(0, 0, 7, 15, 6)
        cv.rect(0, 4, 7, 11, 9)
        for x in range(0, 8, 2):
            cv.vline(x, 4, 11, 0)
        cv.hline(0, 7, 3, 1)
        cv.hline(0, 7, 12, 1)
    elif name == "town":
        cv.rect(0, 0, 7, 15, 5)
        for x0, y0 in ((0, 1), (4, 7)):
            cv.poly([(x0, y0 + 3), (x0 + 1.5, y0), (x0 + 3, y0 + 3)], 2)
            cv.hline(x0, x0 + 3, y0 + 3, 0)
            cv.rect(x0, y0 + 4, x0 + 3, y0 + 7, 9)
            cv.set(x0 + 1, y0 + 5, 0)
            cv.hline(x0, x0 + 3, y0 + 8, 0)
    elif name == "castle":
        cv.rect(1, 5, 6, 15, 1)
        for x in (1, 3, 5):
            cv.rect(x, 3, x, 4, 1)
        cv.rect(3, 10, 4, 15, 0)
        cv.set(2, 7, 0)
        cv.set(5, 7, 0)
        cv.vline(7, 5, 15, 0)
        cv.vline(4, 0, 2, 0)
        cv.set(5, 0, 2)
    elif name == "cave":
        cv.ellipse(-1, 2, 8, 22, 0)
        cv.ellipse(0, 3, 7, 22, 9)
        cv.ellipse(2, 7, 5, 18, 0)
        cv.speckle(0, 3, 7, 15, 0, 5, rnd, only=(9,))
    elif name == "sand":
        cv.rect(0, 0, 7, 15, 7)
        cv.speckle(0, 0, 7, 15, 9, 10, rnd)
    elif name == "swamp":
        for x0, y0 in ((0, 2), (4, 9)):
            cv.ellipse(x0, y0, x0 + 3, y0 + 4, 0)
            cv.ellipse(x0, y0 + 1, x0 + 3, y0 + 4, 6)
        for x, y in ((6, 2), (2, 10), (7, 13)):
            cv.vline(x, y, y + 3, 9)
            cv.set(x, y, 0)
    return cv


TILES = [("void", True), ("grass", False), ("forest", False), ("hills", False), ("mountain", True),
         ("water", True), ("road", False), ("town", False), ("castle", False), ("cave", False),
         ("sand", False), ("swamp", False), ("road_ns", False), ("bridge", False), ("crossroads", False)]
PARTY_TILE = 45                  # the party's marker (drawn as a sprite)


def party_img(rnd):
    cv = MC(16, 16, None)
    cv.rect(3, 0, 4, 2, 12)                                   # helm
    cv.set(3, 2, 1)
    cv.rect(2, 3, 5, 9, 6)                                    # blue cloak
    cv.rect(3, 4, 4, 8, 12)                                   # mail
    cv.vline(6, 0, 9, 1)                                      # sword
    cv.hline(5, 7, 7, 12)
    cv.rect(0, 4, 1, 8, 12)                                   # shield
    cv.vline(0, 5, 7, 1)
    cv.rect(2, 10, 3, 14, 6)
    cv.rect(4, 10, 5, 14, 6)
    cv.hline(1, 3, 15, 12)
    cv.hline(4, 6, 15, 12)
    return cv


# ----------------------------------------------------------------------------- combat icons (24 x 24)
BODY = {"fighter": 6, "priest": 1, "mage": 4, "thief": 3, "orc": 5, "skeleton": 1, "goblin": 5, "ogre": 4,
        "zombie": 5, "bandit": 2}


def humanoid(cv, kind):
    body = BODY.get(kind, 3)
    skin = {"orc": 5, "goblin": 5, "zombie": 5, "skeleton": 1}.get(kind, 10)
    big = kind == "ogre"
    small = kind == "goblin"
    top = 6 if small else 1
    hx = 6
    w = 4 if big else 3 if not small else 2
    # head
    cv.ellipse(hx - 2, top, hx + 1, top + 5, skin)
    cv.set(hx - 1, top + 2, 0)
    cv.set(hx + 1, top + 2, 0)
    if kind in ("fighter", "orc", "bandit"):
        cv.rect(hx - 2, top, hx + 1, top + 1, 12)             # helm
    if kind == "mage":
        cv.poly([(hx, top - 2), (hx - 3, top + 1), (hx + 2, top + 1)], 4)
    if kind == "priest":
        cv.rect(hx - 2, top, hx + 1, top + 1, 1)
    if kind in ("orc", "goblin"):
        cv.set(hx - 3, top + 1, skin)
        cv.set(hx + 2, top + 1, skin)
    # torso and arms
    ty = top + 6
    cv.rect(hx - w, ty, hx + w - 1, ty + (9 if not small else 7), body if kind != "skeleton" else 0)
    if kind == "skeleton":
        for y in range(ty, ty + 9, 2):
            cv.hline(hx - 2, hx + 1, y, 1)
        cv.vline(hx - 1, ty, ty + 9, 1)
    if kind in ("fighter", "orc", "priest"):
        cv.rect(hx - w + 1, ty + 1, hx + w - 2, ty + 5, 12)    # mail
    cv.hline(hx - w, hx + w - 1, ty + 6, 0)                   # belt
    cv.rect(hx - w - 1, ty + 1, hx - w - 1, ty + 7, skin if kind != "fighter" else 12)
    cv.rect(hx + w, ty + 1, hx + w, ty + 7, skin if kind != "fighter" else 12)
    # legs
    ly = ty + (10 if not small else 8)
    cv.rect(hx - w + 1, ly, hx - 1, 23, 12 if kind in ("fighter", "orc") else body if kind != "skeleton" else 1)
    cv.rect(hx, ly, hx + w - 2, 23, 12 if kind in ("fighter", "orc") else body if kind != "skeleton" else 1)
    cv.vline(hx - 1 if w > 2 else hx, ly, 23, 0)
    # weapons and gear
    wx = hx + w + 1
    if kind in ("fighter", "orc", "bandit", "skeleton", "goblin"):
        cv.vline(wx, ty - 6, ty + 6, 12)
        cv.vline(wx, ty - 6, ty - 3, 1)
        cv.hline(wx - 1, wx + 1, ty + 4, 9 if kind != "skeleton" else 12)
    if kind in ("fighter", "priest"):
        cv.ellipse(hx - w - 3, ty, hx - w, ty + 8, 12)        # shield
        cv.vline(hx - w - 2, ty + 2, ty + 6, body)
    if kind == "priest":
        cv.vline(wx, ty - 2, ty + 10, 12)
        cv.rect(wx - 1, ty - 4, wx + 1, ty - 1, 12)
    if kind == "mage":
        cv.vline(wx, top, 23, 9)
        cv.ellipse(wx - 1, top - 2, wx + 1, top + 1, 1)
    if kind == "thief":
        cv.rect(hx - 2, top, hx + 1, top + 1, 0)
        cv.vline(wx, ty + 2, ty + 6, 12)
    if kind == "ogre":
        cv.rect(wx, ty - 6, wx + 1, ty + 8, 9)
        cv.rect(wx - 1, ty - 7, wx + 2, ty - 3, 9)
    if kind == "zombie":
        cv.hline(hx + w, hx + w + 3, ty + 2, skin)
        cv.speckle(hx - w, ty, hx + w, 23, 0, 8, random.Random(3))


def beast(cv, kind):
    if kind in ("rat", "wolf"):
        big = kind == "wolf"
        y0 = 10 if big else 14
        cv.ellipse(1, y0, 9, 20, 12)
        cv.ellipse(7, y0 - 3, 11, y0 + 3, 12)                 # head
        cv.set(11, y0, 0)
        cv.set(9, y0 - 1, 0 if not big else 7)
        cv.poly([(8, y0 - 3), (9, y0 - 6), (10, y0 - 3)], 12 if big else 10)
        for x in (2, 4, 7, 8):
            cv.vline(x, 19, 23, 12)
        if big:
            cv.dith(1, y0, 9, y0 + 3, 12, 1, 1)
            cv.line(0, y0 + 2, -1, y0 - 3, 12)
        else:
            cv.line(1, 18, 0, 23, 10)
    elif kind == "spider":
        for k in range(4):
            y = 9 + k * 3
            cv.line(5, 13, 0, y - 4 + k, 12)
            cv.line(6, 13, 11, y - 4 + k, 12)
            cv.vline(0, y - 4 + k, y + 1 + k, 12)
            cv.vline(11, y - 4 + k, y + 1 + k, 12)
        cv.ellipse(3, 10, 8, 20, 4)
        cv.ellipse(4, 7, 7, 11, 4)
        cv.set(5, 8, 2)
        cv.set(6, 8, 2)
        cv.rect(5, 14, 6, 16, 2)
    elif kind == "boulder":
        cv.ellipse(0, 6, 11, 23, 12)
        cv.ellipse(1, 8, 6, 14, 1)
        cv.ellipse(5, 16, 11, 23, 0)


def floor_icon(rnd):
    cv = MC(24, 24, 0)
    for y in (0, 12):
        cv.hline(0, 11, y, 12 if y else 0)
    cv.vline(0, 0, 11, 12)
    cv.vline(6, 12, 23, 12)
    cv.speckle(0, 0, 11, 23, 12, 6, rnd)
    for y in range(24):                                       # dim it: every other pixel
        for x in range(12):
            if (x + y) % 2 and cv.px[y][x] == 12:
                cv.px[y][x] = 0
    return cv


def grass_icon(rnd):
    """Open ground for fights outdoors: dark, so the figures' black backgrounds sit in it."""
    cv = MC(24, 24, 0)
    for _ in range(9):
        x, y = rnd.randrange(0, 11), rnd.randrange(1, 23)
        cv.set(x, y, 5)
        cv.set(x, y - 1, 5 if rnd.random() < .5 else 13)
    cv.speckle(0, 0, 11, 23, 9, 4, rnd)
    return cv


def rock_icon(rnd):
    cv = MC(24, 24, None)
    cv.ellipse(0, 4, 11, 23, 0)
    cv.ellipse(0, 4, 10, 22, 12)
    cv.ellipse(1, 5, 6, 12, 1)
    cv.speckle(0, 4, 11, 23, 0, 10, rnd, only=(12,))
    return cv


def icon_img(kind, rnd):
    if kind == "floor":
        return floor_icon(rnd)
    if kind == "rock":
        return rock_icon(rnd)
    if kind == "grass":
        return grass_icon(rnd)
    cv = MC(24, 24, None)
    if kind in ("rat", "wolf", "spider", "boulder"):
        beast(cv, kind)
    else:
        humanoid(cv, kind)
    return cv


ICONS = ["fighter", "priest", "mage", "thief", "orc", "skeleton", "rat", "wolf", "goblin", "ogre",
         "zombie", "spider", "bandit", "boulder", "floor", "rock", "grass"]


# ----------------------------------------------------------------------------- pictures (88 x 88)
def face(cv, cx, cy, rnd, skin=10, hair=9, beard=None, eyes=0):
    cv.ellipse(cx - 8, cy - 12, cx + 8, cy + 12, 0)
    cv.ellipse(cx - 7, cy - 11, cx + 7, cy + 11, skin)
    cv.ellipse(cx - 8, cy - 14, cx + 8, cy - 2, hair)
    cv.rect(cx - 7, cy - 4, cx + 7, cy - 3, skin)
    cv.rect(cx - 5, cy - 1, cx - 3, cy, eyes)                 # eyes
    cv.rect(cx + 3, cy - 1, cx + 5, cy, eyes)
    cv.hline(cx - 5, cx - 3, cy - 3, hair)
    cv.hline(cx + 3, cx + 5, cy - 3, hair)
    cv.vline(cx, cy, cy + 4, 8 if skin == 10 else 0)           # nose
    cv.set(cx + 1, cy + 4, 0)
    cv.dith(cx + 3, cy - 2, cx + 7, cy + 10, skin, 8, 1)      # shading on the right
    if beard is not None:
        cv.ellipse(cx - 7, cy + 2, cx + 7, cy + 16, beard)
        cv.rect(cx - 2, cy + 7, cx + 2, cy + 7, 0)
    else:
        cv.hline(cx - 2, cx + 2, cy + 7, 2)


def picture_img(kind, rnd):
    cv = MC(88, 88, 0)
    if kind == "title":
        for y in range(56):                                   # night sky
            cv.rect(0, y, 43, y, 6 if y >= 24 else 0)
        cv.speckle(0, 0, 43, 22, 1, 28, rnd)
        cv.ellipse(32, 4, 39, 17, 7)
        cv.ellipse(34, 3, 41, 15, 0)
        cv.poly([(0, 87), (0, 62), (8, 50), (14, 54), (22, 40), (30, 52), (36, 48), (43, 58), (43, 87)], 9)
        cv.speckle(0, 50, 43, 87, 0, 120, rnd, only=(9,))
        cv.rect(14, 22, 30, 44, 12)                           # the keep
        for x in range(14, 31, 3):
            cv.rect(x, 19, x + 1, 21, 12)
        cv.rect(10, 28, 14, 46, 12)
        cv.rect(30, 28, 34, 46, 12)
        for x in (10, 12, 30, 32, 34):
            cv.rect(x, 25, x, 27, 12)
        cv.dith(23, 22, 30, 44, 12, 0, 1)
        for x, y in ((17, 27), (25, 27), (12, 33), (32, 33), (21, 34)):
            cv.rect(x, y, x + 1, y + 2, 7)
        cv.rect(19, 38, 24, 44, 0)
        cv.vline(22, 8, 19, 12)
        cv.rect(23, 8, 27, 11, 2)
        for y in range(62, 88):                               # ground mist
            cv.dith(0, y, 43, y, 9, 5, 1 if y > 74 else 0)
    elif kind == "innkeeper":
        cv.rect(0, 0, 43, 87, 9)
        for x in range(0, 44, 6):
            cv.vline(x, 0, 87, 0)
        cv.rect(0, 70, 43, 87, 8)                             # the bar
        cv.hline(0, 43, 70, 0)
        cv.rect(30, 6, 38, 22, 0)                             # shelf with mugs
        for x in (31, 34, 36):
            cv.rect(x, 12, x + 1, 21, 12)
        face(cv, 20, 30, rnd, beard=1)
        cv.rect(8, 46, 32, 70, 2)                             # shirt
        cv.rect(13, 48, 27, 70, 1)                            # apron
        cv.ellipse(4, 46, 12, 70, 2)
        cv.ellipse(28, 46, 36, 70, 2)
        cv.rect(33, 58, 37, 68, 12)                           # a mug in hand
        cv.rect(37, 60, 38, 65, 12)
        cv.ellipse(31, 64, 36, 70, 10)
    elif kind == "treasure":
        cv.dith(0, 0, 43, 87, 0, 11, 1)
        perspective_floor(cv, rnd, 11, 0, 0, stripes=5, rows=(60, 72))
        cv.rect(6, 40, 37, 72, 9)                             # chest
        cv.ellipse(6, 26, 37, 54, 8)
        cv.rect(6, 40, 37, 42, 0)
        for x in (6, 20, 35):
            cv.rect(x, 26, x + 2, 72, 12)
        cv.rect(19, 44, 23, 52, 7)
        cv.rect(20, 47, 22, 49, 0)
        cv.speckle(8, 20, 36, 30, 7, 60, rnd)                 # spilled coins and gems
        for x, y, c in ((10, 74, 7), (30, 78, 7), (24, 82, 3), (14, 80, 2), (36, 70, 7)):
            cv.ellipse(x, y, x + 2, y + 3, c)
    elif kind == "guard":
        cv.rect(0, 0, 43, 87, 11)
        bricks(cv, 0, 0, 43, 87, rnd, face=11, hi=None, lo=0, rough=0)
        face(cv, 20, 34, rnd, beard=None)
        cv.ellipse(11, 12, 29, 30, 12)                        # helm
        cv.rect(11, 20, 29, 30, 0)
        cv.ellipse(11, 12, 29, 28, 12)
        cv.rect(10, 22, 30, 24, 12)
        cv.hline(10, 30, 24, 0)
        cv.rect(19, 24, 21, 33, 12)
        cv.dith(22, 12, 29, 23, 12, 0, 1)
        cv.rect(6, 48, 34, 87, 12)                            # mail
        cv.dith(6, 48, 34, 87, 12, 0, 1)
        cv.rect(12, 52, 28, 87, 2)                            # tabard
        cv.poly([(17, 58), (23, 58), (20, 66)], 7)
        cv.vline(39, 0, 87, 9)                                # spear
        cv.poly([(37, 10), (41, 10), (39, 0)], 1)
    elif kind == "dragon":
        cv.dith(0, 0, 43, 87, 0, 2, 0)
        cv.ellipse(2, 40, 34, 87, 2)                          # body
        cv.ellipse(6, 54, 24, 87, 8)                          # belly
        for y in range(56, 88, 5):
            cv.hline(8, 22, y, 2)
        cv.poly([(4, 46), (0, 6), (14, 24), (20, 2), (26, 40)], 2)   # wing
        cv.line(0, 6, 10, 40, 0)
        cv.line(20, 2, 16, 40, 0)
        cv.ellipse(22, 16, 40, 36, 2)                         # head
        cv.poly([(36, 24), (43, 28), (36, 32)], 2)
        cv.poly([(24, 18), (22, 6), (28, 16)], 1)             # horns
        cv.poly([(32, 16), (34, 4), (36, 16)], 1)
        cv.ellipse(30, 20, 33, 23, 7)
        cv.set(32, 21, 0)
        cv.rect(14, 30, 26, 56, 2)                            # neck
        cv.dith(14, 30, 26, 56, 2, 8, 1)
        cv.poly([(40, 30), (43, 26), (43, 40)], 7)            # fire
    else:                                                     # goblin king
        cv.rect(0, 0, 43, 87, 9)                              # cave wall behind the throne
        cv.speckle(0, 0, 43, 87, 0, 260, rnd)
        cv.rect(4, 30, 39, 87, 0)                             # throne of bones
        for y in range(32, 88, 5):
            cv.hline(5, 38, y, 1)
            cv.hline(5, 38, y + 1, 12)
        for x in (4, 39):
            cv.ellipse(x - 3, 24, x + 3, 32, 1)
            cv.rect(x - 1, 27, x, 28, 0)
        cv.rect(8, 56, 35, 87, 4)                             # robe
        cv.dith(8, 56, 12, 87, 4, 0, 2)
        cv.dith(31, 56, 35, 87, 4, 0, 2)
        cv.rect(19, 56, 24, 87, 7)
        cv.hline(8, 35, 70, 0)
        cv.ellipse(15, 30, 29, 56, 0)                         # head
        cv.ellipse(16, 31, 28, 55, 5)
        cv.poly([(16, 38), (6, 30), (16, 44)], 5)             # ears
        cv.poly([(28, 38), (38, 30), (28, 44)], 5)
        cv.line(16, 38, 7, 31, 0)
        cv.line(28, 38, 37, 31, 0)
        cv.dith(24, 33, 28, 54, 5, 0, 1)
        cv.rect(18, 40, 20, 42, 7)                            # eyes
        cv.rect(24, 40, 26, 42, 7)
        cv.set(19, 41, 0)
        cv.set(25, 41, 0)
        cv.hline(17, 21, 38, 0)
        cv.hline(23, 27, 38, 0)
        cv.vline(22, 43, 47, 0)
        cv.hline(18, 26, 50, 0)                               # grin with fangs
        cv.set(19, 51, 1)
        cv.set(25, 51, 1)
        cv.rect(15, 24, 29, 30, 7)                            # the golden crown
        for x in (15, 19, 23, 27):
            cv.poly([(x, 24), (x + 1, 17), (x + 2, 24)], 7)
        cv.rect(21, 26, 23, 28, 2)
        cv.hline(15, 29, 30, 0)
    return cv


PICTURES = ["title", "innkeeper", "treasure", "guard", "dragon", "goblin king"]


def save(cv, path, rgb=False):
    (cv.rgb() if rgb else cv.image()).save(path)


def _legal_save(img, path, rule, group=None):
    """Save starter art already keeping to the C64's colour rules, so the editor shows no clashes."""
    shared = (0, 0, 0)
    if rule == "char":
        grids = [G._grid(i) for i in (group or [img])]
        mc1, mc2, _c = G.pick_colours(grids)
        shared = (0, mc1, mc2)
    G.legal(img, rule, shared).save(path)


def write_defaults(root, seed=64):
    """Write the starter art into a project folder (only files that are missing)."""
    rnd = random.Random(seed)
    art = os.path.join(root, "art")
    for sub in ("walls", "tiles", "icons", "pictures", "backdrops"):
        os.makedirs(os.path.join(art, sub), exist_ok=True)
    p = os.path.join(art, "font.png")
    if not os.path.exists(p):
        font_png(p)
    p = os.path.join(art, "font_mc.png")
    if not os.path.exists(p):
        font_mc_png(p)
    for name, (wf, df) in WALLSETS.items():
        dd = os.path.join(art, "walls", name)
        os.makedirs(dd, exist_ok=True)
        if not os.path.exists(os.path.join(dd, "wall.png")):
            w, d = wf(random.Random(seed)).rgb(), df(random.Random(seed)).rgb()
            bd = BACKDROPS[DEFAULT_BACKDROP[name]](random.Random(seed)).rgb()
            _legal_save(w, os.path.join(dd, "wall.png"), "char", [w, d, bd])
            _legal_save(d, os.path.join(dd, "door.png"), "char", [w, d, bd])
    for name, fn in BACKDROPS.items():
        p = os.path.join(art, "backdrops", name + ".png")
        if not os.path.exists(p):
            _legal_save(fn(rnd).rgb(), p, "char")
    tiles = [(i, name, tile_img(name, rnd).rgb()) for i, (name, _b) in enumerate(TILES)]
    for i, name, im in tiles:
        p = os.path.join(art, "tiles", "%02d_%s.png" % (i, name))
        if not os.path.exists(p):
            _legal_save(im, p, "char", [t[2] for t in tiles])
    p = os.path.join(art, "tiles", "%02d_party.png" % PARTY_TILE)
    if not os.path.exists(p):
        save(party_img(rnd), p)
    for name in ICONS:
        p = os.path.join(art, "icons", name + ".png")
        if not os.path.exists(p):
            _legal_save(icon_img(name, rnd).image(), p, "bitmap")
    for name in PICTURES:
        p = os.path.join(art, "pictures", name + ".png")
        if not os.path.exists(p):
            _legal_save(picture_img(name, rnd).rgb(), p, "char")


# the town walls as the studio first drew them (their pixels' SHA-1): a project still using them
# gets the redrawn ones (even, soft-edged braces); art anyone has changed is left alone
OLD_TOWN = {"wall.png": "9c02b4b2db9234b07fc5a4210a2f5cd7094b5423",
            "door.png": "bb586337c82fb82988c9ec83d42aeb2713b20f48"}


def refresh_default_art(root, seed=64):
    """Replace built-in art that has been redrawn since, where the project still has it unchanged."""
    import hashlib
    dd = os.path.join(root, "art", "walls", "town")
    paths = {n: os.path.join(dd, n) for n in OLD_TOWN}
    if not all(os.path.exists(p) for p in paths.values()):
        return []
    if not all(hashlib.sha1(Image.open(p).convert("RGBA").tobytes()).hexdigest() == OLD_TOWN[n]
               for n, p in paths.items()):
        return []
    wf, df = WALLSETS["town"]
    w, d = wf(random.Random(seed)).rgb(), df(random.Random(seed)).rgb()
    bd = BACKDROPS[DEFAULT_BACKDROP["town"]](random.Random(seed)).rgb()
    _legal_save(w, paths["wall.png"], "char", [w, d, bd])
    _legal_save(d, paths["door.png"], "char", [w, d, bd])
    return ["the town walls redrawn (smoother braces)"]


def upgrade_project_art(root):
    """Bring a project made with the first studio version up to the Gold Box sizes: 8x8 tiles become
    16x16, 16x16 icons 24x24, the party marker moves to tile 45, and the backdrops, new wall sets,
    floor and rock icons are added.  Returns a list of what changed."""
    done = []
    art = os.path.join(root, "art")
    td = os.path.join(art, "tiles")
    if os.path.isdir(td):
        for f in sorted(os.listdir(td)):
            p = os.path.join(td, f)
            if not f.lower().endswith(".png"):
                continue
            im = Image.open(p)
            if im.size == (8, 8):
                im.convert("RGBA").resize((16, 16), Image.NEAREST).save(p)
                done.append("tile %s made 16 x 16" % f)
            if f.startswith("63_"):
                q = os.path.join(td, "%02d_party.png" % PARTY_TILE)
                if os.path.exists(q):
                    os.remove(q)
                os.rename(p, q)
                done.append("party marker moved to tile %d" % PARTY_TILE)
    idir = os.path.join(art, "icons")
    if os.path.isdir(idir):
        for f in sorted(os.listdir(idir)):
            p = os.path.join(idir, f)
            if f.lower().endswith(".png") and Image.open(p).size == (16, 16):
                im = Image.open(p).convert("RGBA")
                big = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
                big.paste(im.resize((16, 24), Image.NEAREST), (4, 0))
                big.save(p)
                done.append("icon %s made 24 x 24" % f)
    write_defaults(root)
    return done
