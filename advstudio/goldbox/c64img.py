"""
Commodore-native image formats for the image editors (in addition to PNG/GIF/BMP).

  Koala Painter  .koa .kla  multicolour bitmap  $6000: 8000 bitmap, 1000 screen, 1000 colour, 1 bg
  Art Studio     .art .aas  hi-res bitmap       $2000: 8000 bitmap, 1000 screen, 1 border (+pad)
  Hires bitmap   .hbm/.prg  any load address with 8000 bitmap + 1000 screen
  Charset        .64c       2-byte load address + 8 bytes per character
  Sprites        .spr       64 bytes per sprite: 63 data + 1 (bit7 multicolour, bits0-3 colour),
                            the SpritePad raw layout - identical to the Gold Box sprite files.
  Raw            .prg       any data with a 2-byte load address

Koala/Art Studio pictures are 320x200; a Gold Box image is placed in the top-left corner (cell
aligned) so its cells survive the trip unchanged.  Any picture (also from other C64 painters or a
modern image) can be loaded; the editor then re-encodes it to the studio's picture layout
(the same layout as the Gold Box games' pictures; no Gold Box code is involved).
"""
import numpy as np
from PIL import Image

from .formats import C64_PALETTE

PAL = np.array(C64_PALETTE, dtype=np.int32)
KOALA_SIZE = 10003
ART_SIZE = 9009


def _index_image(im):
    """RGB image -> array of nearest C64 colour indices."""
    a = np.asarray(im.convert("RGB"), dtype=np.int32)
    d = ((a[:, :, None, :] - PAL[None, None, :, :]) ** 2).sum(-1)
    return d.argmin(-1).astype(np.uint8)


def _canvas(im, w, h, bg=(0, 0, 0)):
    c = Image.new("RGB", (w, h), bg)
    im = im.convert("RGB")
    if im.width > w or im.height > h:
        im = im.crop((0, 0, min(w, im.width), min(h, im.height)))
    c.paste(im, (0, 0))
    return c


def to_rgb(idx, double=False):
    out = Image.fromarray(PAL[idx].astype(np.uint8), "RGB")
    if double:
        out = out.resize((out.width * 2, out.height), Image.NEAREST)
    return out


