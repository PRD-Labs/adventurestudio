"""
Art library: take the artwork out of the user's own Gold Box EasyFlash cartridges and put it into
an adventure project, ready to use - event pictures (88 x 88), combat icons (24 x 24), wall sets
(the real 3D view pieces, exactly as the game draws them) and the font.

Pictures and icons are stored as PNG like any other art (they already obey the C64 colour rules,
so they come back unchanged when compiled).  A wall set keeps, next to its preview PNGs, a
goldbox.json with the game's own wall pieces for every view position; the compiler uses those
instead of drawing the walls in perspective.
"""
import json
import os
import re
import shutil
import tempfile
import zipfile

from PIL import Image

from . import c64gfx as G

# The wall positions the Gold Box view draws, in its drawing order: (lx, d, side) as in
# c64gfx.view_slots (side 0 = front wall of square (lx, d), 1 = its west wall, 2 = its east wall).
GB_SLOTS = (
    [(0, 2, 0), (-1, 2, 0), (-2, 2, 0), (-3, 2, 0), (1, 2, 0), (2, 2, 0), (3, 2, 0)] +
    [(0, 2, 1), (-1, 2, 1), (-2, 2, 1)] + [(0, 2, 2), (1, 2, 2), (2, 2, 2)] +
    [(-2, 1, 0), (-2, 1, 1), (-1, 1, 0), (-1, 1, 1), (0, 1, 0), (0, 1, 1)] +
    [(2, 1, 0), (2, 1, 2), (1, 1, 0), (1, 1, 2), (0, 1, 2)] +
    [(-1, 0, 0), (-1, 0, 1), (0, 0, 0), (0, 0, 1)] + [(1, 0, 0), (1, 0, 2), (0, 0, 2)])


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def game_name(path):
    n = os.path.basename(path)
    n = re.sub(r"^[0-9a-f]{8}-", "", n)                    # upload prefixes
    n = re.sub(r"(?i)[-_ ]*(ef|bugfix|_n0_|n0|\(.*?\))+", " ", os.path.splitext(n)[0])
    return re.sub(r"[_\s]+", " ", n).strip() or "game"


SHORT = {"pool of radiance": "por", "curse of the azure bonds": "azure", "curseoftheazurebonds": "azure",
         "secret of the silverblades": "silver", "champions of krynn": "cok", "death knights of krynn": "dkk",
         "buck rogers countdown to doomsday": "buck", "pools of darkness": "pod"}


def short_name(path):
    g = game_name(path).lower()
    for k, v in SHORT.items():
        if k.replace(" ", "") in g.replace(" ", ""):
            return v
    return _slug(g)[:10] or "game"


def find_crt(path, tmp):
    """A .crt file, or the .crt inside a .zip -> path of the .crt."""
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            crts = [n for n in z.namelist() if n.lower().endswith(".crt")]
            if not crts:
                raise ValueError("no .crt file in %s" % os.path.basename(path))
            z.extract(crts[0], tmp)
            return os.path.join(tmp, crts[0])
    return path


def open_cart(path, tmp, log=print):
    from .goldbox.module import unpack, Module
    crt = find_crt(path, tmp)
    out = os.path.join(tmp, "module")
    unpack(crt, out, log=lambda *a: None)
    return Module(out)


# ----------------------------------------------------------------------------- wall pieces
def gb_pieces(wallart, wtype):
    """The cells every view position draws for wall type wtype (1-based): {slot: [(cell, data, colour)]}.
    colour is stored for the engine: bit 3 set = a hi-res cell."""
    from .goldbox.formats import GeoMap
    view = wallart.view
    out = {}
    px, py = 7, 8
    for i, (lx, d, side) in enumerate(GB_SLOTS):
        g = GeoMap()
        x, y = px + lx, py - d
        g.set_wall(x, y, "N" if side == 0 else "W" if side == 1 else "E", wtype)
        grid = view.view(g, px, py, 0)
        cells = []
        for r in range(11):
            for c in range(11):
                if grid[r][c] is not None:
                    code, colour = grid[r][c]
                    cells.append((r * 11 + c, bytes(wallart.chars.char(code)), (colour & 15) ^ 8))
        out[i] = cells
    return out


