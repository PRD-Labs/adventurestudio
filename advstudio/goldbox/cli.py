"""Command line:
  python -m goldbox_ef.cli unpack  CART.crt MODULE_DIR
  python -m goldbox_ef.cli build   MODULE_DIR OUT.crt [--snapshot]   (--snapshot: restore point first)
  python -m goldbox_ef.cli save    MODULE_DIR PROJECT.gbproj      the whole module in one project file
  python -m goldbox_ef.cli open    PROJECT.gbproj [MODULE_DIR]    unpack a project file into a module
  python -m goldbox_ef.cli snapshot  MODULE_DIR ["LABEL"]         take a restore point
  python -m goldbox_ef.cli snapshots MODULE_DIR                   list restore points
  python -m goldbox_ef.cli restore   MODULE_DIR SNAPSHOT          put the module back to one
  python -m goldbox_ef.cli verify  CART.crt
  python -m goldbox_ef.cli new     ENGINE(.crt or module) NEW_MODULE_DIR ["TITLE"] [--keep-events]
  python -m goldbox_ef.cli apply   MODULE_DIR [LEVEL ...]       write design events into level scripts
  python -m goldbox_ef.cli import  FROM_MODULE CONTAINER ID TO_MODULE [SLOT]
  python -m goldbox_ef.cli unused  MODULE_DIR                   content no script names
  python -m goldbox_ef.cli frua adventure DESIGN.DSN FRUA_DIR ENGINE.crt OUT_DIR   whole FRUA adventure
  python -m goldbox_ef.cli frua plan DESIGN.DSN [FRUA_DIR]       what an import would make
  python -m goldbox_ef.cli names   MODULE_DIR [--keep|--clear|--list]  give the script variables meaningful names
  python -m goldbox_ef.cli rename  MODULE_DIR VAR NEW_NAME [SCRIPT] ["NOTE"]   (VAR = var_4A7C, $4A7C or a name)
  python -m goldbox_ef.cli image   IN OUT                       convert pictures: .png .gif .bmp .koa .kla .art
  python -m goldbox_ef.cli map       export|import MODULE_DIR MAP_ID FILE   (.txt .json .csv; .png export)
  python -m goldbox_ef.cli overworld export|import MODULE_DIR SCRIPT FILE    (.csv .json .png grid)
  python -m goldbox_ef.cli bestiary  export|import MODULE_DIR FILE          (.csv .json)
  python -m goldbox_ef.cli wallset   export MODULE_DIR SET FILE.json | import MODULE_DIR FILE.json
  Unlimited Adventures (FRUA):
  python -m goldbox_ef.cli frua export   DESIGN.DSN OUT_DIR [FRUA_DIR]   levels, events, strings as JSON + map PNGs
  python -m goldbox_ef.cli frua images   FILE.TLB OUT_DIR                pictures as PNG
  python -m goldbox_ef.cli frua import   DESIGN.DSN LEVEL MODULE_DIR [SLOT [DONOR]]
  python -m goldbox_ef.cli frua monsters FRUA_DIR MODULE_DIR COPY_OF [ID ...]"""
