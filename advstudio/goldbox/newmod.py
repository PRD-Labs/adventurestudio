"""
New adventures and moving content between modules.

new_adventure(engine, out_dir)  start a new design on a game engine.  `engine` is an EasyFlash
    .crt or an unpacked module.  The result is a module whose levels have no events of their own
    (their start-up and camping code stays, so the engine still loads the maps, walls and
    pictures), ready for the Design screen.  Art, monsters, items, music and the engine code are
    the engine's; replace what you like.  The cartridge is laid out from scratch on every build
    (module.build packs all files one after another and writes a new directory), so nothing has to
    stay where the engine cartridge had it.

import_chunk(src, cname, cid, dst, slot)  copy one sub-file (a picture, monster, map, script ...)
    from another module into a free slot of this one; returns the slot used.
"""
import os
import shutil

from .module import Module, unpack
from .design import Design

COMPATIBLE = {
    # container: what must match between the two modules
    "ECLXX": ("ecl_dialect", "ecl_base"),
    "MONXX": ("monster_layout", "ecl_dialect"),
    "ITEMFILEXX": ("ecl_dialect",),
    "ITEMXX": ("ecl_dialect",),
}


def _copy_module(src, dst):
    def ignore(d, names):
        return [n for n in names if n in (".cache", "design", "__pycache__") or n.endswith(".old")]
    shutil.copytree(src, dst, ignore=ignore)
    os.makedirs(os.path.join(dst, ".cache"), exist_ok=True)


def new_adventure(engine, out_dir, title="NEW ADVENTURE", empty_levels=True, log=print):
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise FileExistsError(out_dir + " is not empty")
    if os.path.isdir(engine):
        if not os.path.exists(os.path.join(engine, "module.json")):
            raise ValueError("%s is not a module folder" % engine)
        if os.path.exists(out_dir):
            os.rmdir(out_dir)
        _copy_module(engine, out_dir)
        m = Module(out_dir)
    else:
        m = unpack(engine, out_dir, log=log)
    m.meta["engine"] = os.path.basename(os.path.normpath(engine))
    m.meta["title"] = title
    m.save_meta()
    if m.meta.get("ecl_format") != "c":
        m.convert_events_to_c()
    d = Design(m)
    d.doc["title"] = title
    if empty_levels:
        geo = {c["id"] for c in m.container("GEOXX")["chunks"]}
        n = 0
        for ch in m.container("ECLXX")["chunks"]:
            if ch["id"] in geo:
                lv = d.level(ch["id"])
                lv["replace_original"] = True
                try:
                    d.apply(ch["id"], log=lambda *a: None)
                    n += 1
                except Exception as ex:
                    lv["replace_original"] = False
                    log("level %d kept its original events (%s)" % (ch["id"], ex))
        log("%d levels emptied; scripts without a map of their own (overland, shops, start-up) kept" % n)
    d.save()
    used, limit = m.usage()
    if used is not None:
        log("new adventure uses %d of %d bytes of flash before the save banks" % (used, limit))
    return m


def compatible(src, dst, cname):
    for key in COMPATIBLE.get(cname, ()):
        a, b = src.meta.get(key), dst.meta.get(key)
        if a != b and not (key == "monster_layout" and a is None and b is None):
            return False, "%s differs (%s / %s)" % (key, a, b)
    return True, ""


def import_chunk(src, cname, cid, dst, slot=None):
    """Copy sub-file `cid` of container `cname` from module `src` into module `dst`."""
    if isinstance(src, str):
        src = Module(src)
    if cname not in dst.meta["containers"]:
        raise ValueError("this game has no %s container" % cname)
    ch = src.chunk_by_id(cname, cid)
    if ch is None:
        raise ValueError("%s %d has no data of its own in the source module" % (cname, cid))
    ok, why = compatible(src, dst, cname)
    if not ok:
        raise ValueError("cannot import %s between these games: %s" % (cname, why))
    raw = src.read_chunk_raw(cname, ch)
    free = dst.free_slots(cname)
    if slot is None:
        if cid in free:
            slot = cid
        elif free:
            slot = free[0]
        else:
            raise ValueError("no free %s slot left - delete an entry first" % cname)
    elif slot not in free:
        raise ValueError("%s slot %d is in use" % (cname, slot))
    dst.add_chunk(cname, slot, raw, header=ch.get("header", "4000"))
    return slot