def pieces_view(pack, m, x, y, face, wall_type=None, door_type=None):
    """The 3D view of a map square drawn from a Gold Box wall pack (for the studio's preview)."""
    regs = pack.get("regs", [0, 11, 12])
    wt = str(wall_type or pack.get("wall_type", 1))
    dt = str(door_type or pack.get("door_type", 2))
    pieces = pack["types"]
    grid = [[None] * 11 for _ in range(11)]
    fx, fy, rx, ry = G.FACINGS[face]
    for i, (lx, d, side) in enumerate(pack["slots"]):
        sx, sy = x + d * fx + lx * rx, y + d * fy + lx * ry
        if not (0 <= sx < 16 and 0 <= sy < 16):
            continue
        wdir = face if side == 0 else (face + 3) % 4 if side == 1 else (face + 1) % 4
        v = (m["walls"][sy][sx] >> (2 * wdir)) & 3
        if not v:
            continue
        t = dt if v == 2 and dt in pieces else wt
        for cell, data, colour in pieces[t].get(str(i), []):
            grid[cell // 11][cell % 11] = (bytes.fromhex(data), colour)
    im = Image.new("RGB", (88, 88))
    px = im.load()
    sky, ground = pack.get("sky", 0), pack.get("ground", 11)
    for r in range(11):
        for c in range(11):
            cell = grid[r][c]
            for yy in range(8):
                for xx in range(8):
                    if cell is None:
                        v = sky if r < 5 else ground
                    else:
                        data, colour = cell
                        colour ^= 8
                        b = data[yy]
                        if colour & 8:
                            v = (regs[0], regs[1], regs[2], colour & 7)[(b >> (6 - 2 * (xx // 2))) & 3]
                        else:
                            v = (colour & 7) if b & (0x80 >> xx) else regs[0]
                    px[c * 8 + xx, r * 8 + yy] = G.PALETTE[v]
    return im


def wallset_from_pack(pack, base=0xA000):
    """The engine's WALL file from a Gold Box wall pack (see c64gfx.wallset for the layout)."""
    slots = [tuple(s) for s in pack["slots"]]
    regs = pack.get("regs", [0, 11, 12])
    wt, dt = str(pack.get("wall_type", 1)), str(pack.get("door_type", 2))
    types = pack["types"]
    if dt not in types:
        dt = wt
    n = len(slots)
    colours = (regs[0], regs[1], regs[2], 1)
    head = bytearray([n]) + bytes(colours)
    for fx, fy, rx, ry in G.FACINGS:
        face = G.FACINGS.index((fx, fy, rx, ry))
        for lx, d, side in slots:
            dx, dy = d * fx + lx * rx, d * fy + lx * ry
            wdir = face if side == 0 else (face + 3) % 4 if side == 1 else (face + 1) % 4
            head += bytes([dx & 0xFF, dy & 0xFF, wdir * 2])
    table_at = len(head)
    head += bytes(4 * n + 4)
    pieces = bytearray()
    ptrs = []

    def enc(cells):
        out = bytearray()
        for cell, data, colour in cells:
            out += bytes([cell, 0, colour]) + bytes.fromhex(data)
        return bytes(out) + b"\xff"
    for i in range(n):
        pw = enc(types[wt].get(str(i), []))
        pd = enc(types[dt].get(str(i), []))
        ptrs.append((len(pieces), len(pieces) + len(pw)))
        pieces += pw + pd
    start = base + len(head)
    for k, (w, d) in enumerate(ptrs):
        a, b = start + w, start + d
        head[table_at + 4 * k:table_at + 4 * k + 4] = bytes([a & 0xFF, a >> 8, b & 0xFF, b >> 8])
    # flat sky / ground: bit pattern 0 = background, 1 = mc1 (the colours of the game: black, dark grey)
    sky, ground = pack.get("sky", 0), pack.get("ground", 11)
    bits = {regs[0]: 0, regs[1]: 1, regs[2]: 2}
    sb, gb_ = bits.get(sky, 3), bits.get(ground, 3)
    head[table_at + 4 * n:table_at + 4 * n + 4] = bytes([sb * 0x55, gb_ * 0x55, sky & 7, ground & 7])
    out = bytes(head + pieces)
    if len(out) > 0x3000:
        raise ValueError("wall set too large: %d bytes" % len(out))
    return out, colours


# ----------------------------------------------------------------------------- importing
def import_cart(path, pr, what=("pictures", "icons", "walls"), log=print, font=False):
    """Copy the art of one cartridge into project pr.  Returns {kind: [names]}."""
    tag = short_name(path)
    done = {"pictures": [], "icons": [], "walls": [], "font": []}
    tmp = tempfile.mkdtemp(prefix="cartart")
    try:
        log("reading %s ..." % os.path.basename(path))
        m = open_cart(path, tmp, log)
        cont = m.meta["containers"]
        if "pictures" in what and "PICXX" in cont:
            from .goldbox.graphics import EventPicture
            for ch in m.container("PICXX")["chunks"]:
                try:
                    g = m.graphic("PICXX", ch)
                except Exception:
                    continue
                if isinstance(g, EventPicture) and (g.w, g.h) == (11, 11):
                    name = "%s_pic%03d" % (tag, ch["id"])
                    pr.set_image("art/pictures/%s.png" % name, g.render(0).convert("RGBA"))
                    done["pictures"].append(name)
        if "icons" in what and "COMPICXX" in cont:
            from .goldbox.formats import CombatIcon
            for ch in m.container("COMPICXX")["chunks"]:
                try:
                    ic = CombatIcon(m.read_chunk_raw("COMPICXX", ch))
                except Exception:
                    continue
                if not ic.blocks:
                    continue
                im = ic.render(0, bg=0, c11=1).convert("RGBA")
                # background pixels see-through
                pxs = im.load()
                bw, bh = ic.size
                for b in range(len(ic.blocks)):
                    ox, oy = (b % bw) * 24, (b // bw) * 24
                    for yy in range(24):
                        for xx in range(12):
                            if ic.blocks[b]["pixels"][0][yy][xx] == 0:
                                pxs[ox + 2 * xx, oy + yy] = (0, 0, 0, 0)
                                pxs[ox + 2 * xx + 1, oy + yy] = (0, 0, 0, 0)
                if im.size != (24, 24):                     # big monsters: shrunk to one square
                    im, _ = G.convert(im, (24, 24), "bitmap", dither=0.3, sharpen=False, contrast=1)
                name = "%s_icon%03d" % (tag, ch["id"])
                pr.set_image("art/icons/%s.png" % name, im)
                done["icons"].append(name)
        if "walls" in what and "WALLDEFXX" in cont:
            for ch in m.container("WALLDEFXX")["chunks"]:
                try:
                    wa = m.graphic("WALLDEFXX", ch)
                except Exception:
                    continue
                if wa is None:
                    continue
                name = "%s_walls%02d" % (tag, ch["id"])
                pack = {"format": "goldbox-wallpack/1", "game": game_name(path), "slots": GB_SLOTS,
                        "regs": list(wa.view_regs), "sky": wa.sky, "ground": wa.ground,
                        "wall_type": 1, "door_type": 2 if wa.frame_count > 1 else 1, "types": {}}
                for t in range(1, wa.frame_count + 1):
                    pk = gb_pieces(wa, t)
                    pack["types"][str(t)] = {str(i): [(c, d.hex(), col) for c, d, col in cells]
                                             for i, cells in pk.items() if cells}
                d = pr.p("art", "walls", name)
                os.makedirs(d, exist_ok=True)
                json.dump(pack, open(os.path.join(d, "goldbox.json"), "w"))
                for part, t in (("wall", pack["wall_type"]), ("door", pack["door_type"])):
                    pr.set_image("art/walls/%s/%s.png" % (name, part), wa.render(t - 1).convert("RGBA"))
                for t in range(1, wa.frame_count + 1):
                    wa.render(t - 1).save(os.path.join(d, "type%d.png" % t))
                done["walls"].append(name)
        if font:
            raw = m.file_bytes("CHARSET")
            if raw:
                im = Image.new("RGB", (128, 32))
                p = im.load()
                for c in range(64):
                    for yy in range(8):
                        b = raw[c * 8 + yy]
                        for xx in range(8):
                            if b & (0x80 >> xx):
                                p[(c % 16) * 8 + xx, (c // 16) * 8 + yy] = (255, 255, 255)
                old = pr.p("art", "font.png")
                if os.path.exists(old) and not os.path.exists(pr.p("art", "font_studio.png")):
                    shutil.copy(old, pr.p("art", "font_studio.png"))
                pr.set_image("art/font.png", im)
                done["font"].append("font")
        pr.mark()
        log("%s: %d pictures, %d icons, %d wall sets%s" % (game_name(path), len(done["pictures"]),
            len(done["icons"]), len(done["walls"]), ", the font" if done["font"] else ""))
        return done
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def wall_pack(pr, wallset):
    p = pr.p("art", "walls", wallset, "goldbox.json")
    return json.load(open(p)) if os.path.exists(p) else None


def front_wall_texture(pack):
    """The wall straight ahead of the party, close up, as the game draws it (for the walls on
    the combat map)."""
    slot = str([tuple(x) for x in pack["slots"]].index((0, 0, 0)))
    cells = pack["types"][str(pack.get("wall_type", 1))].get(slot, [])
    if not cells:
        return None
    regs = pack.get("regs", [0, 11, 12])
    im = Image.new("RGB", (88, 88))
    px = im.load()
    for cell, data, colour in cells:
        data = bytes.fromhex(data)
        colour ^= 8
        r, c = divmod(cell, 11)
        for yy in range(8):
            b = data[yy]
            for xx in range(8):
                if colour & 8:
                    v = (regs[0], regs[1], regs[2], colour & 7)[(b >> (6 - 2 * (xx // 2))) & 3]
                else:
                    v = (colour & 7) if b & (0x80 >> xx) else regs[0]
                px[c * 8 + xx, r * 8 + yy] = G.PALETTE[v]
    rows = sorted({cell // 11 for cell, _d, _c in cells})
    cols = sorted({cell % 11 for cell, _d, _c in cells})
    box = (cols[0] * 8, rows[0] * 8, (cols[-1] + 1) * 8, (rows[-1] + 1) * 8)
    return im.crop(box).resize((88, 88), Image.NEAREST)
