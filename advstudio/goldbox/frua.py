"""
Reader for AD&D Unlimited Adventures (FRUA, SSI 1993) designs and data.

What FRUA is made of (worked out from CKIT.EXE and its data files):

  CKIT.EXE      one program for both the editor and the game (``ckit`` + sound options).  A
                121 KB DOS root plus 465 KB of RTLink/Plus overlays inside the same file.
  *.GLB, *.TLB  "HLIB" archives: 'HLIB', u32 size, u16 count, u8 0, u8 has-index, a 4-byte type
                ('DATA', 'TILE' or 'HLIB' for archives of archives), (count+1) u32 offsets.  With
                has-index set, entry 0 is an index: u16 n, then n pairs (u16 id, u16 entry).
  GEO.GLB       default levels;  GAME.GLB  default game settings;  MONST.GLB  the 127 stock
                monsters;  STRG.GLB  default strings;  SCRIPT.GLB  the editor's forms (below).
  *.TLB         pictures: each picture is an HLIB of type TILE with a palette entry (u16 kind,
                u16 first colour, u16 count, 2 bytes, then RGB triples 0-255) and image entries:
                u16 height, i16 x, i16 y, u8 width/4, u8 flags (bit 1 = PackBits compressed),
                then 256-colour pixels stored row by row as four VGA planes of width/4 bytes.
  NAME.DSN/     a design folder: GAME001.DAT (settings), GEOnnn.DAT (levels), STRGnnn.DAT,
                MONSTnnn.DAT (edited monsters), SAVE/ (saved games, vaults, characters).

A level (GEOnnn.DAT) is an IFF-style 'FORM' .. 'AMOD' with four chunks:
  HDR   290 bytes: height, width, wall art slots, backdrop slots, combat art, zone settings,
        step events, module name ...
  MAP   576 cells x 6 bytes, row by row with the level's width: walls N, E, S, W
        (high nibble = obstruction 0 open .. 14 blocked, 15 false door; low nibble = wall art
        slot), event number (1-100, 0 none), backdrop/zone byte.
  ENCR  100 events x 20 bytes.  Byte 0 = event type (the number of its form in SCRIPT.GLB).
        The common part: byte 1 = once (bit 0), chain control (bits 1-2), condition
        (bits 3-7); byte 2 = the condition's parameter; byte 3 = chained event; bytes 4-5 =
        main text; byte 6 = art; byte 7 = art/flag bits.  Bytes 8-19 are per type.
  STRG  7168 bytes: u16 capacity, u16, u16 bytes used, 400 string lengths (one byte each),
        then the strings: Gold Box 6-bit text, each ending with code 0.  Events name a string
        by its 1-based number.

The editor is data-driven: every event page, the level and game settings and the monster editor
are forms in SCRIPT.GLB, a small layout language (labels with x, y; byte, word and bit-field
bindings; option lists; min/max).  parse_forms() reads them, so the field layouts below come
from the program's own data rather than from guesses.
"""
import json
import os
import re
import struct

# ----------------------------------------------------------------------------- HLIB archives


class HLib:
    def __init__(self, data):
        if data[:4] != b"HLIB":
            raise ValueError("not an HLIB archive")
        self.size, self.count, _a, self.indexed = struct.unpack("<IHBB", data[4:12])
        self.kind = data[12:16].decode("latin1")
        offs = struct.unpack("<%dI" % (self.count + 1), data[16:16 + 4 * (self.count + 1)])
        self.entries = [data[offs[i]:offs[i + 1]] for i in range(self.count)]
        self.ids = {}
        if self.indexed and self.entries:
            idx = self.entries[0]
            n = struct.unpack("<H", idx[:2])[0]
            for k in range(n):
                i, e = struct.unpack("<HH", idx[2 + 4 * k:6 + 4 * k])
                self.ids[i] = e

    def by_id(self, i):
        e = self.ids.get(i)
        return self.entries[e] if e is not None and e < len(self.entries) else None


# ----------------------------------------------------------------------------- 6-bit text