# ----------------------------------------------------------------------------- Koala
def koala_encode(im, bg=None, load=0x6000):
    """Any image at hi-res pixel scale (up to 320x200, multicolour pixels 2 wide) -> Koala bytes."""
    im = _canvas(im, 320, 200).resize((160, 200), Image.NEAREST)     # hi-res pixel scale in
    idx = _index_image(im)
    if bg is None:
        bg = int(np.bincount(idx.ravel(), minlength=16).argmax())
    bitmap = bytearray(8000)
    screen = bytearray(1000)
    colour = bytearray(1000)
    for cy in range(25):
        for cx in range(40):
            cell = idx[cy * 8:cy * 8 + 8, cx * 4:cx * 4 + 4]
            cnt = np.bincount(cell.ravel(), minlength=16)
            cnt[bg] = 0
            top = [int(c) for c in np.argsort(-cnt, kind="stable")[:3] if cnt[c] > 0]
            while len(top) < 3:
                top.append(0 if 0 != bg and 0 not in top else next(c for c in range(16) if c != bg and c not in top))
            pens = [bg] + top
            pal = PAL[pens]
            px = PAL[cell]
            d = ((px[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
            sel = d.argmin(-1)
            for r in range(8):
                v = 0
                for k in range(4):
                    v = (v << 2) | int(sel[r, k])
                bitmap[(cy * 40 + cx) * 8 + r] = v
            screen[cy * 40 + cx] = (top[0] << 4) | top[1]
            colour[cy * 40 + cx] = top[2]
    return bytes([load & 255, load >> 8]) + bytes(bitmap) + bytes(screen) + bytes(colour) + bytes([bg])


def koala_decode(data):
    d = data[2:] if len(data) in (KOALA_SIZE, KOALA_SIZE + 1) or len(data) > 10001 else data
    bitmap, screen, colour, bg = d[:8000], d[8000:9000], d[9000:10000], d[10000] & 15
    idx = np.zeros((200, 160), dtype=np.uint8)
    for c in range(1000):
        cy, cx = divmod(c, 40)
        pens = [bg, screen[c] >> 4, screen[c] & 15, colour[c] & 15]
        for r in range(8):
            v = bitmap[c * 8 + r]
            for k in range(4):
                idx[cy * 8 + r, cx * 4 + k] = pens[(v >> (6 - 2 * k)) & 3]
    return to_rgb(idx, double=True)


# ----------------------------------------------------------------------------- hi-res
def hires_encode(im, load=0x2000, border=0):
    idx = _index_image(_canvas(im, 320, 200))
    bitmap = bytearray(8000)
    screen = bytearray(1000)
    for cy in range(25):
        for cx in range(40):
            cell = idx[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
            cnt = np.bincount(cell.ravel(), minlength=16)
            order = [int(c) for c in np.argsort(-cnt, kind="stable")]
            bgc = order[0]
            fgc = order[1] if cnt[order[1]] else (1 if bgc != 1 else 0)
            pal = PAL[[bgc, fgc]]
            d = ((PAL[cell][:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
            sel = d.argmin(-1)
            for r in range(8):
                v = 0
                for k in range(8):
                    v = (v << 1) | int(sel[r, k])
                bitmap[(cy * 40 + cx) * 8 + r] = v
            screen[cy * 40 + cx] = (fgc << 4) | bgc
    out = bytes([load & 255, load >> 8]) + bytes(bitmap) + bytes(screen) + bytes([border])
    return out + bytes(max(0, ART_SIZE - len(out)))


def hires_decode(data):
    d = data[2:]
    bitmap, screen = d[:8000], d[8000:9000]
    idx = np.zeros((200, 320), dtype=np.uint8)
    for c in range(1000):
        cy, cx = divmod(c, 40)
        fg, bg = screen[c] >> 4, screen[c] & 15
        for r in range(8):
            v = bitmap[c * 8 + r]
            for k in range(8):
                idx[cy * 8 + r, cx * 8 + k] = fg if (v >> (7 - k)) & 1 else bg
    return to_rgb(idx)


# ----------------------------------------------------------------------------- dispatch
IMAGE_TYPES = [("Koala Painter (multicolour)", "*.koa *.kla"), ("Art Studio (hi-res)", "*.art *.aas *.hbm"),
               ("PNG image", "*.png"), ("GIF image", "*.gif"), ("BMP image", "*.bmp")]


def sniff(data, name=""):
    n = name.lower()
    if n.endswith((".koa", ".kla")):
        return "koala"
    if n.endswith((".art", ".aas", ".hbm")):
        return "hires"
    if n.endswith((".png", ".gif", ".bmp", ".jpg", ".jpeg")):
        return None
    if len(data) in (10001, 10003, 10004, 10006):
        return "koala"
    if 9002 <= len(data) <= 9010:
        return "hires"
    return None


def load_image(path):
    """Open a modern or C64 picture as an RGB PIL image (C64 multicolour pixels doubled)."""
    data = open(path, "rb").read()
    kind = sniff(data, path)
    if kind == "koala":
        return koala_decode(data)
    if kind == "hires":
        return hires_decode(data)
    return Image.open(path).convert("RGB")


def save_image(im, path):
    """Save by extension: .koa/.kla Koala, .art/.aas/.hbm Art Studio, anything else via PIL."""
    n = path.lower()
    if n.endswith((".koa", ".kla")):
        open(path, "wb").write(koala_encode(im))
    elif n.endswith((".art", ".aas", ".hbm")):
        open(path, "wb").write(hires_encode(im))
    else:
        im.save(path)


# ----------------------------------------------------------------------------- charsets / sprites
def charset_write(chars, path, load=0x3800):
    open(path, "wb").write(bytes([load & 255, load >> 8]) + bytes(chars))


def charset_read(path):
    d = open(path, "rb").read()
    if len(d) % 8 == 2:
        d = d[2:]
    return d


def sprites_write(sprites, flags, path):
    out = bytearray()
    for s, f in zip(sprites, flags):
        out += bytes(s[:63]).ljust(63, b"\0") + bytes([f & 255])
    if path.lower().endswith(".prg"):
        out = b"\x00\x20" + out
    open(path, "wb").write(bytes(out))


def sprites_read(path):
    d = open(path, "rb").read()
    if len(d) % 64 == 2:
        d = d[2:]
    return [(bytearray(d[i:i + 63]), d[i + 63]) for i in range(0, len(d) - 63, 64)]


def prg_write(raw, path, load):
    open(path, "wb").write(bytes([load & 255, (load >> 8) & 255]) + bytes(raw))


def prg_read(path):
    d = open(path, "rb").read()
    return d[:2], d[2:]
