"""
PNG artwork -> Commodore 64 data for the engine.

Colour model of the engine's screen (multicolour character mode):
  view window, pictures, tiles, icons: 4 colours per cell - background (shared, black by default),
  two shared colours and one cell colour (0-7).  Each multicolour pixel is two screen pixels wide.
  text: hires characters, one colour.

Everything is stored in the project as ordinary PNG files; these functions make the C64 bytes
when the game is compiled.
"""
import math

from PIL import Image

PALETTE = [(0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189), (139, 63, 150), (85, 160, 73),
           (64, 49, 141), (191, 206, 114), (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
           (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159)]
NAMES = ["black", "white", "red", "cyan", "purple", "green", "blue", "yellow", "orange", "brown",
         "light red", "dark grey", "grey", "light green", "light blue", "light grey"]

VIEW = 88          # view window, screen pixels (11 x 11 cells)
CELLS = 11


def nearest(rgb, allowed=range(16)):
    r, g, b = rgb[:3]
    best, bd = 0, None
    for i in allowed:
        pr, pg, pb = PALETTE[i]
        d = (r - pr) ** 2 * 3 + (g - pg) ** 2 * 4 + (b - pb) ** 2 * 2
        if bd is None or d < bd:
            best, bd = i, d
    return best


def to_indexes(img):
    """RGB(A) image -> 2D list of C64 colour indexes (transparent pixels -> None)."""
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    cache = {}
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            p = px[x, y]
            if p[3] < 128:
                row.append(None)
                continue
            k = p[:3]
            if k not in cache:
                cache[k] = nearest(k)
            row.append(cache[k])
        out.append(row)
    return out


DIST = [[sum((a - b) ** 2 * w for a, b, w in zip(PALETTE[i], PALETTE[j], (3, 4, 2))) for j in range(16)] for i in range(16)]


def _cell_hists(grid, cw=4, px=2):
    """Colour counts of every 8x8 character cell of a grid of indexes (multicolour: every 2nd pixel)."""
    from collections import Counter
    h, w = len(grid), len(grid[0])
    out = []
    for cy in range(0, h, 8):
        for cx in range(0, w, 8):
            c = Counter()
            for y in range(cy, min(h, cy + 8)):
                for x in range(cx, min(w, cx + 8), px):
                    v = grid[y][x]
                    if v is None and px == 2 and x + 1 < w:
                        v = grid[y][x + 1]
                    if v is not None:
                        c[v] += 1
            out.append(c)
    return out


def _cell_error(hist, opts):
    return sum(n * min(DIST[v][o] for o in opts) for v, n in hist.items())


def pick_colours(grids, bg=0, fixed=None):
    """Choose the two shared multicolour colours (mc1, mc2) for a set of index grids so that,
    with the best colour per character cell (0-7), the pictures look as close as possible.
    Returns (mc1, mc2, a default cell colour)."""
    if fixed:
        return fixed
    from collections import Counter
    hists = []
    total = Counter()
    for g in grids:
        for h in _cell_hists(g):
            hists.append(h)
            total.update(h)
    cands = [k for k, _ in total.most_common(7) if k != bg] or [11, 12]
    for extra in (11, 12, 15):
        if extra not in cands:
            cands.append(extra)
    best, be = (cands[0], cands[1] if len(cands) > 1 else 12), None
    for i, a in enumerate(cands):
        for b in cands[i + 1:]:
            e = 0
            for h in hists:
                e += min(_cell_error(h, (bg, a, b, c)) for c in range(8))
                if be is not None and e >= be:
                    break
            if be is None or e < be:
                best, be = (a, b), e
    cell = next((k for k, _ in total.most_common() if k < 8 and k not in (bg,) + best), 1)
    return best[0], best[1], cell


def mc_bits(index, colours):
    """Colour index -> 2-bit multicolour value for (bg, mc1, mc2, cell)."""
    if index is None:
        return None
    for k, v in enumerate(colours):
        if v == index:
            return k
    return min(range(4), key=lambda k: DIST[index][colours[k]])


def encode_cell(pixels, shared, behind=None):
    """pixels: 8 rows x 4 multicolour pixels (indexes or None).  shared = (bg, mc1, mc2).
    Returns (data 8 bytes, mask 8 bytes, cell colour 0-7 or 255 when %11 is not used)."""
    from collections import Counter
    h = Counter(v for row in pixels for v in row if v is not None)
    colour = min(range(8), key=lambda c: (_cell_error(h, shared + (c,)), c not in h)) if h else 0
    opts = shared + (colour,)
    # A wall's edge over the backdrop: the cell's own colour is the backdrop's there too (the sky
    # behind a roof).  If more of the cell is backdrop than wall in that colour, the wall gives the
    # colour up (its few pixels take the nearest shared colour) and the sky stays the sky.
    # (behind: for each backdrop drawn behind this wall, which pixels of this cell use its own
    # colour, and that colour - only a backdrop that shows its own colour through the gaps, in a
    # different colour, is in the way)
    holes = sum(1 for row in pixels for v in row if v is None)
    if holes and behind:
        clash = any(bc != colour and any(b3[y][x] and pixels[y][x] is None for y in range(8) for x in range(4))
                    for b3, bc in behind)
        own = sum(n for k, n in h.items() if min(range(4), key=lambda j: DIST[k][opts[j]]) == 3)
        if clash and own and holes > own:
            opts = tuple(shared) + (shared[0],)
    data, mask, used3 = [], [], False
    for row in pixels:
        db = mb = 0
        for px, v in enumerate(row):
            if v is None:
                continue
            bits = min(range(4), key=lambda k: DIST[v][opts[k]])
            if bits == 3:
                used3 = True
            db |= bits << (6 - 2 * px)
            mb |= 3 << (6 - 2 * px)
        data.append(db)
        mask.append(mb)
    return bytes(data), bytes(mask), (colour if used3 else 255)


def grid_cells(grid, shared, cols=None, rows=None, behind=None):
    """A grid of indexes (multicolour pairs) -> {cell number: (data, mask, colour)} for covered cells.
    behind: {cell number: [(4x8 own-colour use, colour) for each backdrop]} (wall pieces)."""
    rows = rows or len(grid) // 8
    cols = cols or len(grid[0]) // 8
    out = {}
    for cy in range(rows):
        for cx in range(cols):
            px = []
            for y in range(8):
                r = []
                for p in range(4):
                    v = grid[cy * 8 + y][cx * 8 + p * 2]
                    if v is None:
                        v = grid[cy * 8 + y][cx * 8 + p * 2 + 1]
                    r.append(v)
                px.append(r)
            if any(v is not None for row in px for v in row):
                out[cy * cols + cx] = encode_cell(px, shared, (behind or {}).get(cy * cols + cx))
    return out


def cells_image(cells, shared, cols, rows):
    """Render encoded cells back to an RGB image (what the C64 shows)."""
    im = Image.new("RGB", (cols * 8, rows * 8))
    px = im.load()
    for n, (data, mask, colour) in cells.items():
        cy, cx = divmod(n, cols)
        opts = shared + ((colour if colour != 255 else 0),)
        for y in range(8):
            for p in range(4):
                if not (mask[y] >> (6 - 2 * p)) & 3:
                    continue
                c = PALETTE[opts[(data[y] >> (6 - 2 * p)) & 3]]
                px[cx * 8 + p * 2, cy * 8 + y] = c
                px[cx * 8 + p * 2 + 1, cy * 8 + y] = c
    return im


# ----------------------------------------------------------------------------- 3D view geometry
def view_slots():
    """The wall positions the 3D view can show, in drawing order (far to near).
    Each: (lx, d, side) with side 0 = front wall of square (lx, d), 1 = its west wall, 2 = its east."""
    slots = []
    for d in (3, 2, 1):
        for lx in range(-d, d + 1):
            slots.append((lx, d, 0))
        for lx in range(-(d - 1), 1):            # west walls, outer first
            slots.append((lx, d, 1))
        for lx in range(d - 1, -1, -1):          # east walls, outer first
            slots.append((lx, d, 2))
    slots.append((0, 0, 0))
    return slots


F = 44.0      # focal length in screen pixels (the wall in front fills the view)
EYE = 0.5


def _project(X, Y, Z):
    return VIEW / 2 + F * X / Z, VIEW / 2 - F * (Y - EYE) / Z


def slot_quad(lx, d, side):
    """Corners of a wall in camera space: (x0,z0) -> (x1,z1) at the floor, height 1."""
    if side == 0:
        z = d + 0.5
        return (lx - 0.5, z), (lx + 0.5, z)
    x = lx - 0.5 if side == 1 else lx + 0.5
    z0, z1 = d - 0.5, d + 0.5
    if side == 1:
        return (x, z1), (x, z0)       # left edge = far end for west walls
    return (x, z0), (x, z1)


def render_slot(tex, lx, d, side, near=0.5):
    """Perspective-map a texture (2D list of indexes, any size) onto one wall position.
    Returns an 88x88 grid of texture colour indexes / None."""
    (x0, z0), (x1, z1) = slot_quad(lx, d, side)
    th, tw = len(tex), len(tex[0])
    out = [[None] * VIEW for _ in range(VIEW)]
    # sample per multicolour pixel (two screen columns wide: the C64 shows nothing finer), at its
    # middle, so each wide pixel has one top and one bottom and a sloping edge steps evenly
    for sx in range(0, VIEW, 2):
        # ray direction for this pixel
        rx = (sx + 1.0 - VIEW / 2) / F
        # wall line: P = A + u (B - A); ray: (rx*t, t)
        ax, az, bx, bz = x0, z0, x1, z1
        dx, dz = bx - ax, bz - az
        den = dx - rx * dz
        if abs(den) < 1e-9:
            continue
        u = (rx * az - ax) / den
        if not 0 <= u < 1:
            continue
        zt = az + u * dz
        if zt < near - 1e-6:
            continue
        top = VIEW / 2 - F * (1 - EYE) / zt
        bot = VIEW / 2 - F * (0 - EYE) / zt
        tx = min(tw - 1, int(u * tw))
        y0, y1 = max(0, int(math.floor(top))), min(VIEW, int(math.ceil(bot)))
        for sy in range(y0, y1):
            v = (sy + 0.5 - top) / (bot - top)
            if 0 <= v < 1:
                out[sy][sx] = out[sy][sx + 1] = tex[min(th - 1, int(v * th))][tx]
    return out


def background(colours, ceiling=None, floor=None):
    """Ceiling / floor fill of the view: 88x88 grid of bit values (0-3)."""
    ceiling = 0 if ceiling is None else ceiling
    floor = 1 if floor is None else floor
    g = []
    for y in range(VIEW):
        g.append([ceiling if y < VIEW // 2 else floor] * VIEW)
    return g


def grid_to_cells(grid, colours, behind=None):
    return grid_cells(grid, tuple(colours[:3]), CELLS, CELLS, behind)


def own_colour_use(back_grids, colours):
    """For backdrops (88x88 index grids): {cell: [(4x8 bools: pixel uses the cell's own colour,
    that colour)]}, as the backdrop is encoded."""
    out = {}
    for g in back_grids:
        for c, (data, _mask, col) in grid_cells(g, tuple(colours[:3]), CELLS, CELLS).items():
            use = [[(data[y] >> (6 - 2 * x)) & 3 == 3 for x in range(4)] for y in range(8)]
            out.setdefault(c, []).append((use, col))
    return out


def encode_piece(cells):
    """cell records: cell, kind (0 full, 1 masked), colour (0-7, 255 keep), 8 data [, 8 keep-mask] ... $FF.
    A piece covering the whole view is $FE + 968 data bytes + 121 colours."""
    out = bytearray()
    if len(cells) == CELLS * CELLS and all(all(m == 0xFF for m in cells[c][1]) for c in cells):
        return (b"\xfe" + b"".join(cells[c][0] for c in range(CELLS * CELLS)) +
                bytes(cells[c][2] if cells[c][2] != 255 else 0 for c in range(CELLS * CELLS)))
    for c in sorted(cells):
        data, mask, col = cells[c]
        if all(m == 0xFF for m in mask):
            out += bytes([c, 0, col]) + data
        else:
            out += bytes([c, 1, col]) + data + bytes(m ^ 0xFF for m in mask)
    out.append(0xFF)
    return bytes(out)


FACINGS = [(0, -1, 1, 0), (1, 0, 0, 1), (0, 1, -1, 0), (-1, 0, 0, -1)]   # forward (fx,fy), right (rx,ry)


def _grid(x, size=None):
    if isinstance(x, str):
        x = Image.open(x)
    if hasattr(x, "size"):
        if size and x.size != size:
            x = x.convert("RGBA").resize(size, Image.NEAREST)
        return to_indexes(x)
    return x


def wallset(wall_png, door_png, colours=None, base=0xA000, ceiling=None, floor=None, backdrop=None,
            behind=None):
    """Build the WALL file: slot tables for the 4 facings, then the wall and door pieces.

    Layout (loaded at `base`):
      +0  slot count N        +1  bg, mc1, mc2, default cell colour
      +5  facing tables: 4 x N x (dx, dy, wall-bit shift)
      ... piece pointer table: N x (wall lo, wall hi, door lo, door hi)
      ... flat backdrop: ceiling byte, floor byte, ceiling colour, floor colour
      ... pieces
    Returns (bytes, colours)."""
    wall, door = _grid(wall_png, (VIEW, VIEW)), _grid(door_png, (VIEW, VIEW))
    if colours is None:
        grids = [wall, door] + ([_grid(backdrop, (VIEW, VIEW))] if backdrop is not None else [])
        mc1, mc2, cell = pick_colours(grids)
        colours = (0, mc1, mc2, cell)
    slots = view_slots()
    n = len(slots)
    head = bytearray([n]) + bytes(colours)
    for fx, fy, rx, ry in FACINGS:
        face = FACINGS.index((fx, fy, rx, ry))
        for lx, d, side in slots:
            dx = d * fx + lx * rx
            dy = d * fy + lx * ry
            wdir = face if side == 0 else (face + 3) % 4 if side == 1 else (face + 1) % 4
            head += bytes([dx & 0xFF, dy & 0xFF, wdir * 2])
    table_at = len(head)
    head += bytes(4 * n + 4)
    pieces = bytearray()
    ptrs = []
    for lx, d, side in slots:
        pw = encode_piece(grid_to_cells(render_slot(wall, lx, d, side), colours, behind))
        if d >= 3:                       # far away a door looks like a wall
            ptrs.append((len(pieces), len(pieces)))
            pieces += pw
            continue
        pd = encode_piece(grid_to_cells(render_slot(door, lx, d, side), colours, behind))
        ptrs.append((len(pieces), len(pieces) + len(pw)))
        pieces += pw + pd
    start = base + len(head)
    for k, (w, dd) in enumerate(ptrs):
        a, b = start + w, start + dd
        head[table_at + 4 * k:table_at + 4 * k + 4] = bytes([a & 0xFF, a >> 8, b & 0xFF, b >> 8])
    # flat ceiling / floor when the map has no backdrop picture
    cbits = 0 if ceiling is None else ceiling
    fbits = 1 if floor is None else floor
    head[table_at + 4 * n:table_at + 4 * n + 4] = bytes([cbits * 0x55 & 0xFF, fbits * 0x55 & 0xFF,
                                                       colours[3], colours[3]])
    out = bytes(head + pieces)
    if len(out) > 0x3000:
        raise ValueError("wall set too detailed: %d bytes (at most 12288)" % len(out))
    return out, colours


def full_cells(img, shared, w=VIEW, h=VIEW):
    """Every cell of a picture (none transparent): -> (data bytes, colour bytes)."""
    g = _grid(img, (w, h))
    g = [[shared[0] if v is None else v for v in row] for row in g]
    cells = grid_cells(g, tuple(shared[:3]))
    data = b"".join(cells[c][0] for c in range(len(cells)))
    cols = bytes(cells[c][2] if cells[c][2] != 255 else 0 for c in range(len(cells)))
    return data, cols, cells


def picture(png, colours=None):
    """A picture for the view window (88x88 screen pixels, 44x88 multicolour, 4 colours per cell).
    Returns 968 bytes of characters + 121 cell colours + mc1 + mc2, and the colours."""
    g = _grid(png, (VIEW, VIEW))
    if colours is None:
        mc1, mc2, cell = pick_colours([g])
        colours = (0, mc1, mc2, cell)
    data, cols, _ = full_cells(g, colours)
    return data + cols + bytes([colours[1], colours[2]]), colours


def backdrop(png, colours):
    """The ceiling / sky and floor / ground drawn behind the walls, in the wall set's colours:
    968 bytes + 121 cell colours."""
    data, cols, _ = full_cells(png, colours)
    return data + cols


def tile(png_or_grid, shared):
    """A 16x16 overworld tile (2x2 characters, multicolour) -> 32 bytes (TL, TR, BL, BR) + 4 colours."""
    g = _grid(png_or_grid, (16, 16))
    g = [[shared[0] if v is None else v for v in row] for row in g]
    cells = grid_cells(g, tuple(shared[:3]), 2, 2)
    return b"".join(cells[c][0] for c in range(4)), bytes(cells[c][2] if cells[c][2] != 255 else 0 for c in range(4))


def bm_cell(pixels, bg=0, fixed=None):
    """One cell of the multicolour bitmap (8 rows x 4 pixels): background + three colours of its own.
    -> (8 data bytes, screen byte (colour for %01 high, %10 low), colour-RAM byte (%11))."""
    from collections import Counter
    flat = [bg if v is None else v for row in pixels for v in row]
    if fixed:
        own = list(fixed)
    else:
        cnt = Counter(v for v in flat if v != bg)
        own = [k for k, _ in cnt.most_common()]
        if len(own) > 3:                           # keep the three that leave the least error
            cands = own[:7]
            best, be = None, None
            import itertools
            for combo in itertools.combinations(cands, 3):
                opts = (bg,) + combo
                e = sum(n * min(DIST[k][o] for o in opts) for k, n in cnt.items())
                if be is None or e < be:
                    best, be = combo, e
            own = list(best)
        while len(own) < 3:
            own.append(bg if not own else own[-1])
    opts = [bg] + own[:3]
    data = bytearray()
    for row in pixels:
        b = 0
        for p, v in enumerate(row):
            v = bg if v is None else v
            k = min(range(4), key=lambda i: (DIST[v][opts[i]], i))
            b |= k << (6 - 2 * p)
        data.append(b)
    return bytes(data), ((opts[1] & 15) << 4) | (opts[2] & 15), opts[3] & 15


def bm_cells(grid, w, h, bg=0):
    """A grid of indexes (multicolour pairs, None = background) -> [(data, screen, colour)] per cell."""
    out = []
    for cy in range(h):
        for cx in range(w):
            px = [[grid[cy * 8 + y][cx * 8 + 2 * p] for p in range(4)] for y in range(8)]
            out.append(bm_cell(px, bg))
    return out


def bm_image(cells, w, h, bg=0):
    """Render bitmap cells (what the C64 shows)."""
    im = Image.new("RGB", (w * 8, h * 8))
    px = im.load()
    for n, (data, scr, col) in enumerate(cells):
        cy, cx = divmod(n, w)
        opts = (bg, scr >> 4, scr & 15, col)
        for y in range(8):
            for p in range(4):
                c = PALETTE[opts[(data[y] >> (6 - 2 * p)) & 3]]
                px[cx * 8 + 2 * p, cy * 8 + y] = c
                px[cx * 8 + 2 * p + 1, cy * 8 + y] = c
    return im


def icon(png_or_grid, shared=None):
    """A 24x24 combat icon for the bitmap combat screen (3x3 cells, each with three colours of
    its own; transparent = background) -> 90 bytes: 72 pixels, 9 screen colours, 9 colour-RAM colours."""
    g = _grid(png_or_grid, (24, 24))
    cells = bm_cells(g, 3, 3)
    return (b"".join(c[0] for c in cells) + bytes(c[1] for c in cells) + bytes(c[2] for c in cells))


def icon_image(png_or_grid):
    g = _grid(png_or_grid, (24, 24))
    return bm_image(bm_cells(g, 3, 3), 3, 3)


def sprite(png_or_grid, shared=(0, 1, 12)):
    """A multicolour sprite from a 24x21 (or smaller) picture: 63 bytes + its own colour.
    shared = (transparent, $d025, $d026)."""
    g = _grid(png_or_grid)
    from collections import Counter
    c = Counter(v for row in g for v in row if v is not None and v not in shared)
    own = c.most_common(1)[0][0] if c else 7
    opts = (shared[0], shared[1], own, shared[2])        # %00 %01 %10(own) %11
    out = bytearray(63)
    for y in range(min(21, len(g))):
        for p in range(12):
            x = p * 2
            if x >= len(g[0]):
                continue
            v = g[y][x]
            if v is None or v == shared[0]:
                continue
            bits = min(range(1, 4), key=lambda k: DIST[v][opts[k]])
            byte = y * 3 + p // 4
            out[byte] |= bits << (6 - 2 * (p % 4))
    return bytes(out) + bytes([own])


def font(png):
    """64 hires characters from a 128x32 (16 x 4 characters) PNG, in C64 screen-code order:
    @ A-Z [ £ ] ^ <-  space ! " # ... 0-9 : ; < = > ?   Lit pixels = any non-background colour."""
    im = Image.open(png).convert("RGB") if isinstance(png, str) else png.convert("RGB")
    px = im.load()
    bgc = px[0, 0] if False else (0, 0, 0)
    out = bytearray()
    for ch in range(64):
        cx, cy = (ch % 16) * 8, (ch // 16) * 8
        for y in range(8):
            b = 0
            for x in range(8):
                r, g, bb = px[cx + x, cy + y]
                if r + g + bb > 200:
                    b |= 0x80 >> x
            out.append(b)
    return bytes(out)


def mc_font(png):
    """The same 64 characters for the multicolour bitmap screen (each pixel two wide): every
    glyph is fitted to the pixel pairs, so the letters stay readable in combat."""
    hires = font(png)
    out = bytearray()
    for ch in range(64):
        rows = hires[ch * 8:ch * 8 + 8]
        best, bs = None, None
        for off in (0, 1):
            fat = []
            for r in rows:
                bits = [(r >> (7 - x)) & 1 for x in range(8)] + [0]
                f = [bits[2 * k + off] & bits[2 * k + 1 + off] for k in range(4)]
                if not any(f) and r:                    # a row of thin strokes: keep them
                    f = [bits[2 * k + off] | bits[2 * k + 1 + off] for k in range(4)]
                fat.append(f)
            score = 0
            for r, f in zip(rows, fat):
                for x in range(8):
                    o = (r >> (7 - x)) & 1
                    k = (x - off) // 2
                    n = f[k] if 0 <= k < 4 else 0
                    score += (o == n)
            if bs is None or score > bs:
                best, bs = fat, score
        for f in best:
            out.append(sum((3 if f[k] else 0) << (6 - 2 * k) for k in range(4)))
    return bytes(out)


# ----------------------------------------------------------------------------- converting artwork
def _rgb_dist(a, b):
    return (a[0] - b[0]) ** 2 * 3 + (a[1] - b[1]) ** 2 * 4 + (a[2] - b[2]) ** 2 * 2


def convert(img, size, mode="char", shared=None, dither=0.75, sharpen=True, contrast=1.15):
    """Turn any picture (a drawing, a scan, a photo) into C64 art that obeys the colour rules, the
    way SSI's artists worked: multicolour pixels, a few colours per 8x8 cell, dithered shading.
      mode "char":   background black, two colours shared by the picture (or `shared`), one per cell
      mode "bitmap": background black and three colours per cell (combat icons)
    Transparent pixels stay transparent.  Returns (RGBA image at `size`, (bg, mc1, mc2))."""
    from PIL import ImageEnhance, ImageFilter
    w, h = size
    src = img.convert("RGBA")
    alpha = src.getchannel("A").resize((w // 2, h), Image.BILINEAR)
    rgb = Image.new("RGB", src.size, (0, 0, 0))
    rgb.paste(src, (0, 0), src)
    rgb = rgb.resize((w // 2, h), Image.LANCZOS)
    if contrast and contrast != 1:
        rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    if sharpen:
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))
    W, H = w // 2, h
    px = [[list(rgb.getpixel((x, y))) for x in range(W)] for y in range(H)]
    solid = [[alpha.getpixel((x, y)) >= 128 for x in range(W)] for y in range(H)]
    near = [[nearest(tuple(int(c) for c in px[y][x])) if solid[y][x] else None for x in range(W)] for y in range(H)]
    full = [[v for v in row for _ in (0, 1)] for row in near]
    cw, ch = w // 8, h // 8
    # the colours each cell may use
    if mode == "char":
        if shared is None:
            mc1, mc2, _ = pick_colours([full])
            shared = (0, mc1, mc2)
        allowed = []
        for cy in range(ch):
            for cx in range(cw):
                from collections import Counter
                cnt = Counter(near[y][x] for y in range(cy * 8, cy * 8 + 8) for x in range(cx * 4, cx * 4 + 4)
                              if near[y][x] is not None)
                best = min(range(8), key=lambda c: sum(n * min(DIST[k][o] for o in shared + (c,))
                                                      for k, n in cnt.items()))
                allowed.append(tuple(shared) + (best,))
    else:
        shared = shared or (0, 0, 0)
        allowed = []
        for cy in range(ch):
            for cx in range(cw):
                cell = [[near[y][x] for x in range(cx * 4, cx * 4 + 4)] for y in range(cy * 8, cy * 8 + 8)]
                data, scr, col = bm_cell(cell, 0)
                allowed.append((0, scr >> 4, scr & 15, col))
    # error diffusion inside the allowed colours
    out = [[None] * W for _ in range(H)]
    for y in range(H):
        rng = range(W) if y % 2 == 0 else range(W - 1, -1, -1)
        step = 1 if y % 2 == 0 else -1
        for x in rng:
            if not solid[y][x]:
                continue
            opts = allowed[(y // 8) * cw + x // 4]
            old = px[y][x]
            c = min(opts, key=lambda o: _rgb_dist(old, PALETTE[o]))
            out[y][x] = c
            if dither:
                err = [(old[i] - PALETTE[c][i]) * dither for i in range(3)]
                for dx, dy, f in ((step, 0, 7 / 16), (-step, 1, 3 / 16), (0, 1, 5 / 16), (step, 1, 1 / 16)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and solid[ny][nx]:
                        q = px[ny][nx]
                        for i in range(3):
                            q[i] = max(0, min(255, q[i] + err[i] * f))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    p2 = im.load()
    for y in range(H):
        for x in range(W):
            if out[y][x] is not None:
                p2[2 * x, y] = p2[2 * x + 1, y] = PALETTE[out[y][x]] + (255,)
    return im, tuple(shared)


def grid_from_png(path, size):
    im = Image.open(path).convert("RGBA").resize(size, Image.NEAREST)
    return to_indexes(im)


# ----------------------------------------------------------------------------- the rules while drawing
# What a picture may use, by kind of art:
#   "char"   multicolour characters (pictures, walls, backdrops, tiles): in every 8 x 8 cell black,
#            the two colours the set shares, and one colour of the cell's own from the first eight
#   "bitmap" combat icons: in every 8 x 8 cell black (see-through) and any three colours
#   "sprite" the party's marker: see-through, white, grey and one colour of its own
#   "hires"  the fonts: black and white
RULES = {"pictures": "char", "walls": "char", "backdrops": "char", "tiles": "char", "icons": "bitmap",
         "splash": "bitmap",
         "font": "hires", "combatfont": "hires", "sprite": "sprite"}
SPRITE_SHARED = (1, 12)


def _cells_of(img):
    """{(cx, cy): Counter of colour indexes} over the multicolour pixel pairs (None = see-through)."""
    from collections import Counter
    g = _grid(img)
    h, w = len(g), len(g[0])
    out = {}
    for y in range(h):
        for x in range(0, w, 2):
            v = g[y][x]
            c = out.setdefault((x // 8, y // 8), Counter())
            if v is not None:
                c[v] += 1
    return out, g


def cell_own(counter, shared):
    """The colours of a cell beyond the shared ones."""
    return [c for c in counter if c not in shared]


def clashes(img, rule, shared=(0, 0, 0)):
    """Cells that break the rules -> [(cx, cy, why)]."""
    out = []
    if rule == "hires":
        g = _grid(img)
        for y, row in enumerate(g):
            for x, v in enumerate(row):
                if v not in (None, 0, 1):
                    out.append((x // 8, y // 8, "only black and white"))
        return sorted(set(out))
    cells, g = _cells_of(img)
    if rule == "sprite":
        own = {c for cnt in cells.values() for c in cnt if c not in (0,) + SPRITE_SHARED}
        if len(own) > 1:
            out = [(cx, cy, "the marker may have one colour besides white and grey")
                   for (cx, cy), cnt in cells.items() if set(cnt) & own]
        return out
    for (cx, cy), cnt in cells.items():
        if rule == "char":
            own = cell_own(cnt, tuple(shared))
            if len(own) > 1:
                out.append((cx, cy, "more than one colour of its own"))
            elif own and own[0] > 7:
                out.append((cx, cy, "%s can't be a cell's own colour" % NAMES[own[0]]))
        elif rule == "bitmap":
            if len([c for c in cnt if c != 0]) > 3:
                out.append((cx, cy, "more than three colours"))
    return out


def may_paint(img, rule, shared, x, y, col):
    """Can colour col go at pixel x,y?  -> (True, None) or (False, reason, the cell's own colours)."""
    if rule == "hires":
        return (True, None) if col in (0, 1) else (False, "fonts are black and white only", [])
    if rule == "sprite":
        cells, _g = _cells_of(img)
        own = {c for cnt in cells.values() for c in cnt if c not in (0,) + SPRITE_SHARED}
        if col in (0,) + SPRITE_SHARED or not own or own == {col}:
            return True, None
        return False, "the marker already has its own colour (%s)" % NAMES[min(own)], sorted(own)
    bx, by = x - x % 8, y - y % 8
    cells, g = _cells_of(img.crop((bx, by, bx + 8, by + 8)))
    cnt = cells.get((0, 0)).copy()
    # the pixel being painted over no longer counts
    old = g[y - by][(x - bx) - (x - bx) % 2]
    if old is not None:
        cnt[old] -= 1
        if cnt[old] <= 0:
            del cnt[old]
    if rule == "char":
        if col in shared:
            return True, None
        own = cell_own(cnt, tuple(shared))
        if col > 7:
            return False, "%s can't be a cell's own colour - only %s and %s are shared" % (
                NAMES[col], NAMES[shared[1]], NAMES[shared[2]]), own
        if not own or own == [col]:
            return True, None
        return False, "this cell already has its own colour (%s)" % NAMES[own[0]], own
    if rule == "bitmap":
        have = [c for c in cnt if c != 0]
        if col == 0 or col in have or len(have) < 3:
            return True, None
        return False, "this cell already has three colours", have
    return True, None


def legal(img, rule, shared=(0, 0, 0)):
    """The picture as the C64 will show it, as an RGBA picture (see-through kept)."""
    im = img.convert("RGBA")
    w, h = im.size
    if rule == "hires":
        out = Image.new("RGBA", im.size)
        px, po = im.load(), out.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                po[x, y] = (255, 255, 255, 255) if r + g + b > 300 else (0, 0, 0, 255)
        return out
    grid = _grid(im)
    cw, ch = (w + 7) // 8, (h + 7) // 8
    if rule == "bitmap":
        rgb = bm_image(bm_cells([[v for v in row] for row in grid], cw, ch), cw, ch)
    elif rule == "sprite":
        cells, _g = _cells_of(im)
        from collections import Counter
        allc = Counter()
        for cnt in cells.values():
            allc.update(cnt)
        own = [c for c, _n in allc.most_common() if c not in (0,) + SPRITE_SHARED][:1]
        opts = (0,) + SPRITE_SHARED + tuple(own)
        rgb = Image.new("RGB", im.size)
        pr = rgb.load()
        for y in range(h):
            for x in range(w):
                v = grid[y][x]
                if v is not None:
                    pr[x, y] = PALETTE[min(opts, key=lambda o: DIST[v][o])]
    else:
        filled = [[shared[0] if v is None else v for v in row] for row in grid]
        rgb = cells_image(grid_cells(filled, tuple(shared[:3]), cw, ch), tuple(shared[:3]), cw, ch)
    out = rgb.convert("RGBA")
    a = im.getchannel("A")
    out.putalpha(a.point(lambda v: 255 if v >= 128 else 0))
    return out
