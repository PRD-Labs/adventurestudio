"""
The combat map in a 3/4 view (as in the Gold Box games on the PC): the grid stays square, but
walls stand up - a lit top, and a face where the wall's front can be seen - the floor in front of
a wall lies in its shadow, and the figures stand on the floor with a shadow at their feet.

These pictures are made from the adventure's art when it is compiled (24 x 24 RGBA each).
"""
from PIL import Image, ImageEnhance, ImageDraw

SIZE = (24, 24)


def _rgba(im):
    im = im.convert("RGBA")
    return im if im.size == SIZE else im.resize(SIZE, Image.NEAREST)


def figure_alpha(im):
    """A figure's see-through parts.  Icons drawn on a solid black ground (with no transparency at
    all) get the black that touches the edges made see-through."""
    im = _rgba(im)
    a = im.getchannel("A")
    if a.getextrema()[0] < 128:
        return im
    px = im.load()
    w, h = im.size
    seen = set()
    todo = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while todo:
        x, y = todo.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h):
            continue
        seen.add((x, y))
        r, g, b, al = px[x, y]
        if r + g + b > 30:
            continue
        px[x, y] = (0, 0, 0, 0)
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return im


def darken(im, f):
    rgb = ImageEnhance.Brightness(im.convert("RGB")).enhance(f)
    out = rgb.convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


def floor_shadow(floor):
    """The floor just in front of a wall: the wall's shadow across its top part."""
    f = _rgba(floor)
    dark = darken(f, 0.35)
    out = f.copy()
    mask = Image.new("L", SIZE, 0)
    d = ImageDraw.Draw(mask)
    d.rectangle((0, 0, 23, 9), fill=255)
    d.rectangle((0, 10, 23, 12), fill=150)
    out.paste(dark, (0, 0), mask)
    return out


def figure_on(floor, figure):
    """A figure standing on the floor, its shadow at its feet."""
    f = _rgba(floor).copy()
    fig = figure_alpha(figure)
    a = fig.getchannel("A")
    box = a.getbbox()
    if box:
        x0, y0, x1, y1 = box
        cx, foot = (x0 + x1) // 2, y1
        sh = Image.new("L", SIZE, 0)
        ImageDraw.Draw(sh).ellipse((max(0, cx - 8), min(23, foot - 3), min(23, cx + 7), min(23, foot + 1)), fill=200)
        f.paste(darken(f, 0.2), (0, 0), sh)
    f.paste(fig, (0, 0), a)
    return f


def wall_pieces(texture):
    """From a wall picture: (top, front) - the top of a wall seen from above (more wall in front of
    it), and a wall whose face can be seen: its top along the upper edge, the face below."""
    tex = texture.convert("RGBA")
    if tex.size != (88, 88):
        tex = tex.resize((88, 88), Image.NEAREST)
    small = tex.resize(SIZE, Image.BILINEAR)
    top = ImageEnhance.Brightness(small.convert("RGB")).enhance(1.7)
    top = ImageEnhance.Contrast(top).enhance(0.7).convert("RGBA")
    face = darken(tex.crop((0, 22, 88, 88)).resize((24, 16), Image.BILINEAR), 0.6)
    front = Image.new("RGBA", SIZE, (0, 0, 0, 255))
    front.paste(top.crop((0, 0, 24, 7)), (0, 0))
    front.paste(face, (0, 8))
    d = ImageDraw.Draw(front)
    d.line((0, 7, 23, 7), fill=(0, 0, 0, 255))                 # the edge between top and face
    d.line((0, 23, 23, 23), fill=(0, 0, 0, 255))               # its foot
    return top, front
