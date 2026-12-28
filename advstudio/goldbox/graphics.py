"""
C64 Gold Box graphics formats (all six EasyFlash games).

EventPicture  (PICXX, the 11x11-cell pictures shown in the 3D view window)
    $00-$1F  frame letters, one per stored frame (e.g. "ABGH"), zero padded
    $20-$2B  12 timing bytes
    $2C      mode/speed byte (kept as is)
    $2D,$2E  width, height in cells (11, 11)
    $2F-$30  bitmap bytes per frame (968, LE)     $31-$32  colour bytes per frame (121, LE)
    $33      flag byte (kept)                     $34-$36  VIC $D021-$D023 (bg, multicolour 1, 2)
    $37      byte kept as is ($D8)
    $38-     per frame: bitmap section, colour section; each section is PackBits-like:
             1..127 = that many literal bytes, 128..255 = repeat next byte 256-n times,
             0 = end of section (missing bytes are zero).  Frame 1 is the picture;
             each later frame is XORed onto the frame before it.
    Cells are multicolour characters: colour RAM bit 3 = multicolour, bits 0-2 = colour.

BigPicture  (PICXX full-screen pictures, usually 38x15 cells)
    w*h screen codes, w*h colour RAM bytes, character set for codes $40 upwards,
    then (usually) 3 bytes: $D021-$D023.  Codes below $40 come from the game font (CHARSET).

SpriteSet  (SPRITEXX, monster seen approaching in the 3D view)
    12 x (63 bytes sprite + 1 flag byte: bit7 multicolour, bit6 double width,
    bit5 double height, bits0-3 colour; $FF = unused), then 12 x 6-byte table
    (x, y, x-expand, y-expand, multicolour, colour), then 8 bytes: $D025, $D026, 6 kept.
    Sprites 0-1 = far, 2-5 = middle, 6-11 = near.
"""
from .formats import C64_PALETTE

PAL = C64_PALETTE


# ============================================================================ PackBits
def pb_decode(d, i):
    out = bytearray()
    n_d = len(d)
    while i < n_d:
        n = d[i]
        i += 1
        if n == 0:
            return bytes(out), i
        if n < 0x80:
            out += d[i:i + n]
            i += n
        else:
            out += bytes([d[i]]) * (256 - n)
            i += 1
    return bytes(out), i


def pb_encode(data):
    out = bytearray()
    i, n = 0, len(data)
    lit = bytearray()

    def flush():
        while lit:
            chunk = lit[:127]
            out.append(len(chunk))
            out.extend(chunk)
            del lit[:127]
    while i < n:
        v = data[i]
        r = 1
        while i + r < n and data[i + r] == v and r < 128:
            r += 1
        if r >= 3:
            flush()
            out += bytes([256 - r, v])
            i += r
        else:
            lit.extend(data[i:i + r])
            i += r
    flush()
    out.append(0)
    return bytes(out)


# ============================================================================ helpers
def _cell_pixels(bm8, colour, regs, mc_ok=True):
    """8 rows of 8 C64 colour indices for one character cell."""
    bg, c1, c2 = regs
    rows = []
    if mc_ok and colour & 8:
        pal = (bg, c1, c2, colour & 7)
        for v in bm8:
            row = []
            for k in range(4):
                c = pal[(v >> (6 - 2 * k)) & 3]
                row += [c, c]
            rows.append(row)
    else:
        for v in bm8:
            rows.append([(colour & 15) if v >> (7 - k) & 1 else bg for k in range(8)])
    return rows


def _nearest(rgb, allowed=range(16)):
    return min(allowed, key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb, PAL[i])))


def _encode_cell(px, regs):
    """px: 8x8 C64 colour indices -> (8 bitmap bytes, colour RAM byte), multicolour."""
    from collections import Counter
    bg, c1, c2 = regs
    pairs = [[px[r][2 * k] for k in range(4)] for r in range(8)]
    cnt = Counter(c for row in pairs for c in row if c not in (bg, c1, c2))
    own = cnt.most_common(1)[0][0] if cnt else 1
    own = own if own < 8 else _nearest(PAL[own], range(8))
    pal = [bg, c1, c2, own]
    bm = bytearray(8)
    for r in range(8):
        v = 0
        for k in range(4):
            c = pairs[r][k]
            idx = pal.index(c) if c in pal else min(range(4), key=lambda j: sum((a - b) ** 2 for a, b in zip(PAL[c], PAL[pal[j]])))
            v |= idx << (6 - 2 * k)
        bm[r] = v
    return bytes(bm), 8 | own