def unreferenced(module):
    """Picture / monster / map / script slots no event script names with a constant.
    (A report only: the engine itself may still use some of them.)"""
    from .formats import ecl_scan, ECL_DIALECTS
    dialect, base = module.ecl_args()
    ops = ECL_DIALECTS[dialect]
    used = {"PICXX": set(), "MONXX": set(), "ECLXX": set(), "GEOXX": set()}
    for ch in module.container("ECLXX")["chunks"]:
        used["ECLXX"].add(ch["id"])
        try:
            ins, _ = ecl_scan(module.read_chunk_raw("ECLXX", ch), dialect, base)
        except Exception:
            continue
        for _o, op, args, _l in ins:
            nm = ops.get(op, ("?",))[0]
            c = [a[1] for a in args if a[0] in (0, 2)]
            if nm == "PICTURE" and c:
                used["PICXX"].add(c[0])
            elif nm in ("LOAD_MONSTER",) and c:
                used["MONXX"].add(c[0])
            elif nm == "NEW_ECL" and c:
                used["ECLXX"].add(c[0])
            elif nm == "LOAD_FILES" and c:
                used["GEOXX"].add(c[0])
    out = {}
    for cname, s in used.items():
        if cname in module.meta["containers"]:
            out[cname] = [c["id"] for c in module.container(cname)["chunks"] if c["id"] not in s]
    return out


# ----------------------------------------------------------------------------- wall sets
def wallset_slots(m, grow=True):
    """Slot numbers free in both WALLDEFXX and WALLSETXX (a wall set needs the same number in both).
    With grow, both containers get one more slot number when none is free."""
    a, b = set(m.free_slots("WALLDEFXX")), set(m.free_slots("WALLSETXX"))
    if not (a & b) and grow:
        na, nb = len(m.container("WALLDEFXX")["index_map"]), len(m.container("WALLSETXX")["index_map"])
        n = max(na, nb)
        m.grow_container("WALLDEFXX", n + 1 - na)
        m.grow_container("WALLSETXX", n + 1 - nb)
        a, b = set(m.free_slots("WALLDEFXX")), set(m.free_slots("WALLSETXX"))
    return sorted(a & b)


def copy_wallset(m, src_id, slot=None):
    wd, ws = m.chunk_by_id("WALLDEFXX", src_id), m.chunk_by_id("WALLSETXX", src_id)
    if wd is None or ws is None:
        raise ValueError("wall set %d is not complete" % src_id)
    free = wallset_slots(m)
    slot = free[0] if slot is None and free else slot
    if slot is None or slot not in free:
        raise ValueError("no slot number is free in both wall containers")
    m.add_chunk("WALLDEFXX", slot, m.read_chunk_raw("WALLDEFXX", wd), wd.get("header", "4000"))
    m.add_chunk("WALLSETXX", slot, m.read_chunk_raw("WALLSETXX", ws), ws.get("header", "4000"))
    return slot


def export_wallset(m, wid, path):
    """JSON package (both files, exact) plus a PNG preview of every wall type next to it."""
    import json
    import os
    wd, ws = m.chunk_by_id("WALLDEFXX", wid), m.chunk_by_id("WALLSETXX", wid)
    pkg = {"format": "goldbox-wallset/1", "game": m.meta.get("title"), "ecl_dialect": m.meta.get("ecl_dialect"),
           "walldef_hex": m.read_chunk_raw("WALLDEFXX", wd).hex(), "wallset_hex": m.read_chunk_raw("WALLSETXX", ws).hex()}
    json.dump(pkg, open(path, "w"), indent=1)
    g = m.graphic("WALLDEFXX", wd)
    if g is not None:
        from PIL import Image
        ims = [g.render(f, 2) for f in range(g.frame_count)]
        sheet = Image.new("RGB", (sum(i.width + 4 for i in ims), max(i.height for i in ims)))
        x = 0
        for i in ims:
            sheet.paste(i, (x, 0))
            x += i.width + 4
        sheet.save(os.path.splitext(path)[0] + "_preview.png")
    return path


def import_wallset(m, path, slot=None):
    import json
    pkg = json.load(open(path))
    wd, ws = bytes.fromhex(pkg["walldef_hex"]), bytes.fromhex(pkg["wallset_hex"])
    sizes = {len(m.read_chunk_raw("WALLSETXX", c)) for c in m.container("WALLSETXX")["chunks"]}
    big = {s >= 1536 for s in sizes}
    if (len(ws) >= 1536) not in big:
        raise ValueError("this wall set uses a different character layout from this game's wall sets "
                         "(%d bytes; this game's are %s)" % (len(ws), sorted(sizes)))
    free = wallset_slots(m)
    slot = free[0] if slot is None and free else slot
    if slot is None or slot not in free:
        raise ValueError("no slot number is free in both wall containers")
    hd = m.container("WALLDEFXX")["chunks"][0].get("header", "4000")
    hs = m.container("WALLSETXX")["chunks"][0].get("header", "4000")
    m.add_chunk("WALLDEFXX", slot, wd, hd)
    m.add_chunk("WALLSETXX", slot, ws, hs)
    return slot