def text6_decode(b, p=0):
    """One string; returns (text, end offset)."""
    out = []
    bits = nb = 0
    i = p
    while i < len(b):
        bits = (bits << 8) | b[i]
        nb += 8
        i += 1
        while nb >= 6:
            nb -= 6
            v = (bits >> nb) & 63
            if v == 0:
                return "".join(out), i
            out.append(chr(v + 0x40) if v < 0x20 else chr(v))
    return "".join(out), i


class Strings:
    """A STRG table: up to 400 strings, numbered from 1."""

    def __init__(self, data):
        self.capacity, self.unknown, self.used = struct.unpack("<HHH", data[:6])
        lens = data[6:406]
        self.items = []
        p = 406
        for n in lens:
            if not n:
                self.items.append("")
                continue
            s, _ = text6_decode(data[p:p + n], 0)    # a string fills its n bytes; code 0 ends it early
            self.items.append(s)
            p += n

    def get(self, i):
        return self.items[i - 1] if 1 <= i <= len(self.items) else ""


# ----------------------------------------------------------------------------- forms (SCRIPT.GLB)
_ARGS = {0x32: 2, 0x33: 2, 0x38: 4, 0x39: 4, 0x46: 1, 0x36: 1, 0x34: 2, 0x20: 3, 0x21: 3, 0x30: 1, 0x31: 2, 0x45: 1}


def parse_form(e):
    """A form script -> list of items (label, byte/word field, bit field, option, min, max ...)."""
    title = e[1:e[0] - 1].decode("latin1")
    p = e[0]
    out = [("title", title)]
    while p < len(e):
        op = e[p]
        if op == 0x00:
            p += 1
            continue
        if op == 0x01:
            out.append(("page", e[p + 3]))
            p += 4
            continue
        if op == 0x02:
            p += 1
            continue
        if op < 0x20:
            ln = e[p + 5]
            out.append(("label", op, e[p + 3], e[p + 4], e[p + 6:p + 6 + ln - 2].decode("latin1")))
            p += 5 + ln
            continue
        if op == 0x37:
            v, ln = e[p + 1], e[p + 2]
            out.append(("option", v, e[p + 3:p + 3 + ln - 2].decode("latin1")))
            p += 2 + ln
            continue
        if op == 0x49:
            ln = e[p + 1]
            out.append(("default", e[p + 2:p + 2 + ln - 2].decode("latin1")))
            p += 1 + ln
            continue
        if op == 0x35:
            k = e[p + 1]
            out.append(("bits", list(struct.unpack("<%dH" % k, e[p + 2:p + 2 + 2 * k]))))
            p += 2 + 2 * k
            continue
        n = _ARGS.get(op, 0)
        arg = e[p + 1:p + 1 + n]
        if op == 0x32:
            out.append(("byte", struct.unpack("<H", arg)[0]))
        elif op == 0x33:
            out.append(("word", struct.unpack("<H", arg)[0]))
        elif op in (0x38, 0x39):
            out.append(("min" if op == 0x38 else "max", struct.unpack("<i", arg)[0]))
        p += 1 + n
    return out


def form_fields(e):
    """Fields of a form: [{label, kind, at, options, min, max}] in screen order."""
    fields = []
    label = ""
    pend = {}
    opts = {}
    for it in parse_form(e):
        k = it[0]
        if k == "label":
            label = it[4].strip()
            opts = {}
            pend = {}
        elif k == "option":
            opts[it[1]] = it[2]
        elif k in ("min", "max"):
            pend[k] = it[1]
        elif k in ("byte", "word", "bits"):
            f = {"label": label, "kind": k, "at": it[1], "options": dict(opts)}
            f.update(pend)
            fields.append(f)
            opts = {}
            pend = {}
    return parse_form(e)[0][1], fields


def parse_forms(script_glb):
    lib = HLib(script_glb)
    out = {}
    for i, e in enumerate(lib.entries):
        if e:
            try:
                out[i] = form_fields(e)
            except (IndexError, struct.error, UnicodeDecodeError):
                pass
    return out