# ============================================================================ EventPicture
class EventPicture:
    kind = "event"

    def __init__(self, raw):
        self.header = bytearray(raw[:0x38])
        self.w, self.h = raw[0x2D], raw[0x2E]
        self.bm_len = raw[0x2F] | raw[0x30] << 8
        self.col_len = raw[0x31] | raw[0x32] << 8
        i = 0x38
        frames = []
        prev_b = bytes(self.bm_len)
        prev_c = bytes(self.col_len)
        first = True
        self.short_first = None
        while i < len(raw):
            b, i = pb_decode(raw, i)
            c, i = pb_decode(raw, i)
            b = b.ljust(self.bm_len, b"\0")[:self.bm_len]
            c = c.ljust(self.col_len, b"\0")[:self.col_len]
            if first:
                fb, fc = b, c
                first = False
            else:
                fb = bytes(x ^ y for x, y in zip(prev_b, b))
                fc = bytes(x ^ y for x, y in zip(prev_c, c))
            frames.append([bytearray(fb), bytearray(fc)])
            prev_b, prev_c = fb, fc
        self.frames = frames

    @staticmethod
    def detect(raw):
        if len(raw) <= 0x40:
            return False
        w, h = raw[0x2D], raw[0x2E]
        return (0 < w <= 40 and 0 < h <= 25 and (raw[0x2F] | raw[0x30] << 8) == w * h * 8
                and (raw[0x31] | raw[0x32] << 8) == w * h)

    @property
    def regs(self):
        return (self.header[0x34] & 15, self.header[0x35] & 15, self.header[0x36] & 15)

    def set_regs(self, bg, c1, c2):
        self.header[0x34], self.header[0x35], self.header[0x36] = 0xF0 | bg, 0xF0 | c1, 0xF0 | c2

    @property
    def letters(self):
        return bytes(self.header[:32]).rstrip(b"\0").decode("latin1")

    def set_letters(self, s):
        s = s.upper()[:32].encode("latin1")
        self.header[:32] = s.ljust(32, b"\0")

    @property
    def timings(self):
        return list(self.header[0x20:0x2C])

    def to_bytes(self):
        out = bytearray(self.header)
        prev_b = prev_c = None
        for k, (b, c) in enumerate(self.frames):
            if k == 0:
                db, dc = bytes(b), bytes(c)
            else:
                db = bytes(x ^ y for x, y in zip(prev_b, b)).rstrip(b"\0")
                dc = bytes(x ^ y for x, y in zip(prev_c, c)).rstrip(b"\0")
            out += pb_encode(db) + pb_encode(dc)
            prev_b, prev_c = b, c
        return bytes(out)

    # --- pixel access (x 0..87 in real pixels, y 0..87)
    def cell_colour(self, f, cx, cy):
        return self.frames[f][1][cy * self.w + cx]

    def set_cell_colour(self, f, cx, cy, v):
        self.frames[f][1][cy * self.w + cx] = v & 15

    def get_index(self, f, x, y):
        cx, cy = x // 8, y // 8
        cell = cy * self.w + cx
        v = self.frames[f][0][cell * 8 + y % 8]
        if self.frames[f][1][cell] & 8:
            return (v >> (6 - 2 * ((x % 8) // 2))) & 3
        return (v >> (7 - x % 8)) & 1

    def set_index(self, f, x, y, idx):
        cx, cy = x // 8, y // 8
        cell = cy * self.w + cx
        o = cell * 8 + y % 8
        v = self.frames[f][0][o]
        if self.frames[f][1][cell] & 8:
            sh = 6 - 2 * ((x % 8) // 2)
            v = (v & ~(3 << sh)) | ((idx & 3) << sh)
        else:
            sh = 7 - x % 8
            v = (v & ~(1 << sh)) | ((1 if idx else 0) << sh)
        self.frames[f][0][o] = v & 255

    def colour_grid(self, f):
        g = [[0] * (self.w * 8) for _ in range(self.h * 8)]
        b, c = self.frames[f]
        for cell in range(self.w * self.h):
            cx, cy = cell % self.w, cell // self.w
            for r, row in enumerate(_cell_pixels(b[cell * 8:cell * 8 + 8], c[cell], self.regs)):
                g[cy * 8 + r][cx * 8:cx * 8 + 8] = row
        return g

    def render(self, f=0, scale=1):
        from PIL import Image
        g = self.colour_grid(f)
        im = Image.new("RGB", (self.w * 8, self.h * 8))
        im.putdata([PAL[c] for row in g for c in row])
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    def import_image(self, im, f=0):
        im = im.convert("RGB").resize((self.w * 8, self.h * 8))
        b, c = self.frames[f]
        cache = {}
        for cell in range(self.w * self.h):
            cx, cy = cell % self.w, cell // self.w
            px = []
            for r in range(8):
                row = []
                for k in range(8):
                    rgb = im.getpixel((cx * 8 + k, cy * 8 + r))
                    if rgb not in cache:
                        cache[rgb] = _nearest(rgb)
                    row.append(cache[rgb])
                px.append(row)
            bm, col = _encode_cell(px, self.regs)
            b[cell * 8:cell * 8 + 8] = bm
            c[cell] = col

    def add_frame(self, copy_of=None):
        src = self.frames[copy_of if copy_of is not None else len(self.frames) - 1]
        self.frames.append([bytearray(src[0]), bytearray(src[1])])
        used = self.letters
        nxt = next(ch for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if ch not in used)
        self.set_letters(used + nxt)

    def delete_frame(self, f):
        if len(self.frames) <= 1:
            raise ValueError("a picture needs at least one frame")
        del self.frames[f]
        s = self.letters
        self.set_letters(s[:f] + s[f + 1:])

    def save_gif(self, path, ms=150):
        ims = [self.render(k, 3) for k in range(len(self.frames))]
        if len(ims) == 1:
            ims[0].save(path)
            return
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=ms, loop=0)


# ============================================================================ BigPicture
class BigPicture:
    kind = "full"

    def __init__(self, raw, font=None):
        raw = bytes(raw)
        self.font = font or bytes(512)
        if len(raw) >= 38 * 15 * 2 + 1536 + 3:
            w, h, nch = 38, 15, 192
        else:
            r = self.detect_size(raw)
            if not r:
                raise ValueError("not a full-screen picture")
            w, h, nch = r
        self.w, self.h, self.nch = w, h, nch
        N = w * h
        self.codes = bytearray(raw[:N])
        self.colours = bytearray(raw[N:2 * N])
        self.chars = bytearray(raw[2 * N:2 * N + nch * 8])
        self.tail = bytearray(raw[2 * N + nch * 8:])

    @staticmethod
    def detect_size(d):
        best = None
        for w in range(8, 41):
            for h in range(3, 26):
                N = w * h
                if 2 * N >= len(d):
                    break
                hi = max(d[:N])
                if hi < 0x40:
                    continue
                nch = (len(d) - 2 * N) // 8
                if nch < hi - 0x3F or len(d) - 2 * N - nch * 8 > 32:
                    continue
                s = 2 * N
                sc = cnt = 0
                for cell in range(N - w):
                    a, b = d[cell], d[cell + w]
                    ra = d[s + (a - 0x40) * 8 + 7] if a >= 0x40 else 0
                    rb = d[s + (b - 0x40) * 8] if b >= 0x40 else 0
                    sc += bin(ra ^ rb).count("1")
                    cnt += 1
                sc /= max(cnt, 1)
                if best is None or sc < best[0]:
                    best = (sc, w, h, nch)
        return best[1:] if best else None

    @staticmethod
    def detect(raw):
        try:
            BigPicture(raw)
            return True
        except Exception:
            return False

    @property
    def has_regs(self):
        return len(self.tail) >= 3

    @property
    def regs(self):
        return tuple(x & 15 for x in self.tail[:3]) if self.has_regs else (0, 1, 12)

    def set_regs(self, bg, c1, c2):
        if self.has_regs:
            self.tail[0], self.tail[1], self.tail[2] = bg, c1, c2

    def to_bytes(self):
        return bytes(self.codes + self.colours + self.chars + self.tail)

    def char_bytes(self, code):
        if code >= 0x40:
            o = (code - 0x40) * 8
            return self.chars[o:o + 8] if o + 8 <= len(self.chars) else bytes(8)
        return self.font[code * 8:code * 8 + 8] if code * 8 + 8 <= len(self.font) else bytes(8)

    def colour_grid(self):
        g = [[0] * (self.w * 8) for _ in range(self.h * 8)]
        for cell in range(self.w * self.h):
            cx, cy = cell % self.w, cell // self.w
            code = self.codes[cell]
            rows = _cell_pixels(self.char_bytes(code), self.colours[cell], self.regs, mc_ok=code >= 0x40)
            for r, row in enumerate(rows):
                g[cy * 8 + r][cx * 8:cx * 8 + 8] = row
        return g

    def render(self, f=0, scale=1):
        from PIL import Image
        g = self.colour_grid()
        im = Image.new("RGB", (self.w * 8, self.h * 8))
        im.putdata([PAL[c] for row in g for c in row])
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    def usage(self):
        used = {}
        for c in self.codes:
            used[c] = used.get(c, 0) + 1
        return used

    def free_codes(self):
        used = self.usage()
        return [0x40 + k for k in range(self.nch) if (0x40 + k) not in used]

    def own_char(self, cell):
        """Make the cell's character private (copy-on-write).  Returns False if none free."""
        code = self.codes[cell]
        if code >= 0x40 and self.usage()[code] == 1:
            return True
        free = self.free_codes()
        if not free:
            return False
        new = free[0]
        o = (new - 0x40) * 8
        self.chars[o:o + 8] = self.char_bytes(code)
        if code < 0x40:      # font glyph: becomes a hi-res cell of the same look
            self.colours[cell] &= 7
        self.codes[cell] = new
        return True

    def get_index(self, f, x, y):
        cell = (y // 8) * self.w + x // 8
        v = self.char_bytes(self.codes[cell])[y % 8]
        if self.codes[cell] >= 0x40 and self.colours[cell] & 8:
            return (v >> (6 - 2 * ((x % 8) // 2))) & 3
        return (v >> (7 - x % 8)) & 1

    def set_index(self, f, x, y, idx):
        cell = (y // 8) * self.w + x // 8
        shared = not self.own_char(cell)
        code = self.codes[cell]
        if code < 0x40:
            return "no free characters left - this cell uses a font glyph"
        o = (code - 0x40) * 8 + y % 8
        v = self.chars[o]
        if self.colours[cell] & 8:
            sh = 6 - 2 * ((x % 8) // 2)
            v = (v & ~(3 << sh)) | ((idx & 3) << sh)
        else:
            sh = 7 - x % 8
            v = (v & ~(1 << sh)) | ((1 if idx else 0) << sh)
        self.chars[o] = v & 255
        return "shared character: other cells changed too (no free characters)" if shared else None

    def cell_colour(self, f, cx, cy):
        return self.colours[cy * self.w + cx]

    def set_cell_colour(self, f, cx, cy, v):
        self.colours[cy * self.w + cx] = v & 15

    def import_image(self, im, f=0):
        """Quantise an image into the picture.  Cells that still look the same keep their
        character and colour; only changed cells are re-encoded, into characters freed by
        the change.  Returns the number of characters in use."""
        im = im.convert("RGB").resize((self.w * 8, self.h * 8))
        cache = {}
        cells = []
        for cell in range(self.w * self.h):
            cx, cy = cell % self.w, cell // self.w
            px = []
            for r in range(8):
                row = []
                for k in range(8):
                    rgb = im.getpixel((cx * 8 + k, cy * 8 + r))
                    if rgb not in cache:
                        cache[rgb] = _nearest(rgb)
                    row.append(cache[rgb])
                px.append(row)
            cells.append(px)
        bg = self.regs[0]
        solid = self.font.find(b"\xff" * 8)
        solid_code = solid // 8 if solid >= 0 and solid % 8 == 0 and solid < 0x40 * 8 else None
        codes, cols, new_cells = list(self.codes), list(self.colours), {}
        for cell, px in enumerate(cells):
            code = self.codes[cell]
            now = _cell_pixels(self.char_bytes(code), self.colours[cell], self.regs, mc_ok=code >= 0x40)
            if now == px:
                continue                                     # unchanged: keep as is
            colours = {c for row in px for c in row}
            if colours == {bg}:
                codes[cell], cols[cell] = 0x20, 0
            elif len(colours) == 1 and solid_code is not None and next(iter(colours)) < 8:
                codes[cell], cols[cell] = solid_code, next(iter(colours))
            else:
                others = colours - {bg}
                if len(others) == 1 and next(iter(others)) < 8 and any(
                        px[r][2 * k] != px[r][2 * k + 1] for r in range(8) for k in range(4)):
                    ink = next(iter(others))
                    bm = bytes(sum((1 << (7 - k)) for k in range(8) if px[r][k] == ink) for r in range(8))
                    col = ink
                else:
                    bm, col = _encode_cell(px, self.regs)
                new_cells[cell] = bm
                cols[cell] = col
                codes[cell] = None
        # characters still used by kept cells
        kept = {c for c in codes if c is not None and c >= 0x40}
        by_bitmap = {bytes(self.char_bytes(c)): c for c in kept}
        free = [0x40 + k for k in range(self.nch) if 0x40 + k not in kept]
        chars = bytearray(self.chars)
        for cell, bm in new_cells.items():
            if bm not in by_bitmap:
                if not free:
                    need = len(kept) + len({b for b in new_cells.values() if b not in
                                            {bytes(self.char_bytes(c)) for c in kept}})
                    raise ValueError("image needs %d different characters; this picture holds %d. "
                                     "Simplify the changed areas (fewer details or more flat areas)." % (need, self.nch))
                c = free.pop(0)
                chars[(c - 0x40) * 8:(c - 0x40) * 8 + 8] = bm
                by_bitmap[bm] = c
            codes[cell] = by_bitmap[bm]
        self.codes = bytearray(codes)
        self.colours = bytearray(cols)
        self.chars = chars
        return len({c for c in codes if c >= 0x40})


# ============================================================================ SpriteSet
SPRITE_GROUPS = {"far": (0, 1), "middle": (2, 3, 4, 5), "near": (6, 7, 8, 9, 10, 11)}


class SpriteSet:
    kind = "sprites"

    def __init__(self, raw):
        raw = bytes(raw)
        self.sprites = [bytearray(raw[i * 64:i * 64 + 63]) for i in range(12)]
        self.flags = bytearray(raw[i * 64 + 63] for i in range(12))
        self.table = [bytearray(raw[768 + i * 6:768 + i * 6 + 6]) for i in range(12)]
        self.trailer = bytearray(raw[840:848])
        self.extra = bytes(raw[848:])

    @staticmethod
    def detect(raw):
        return len(raw) >= 848

    @property
    def shared(self):
        return self.trailer[0] & 15, self.trailer[1] & 15

    def set_shared(self, a, b):
        self.trailer[0], self.trailer[1] = 0xF0 | a, 0xF0 | b

    def to_bytes(self):
        out = bytearray()
        for i in range(12):
            out += self.sprites[i] + bytes([self.flags[i]])
        for t in self.table:
            out += t
        return bytes(out + self.trailer + self.extra)

    def used(self, i):
        return self.flags[i] != 0xFF

    def is_mc(self, i):
        return bool(self.flags[i] & 0x80)

    def set_flag(self, i, colour=None, mc=None, xexp=None, yexp=None):
        f = self.flags[i]
        if f == 0xFF:
            f = 0
        if colour is not None:
            f = (f & 0xF0) | (colour & 15)
        for bit, v in ((0x80, mc), (0x40, xexp), (0x20, yexp)):
            if v is not None:
                f = (f | bit) if v else (f & ~bit)
        self.flags[i] = f & 255
        t = self.table[i]
        t[2], t[3], t[4], t[5] = 1 if f & 0x40 else 0, 1 if f & 0x20 else 0, 1 if f & 0x80 else 0, f & 15

    def get_index(self, i, x, y):
        v = self.sprites[i][y * 3 + x // 8]
        if self.is_mc(i):
            return (v >> (6 - 2 * ((x % 8) // 2))) & 3
        return (v >> (7 - x % 8)) & 1

    def set_index(self, i, x, y, idx):
        o = y * 3 + x // 8
        v = self.sprites[i][o]
        if self.is_mc(i):
            sh = 6 - 2 * ((x % 8) // 2)
            v = (v & ~(3 << sh)) | ((idx & 3) << sh)
        else:
            sh = 7 - x % 8
            v = (v & ~(1 << sh)) | ((1 if idx else 0) << sh)
        self.sprites[i][o] = v & 255

    def pixel_colour(self, i, x, y):
        """C64 colour index or None (transparent)."""
        idx = self.get_index(i, x, y)
        if not idx:
            return None
        if self.is_mc(i):
            a, b = self.shared
            return (a, self.flags[i] & 15, b)[idx - 1]
        return self.flags[i] & 15

    def render_sprite(self, i, scale=1, expand=False):
        from PIL import Image
        im = Image.new("RGBA", (24, 21), (0, 0, 0, 0))
        for y in range(21):
            for x in range(24):
                c = self.pixel_colour(i, x, y)
                if c is not None:
                    im.putpixel((x, y), PAL[c] + (255,))
        w, h = 24, 21
        if expand:
            w, h = (48 if self.flags[i] & 0x40 else 24), (42 if self.flags[i] & 0x20 else 21)
        if scale > 1 or expand:
            im = im.resize((w * scale, h * scale), Image.NEAREST)
        return im

    def render_group(self, name, scale=1, bg=(40, 40, 70)):
        from PIL import Image
        idx = [i for i in SPRITE_GROUPS[name] if self.used(i)]
        if not idx:
            return Image.new("RGB", (24 * scale, 21 * scale), bg)
        ox = min(self.table[i][0] for i in idx)
        oy = min(self.table[i][1] for i in idx)
        W = max(self.table[i][0] - ox + (48 if self.flags[i] & 0x40 else 24) for i in idx)
        H = max(self.table[i][1] - oy + (42 if self.flags[i] & 0x20 else 21) for i in idx)
        im = Image.new("RGB", (W, H), bg)
        for i in reversed(idx):
            s = self.render_sprite(i, expand=True)
            im.paste(s, (self.table[i][0] - ox, self.table[i][1] - oy), s)
        if scale > 1:
            im = im.resize((W * scale, H * scale), Image.NEAREST)
        return im

    def render(self, f=0, scale=1):
        from PIL import Image
        parts = [self.render_group(n) for n in ("far", "middle", "near")]
        W = sum(p.width for p in parts) + 16
        H = max(p.height for p in parts)
        im = Image.new("RGB", (W, H), (40, 40, 70))
        x = 0
        for p in parts:
            im.paste(p, (x, H - p.height))
            x += p.width + 8
        if scale > 1:
            im = im.resize((W * scale, H * scale), Image.NEAREST)
        return im

    def import_sprite(self, i, im):
        """Quantise a 24x21 (or 12x21 multicolour-wide) image into sprite i; transparent/background = 0."""
        im = im.convert("RGBA").resize((24, 21))
        a, b = self.shared
        own = self.flags[i] & 15
        for y in range(21):
            for x in range(24):
                r, g, bl, al = im.getpixel((x, y))
                if al < 128:
                    idx = 0
                else:
                    c = _nearest((r, g, bl))
                    if self.is_mc(i):
                        opts = {1: a, 2: own, 3: b}
                        idx = min(opts, key=lambda k: sum((p - q) ** 2 for p, q in zip(PAL[c], PAL[opts[k]])))
                    else:
                        idx = 1
                self.set_index(i, x, y, idx)


# ============================================================================ factory
def load_picture(raw, font=None):
    """EventPicture, BigPicture, or None for things that are not pictures (code overlays)."""
    if EventPicture.detect(raw):
        return EventPicture(raw)
    if len(raw) >= 1000:
        try:
            return BigPicture(raw, font)
        except ValueError:
            return None
    return None


class SpriteSheet(SpriteSet):
    """Sprite files whose placement table is not decoded (Pool of Radiance, Silver Blades):
    every sprite and its flag byte are editable, header/table/trailer bytes are kept."""
    kind = "sheet"

    def __init__(self, raw):
        raw = bytes(raw)
        if len(raw) % 64 == 0:                       # Pool of Radiance: 64-byte header first
            self.layout, self.start = "por", 64
            n = len(raw) // 64 - 1
            self.default_shared = (raw[0] & 15, raw[1] & 15)
        else:                                        # Silver Blades: 72-byte table, sprites, 5 bytes
            self.layout, self.start = "ssb", 72
            n = (len(raw) - 77) // 64
            self.default_shared = (12, 11)
        self.raw = bytearray(raw)
        self.n = n
        self.sprites = [bytearray(raw[self.start + i * 64:self.start + i * 64 + 63]) for i in range(n)]
        self.flags = bytearray(raw[self.start + i * 64 + 63] for i in range(n))
        self._shared = list(self.default_shared)

    @staticmethod
    def detect(raw):
        return len(raw) >= 128 and (len(raw) % 64 == 0 or (len(raw) - 77) % 64 == 0)

    @property
    def shared(self):
        return tuple(self._shared)

    def set_shared(self, a, b):
        self._shared = [a, b]
        if self.layout == "por":
            self.raw[0] = (self.raw[0] & 0xF0) | a
            self.raw[1] = (self.raw[1] & 0xF0) | b

    def used(self, i):
        return True

    def set_flag(self, i, colour=None, mc=None, xexp=None, yexp=None):
        f = self.flags[i]
        if colour is not None:
            f = (f & 0xF0) | (colour & 15)
        for bit, v in ((0x80, mc), (0x40, xexp), (0x20, yexp)):
            if v is not None:
                f = (f | bit) if v else (f & ~bit)
        self.flags[i] = f & 255

    def to_bytes(self):
        out = bytearray(self.raw)
        for i in range(self.n):
            o = self.start + i * 64
            out[o:o + 63] = self.sprites[i]
            out[o + 63] = self.flags[i]
        return bytes(out)

    def render(self, f=0, scale=1):
        from PIL import Image
        cols = min(self.n, 7)
        rows = (self.n + cols - 1) // cols
        im = Image.new("RGB", (cols * 26, rows * 23), (40, 40, 70))
        for i in range(self.n):
            s = self.render_sprite(i)
            im.paste(s, ((i % cols) * 26 + 1, (i // cols) * 23 + 1), s)
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im


def load_sprites(raw):
    if len(raw) >= 848 and (len(raw) - 848) < 64:
        return SpriteSet(raw)
    if SpriteSheet.detect(raw):
        return SpriteSheet(raw)
    return None


# ============================================================================ 3D view walls
"""
Wall art (WALLDEFXX + WALLSETXX), same geometry as the PC Gold Box engine:

WALLDEF: per wall set, 5 wall types x 156 tile codes, then the same number of colour bytes.
  Pool of Radiance: codes raw, colours run-length coded ($80+n v = n x v), $FF end.
  Later games: the whole stream (codes then colours) is coded as
               n<$80 -> n literal bytes follow, $80+n v -> n x v.
  1 set = 780 codes; DKK/Buck (and two Silver Blades files) hold 3 sets = 15 wall types.
  Colour $70 (PoR) / $F0 (later) = tile not drawn; code 0 = not drawn.
WALLSET: characters.  400 bytes = 50 characters for one slot, 1200 = all three slots,
  1536 = a complete 192-character set ($40-$FF).
Character codes in the 3D view: $00-$3F game font, $40-$69 shared 3D characters
  (SECSET02 in the 50-character games), $6A-$9B / $9C-$CD / $CE-$FF wall slots 1-3.
The 156 tiles of a wall type form 10 pieces (start, columns, rows), drawn at fixed places
in the 11x11 view: far front/left/right/corner, middle front/left/right, near front/left/right.
"""
WALL_PIECES = [(0, 1, 2), (2, 1, 4), (6, 1, 4), (10, 3, 4), (22, 2, 8), (38, 2, 8), (54, 7, 8),
               (110, 2, 11), (132, 2, 11), (154, 1, 2)]
WALL_PIECE_NAMES = ["far front", "far left side", "far right side", "middle front", "middle left side",
                    "middle right side", "near front", "near left side", "near right side", "far corner"]
_COL = {"A": 5, "B": 4, "C": 6, "D": 4, "E": 2, "F": 7, "G": 2, "H": 0, "I": 9, "J": 5}
_ROW = {"A": 4, "B": 3, "C": 3, "D": 3, "E": 1, "F": 1, "G": 1, "H": 0, "I": 0, "J": 4}
DX = {0: 0, 2: 1, 4: 0, 6: -1}
DY = {0: -1, 2: 0, 4: 1, 6: 0}


def _lit_decode(d, i=0, stop=None):
    out = bytearray()
    while i < len(d) and (stop is None or len(out) < stop):
        b = d[i]
        if b >= 0x80:
            if i + 1 >= len(d):
                break
            out += bytes([d[i + 1]]) * (b - 0x80)
            i += 2
        else:
            out += d[i + 1:i + 1 + b]
            i += 1 + b
    return bytes(out)


def _lit_decode_pos(d, i=0, stop=None):
    """Like _lit_decode but also returns the input position reached."""
    out = bytearray()
    while i < len(d) and (stop is None or len(out) < stop):
        b = d[i]
        if b >= 0x80:
            if i + 1 >= len(d):
                break
            out += bytes([d[i + 1]]) * (b - 0x80)
            i += 2
        else:
            out += d[i + 1:i + 1 + b]
            i += 1 + b
    return bytes(out), i


def _lit_encode(data):
    out = bytearray()
    i, n = 0, len(data)
    lit = bytearray()

    def flush():
        while lit:
            chunk = lit[:127]
            out.append(len(chunk))
            out.extend(chunk)
            del lit[:127]
    while i < n:
        v = data[i]
        r = 1
        while i + r < n and data[i + r] == v and r < 126:
            r += 1
        if r >= 3:
            flush()
            out += bytes([0x80 + r, v])
            i += r
        else:
            lit.extend(data[i:i + r])
            i += r
    flush()
    return bytes(out)


def _rep_decode(d, i, want):
    out = bytearray()
    while i < len(d) and len(out) < want and d[i] != 0xFF:
        b = d[i]
        if b >= 0x80:
            out += bytes([d[i + 1]]) * (b - 0x80)
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out), i


def _rep_encode(data):
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        v = data[i]
        r = 1
        while i + r < n and data[i + r] == v and r < 126:
            r += 1
        if r >= 2 or v >= 0x80:
            out += bytes([0x80 + r, v])
        else:
            out.append(v)
        i += r
    return bytes(out) + b"\xff"


class WallDef:
    kind = "walldef"

    def __init__(self, raw):
        raw = bytes(raw)
        self.raw = raw
        if len(raw) >= 781 and raw[-1] == 0xFF and self._por_ok(raw):
            self.style = "por"
            self.codes = bytearray(raw[:780])
            cols, _ = _rep_decode(raw, 780, 780)
            self.colours = bytearray(cols)
            self.transparent = 0x70
        else:
            self.style = "lit"
            d = _lit_decode(raw)
            half = len(d) // 2
            self.codes = bytearray(d[:half])
            self.colours = bytearray(d[half:])
            self.transparent = 0xF0
        self.sets = len(self.codes) // 780

    @staticmethod
    def _por_ok(raw):
        cols, i = _rep_decode(raw, 780, 780)
        return len(cols) == 780 and i == len(raw) - 1

    @staticmethod
    def detect(raw):
        try:
            w = WallDef(raw)
            return w.sets >= 1 and len(w.codes) == len(w.colours) and len(w.codes) % 780 == 0
        except Exception:
            return False

    @property
    def types(self):
        return self.sets * 5

    def to_bytes(self):
        if self.style == "por":
            return bytes(self.codes) + _rep_encode(self.colours)
        return _lit_encode(bytes(self.codes) + bytes(self.colours))

    def tile(self, wtype, idx):
        """wtype 0-based within this file."""
        o = wtype * 156 + idx
        return self.codes[o], self.colours[o]

    def set_tile(self, wtype, idx, code=None, colour=None):
        o = wtype * 156 + idx
        if code is not None:
            self.codes[o] = code & 255
        if colour is not None:
            self.colours[o] = colour & 255


class WallChars:
    """The 256-character set the 3D view uses, assembled from font + shared + wall sets."""

    def __init__(self, font=None, shared=None):
        self.data = bytearray(256 * 8)
        if font:
            self.data[:min(len(font), 512)] = font[:512]
        if shared:
            n = min(len(shared), 42 * 8)
            self.data[0x40 * 8:0x40 * 8 + n] = shared[:n]

    def load_wallset(self, ws, slot=1):
        ws = bytes(ws)
        if len(ws) >= 1536:
            self.data[0x40 * 8:0x100 * 8] = ws[:1536]
        elif len(ws) >= 1200:
            self.data[0x6A * 8:0x100 * 8] = ws[:1200]
        else:
            base = (0x6A + 50 * (slot - 1)) * 8
            self.data[base:base + len(ws[:400])] = ws[:400]

    def char(self, code):
        return self.data[code * 8:code * 8 + 8]


class WallView:
    """Renders the 11x11-cell 3D view exactly the way the engine places wall pieces."""

    def __init__(self, chars, regs=(0, 11, 12), sky=0, ground=11):
        self.chars = chars
        self.regs = regs
        self.sky, self.ground = sky, ground
        self.defs = {}        # slot (1-3) -> (WallDef, set index inside it)

    def set_slot(self, slot, walldef, sub=0):
        self.defs[slot] = (walldef, sub)

    def _wall_tile(self, wtype, idx):
        slot = (wtype - 1) // 5 + 1
        if slot not in self.defs:
            return None
        wd, sub = self.defs[slot]
        t = (sub + (slot - 1 if wd.sets > 1 else 0)) * 5 + (wtype - 1) % 5
        if t >= wd.types:
            return None
        return wd.tile(t, idx), wd.transparent

    def draw_piece(self, grid, piece, wtype, row0, col0):
        start, cols, rows = WALL_PIECES[piece]
        idx = start
        for r in range(row0, row0 + rows):
            for c in range(col0, col0 + cols):
                t = self._wall_tile(wtype, idx)
                idx += 1
                if t is None:
                    continue
                (code, colour), transp = t
                if 0 <= r <= 10 and 0 <= c <= 10 and code > 0 and colour != transp:
                    grid[r][c] = (code, colour)

    def view(self, geo, px, py, d):
        """geo: formats.GeoMap; d in 0,2,4,6 (N,E,S,W).  Returns 11x11 grid of (code, colour) or None."""
        grid = [[None] * 11 for _ in range(11)]
        names = {0: "N", 2: "E", 4: "S", 6: "W"}

        def wall(direction, y, x):
            if not (0 <= x < 16 and 0 <= y < 16):
                return 0
            return geo.walls[names[direction]][y][x]
        left, behind, right = (d + 6) % 8, (d + 4) % 8, (d + 2) % 8
        x, y = px + 2 * DX[d], py + 2 * DY[d]
        for step in (2, 1, 0):
            if step == 2:
                self._far(grid, wall, d, left, right, x, y)
            elif step == 1:
                self._mid(grid, wall, d, left, right, x, y)
            else:
                self._near(grid, wall, d, left, right, x, y)
            x += DX[behind]
            y += DY[behind]
        return grid

    def _far(self, g, wall, d, left, right, X, Y):
        for side, step_dir, sign, other in ((0, left, 1, left), (1, right, -1, right)):
            tx, ty, col, prev = X, Y, 0, 0
            for _ in range(4):
                w = wall(d, ty, tx)
                if w:
                    if prev:
                        self.draw_piece(g, 9, prev, _ROW["J"], _COL["J"] + col + sign)
                    prev = w
                    self.draw_piece(g, 0, w, _ROW["A"], _COL["A"] + col)
                else:
                    if prev and wall(other, ty - DY[other], tx - DX[other]):
                        self.draw_piece(g, 9, prev, _ROW["J"], _COL["J"] + col + sign)
                    prev = 0
                col += -2 if side == 0 else 2
                tx += DX[step_dir]
                ty += DY[step_dir]
        tx, ty, col = X, Y, 0
        for k in range(3):
            w = wall(left, ty, tx)
            if w:
                self.draw_piece(g, 1, w, _ROW["B"], _COL["B"] + col - (0 if k == 0 else 1))
            col -= 2
            tx += DX[left]
            ty += DY[left]
        tx, ty, col = X, Y, 0
        for k in range(3):
            w = wall(right, ty, tx)
            if w:
                self.draw_piece(g, 2, w, _ROW["C"], _COL["C"] + col + (0 if k == 0 else 1))
            col += 2
            tx += DX[right]
            ty += DY[right]

    def _mid(self, g, wall, d, left, right, X, Y):
        tx, ty, c = X + 2 * DX[left], Y + 2 * DY[left], -6
        for _ in range(3):
            w = wall(d, ty, tx)
            if w:
                self.draw_piece(g, 3, w, _ROW["D"], _COL["D"] + c)
            w = wall(left, ty, tx)
            if w:
                self.draw_piece(g, 4, w, _ROW["E"], _COL["E"] + c)
            c += 3
            tx += DX[right]
            ty += DY[right]
        tx, ty, c = X + 2 * DX[right], Y + 2 * DY[right], 6
        for _ in range(3):
            w = wall(d, ty, tx)
            if w:
                self.draw_piece(g, 3, w, _ROW["D"], _COL["D"] + c)
            w = wall(right, ty, tx)
            if w:
                self.draw_piece(g, 5, w, _ROW["F"], _COL["F"] + c)
            c -= 3
            tx += DX[left]
            ty += DY[left]

    def _near(self, g, wall, d, left, right, X, Y):
        tx, ty, c = X + DX[left], Y + DY[left], -7
        for _ in range(2):
            w = wall(d, ty, tx)
            if w:
                self.draw_piece(g, 6, w, _ROW["G"], _COL["G"] + c)
            w = wall(left, ty, tx)
            if w:
                self.draw_piece(g, 7, w, _ROW["H"], _COL["H"] + c)
            c += 7
            tx += DX[right]
            ty += DY[right]
        tx, ty, c = X + DX[right], Y + DY[right], 7
        for _ in range(2):
            w = wall(d, ty, tx)
            if w:
                self.draw_piece(g, 6, w, _ROW["G"], c + _COL["G"])
            w = wall(right, ty, tx)
            if w:
                self.draw_piece(g, 8, w, _ROW["I"], c + _COL["I"])
            c -= 7
            tx += DX[left]
            ty += DY[left]

    def render_grid(self, grid, scale=1):
        from PIL import Image
        im = Image.new("RGB", (88, 88))
        px = im.load()
        for r in range(11):
            for c in range(11):
                cell = grid[r][c]
                if cell is None:
                    col = PAL[self.sky if r < 5 else self.ground]
                    for y in range(8):
                        for x in range(8):
                            px[c * 8 + x, r * 8 + y] = col
                    continue
                code, colour = cell
                for y, row in enumerate(_cell_pixels(self.chars.char(code), colour, self.regs, mc_ok=code >= 0x40)):
                    for x, v in enumerate(row):
                        px[c * 8 + x, r * 8 + y] = PAL[v]
        if scale > 1:
            im = im.resize((88 * scale, 88 * scale), Image.NEAREST)
        return im

    def render(self, geo, px_, py_, d, scale=1):
        return self.render_grid(self.view(geo, px_, py_, d), scale)


def wall_demo_map(wtype=1):
    """A small test map: a corridor that opens into a room, every wall of type wtype."""
    from .formats import GeoMap
    g = GeoMap()
    for y in range(4, 12):
        g.set_wall(7, y, "W", wtype)
        g.set_wall(7, y, "E", wtype)
    for x in range(5, 10):
        g.set_wall(x, 3, "N", wtype)
    g.set_wall(6, 4, "S", wtype)
    g.set_wall(8, 4, "S", wtype)
    g.set_wall(5, 4, "W", wtype)
    g.set_wall(9, 4, "E", wtype)
    g.set_wall(5, 3, "W", wtype)
    g.set_wall(9, 3, "E", wtype)
    return g, 7, 8, 0



# ============================================================================ character sets
class CharSet:
    """Any file of 8x8 characters: the font (CHARSET), wall characters (WALLSETxx), terrain and
    special sets (SECSETxx, SQRPACIxx, FSDEF).  Bytes after the last whole character are kept.
    Shown 16 characters wide; multicolour or hi-res is a viewing choice, stored as is."""
    kind = "charset"
    COLS = 16

    def __init__(self, raw, mc=True, first_code=0):
        raw = bytes(raw)
        self.n = len(raw) // 8
        self.chars = bytearray(raw[:self.n * 8])
        self.tail = bytes(raw[self.n * 8:])
        self.mc = mc
        self.first_code = first_code
        self.preview = [0, 11, 12, 1]          # colours for pens 0-3 (view only)

    @property
    def w(self):
        return self.COLS

    @property
    def h(self):
        return max(1, (self.n + self.COLS - 1) // self.COLS)

    @property
    def regs(self):
        return tuple(self.preview[:3])

    def set_regs(self, a, b, c):
        self.preview[:3] = [a, b, c]

    def to_bytes(self):
        return bytes(self.chars) + self.tail

    def _addr(self, x, y):
        ch = (y // 8) * self.COLS + x // 8
        if ch >= self.n:
            return None, None
        return ch, ch * 8 + y % 8

    def get_index(self, f, x, y):
        ch, o = self._addr(x, y)
        if ch is None:
            return 0
        v = self.chars[o]
        if self.mc:
            return (v >> (6 - 2 * ((x % 8) // 2))) & 3
        return (v >> (7 - x % 8)) & 1

    def set_index(self, f, x, y, idx):
        ch, o = self._addr(x, y)
        if ch is None:
            return "outside the character set"
        v = self.chars[o]
        if self.mc:
            sh = 6 - 2 * ((x % 8) // 2)
            v = (v & ~(3 << sh)) | ((idx & 3) << sh)
        else:
            sh = 7 - x % 8
            v = (v & ~(1 << sh)) | ((1 if idx else 0) << sh)
        self.chars[o] = v & 255
        return None

    def cell_colour(self, f, cx, cy):
        return 8 | (self.preview[3] & 7) if self.mc else self.preview[3]

    def set_cell_colour(self, f, cx, cy, v):
        self.preview[3] = v & 7

    def render(self, f=0, scale=1):
        from PIL import Image
        im = Image.new("RGB", (self.w * 8, self.h * 8), (40, 40, 70))
        px = im.load()
        pal = [PAL[c] for c in self.preview]
        for ch in range(self.n):
            cx, cy = ch % self.COLS, ch // self.COLS
            for r in range(8):
                v = self.chars[ch * 8 + r]
                for k in range(8):
                    if self.mc:
                        idx = (v >> (6 - 2 * (k // 2))) & 3
                    else:
                        idx = 3 if v >> (7 - k) & 1 else 0
                    px[cx * 8 + k, cy * 8 + r] = pal[idx]
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    def import_image(self, im, f=0):
        im = im.convert("RGB").resize((self.w * 8, self.h * 8))
        pal = self.preview
        for ch in range(self.n):
            cx, cy = ch % self.COLS, ch // self.COLS
            for y in range(8):
                for x in range(0, 8, 2 if self.mc else 1):
                    c = _nearest(im.getpixel((cx * 8 + x, cy * 8 + y)))
                    opts = range(4) if self.mc else (0, 3)
                    idx = min(opts, key=lambda i: sum((a - b) ** 2 for a, b in zip(PAL[c], PAL[pal[i]])))
                    self.set_index(0, cx * 8 + x, cy * 8 + y, idx if self.mc else (1 if idx else 0))


# ============================================================================ plain sprite files
class PlainSprites(SpriteSheet):
    """N x 64-byte sprites with no header (SPR.TP pointers)."""
    kind = "sheet"

    def __init__(self, raw):
        raw = bytes(raw)
        self.layout, self.start = "plain", 0
        self.n = len(raw) // 64
        self.raw = bytearray(raw)
        self.sprites = [bytearray(raw[i * 64:i * 64 + 63]) for i in range(self.n)]
        self.flags = bytearray(raw[i * 64 + 63] for i in range(self.n))
        self.default_shared = (12, 11)
        self._shared = [12, 11]

    def set_shared(self, a, b):
        self._shared = [a, b]


# ============================================================================ title page
class TitlePage:
    """TITLEPG: hi-res 320-pixel-wide bitmap, run-length coded (n<$80: n literals, $80+n v: n x v).
    The first 64 decoded bytes come before the image; trailing bytes are kept."""
    kind = "title"
    LEAD = 64

    def __init__(self, raw):
        raw = bytes(raw)
        data, i = _lit_decode_pos(raw)
        self.data = bytearray(data)
        self.trailer = raw[i:]
        self.w = 40
        self.h = (len(self.data) - self.LEAD) // 320
        self.ink, self.paper = 1, 0

    @property
    def regs(self):
        return (self.paper, self.ink, self.ink)

    def set_regs(self, bg, c1, c2):
        self.paper, self.ink = bg, c1

    def to_bytes(self):
        return _lit_encode(bytes(self.data)) + self.trailer

    def _o(self, x, y):
        return self.LEAD + (y // 8) * 320 + (x // 8) * 8 + y % 8

    def get_index(self, f, x, y):
        return (self.data[self._o(x, y)] >> (7 - x % 8)) & 1

    def set_index(self, f, x, y, idx):
        o = self._o(x, y)
        sh = 7 - x % 8
        self.data[o] = (self.data[o] & ~(1 << sh)) | ((1 if idx else 0) << sh)
        return None

    def cell_colour(self, f, cx, cy):
        return self.ink

    def set_cell_colour(self, f, cx, cy, v):
        self.ink = v & 15

    def render(self, f=0, scale=1):
        from PIL import Image
        im = Image.new("RGB", (320, self.h * 8))
        px = im.load()
        on, off = PAL[self.ink], PAL[self.paper]
        for y in range(self.h * 8):
            for xb in range(40):
                v = self.data[self._o(xb * 8, y)]
                for k in range(8):
                    px[xb * 8 + k, y] = on if v >> (7 - k) & 1 else off
        if scale > 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    def import_image(self, im, f=0):
        im = im.convert("L").resize((320, self.h * 8))
        for y in range(self.h * 8):
            for x in range(320):
                self.set_index(0, x, y, 1 if im.getpixel((x, y)) >= 128 else 0)


# ============================================================================ wall art model
class WallArt:
    """Editing model for one wall set: WALLDEF (tile layout + colours) and WALLSET (characters).
    The editor shows the 3D view; painting changes the wall characters, Shift+click picks a tile."""
    kind = "walls"

    def __init__(self, walldef_raw, wallset_raw, font=None, shared=None):
        self.wd = WallDef(walldef_raw)
        self.ws = bytearray(wallset_raw)
        self.font = font
        self.shared = bytearray(shared) if shared else None
        self.shared_changed = False
        self.w = self.h = 11
        self.view_regs = [0, 11, 12]
        self.sky, self.ground = 0, 11
        self.frame_count = self.wd.types
        self.rebuild()

    def rebuild(self):
        self.chars = WallChars(self.font, bytes(self.shared) if self.shared else None)
        self.chars.load_wallset(bytes(self.ws), 1)
        self.view = WallView(self.chars, tuple(self.view_regs), self.sky, self.ground)
        for slot in (1, 2, 3):
            if self.wd.sets > 1 or slot == 1:
                self.view.set_slot(slot, self.wd)

    @property
    def regs(self):
        return tuple(self.view_regs)

    def set_regs(self, a, b, c):
        self.view_regs = [a, b, c]
        self.rebuild()

    def grid(self, f):
        g, x, y, d = wall_demo_map(f + 1)
        return self.view.view(g, x, y, d), (g, x, y, d)

    def render(self, f=0, scale=1):
        g, (geo, x, y, d) = self.grid(f)
        return self.view.render_grid(g, scale)

    def char_index(self, code):
        n = len(self.ws)
        if n >= 1536:
            k = code - 0x40
        elif n >= 1200:
            k = code - 0x6A
        else:
            k = (code - 0x6A) % 50 if code >= 0x6A else -1
        return k if 0 <= k < n // 8 else None

    def tile_at(self, f, x, y):
        g, _ = self.grid(f)
        return g[y // 8][x // 8]

    def get_index(self, f, x, y):
        t = self.tile_at(f, x, y)
        if not t:
            return 0
        code, colour = t
        bm = self.chars.char(code)[y % 8]
        if colour & 8:
            return (bm >> (6 - 2 * ((x % 8) // 2))) & 3
        return (bm >> (7 - x % 8)) & 1

    def set_index(self, f, x, y, idx):
        t = self.tile_at(f, x, y)
        if not t:
            return "nothing drawn here (sky or floor)"
        code, colour = t
        k = self.char_index(code)
        buf, note = self.ws, None
        if k is None:
            if self.shared is not None and 0x40 <= code < 0x6A and (code - 0x40) * 8 + 8 <= len(self.shared):
                k, buf = code - 0x40, self.shared
                self.shared_changed = True
                note = "shared 3D character $%02X (SECSET02): this changes every wall set" % code
            else:
                return "this tile uses a font character ($%02X); pick another character for the tile" % code
        o = k * 8 + y % 8
        v = buf[o]
        if colour & 8:
            sh = 6 - 2 * ((x % 8) // 2)
            v = (v & ~(3 << sh)) | ((idx & 3) << sh)
        else:
            sh = 7 - x % 8
            v = (v & ~(1 << sh)) | ((1 if idx else 0) << sh)
        buf[o] = v & 255
        self.rebuild()
        return note

    def tile_source(self, f, cx, cy):
        """Which WALLDEF entry drew view cell (cx, cy) for wall type f+1: (type, index) or None."""
        geo, x, y, d = wall_demo_map(f + 1)
        hit = []
        view = self.view
        orig = view.draw_piece

        def spy(grid, piece, wtype, row0, col0):
            start, cols, rows = WALL_PIECES[piece]
            idx = start
            for r in range(row0, row0 + rows):
                for c in range(col0, col0 + cols):
                    if r == cy and c == cx:
                        t = view._wall_tile(wtype, idx)
                        if t and t[0][0] > 0 and t[0][1] != t[1]:
                            hit.append((wtype, idx, piece))
                    idx += 1
            orig(grid, piece, wtype, row0, col0)
        view.draw_piece = spy
        try:
            view.view(geo, x, y, d)
        finally:
            view.draw_piece = orig
        return hit[-1] if hit else None

    def cell_colour(self, f, cx, cy):
        src = self.tile_source(f, cx, cy)
        if not src:
            return 0
        wtype, idx, piece = src
        return self.wd.tile(wtype - 1, idx)[1]

    def set_cell_colour(self, f, cx, cy, v):
        src = self.tile_source(f, cx, cy)
        if src:
            wtype, idx, piece = src
            self.wd.set_tile(wtype - 1, idx, colour=v)
            self.rebuild()

    def set_tile_code(self, f, cx, cy, code):
        src = self.tile_source(f, cx, cy)
        if src:
            wtype, idx, piece = src
            self.wd.set_tile(wtype - 1, idx, code=code)
            self.rebuild()

    def import_view(self, f, im):
        """Paint an edited picture of wall type f's 3D view back into the wall characters.
        Only pixels that differ from the current view change; each becomes the nearest pen the
        tile can show.  Characters are shared, so the last cell painted wins where two disagree.
        Returns (pixels changed, notes)."""
        g, _ = self.grid(f)
        cur = self.render(f, 1).convert("RGB")
        im = im.convert("RGB")
        W, H = cur.size
        cp, np_ = cur.load(), im.load()
        iw, ih = im.size
        changed, notes = 0, set()
        writes = {}
        for cy in range(len(g)):
            for cx in range(len(g[cy])):
                t = g[cy][cx]
                if not t:
                    continue
                code, colour = t
                mc = bool(colour & 8)
                step = 2 if mc else 1
                pens = {}
                for yy in range(8):
                    for xx in range(0, 8, step):
                        X, Y = cx * 8 + xx, cy * 8 + yy
                        bm = self.chars.char(code)[yy]
                        idx = (bm >> (6 - 2 * (xx // 2))) & 3 if mc else (bm >> (7 - xx)) & 1
                        pens.setdefault(idx, cp[X, Y])
                if mc:
                    for k, c in ((1, self.view_regs[1]), (2, self.view_regs[2]), (3, colour & 7)):
                        pens.setdefault(k, PAL[c])
                else:
                    pens.setdefault(1, PAL[colour & 7])
                k = self.char_index(code)
                buf = self.ws
                if k is None:
                    if self.shared is not None and 0x40 <= code < 0x6A:
                        k, buf = code - 0x40, self.shared
                    else:
                        continue
                for yy in range(8):
                    for xx in range(0, 8, step):
                        X, Y = cx * 8 + xx, cy * 8 + yy
                        if X >= iw or Y >= ih or np_[X, Y] == cp[X, Y]:
                            continue
                        want = np_[X, Y]
                        pen = min(pens, key=lambda p: sum((a - b) ** 2 for a, b in zip(pens[p], want)))
                        key = (id(buf), k * 8 + yy)
                        v = writes.get(key, (buf, buf[k * 8 + yy]))[1]
                        if mc:
                            sh = 6 - 2 * (xx // 2)
                            v = (v & ~(3 << sh)) | (pen << sh)
                        else:
                            sh = 7 - xx
                            v = (v & ~(1 << sh)) | ((1 if pen else 0) << sh)
                        writes[key] = (buf, v & 255)
                        changed += 1
                        if buf is self.shared:
                            notes.add("shared 3D characters (SECSET02) changed: this affects every wall set")
                            self.shared_changed = True
        for (bid, o), (buf, v) in writes.items():
            buf[o] = v
        self.rebuild()
        return changed, sorted(notes)

    def walldef_bytes(self):
        return self.wd.to_bytes()

    def wallset_bytes(self):
        return bytes(self.ws)