import os, sys, tempfile
from . import rom
from .module import unpack, Module


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if len(a) >= 3 and a[0] == "unpack":
        unpack(a[1], a[2]); print("module written to", a[2])
    elif len(a) >= 3 and a[0] == "build":
        if "--snapshot" in a:
            from . import project
            print("snapshot:", project.snapshot(a[1], "before build " + os.path.basename(a[2]), auto=True)["name"])
        Module(a[1]).build(a[2])
    elif len(a) >= 3 and a[0] == "save":
        from . import project
        man = project.save_project(a[1], a[2])
        print("project saved: %s (%d files)" % (a[2] if a[2].lower().endswith(".gbproj") else a[2] + ".gbproj", man["files"]))
    elif len(a) >= 2 and a[0] == "open":
        from . import project
        print("module unpacked into", project.open_project(a[1], a[2] if len(a) > 2 else None))
    elif len(a) >= 2 and a[0] == "snapshot":
        from . import project
        print("snapshot:", project.snapshot(a[1], a[2] if len(a) > 2 else "snapshot")["name"])
    elif len(a) >= 2 and a[0] == "snapshots":
        from . import project
        for sn in project.list_snapshots(a[1]):
            print("%-48s %s %-5s %s" % (sn["name"], sn.get("saved", ""), "auto" if sn["auto"] else "", sn.get("label", "")))
    elif len(a) >= 3 and a[0] == "restore":
        from . import project
        project.restore_snapshot(a[1], a[2])
        print("module restored to", a[2])
    elif len(a) >= 2 and a[0] == "verify":
        with tempfile.TemporaryDirectory() as t:
            m = unpack(a[1], os.path.join(t, "m"), log=lambda *x: None)
            out = m.build(None, log=lambda *x: None).to_bytes()
            same = out == open(a[1], "rb").read()
            print("byte-identical rebuild:", same)
            return 0 if same else 1
    elif len(a) >= 3 and a[0] == "new":
        from .newmod import new_adventure
        rest = [x for x in a[3:] if not x.startswith("--")]
        new_adventure(a[1], a[2], rest[0] if rest else "NEW ADVENTURE", "--keep-events" not in a)
        print("new module in", a[2])
    elif len(a) >= 2 and a[0] == "apply":
        from .design import Design
        m = Module(a[1])
        d = Design(m)
        for lv in a[2:] or sorted(d.levels(), key=int):
            d.apply(int(lv))
    elif len(a) >= 5 and a[0] == "import":
        from .newmod import import_chunk
        slot = import_chunk(a[1], a[2], int(a[3]), Module(a[4]), int(a[5]) if len(a) > 5 else None)
        print("imported into %s slot %d" % (a[2], slot))
    elif len(a) >= 2 and a[0] == "unused":
        from .newmod import unreferenced
        for k, v in unreferenced(Module(a[1])).items():
            print("%-8s %s" % (k, v))
    elif len(a) >= 4 and a[0] == "frua" and a[1] == "adventure":
        from . import fruaimport
        if len(a) < 6:
            print("frua adventure DESIGN.DSN FRUA_DIR ENGINE.crt OUT_DIR"); return 1
        print(fruaimport.describe_plan(fruaimport.plan_adventure(a[2], a[3])))
        m, imp = fruaimport.import_adventure(a[2], a[3], a[4], a[5])
        print(open(os.path.join(a[5], "import_report.txt")).read())
    elif len(a) >= 3 and a[0] == "frua" and a[1] == "plan":
        from . import fruaimport
        print(fruaimport.describe_plan(fruaimport.plan_adventure(a[2], a[3] if len(a) > 3 else a[2])))
    elif len(a) >= 2 and a[0] == "names":
        from . import varnames
        m = Module(a[1])
        if "--clear" in a:
            varnames.clear(m)
            print("generated names removed")
        elif "--list" in a:
            d = m.names_data()
            desc = d.get("_desc", {})
            for k, v in sorted((k, v) for k, v in d.items() if not k.startswith("_")):
                print("$%s  %-24s %s" % (k, v, desc.get(k, "")))
            for cid, sc in sorted(d.get("_scripts", {}).items(), key=lambda x: int(x[0])):
                for k, v in sorted(sc.get("vars", {}).items()):
                    print("ECL %-3s $%s  %s" % (cid, k, v))
                for k, v in sorted(sc.get("labels", {}).items()):
                    print("ECL %-3s %s:  (routine at $%s)" % (cid, v, k))
        else:
            varnames.apply(m, refresh="--keep" not in a)
    elif len(a) >= 4 and a[0] == "rename":
        import re as _re
        m = Module(a[1])
        mm = _re.fullmatch(r"(?:var_|\$)?([0-9A-Fa-f]{4})", a[2])
        script = int(a[4]) if len(a) > 4 and a[4].isdigit() else None
        if mm:
            addr = int(mm.group(1), 16)
        else:
            names = m.ecl_names(script)
            addr = next((int(k, 16) for k, v in names.items() if v == a[2]), None)
            if addr is None:
                print("no variable called", a[2]); return 1
        note = a[5] if len(a) > 5 else (a[4] if len(a) > 4 and not a[4].isdigit() else None)
        m.rename_variable(addr, "" if a[3] in ("-", '""') else a[3], script, note)
        print("$%04X is now %s" % (addr, a[3]))
    elif len(a) >= 3 and a[0] == "image":
        from . import c64img
        c64img.save_image(c64img.load_image(a[1]), a[2])
        print("wrote", a[2])
    elif len(a) >= 5 and a[0] == "map":
        from . import mapio
        from .formats import GeoMap
        m = Module(a[2])
        ch = m.chunk_by_id("GEOXX", int(a[3]))
        if a[1] == "export":
            mapio.export_map(GeoMap(m.read_chunk_raw("GEOXX", ch)), a[4])
        else:
            g = mapio.import_map(a[4], GeoMap(m.read_chunk_raw("GEOXX", ch)))
            m.write_chunk_raw("GEOXX", ch, g.to_bytes())
        print("done")
    elif len(a) >= 5 and a[0] == "overworld":
        from .overworld import Overworld
        ow = Overworld(Module(a[2]), int(a[3]))
        if a[1] == "export":
            ow.export(a[4])
        else:
            ow.load(a[4])
            print("script now %d bytes" % ow.save())
    elif len(a) >= 4 and a[0] == "bestiary":
        from . import bestiary
        m = Module(a[2])
        print(bestiary.export(m, a[3]) if a[1] == "export" else bestiary.import_(m, a[3]))
    elif len(a) >= 4 and a[0] == "wallset":
        from .newmod import export_wallset, import_wallset
        m = Module(a[2])
        if a[1] == "export":
            print(export_wallset(m, int(a[3]), a[4]))
        else:
            print("imported as wall set", import_wallset(m, a[3]))
    elif len(a) >= 3 and a[0] == "frua":
        from . import frua
        if a[1] == "export":
            frua.Design(a[2], a[4] if len(a) > 4 else None).export(a[3])
        elif a[1] == "images":
            os.makedirs(a[3], exist_ok=True)
            for i, im in frua.tlb_images(open(a[2], "rb").read()):
                im.save(os.path.join(a[3], "%s_%s.png" % (os.path.splitext(os.path.basename(a[2]))[0], i)))
        elif a[1] == "import":
            m = Module(a[4])
            geo = {c["id"] for c in m.container("GEOXX")["chunks"]}
            slot = int(a[5]) if len(a) > 5 else m.free_slots("ECLXX")[0]
            donor = int(a[6]) if len(a) > 6 else next(c["id"] for c in m.container("ECLXX")["chunks"] if c["id"] in geo and c["id"] > 3)
            frua.import_level(frua.Design(a[2]), int(a[3]), m, slot, donor)
            from .design import Design
            print("script %d bytes (largest original %d)" % Design(m).apply(slot)[1:])
        elif a[1] == "monsters":
            m = Module(a[3])
            stock = frua.stock_monsters(a[2])
            ids = [int(x) for x in a[5:]] or sorted(stock)
            frua.import_monsters({i: stock[i] for i in ids if i in stock}, m, int(a[4]))
        else:
            print(__doc__); return 2
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