def field_value(rec, f):
    at = f["at"]
    if f["kind"] == "bits":
        v = 0
        for k, bit in enumerate(at):
            if bit // 8 < len(rec) and rec[bit // 8] >> (bit % 8) & 1:
                v |= 1 << k
        return v
    if f["kind"] == "byte":
        return rec[at] if at < len(rec) else None
    return struct.unpack("<H", rec[at:at + 2])[0] if at + 1 < len(rec) else None


# ----------------------------------------------------------------------------- levels
OBSTRUCTIONS = ["open", "open secret", "locked", "locked secret", "locked wizard", "locked wizard secret",
                "locked key 1", "locked key 2", "locked key 3", "locked key 4", "locked key 5", "locked key 6",
                "locked key 7", "locked key 8", "blocked", "false door"]
CONDITIONS = ["always", "party has special item", "party doesn't have special item", "day time", "night time",
              "random percent chance", "party is searching", "party is not searching", "facing correct direction",
              "quest complete", "quest failed", "quest in progress", "party is detecting traps",
              "party is not detecting traps", "party can see invisible", "party can not see invisible",
              "class in party", "race in party"]


def amod_chunks(data):
    if data[:4] != b"FORM" or data[8:12] != b"AMOD":
        raise ValueError("not an AMOD level")
    inner = struct.unpack(">I", data[12:16])[0]
    off = 16
    out = {}
    while off + 8 <= 16 + inner:
        cid = data[off:off + 4].decode("latin1")
        size = struct.unpack(">I", data[off + 4:off + 8])[0]
        out[cid] = data[off + 8:off + 8 + size]
        off += 8 + size + (size & 1)
    return out


class Level:
    def __init__(self, data, number=None):
        c = amod_chunks(data)
        self.number = number
        self.hdr = c["HDR "]
        self.height, self.width = self.hdr[2], self.hdr[3]
        self.raw_map = c["MAP "]
        self.raw_events = c["ENCR"]
        self.strings = Strings(c["STRG"])
        self.name = self.hdr[0x6e:0x6e + 40].split(b"\0")[0].decode("latin1").strip()

    def cell(self, x, y):
        o = (y * self.width + x) * 6
        b = self.raw_map[o:o + 6]
        walls = {d: {"art": b[k] & 15, "obstruction": b[k] >> 4} for k, d in enumerate("NESW")}
        return {"walls": walls, "event": b[4], "backdrop": b[5] & 3, "zone": b[5] >> 2, "raw": b.hex()}

    def events(self):
        out = {}
        for i in range(100):
            r = self.raw_events[i * 20:i * 20 + 20]
            if any(r):
                out[i + 1] = r
        return out

    def event_squares(self):
        sq = {}
        for y in range(self.height):
            for x in range(self.width):
                e = self.raw_map[(y * self.width + x) * 6 + 4]
                if e:
                    sq.setdefault(e, []).append((x, y))
        return sq

    def wall_art_slots(self):
        return list(self.hdr[4:7])

    def overland(self):
        return self.hdr[4] == 0xFF

    def entry_points(self):
        """[(x, y, facing 0-3)] for entry points 1-8 (header 0x0E, 4 bytes each: row, column, 2/4/6/8)."""
        out = []
        for k in range(8):
            y, x, f = self.hdr[0x0E + 4 * k], self.hdr[0x0F + 4 * k], self.hdr[0x10 + 4 * k]
            out.append((x, y, max(0, min(3, f // 2 - 1)) if f else 0))
        return out

    def zone_names(self):
        out = []
        for k in range(9):
            o = 0x76 + 16 * k
            n = self.hdr[o:o + 16].split(b"\0")[0].decode("latin1").strip()
            out.append(n)
        return out

    def title(self):
        """A readable name: the level name, else its first named zone."""
        if self.name and self.name.lower() != "blank":
            return self.name
        return next((z for z in self.zone_names() if z), "") or "level %s" % self.number

    def render(self, path, cell=16):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (self.width * cell + 1, self.height * cell + 1), (12, 12, 30))
        d = ImageDraw.Draw(im)
        zc = [(20, 20, 40), (30, 30, 60), (40, 30, 30), (30, 40, 30), (40, 40, 20), (20, 40, 40), (40, 20, 40), (35, 35, 35)]
        for y in range(self.height):
            for x in range(self.width):
                c = self.cell(x, y)
                x0, y0 = x * cell, y * cell
                d.rectangle((x0, y0, x0 + cell, y0 + cell), fill=zc[c["zone"] & 7])
                for k, (dd, seg) in enumerate((("N", (x0, y0, x0 + cell, y0)), ("E", (x0 + cell, y0, x0 + cell, y0 + cell)),
                                                ("S", (x0, y0 + cell, x0 + cell, y0 + cell)), ("W", (x0, y0, x0, y0 + cell)))):
                    w = c["walls"][dd]
                    if w["art"] or w["obstruction"]:
                        col = (230, 230, 230) if w["obstruction"] == 14 else (255, 200, 60) if 1 <= w["obstruction"] <= 13 else (120, 200, 255)
                        d.line(seg, fill=col, width=2)
                if c["event"]:
                    d.text((x0 + 2, y0 + 2), str(c["event"]), fill=(255, 120, 120))
        im.save(path)


# ----------------------------------------------------------------------------- images (TLB)


def _packbits(src, n):
    out = bytearray()
    i = 0
    while i < len(src) and len(out) < n:
        c = src[i]
        i += 1
        if c < 0x80:
            out += src[i:i + c + 1]
            i += c + 1
        elif c > 0x80:
            out += bytes([src[i]]) * (257 - c)
            i += 1
    return bytes(out)


def tile_palette(entry, base=None):
    kind, first, count = struct.unpack("<HHH", entry[:6])
    pal = list(base) if base else [(i, i, i) for i in range(256)]
    for k in range(count):
        if first + k < 256 and 8 + 3 * k + 3 <= len(entry):
            pal[first + k] = tuple(entry[8 + 3 * k:11 + 3 * k])
    return pal


def tile_image(img, pal):
    from PIL import Image
    h, x, y, w4, flags = struct.unpack("<HhhBB", img[:8])
    W = w4 * 4
    raw = _packbits(img[8:], h * W) if flags & 2 else img[8:8 + h * W]
    raw = raw.ljust(h * W, b"\0")
    data = bytearray(h * W)
    for yy in range(h):
        row = raw[yy * W:(yy + 1) * W]
        for p in range(4):
            data[yy * W + p:yy * W + W:4] = row[p * w4:(p + 1) * w4]
    im = Image.new("RGB", (W, h))
    im.putdata([pal[v] for v in data])
    return im


def tlb_images(data):
    """All pictures of a .TLB file: [(id, PIL image)]."""
    lib = HLib(data)
    out = []
    if lib.kind == "HLIB":
        idmap = {e: i for i, e in lib.ids.items()}
        for k, sub in enumerate(lib.entries):
            if sub[:4] == b"HLIB":
                for j, im in tlb_images(sub):
                    out.append((idmap.get(k, k), im) if j == 1 else ("%s.%s" % (idmap.get(k, k), j), im))
        return out
    pal = tile_palette(lib.entries[0]) if lib.entries else None
    for k, e in enumerate(lib.entries[1:], 1):
        if len(e) > 8:
            try:
                out.append((k, tile_image(e, pal)))
            except (ValueError, struct.error, IndexError):
                pass
    return out


# ----------------------------------------------------------------------------- designs


def main_text_field(fields):
    """Byte offset of the text the player reads first (from the event's own form)."""
    for f in fields:
        if f["kind"] == "word" and f["at"] < 20 and any(k in f["label"].lower() for k in ("reads", "ask", "read:")):
            return f["at"]
    for f in fields:
        if f["kind"] == "word" and f["at"] < 20 and not f.get("max"):
            return f["at"]
    return None


def game_settings(dsn):
    """GAME001.DAT: title, start (level, entry point), key and special item names."""
    path = None
    for f in os.listdir(dsn):
        if f.upper() == "GAME001.DAT":
            path = os.path.join(dsn, f)
    if not path:
        return {"title": "", "start_level": None, "start_entry": 1, "keys": [], "specials": []}
    d = open(path, "rb").read()
    txt = lambda o, n=16: d[o:o + n].split(b"\0")[0].decode("latin1").strip()
    return {"title": txt(0, 32), "start_level": d[0x30] if len(d) > 0x31 else None,
            "start_entry": (d[0x31] if len(d) > 0x31 else 1) or 1,
            "keys": [txt(0x34 + 16 * k) for k in range(8)],
            "specials": [txt(0xB4 + 16 * k) for k in range(12)]}


class Design:
    """A FRUA design folder (NAME.DSN), with the program's data folder for defaults and forms."""

    def __init__(self, dsn, ckit=None):
        self.dsn = dsn
        self.ckit = ckit or os.path.dirname(os.path.normpath(dsn))
        self.forms = {}
        sg = self._find("SCRIPT.GLB")
        if sg:
            self.forms = parse_forms(open(sg, "rb").read())
        g = os.path.join(dsn, "GAME001.DAT")
        self.game = open(g, "rb").read() if os.path.exists(g) else b""
        self.title = self.game[:32].split(b"\0")[0].decode("latin1") if self.game else os.path.basename(dsn)

    def _find(self, name):
        for root, _dirs, files in os.walk(self.ckit):
            for f in files:
                if f.upper() == name.upper():
                    return os.path.join(root, f)
        return None

    def level_numbers(self):
        return sorted(int(m.group(1)) for f in os.listdir(self.dsn) for m in [re.match(r"GEO(\d+)\.DAT$", f, re.I)] if m)

    def level(self, n):
        for f in os.listdir(self.dsn):
            if f.upper() == "GEO%03d.DAT" % n:
                return Level(open(os.path.join(self.dsn, f), "rb").read(), n)
        raise FileNotFoundError("level %d" % n)

    def event_name(self, t):
        return self.forms.get(t, ("event type %d" % t, []))[0]

    def decode_event(self, rec, lv=None):
        t = rec[0]
        out = {"type": t, "type_name": self.event_name(t), "once": bool(rec[1] & 1),
               "chain_control": (rec[1] >> 1) & 3, "condition": CONDITIONS[rec[1] >> 3] if rec[1] >> 3 < len(CONDITIONS) else rec[1] >> 3,
               "condition_param": rec[2], "chain": rec[3], "text": struct.unpack("<H", rec[4:6])[0],
               "art": rec[6], "raw": rec.hex(), "fields": {}}
        _title, fields = self.forms.get(t, ("", []))
        main = main_text_field(fields)
        out["text"] = struct.unpack("<H", rec[main:main + 2])[0] if main is not None else 0
        if lv is not None and out["text"]:
            out["text_string"] = lv.strings.get(out["text"])
        for f in fields:
            at = f["at"]
            if (f["kind"] == "bits" and max(at) >= 160) or (f["kind"] != "bits" and at >= 20):
                continue                      # ids past the 20-byte record are handled in the program
            v = field_value(rec, f)
            label = f["label"] or "field"
            key = "%s@%s" % (label, at if f["kind"] != "bits" else "bits%d" % at[0])
            if f["options"] and v in f["options"]:
                v = "%d (%s)" % (v, f["options"][v])
            elif f["kind"] == "word" and lv is not None and isinstance(v, int) and v and ("read" in label or "label" in label or "text" in label or "ask" in label or "hear" in label):
                v = "%d: %s" % (v, lv.strings.get(v))
            out["fields"][key] = v
        return out

    def export(self, out_dir, log=print):
        os.makedirs(out_dir, exist_ok=True)
        summary = {"title": self.title, "levels": []}
        for n in self.level_numbers():
            lv = self.level(n)
            sq = lv.event_squares()
            evs = []
            for i, rec in lv.events().items():
                e = self.decode_event(rec, lv)
                e["id"] = i
                e["squares"] = sq.get(i, [])
                evs.append(e)
            doc = {"level": n, "name": lv.name, "width": lv.width, "height": lv.height,
                   "wall_art_slots": lv.wall_art_slots(), "events": evs,
                   "strings": [s for s in lv.strings.items],
                   "cells": [[lv.cell(x, y)["raw"] for x in range(lv.width)] for y in range(lv.height)]}
            json.dump(doc, open(os.path.join(out_dir, "level_%03d.json" % n), "w"), indent=1)
            lv.render(os.path.join(out_dir, "level_%03d.png" % n))
            summary["levels"].append({"level": n, "name": lv.name, "size": [lv.width, lv.height], "events": len(evs)})
            log("level %d '%s' %dx%d, %d events" % (n, lv.name, lv.width, lv.height, len(evs)))
        json.dump(summary, open(os.path.join(out_dir, "design.json"), "w"), indent=1)
        schemas = {t: {"name": name, "fields": f} for t, (name, f) in self.forms.items()}
        json.dump(schemas, open(os.path.join(out_dir, "event_forms.json"), "w"), indent=1)
        return summary


# ----------------------------------------------------------------------------- import into a C64 module
FRUA_TO_DESIGN = {2: "text", 36: "question_yesno", 1: "combat", 11: "transfer", 34: "teleport",
                  23: "chain", 3: "treasure", 4: "damage", 28: "damage", 15: "encounter"}


def best_window(lv):
    """The 16x16 part of a level with the most event squares and walls (C64 maps are 16x16)."""
    best = (-1, (0, 0))
    sq = lv.event_squares()
    for oy in range(0, max(1, lv.height - 15)):
        for ox in range(0, max(1, lv.width - 15)):
            ev = sum(1 for cells in sq.values() for x, y in cells if ox <= x < ox + 16 and oy <= y < oy + 16)
            walls = sum(1 for y in range(oy, min(lv.height, oy + 16)) for x in range(ox, min(lv.width, ox + 16))
                        if any(lv.raw_map[(y * lv.width + x) * 6 + k] for k in range(4)))
            score = ev * 20 + walls
            if score > best[0]:
                best = (score, (ox, oy))
    return best[1]


def combat_monsters(rec):
    """[(FRUA monster id, count)] of a combat event (6 groups: count in bits 0-4 of bytes 8, 10 ..
    18, monster in bytes 9, 11 .. 19)."""
    out = []
    for k in range(6):
        cnt, mid = rec[8 + 2 * k] & 31, rec[9 + 2 * k]
        if cnt and mid:
            out.append((mid, cnt))
    return out


def import_level(frua, n, module, slot, donor, window=None, level_map=None, log=print, monster_map=None):
    """Bring FRUA level n into C64 module slot: a 16x16 window of its map and its events.

    Walls become the donor level's wall graphic (and door where FRUA has a door), events become
    Design events with their text; anything the C64 engine has no equivalent for becomes a text
    event with a note.  level_map maps FRUA level numbers to C64 script slots for transfers."""
    from .design import Design as C64Design
    from .formats import GeoMap
    lv = frua.level(n)
    if window is None:
        window = best_window(lv)
    d = C64Design(module)
    d.new_level(slot, donor, "copy", log=log)
    lvd = d.level(slot)
    lvd["name"] = (lv.name or "FRUA %d" % n)[:20].upper()
    geo_ch = module.chunk_by_id("GEOXX", slot)
    if geo_ch is not None:
        g = GeoMap(module.read_chunk_raw("GEOXX", geo_ch))
        walls = [g.walls[dd][y][x] for dd in "NESW" for y in range(16) for x in range(16) if g.walls[dd][y][x]]
        doors = [(g.walls[dd][y][x], g.doors[dd][y][x]) for dd in "NESW" for y in range(16) for x in range(16) if g.doors[dd][y][x]]
        wall = max(set(walls), key=walls.count) if walls else 1
        door_wall, door_kind = max(set(doors), key=doors.count) if doors else (wall, 1)
        sq0 = g.square[0][0]
        ng = GeoMap()
        ox, oy = window
        for y in range(16):
            for x in range(16):
                ng.square[y][x] = sq0
                if not (0 <= x + ox < lv.width and 0 <= y + oy < lv.height):
                    continue
                c = lv.cell(x + ox, y + oy)
                for dd in "NESW":
                    w = c["walls"][dd]
                    if w["obstruction"] == 14:                     # blocked: a solid wall
                        ng.walls[dd][y][x] = wall
                    elif w["obstruction"] or w["art"]:             # doors, locks, false doors, open arches
                        ng.walls[dd][y][x] = door_wall
                        ng.doors[dd][y][x] = door_kind
        module.write_chunk_raw("GEOXX", geo_ch, ng.to_bytes())
    # events: those on squares inside the window, and every event they chain to
    sq = lv.event_squares()
    allev = lv.events()
    keep = set()
    work = [i for i, cells in sq.items() if any(0 <= x - window[0] < 16 and 0 <= y - window[1] < 16 for x, y in cells)]
    while work:
        i = work.pop()
        if i in keep or i not in allev:
            continue
        keep.add(i)
        r = allev[i]
        nxt = [r[3]]
        if r[0] == 36:
            nxt += [r[8], r[9]]
        if r[0] == 10:
            nxt += list(r[10:15])
        if r[0] == 15:
            nxt += list(r[17:20])
        work += [x for x in nxt if x]
    idmap = {}
    for i, rec in sorted(allev.items()):
        if i not in keep:
            continue
        t = rec[0]
        kind = FRUA_TO_DESIGN.get(t, "text")
        ev = d.add_event(slot, kind)
        idmap[i] = ev["id"]
        e = frua.decode_event(rec, lv)
        ev["name"] = ("FRUA %d %s" % (i, e["type_name"]))[:40]
        ev["once"] = e["once"]
        text = e.get("text_string", "")
        if "text" in ev:
            ev["text"] = text
        if kind == "text" and t != 2:
            ev["text"] = (text + "  " if text else "") + "[FRUA %s: set it up by hand]" % e["type_name"]
        if t == 2:
            ids = [struct.unpack("<H", rec[k:k + 2])[0] for k in (4, 8, 10, 12, 14)]
            ev["text"] = " ".join(lv.strings.get(i) for i in ids if i).strip()
        if t == 1 and kind == "combat":
            mons = combat_monsters(rec)
            ev["monsters"] = [[(monster_map or {})[mid], c, (monster_map or {})[mid]] for mid, c in mons if mid in (monster_map or {})]
            missing = [mid for mid, _c in mons if mid not in (monster_map or {})]
            if missing:
                ev["name"] = (ev["name"] + " (FRUA monsters %s)" % missing)[:60]
        if t in (11, 34):
            ev["x"], ev["y"] = rec[9] - window[0], rec[8] - window[1]
            ev["to_facing"] = "NESW"[(rec[7] >> 2) & 3]
            if t == 11:
                ev["level"] = (level_map or {}).get(rec[14], rec[14])
        for x, y in sq.get(i, []):
            x, y = x - window[0], y - window[1]
            if 0 <= x < 16 and 0 <= y < 16 and not ev.get("trigger"):
                ev["trigger"] = {"x": x, "y": y, "facing": "ANY", "on": "step"}
    # chains and yes/no answers after all ids exist
    for i, rec in allev.items():
        if i not in idmap:
            continue
        ev = d.event(lvd, idmap[i])
        if rec[0] == 36:
            ev["yes"] = idmap.get(rec[8], 0)
            ev["no"] = idmap.get(rec[9], 0)
        if rec[0] == 23 and rec[3]:
            ev["events"] = [idmap[rec[3]]] if rec[3] in idmap else []
        elif rec[3] in idmap and rec[0] != 23 and "after" in ev:
            ev["after"] = idmap[rec[3]]
    d.save()
    placed = sum(1 for e in lvd["events"] if e.get("trigger"))
    log("FRUA level %d -> slot %d: %d of %d events (%d on squares inside the 16x16 window at %s, the rest chained)" % (
        n, slot, len(lvd["events"]), len(allev), placed, window))
    return lvd


# ----------------------------------------------------------------------------- monsters
def _s8(v):
    return v - 256 if v > 127 else v


def monster(raw):
    """A 450-byte FRUA monster/character record (layout from the Monster Editor form)."""
    w = lambda o: raw[o] | raw[o + 1] << 8
    name = raw[96:112].split(b"\0")[0].decode("latin1").strip()
    levels = list(raw[157:164])
    return {"name": name, "race": raw[88], "class": raw[89], "undead": raw[90], "sex": raw[92], "align": raw[93],
            "str": raw[112], "str_pct": raw[124], "int": raw[114], "wis": raw[116], "dex": raw[118],
            "con": raw[120], "cha": raw[122], "hp": raw[184], "age": w(82), "xp": w(84),
            "to_hit": 60 - raw[127], "ac": 60 - raw[179], "move": raw[136], "magic_resistance": raw[196],
            "levels": levels, "treasure": {"platinum": w(76), "gems": w(78), "jewelry": w(80)},
            "attacks": [{"n": raw[171 + k], "dice": raw[173 + k], "sides": raw[175 + k], "plus": _s8(raw[177 + k])}
                        for k in (0, 1)]}


def stock_monsters(ckit):
    """{id: monster} from MONST.GLB (each entry: 2-byte header, then PackBits of 450 bytes)."""
    path = None
    for root, _d, files in os.walk(ckit):
        for f in files:
            if f.upper() == "MONST.GLB":
                path = os.path.join(root, f)
    if not path:
        return {}
    lib = HLib(open(path, "rb").read())
    out = {}
    for i, e in lib.ids.items():
        ent = lib.entries[e] if e < len(lib.entries) else b""
        if len(ent) > 2:
            out[i] = monster(_packbits(ent[2:], 450))
    return out


def design_monsters(dsn):
    out = {}
    for f in os.listdir(dsn):
        m = re.match(r"MONST(\d+)\.DAT$", f, re.I)
        if m:
            out[int(m.group(1))] = monster(open(os.path.join(dsn, f), "rb").read())
    return out


def c64_fields(m):
    """FRUA monster -> the C64 monster editor's field names."""
    hd = max(m["levels"]) or max(1, m["hp"] // 5)
    a1, a2 = m["attacks"]
    return {"name": m["name"].upper()[:15], "str": m["str"], "str_pct": m["str_pct"], "int": m["int"], "wis": m["wis"],
            "dex": m["dex"], "con": m["con"], "cha": m["cha"], "to_hit": m["to_hit"], "ac": m["ac"],
            "hp_max": m["hp"] or hd * 5, "hp": m["hp"] or hd * 5, "hit_dice": hd, "move": m["move"],
            "sex": m["sex"], "align": m["align"],
            "att1_n": a1["n"], "att1_dice": a1["dice"], "att1_sides": a1["sides"], "att1_plus": a1["plus"],
            "att2_n": a2["n"], "att2_dice": a2["dice"], "att2_sides": a2["sides"], "att2_plus": a2["plus"]}


def import_monsters(mons, module, copy_of, log=print):
    """Add FRUA monsters to a C64 module (each copied from monster `copy_of`, then given the FRUA stats).
    Returns {frua id: c64 slot}."""
    from .formats import monster_encode
    eng = module.meta.get("monster_layout", module.meta.get("ecl_dialect"))
    base_ch = module.chunk_by_id("MONXX", copy_of)
    if base_ch is None:
        raise ValueError("no monster %d to copy from" % copy_of)
    base = module.read_chunk_raw("MONXX", base_ch)
    out = {}
    for fid, m in sorted(mons.items()):
        free = module.free_slots("MONXX") or module.grow_container("MONXX", 1)
        slot = free[0]
        fields = c64_fields(m)
        try:
            raw = monster_encode(fields, base, eng)
        except Exception:
            raw = monster_encode({k: v for k, v in fields.items() if k in ("name", "hp_max", "hp")}, base, eng)
        module.add_chunk("MONXX", slot, raw, base_ch.get("header", "4000"))
        out[fid] = slot
        log("FRUA monster %d %s -> slot %d" % (fid, m["name"], slot))
    return out
