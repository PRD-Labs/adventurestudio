"""
Adventure module = a folder of modern files, unpacked from (and buildable back into) an
EasyFlash Gold Box cartridge.

    module.json            layout: directory, containers, slot tables, headers
    maps/geo_NN.json       16x16 levels (walls / doors / square bytes)   + .png preview
    events/ecl_NN.c        event scripts as C-like source (ECL-C); names.json names variables
    monsters/mon_NN.json   monster records (decoded fields + raw bytes)
    items/items.json       item list, item_words.json name words, item_types.json
    icons/compic_NN.json   combat icons (2-bit pixels + cell colours)    + .png preview
    resources/picxx_NN.*   pictures: .bin (exact data) + .png preview (+ .gif if animated)
    resources/spritexx_NN.* monster sprites: .bin + .png preview
    resources/headxx/bodyxx portraits, walldefxx (3D view sheet of every wall type),
              CHARSET/SECSET/TITLEPG/SPR_TP ...: .bin + .png preview
    resources/*.bin        everything else, decompressed (walls, music, code ...)
    boot/, flash/          verbatim boot bank and save-game banks
    .cache/                original compressed bytes, reused when content is unchanged
"""
import hashlib
import json
import os
import shutil

from . import rom
from .eclc import decompile as ecl_decompile, compile_source as ecl_compile
from .formats import (GeoMap, monster_decode, monster_encode, item_decode, item_encode, ItemWords,
                      CombatIcon, ecl_disassemble, ecl_assemble, ecl_pick_dialect)

FORMAT = "goldbox-ef-module/1"
SAVE_REGION = 40 * rom.BANK_SIZE     # data must end before bank 40 (save slots live at 40/48/56)

CONTAINER_KIND = {"ECLXX": ("events", "ecl", ".asm"), "GEOXX": ("maps", "geo", ".json"),
                  "MONXX": ("monsters", "mon", ".json"), "COMPICXX": ("icons", "compic", ".json"),
                  "ITEMFILEXX": ("items", "itemfile", ".json"), "ITEMXX": ("items", "itemlist", ".json")}
ITEM_CONTAINERS = ("ITEMFILEXX", "ITEMXX")


def _sha(b):
    return hashlib.sha1(b).hexdigest()


def _wjson(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)


def _rjson(path):
    with open(path) as f:
        return json.load(f)


class Module:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.meta = _rjson(self.p("module.json"))

    def p(self, *a):
        return os.path.join(self.root, *a)

    # ------------------------------------------------------------------ container helpers
    def container(self, name):
        return self.meta["containers"][name]

    def chunk_path(self, cname, chunk):
        folder, prefix, ext = CONTAINER_KIND.get(cname, ("resources", cname.lower(), ".bin"))
        if cname == "ECLXX" and self.meta.get("ecl_format") == "c":
            ext = ".c"
        return self.p(folder, "%s_%02d%s" % (prefix, chunk["id"], ext))

    # ------------------------------------------------------------------ event script names / formats
    def names_data(self):
        """events/names.json as stored: hex address -> name, plus '_desc' (notes), '_auto' (generated
        names that 'names' may refresh) and '_scripts' {id: {vars, labels, auto}} for names that only
        hold inside one script (scratch variables, subroutines)."""
        path = self.p("events", "names.json")
        if os.path.exists(path):
            try:
                return _rjson(path)
            except ValueError:
                pass
        return {}

    def save_names_data(self, data):
        os.makedirs(self.p("events"), exist_ok=True)
        out = {"_note": "variable names used in the .c event scripts: hex address -> name"}
        for k in ("_desc", "_auto", "_scripts"):
            if data.get(k):
                out[k] = data[k]
        out.update({k.upper(): v for k, v in sorted(data.items()) if not k.startswith("_")})
        _wjson(self.p("events", "names.json"), out)

    def ecl_names(self, cid=None):
        """Variable names for script cid (global names, overridden by that script's own)."""
        data = self.names_data()
        names = {k.upper(): v for k, v in data.items() if not k.startswith("_")}
        if cid is not None:
            loc = data.get("_scripts", {}).get(str(cid), {}).get("vars", {})
            taken = {k for k, v in names.items() if v in loc.values()}
            for k in taken:
                names.pop(k)
            names.update({k.upper(): v for k, v in loc.items()})
        return names

    def ecl_labels(self, cid):
        """Names of labels / subroutines inside script cid: hex address -> name."""
        return {k.upper(): v for k, v in
                self.names_data().get("_scripts", {}).get(str(cid), {}).get("labels", {}).items()}

    def ecl_legend(self):
        return {int(k, 16): v for k, v in self.names_data().get("_desc", {}).items()}

    def save_ecl_names(self, names):
        data = self.names_data()
        for k in [k for k in data if not k.startswith("_")]:
            del data[k]
        data.update({k.upper(): v for k, v in names.items()})
        self.save_names_data(data)

    def ecl_decompile_chunk(self, raw, cid):
        dia, base = self.ecl_args()
        names = dict(self.ecl_names(cid))
        names.update(self.ecl_labels(cid))
        legend = self.ecl_legend()
        for k in self.names_data().get("_scripts", {}).get(str(cid), {}).get("vars", {}):
            a = int(k, 16)
            legend[a] = "(this script) " + legend.get(a, "scratch value")
        return ecl_decompile(raw, dia, base, names, title="ECL %d" % cid, legend=legend)

    def _name_maps(self, cid):
        """name -> plain spelling (var_XXXX / the decompiler's label) for script cid."""
        import re as _re
        to_plain = {v: "var_" + k for k, v in self.ecl_names(cid).items()}
        labels = self.ecl_labels(cid)
        if labels:
            ch = self.chunk_by_id("ECLXX", cid)
            dia, base = self.ecl_args()
            plain = ecl_decompile(self.read_chunk_raw("ECLXX", ch), dia, base, {})
            for k, v in labels.items():
                m = _re.search(r"\b((?:sub|L|tbl|dat)_%s)\b" % k, plain)
                if m:
                    to_plain[v] = m.group(1)
        return to_plain

    @staticmethod
    def _swap_ids(text, table):
        import re as _re
        if not table:
            return text
        tok = _re.compile(r'("(?:[^"\\\n]|\\.)*")|(//[^\n]*)|(/\*.*?\*/)|(@?[A-Za-z_][A-Za-z0-9_]*)', _re.S)

        def rep(m):
            if m.group(4) and m.group(4) in table:
                return table[m.group(4)]
            return m.group(0)
        return tok.sub(rep, text)

    def ecl_plain(self, text, cid):
        """Script text with every name spelled var_XXXX / sub_XXXX (for tools that parse scripts)."""
        return self._swap_ids(text, self._name_maps(cid))

    def ecl_named(self, text, cid):
        """The reverse of ecl_plain: put the names back (comments and strings untouched)."""
        return self._swap_ids(text, {v: k for k, v in self._name_maps(cid).items()})

    def ecl_source(self, cid):
        """Stored .c text of script cid, in plain spelling."""
        ch = self.chunk_by_id("ECLXX", cid)
        return self.ecl_plain(open(self.chunk_path("ECLXX", ch)).read(), cid)

    def rewrite_events(self, names_data):
        """Store new names and re-render every .c script with them; each must compile to the same bytes."""
        if self.meta.get("ecl_format") != "c":
            raise ValueError("convert the event scripts to C first")
        codes = [(ch, self.read_chunk_raw("ECLXX", ch)) for ch in self.container("ECLXX")["chunks"]]
        old = self.names_data()
        self.save_names_data(names_data)
        try:
            for ch, code in codes:
                self.write_chunk_raw("ECLXX", ch, code)
                if self.read_chunk_raw("ECLXX", ch) != code:
                    raise ValueError("script %d does not compile back with the new names" % ch["id"])
        except Exception:
            self.save_names_data(old)
            for ch, code in codes:
                self.write_chunk_raw("ECLXX", ch, code)
            raise

    def ecl_args(self):
        return self.meta.get("ecl_dialect", "krynn"), self.meta.get("ecl_base", 0x8000)

    def rename_variable(self, addr, new_name, script=None, note=None):
        """Give game variable $addr a name in every event script (or only in script `script`).
        An empty name removes it.  note: optional description shown in the script headers."""
        import re as _re
        if new_name and not _re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", new_name):
            raise ValueError("names are letters, digits and _ and must not start with a digit")
        from .varnames import RESERVED
        if new_name and new_name.lower() in RESERVED:
            raise ValueError("%s is a command or keyword of the script language" % new_name)
        data = self.names_data()
        key = "%04X" % addr
        if script is None:
            table = data
            others = self.ecl_names()
        else:
            sc = data.setdefault("_scripts", {}).setdefault(str(script), {})
            table = sc.setdefault("vars", {})
            others = self.ecl_names(script)
        if new_name:
            if new_name in others.values() and others.get(key) != new_name:
                raise ValueError("%s is already used for another variable" % new_name)
            table[key] = new_name
        else:
            table.pop(key, None)
            if script is not None:   # fall back to the global name: drop a local name hiding it
                pass
        for auto in (data.get("_auto", []),) + ((data["_scripts"][str(script)].get("auto", []),) if script is not None else ()):
            if key in auto:
                auto.remove(key)
        if note is not None:
            if note:
                data.setdefault("_desc", {})[key] = note
            else:
                data.get("_desc", {}).pop(key, None)
        self.rewrite_events(data)

    def convert_events_to_c(self):
        if self.meta.get("ecl_format") == "c":
            return
        codes = [(ch, self.read_chunk_raw("ECLXX", ch)) for ch in self.container("ECLXX")["chunks"]]
        old = [self.chunk_path("ECLXX", ch) for ch, _ in codes]
        self.meta["ecl_format"] = "c"
        for ch, code in codes:
            self.write_chunk_raw("ECLXX", ch, code)
            if self.read_chunk_raw("ECLXX", ch) != code:
                raise ValueError("script %d did not convert exactly" % ch["id"])
        for p in old:
            if os.path.exists(p):
                os.rename(p, p + ".old")
        self.save_meta()

    def slots_for(self, cname, k):
        return [i for i, c in enumerate(self.container(cname)["index_map"]) if c == k]

    def free_slots(self, cname):
        """Slot numbers that only alias another sub-file (usable for new content)."""
        c = self.container(cname)
        owners = {ch["id"] for ch in c["chunks"]}
        return [i for i in range(len(c["index_map"])) if i not in owners]

    def grow_container(self, cname, extra=1):
        """Add slot numbers at the end of a container (they start as aliases of its last entry).
        The original games never ask for these numbers; your own events and level files can.
        Untested on hardware whether every engine accepts numbers past the original count."""
        c = self.container(cname)
        last = c["index_map"][-1]
        c["index_map"] += [last] * int(extra)
        c.setdefault("original_slots", len(c["index_map"]) - int(extra))
        self.save_meta()
        return list(range(len(c["index_map"]) - int(extra), len(c["index_map"])))

    def add_chunk(self, cname, slot, raw, header="4000"):
        c = self.container(cname)
        if slot in {ch["id"] for ch in c["chunks"]}:
            raise ValueError("slot %d already holds its own data" % slot)
        chunk = {"id": slot, "header": header}
        c["chunks"].append(chunk)
        old = c["index_map"][slot]
        k = len(c["chunks"]) - 1
        # this slot and following aliases of the same old chunk now point at the new chunk
        i = slot
        while i < len(c["index_map"]) and c["index_map"][i] == old and (i == slot or i not in {ch["id"] for ch in c["chunks"]}):
            c["index_map"][i] = k
            i += 1
        self.write_chunk_raw(cname, chunk, raw)
        self.save_meta()
        return chunk

    def remove_chunk(self, cname, slot):
        c = self.container(cname)
        idx = [k for k, ch in enumerate(c["chunks"]) if ch["id"] == slot]
        if not idx:
            return
        k = idx[0]
        if len(c["chunks"]) == 1:
            raise ValueError("a container must keep at least one entry")
        prev = c["index_map"][slot - 1] if slot > 0 else None
        if prev is None or prev == k:
            prev = next(j for j in range(len(c["chunks"])) if j != k)
        c["index_map"] = [prev if x == k else x for x in c["index_map"]]
        p = self.chunk_path(cname, c["chunks"][k])
        del c["chunks"][k]
        c["index_map"] = [x - 1 if x > k else x for x in c["index_map"]]
        for f in (p, os.path.splitext(p)[0] + ".png"):
            if os.path.exists(f):
                os.remove(f)
        self.save_meta()

    # ------------------------------------------------------------------ chunk <-> raw bytes
    def read_chunk_raw(self, cname, chunk):
        path = self.chunk_path(cname, chunk)
        if chunk.get("raw_fallback"):
            return open(os.path.splitext(path)[0] + ".raw.bin", "rb").read()
        if cname == "ECLXX":
            if path.endswith(".c"):
                dia, base = self.ecl_args()
                return ecl_compile(open(path).read(), dia, base, self.ecl_names(chunk["id"]))
            return ecl_assemble(open(path).read(), self.meta.get("ecl_dialect", "krynn"), self.meta.get("ecl_base", 0x8000))
        if cname == "GEOXX":
            return GeoMap.from_json(_rjson(path)).to_bytes()
        if cname == "MONXX":
            j = _rjson(path)
            return monster_encode(j["fields"], bytes.fromhex(j["raw_hex"]), self.meta.get("monster_layout", self.meta.get("ecl_dialect")))
        if cname == "COMPICXX":
            return CombatIcon.from_json(_rjson(path)).to_bytes()
        if cname in ITEM_CONTAINERS:
            j = _rjson(path)
            return b"".join(item_encode(it) for it in j["items"]) + bytes.fromhex(j.get("tail_hex", ""))
        return open(path, "rb").read()

    def write_chunk_raw(self, cname, chunk, raw):
        path = self.chunk_path(cname, chunk)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if cname == "ECLXX":
            if path.endswith(".c"):
                dia, base = self.ecl_args()
                open(path, "w").write(self.ecl_decompile_chunk(raw, chunk["id"]))
            else:
                open(path, "w").write(ecl_disassemble(raw, "ECL %d" % chunk["id"], self.meta.get("ecl_dialect", "krynn"), self.meta.get("ecl_base", 0x8000)))
        elif cname == "GEOXX":
            g = GeoMap(raw)
            _wjson(path, g.to_json())
            render_map_png(g, os.path.splitext(path)[0] + ".png")
        elif cname == "MONXX":
            _wjson(path, {"fields": monster_decode(raw, self.meta.get("monster_layout", self.meta.get("ecl_dialect"))), "raw_hex": raw.hex()})
        elif cname == "COMPICXX":
            ic = CombatIcon(raw)
            _wjson(path, ic.to_json())
            ic.render(0, scale=2).save(os.path.splitext(path)[0] + ".png")
        elif cname in ITEM_CONTAINERS:
            n = len(raw) // 16
            _wjson(path, {"items": [item_decode(raw[i * 16:i * 16 + 16]) for i in range(n)],
                          "tail_hex": raw[n * 16:].hex()})
        else:
            open(path, "wb").write(raw)

    # ------------------------------------------------------------------ plain files
    def file_path(self, ent):
        n = ent["name"]
        if n == "ITEMNAMES" and ent.get("kind_note") == "raw":
            return self.p("resources", "ITEMNAMES.bin")
        if n == "ITEMNAMES":
            return self.p("items", "item_words.json")
        if n == "ITEMS":
            return self.p("items", "item_types.json")
        return self.p("resources", n.replace(".", "_") + ".bin")

    def read_file_raw(self, ent):
        path = self.file_path(ent)
        if ent["name"] == "ITEMNAMES" and ent.get("kind_note") != "raw":
            return ItemWords.from_json(_rjson(path)).to_bytes()
        if ent["name"] == "ITEMS":
            return b"".join(bytes.fromhex(r) for r in _rjson(path)["rows"])
        return open(path, "rb").read()

    def write_file_raw(self, ent, raw):
        path = self.file_path(ent)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if ent["name"] == "ITEMNAMES":
            try:
                w = ItemWords(raw)
                ok = w.to_bytes() == raw and sum(1 for x in w.words if x) > 16
            except Exception:
                ok = False
            if ok:
                _wjson(path, w.to_json())
            else:          # unknown layout: keep it as a plain resource
                ent["kind_note"] = "raw"
                path = self.p("resources", "ITEMNAMES.bin")
                open(path, "wb").write(raw)
        elif ent["name"] == "ITEMS":
            _wjson(path, {"note": "item type table, 16 bytes per type (hands, damage dice, range ...)",
                          "rows": [raw[i:i + 16].hex() for i in range(0, len(raw), 16)]})
        else:
            open(path, "wb").write(raw)

    # ------------------------------------------------------------------ graphics
    def font(self):
        for e in self.meta["directory"]:
            if e["name"] == "CHARSET":
                try:
                    return self.read_file_raw(e)
                except OSError:
                    return None
        return None

    def graphic(self, cname, chunk):
        from .graphics import load_picture, load_sprites, WallArt, CharSet
        raw = self.read_chunk_raw(cname, chunk)
        if cname in ("PICXX", "HEADXX", "BODYXX"):
            return load_picture(raw, self.font())
        if cname == "SPRITEXX":
            return load_sprites(raw)
        if cname == "WALLDEFXX":
            ws = self.chunk_by_id("WALLSETXX", chunk["id"])
            if ws is None:
                return None
            return WallArt(raw, self.read_chunk_raw("WALLSETXX", ws), self.font(), self.file_bytes("SECSET02"))
        if cname == "WALLSETXX":
            return CharSet(raw, mc=True, first_code=0x40 if len(raw) >= 1536 else 0x6A)
        return None

    def chunk_by_id(self, cname, cid):
        if cname not in self.meta["containers"]:
            return None
        return next((c for c in self.container(cname)["chunks"] if c["id"] == cid), None)

    def file_bytes(self, name):
        e = next((e for e in self.meta["directory"] if e["name"] == name and e["kind"] in ("rle", "raw")), None)
        if e is None:
            return None
        try:
            return self.read_file_raw(e)
        except OSError:
            return None

    ART_FILES = ("CHARSET", "SECSET", "SQRPACI", "FSDEF", "SPR.TP", "TITLEPG")

    def art_files(self):
        return [e["name"] for e in self.meta["directory"] if e["kind"] in ("rle", "raw")
                and e["name"].startswith(self.ART_FILES)]

    def file_graphic(self, name):
        from .graphics import CharSet, PlainSprites, TitlePage
        raw = self.file_bytes(name)
        if raw is None:
            return None
        if name == "TITLEPG":
            return TitlePage(raw)
        if name == "SPR.TP":
            return PlainSprites(raw)
        if len(raw) < 8:
            return None
        return CharSet(raw, mc=not name.startswith(("CHARSET", "FSDEF")))

    def save_file_graphic(self, name, g):
        e = self.entry(name)
        self.write_file_raw(e, g.to_bytes())
        try:
            g.render(0, scale=2).save(self.p("resources", name.replace(".", "_") + ".png"))
        except Exception:
            pass

    def save_graphic(self, cname, chunk, g):
        if getattr(g, "kind", "") == "walls":
            self.write_chunk_raw("WALLDEFXX", chunk, g.walldef_bytes())
            ws = self.chunk_by_id("WALLSETXX", chunk["id"])
            self.write_chunk_raw("WALLSETXX", ws, g.wallset_bytes())
            if g.shared_changed and g.shared is not None:
                self.write_file_raw(self.entry("SECSET02"), bytes(g.shared))
                g.shared_changed = False
        else:
            self.write_chunk_raw(cname, chunk, g.to_bytes())
        self.write_preview(cname, chunk, g)

    def write_preview(self, cname, chunk, g=None):
        g = g or self.graphic(cname, chunk)
        if g is None:
            return
        base = os.path.splitext(self.chunk_path(cname, chunk))[0]
        if getattr(g, "kind", "") == "walls":
            from PIL import Image
            n = g.frame_count
            sheet = Image.new("RGB", (n * 92, 88), (30, 30, 50))
            for t in range(n):
                sheet.paste(g.render(t), (t * 92, 0))
            sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(base + ".png")
            return
        g.render(0, scale=2).save(base + ".png")
        if getattr(g, "kind", "") == "event" and len(g.frames) > 1:
            g.save_gif(base + ".gif")

    def write_all_previews(self):
        for cname in ("PICXX", "SPRITEXX", "HEADXX", "BODYXX", "WALLDEFXX"):
            if cname in self.meta["containers"]:
                for ch in self.container(cname)["chunks"]:
                    try:
                        self.write_preview(cname, ch)
                    except Exception:
                        pass
        for name in self.art_files():
            try:
                g = self.file_graphic(name)
                if g is not None:
                    g.render(0, scale=2).save(self.p("resources", name.replace(".", "_") + ".png"))
            except Exception:
                pass

    def entry(self, name):
        return next(e for e in self.meta["directory"] if e["name"] == name)

    def save_meta(self):
        _wjson(self.p("module.json"), self.meta)

    # ------------------------------------------------------------------ compression w/ cache
    def _pack(self, key, raw, header_hex):
        cdir = self.p(".cache")
        cp = os.path.join(cdir, key + ".bin")
        sp = os.path.join(cdir, key + ".sha")
        if os.path.exists(cp) and os.path.exists(sp) and open(sp).read().strip() == _sha(raw):
            return open(cp, "rb").read()
        return rom.rle_encode(raw, bytes.fromhex(header_hex))

    # ------------------------------------------------------------------ build
    def build(self, out_path=None, log=print):
        base = rom.Cartridge()
        base.name = self.meta.get("crt_name", "EasyFlash").encode("latin1")
        base.flash[0:0x2000] = open(self.p("boot", "bank00_roml.bin"), "rb").read()
        base.flash[0x2000:0x4000] = open(self.p("boot", "bank00_romh.bin"), "rb").read()
        base.present |= {(0, 0), (0, 1)}
        for fb in self.meta["fixed_banks"]:
            b, half = fb["bank"], fb["half"]
            o = b * rom.BANK_SIZE + half * 0x2000
            base.flash[o:o + 0x2000] = open(self.p(fb["file"]), "rb").read()
            base.present.add((b, half))
        pos = self.meta.get("data_start", rom.BANK_SIZE)
        entries = []
        report = []
        for ent in self.meta["directory"]:
            e = rom.DirEntry.from_json(ent)
            kind = ent["kind"]
            if kind in ("slot", "blank"):
                entries.append(e)
                continue
            if kind == "container":
                c = self.container(ent["name"])
                blobs = []
                for ch in c["chunks"]:
                    raw = self.read_chunk_raw(ent["name"], ch)
                    blobs.append(self._pack("%s_%d" % (ent["name"], ch["id"]), raw, ch["header"]))
                payload = rom.join_container(c["index_map"], blobs, pos)
            elif kind == "rle":
                raw = self.read_file_raw(ent)
                payload = self._pack(ent["name"], raw, ent["header"])
            else:  # raw file (PRG etc.)
                payload = open(self.file_path(ent), "rb").read()
            limit = self.meta.get("data_limit", SAVE_REGION)
            if pos + len(payload) > limit:
                raise ValueError("module too large: %s ends at $%X, limit $%X (first save bank %d)" % (ent["name"], pos + len(payload), limit, limit // rom.BANK_SIZE))
            base.flash[pos:pos + len(payload)] = payload
            base.mark_used(pos, pos + len(payload))
            e.bank, e.offset, e.size = pos // rom.BANK_SIZE, pos % rom.BANK_SIZE, len(payload)
            entries.append(e)
            report.append((ent["name"], pos, len(payload)))
            pos += len(payload)
        rom.write_directory(base, entries, clear_to=self.meta.get("dir_clear", 0))
        self.last_build_end = pos
        log("data ends at bank %d offset $%04X  (%d bytes free before save banks)" % (pos // rom.BANK_SIZE, pos % rom.BANK_SIZE, self.meta.get("data_limit", SAVE_REGION) - pos))
        if out_path:
            base.save(out_path)
            log("wrote " + out_path)
        return base

    def usage(self):
        """Quick size estimate without writing anything."""
        try:
            self.build(None, log=lambda *a: None)
            return self.last_build_end, self.meta.get("data_limit", SAVE_REGION)
        except Exception as ex:
            return None, str(ex)


# ====================================================================== unpack
def unpack(crt_path, out_dir, log=print, title=None):
    cart = rom.Cartridge.load(crt_path)
    ents = rom.read_directory(cart)
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise FileExistsError(out_dir + " is not empty")
    os.makedirs(out_dir, exist_ok=True)
    for d in ("boot", "flash", ".cache", "resources", "maps", "events", "monsters", "items", "icons"):
        os.makedirs(os.path.join(out_dir, d), exist_ok=True)
    open(os.path.join(out_dir, "boot", "bank00_roml.bin"), "wb").write(cart.flash[0:0x2000])
    romh = bytearray(cart.flash[0x2000:0x4000])
    dir_len = len(ents) * rom.DIR_ENTRY
    romh[:dir_len] = b"\xff" * dir_len
    open(os.path.join(out_dir, "boot", "bank00_romh.bin"), "wb").write(romh)

    meta = {"format": FORMAT, "title": title or os.path.splitext(os.path.basename(crt_path))[0],
            "crt_name": cart.name.decode("latin1"), "source": os.path.basename(crt_path),
            "dir_clear": dir_len, "directory": [], "containers": {}, "fixed_banks": []}
    m = Module.__new__(Module)
    m.root, m.meta = os.path.abspath(out_dir), meta
    cache = os.path.join(out_dir, ".cache")
    for e in ents:
        if e.name == "ECLXX":
            _, ch = rom.split_container(bytes(cart.flash[e.linear:e.linear + e.size]), e.linear)
            scripts = [rom.rle_decode(c)[0] for c in ch]
            meta["ecl_dialect"], meta["ecl_base"] = ecl_pick_dialect(scripts)
            meta["ecl_max"] = max(len(x) for x in scripts)
            meta["ecl_format"] = "c"
            log("  ECL dialect: %s, loads at $%04X" % (meta["ecl_dialect"], meta["ecl_base"]))
        if e.name == "MONXX":
            _, ch = rom.split_container(bytes(cart.flash[e.linear:e.linear + e.size]), e.linear)
            sizes = [len(rom.rle_decode(c)[0]) for c in ch]
            if sum(1 for z in sizes if z == 480) < len(sizes) / 2:
                meta["monster_layout"] = "buck"
                log("  monster records: %s bytes -> name-only layout" % sorted(set(sizes)))
    data_start = None
    fixed = set()
    for e in ents:
        j = e.to_json()
        blob = bytes(cart.flash[e.linear:e.linear + e.size])
        if e.type & 0x80:
            j["kind"] = "slot" if e.name else "blank"
            if not e.name:
                meta["directory"].append(j)
                continue
            fixed.add(e.bank)
            meta["directory"].append(j)
            continue
        if data_start is None:
            data_start = e.linear
        if e.name.endswith("XX"):
            j["kind"] = "container"
            index_map, chunks = rom.split_container(blob, e.linear)
            c = {"index_map": index_map, "chunks": []}
            meta["containers"][e.name] = c
            for k, cb in enumerate(chunks):
                cid = index_map.index(k)
                raw, hdr, esc, used = rom.rle_decode(cb)
                ch = {"id": cid, "header": hdr.hex()}
                c["chunks"].append(ch)
                key = "%s_%d" % (e.name, cid)
                open(os.path.join(cache, key + ".bin"), "wb").write(cb)
                open(os.path.join(cache, key + ".sha"), "w").write(_sha(raw))
                m.write_chunk_raw(e.name, ch, raw)
                # sanity: the editable form must reproduce the bytes
                back = m.read_chunk_raw(e.name, ch)
                if back != raw:
                    log("  ! %s #%d: editable form differs, storing raw copy" % (e.name, cid))
                    ch["raw_fallback"] = True
                    open(os.path.splitext(m.chunk_path(e.name, ch))[0] + ".raw.bin", "wb").write(raw)
            log("  %-12s %3d sub-files in %3d slots" % (e.name, len(chunks), len(index_map)))
        elif rom.is_rle(blob):
            raw, hdr, esc, used = rom.rle_decode(blob)
            j["kind"], j["header"] = "rle", hdr.hex()
            open(os.path.join(cache, e.name + ".bin"), "wb").write(blob)
            open(os.path.join(cache, e.name + ".sha"), "w").write(_sha(raw))
            m.write_file_raw(j, raw)
            log("  %-12s %6d bytes" % (e.name, len(raw)))
        else:
            j["kind"] = "raw"
            m.write_file_raw(j, blob)
            log("  %-12s %6d bytes (stored as-is)" % (e.name, len(blob)))
        meta["directory"].append(j)
    first_slot = min(fixed) if fixed else 40
    meta["data_limit"] = first_slot * rom.BANK_SIZE
    for b, half in sorted(h for h in cart.present if h[0] >= first_slot):
        f = "flash/bank%02d_%s.bin" % (b, "roml" if half == 0 else "romh")
        o = b * rom.BANK_SIZE + half * 0x2000
        open(os.path.join(out_dir, f), "wb").write(cart.flash[o:o + 0x2000])
        meta["fixed_banks"].append({"bank": b, "half": half, "file": f})
    meta["data_start"] = data_start or rom.BANK_SIZE
    _wjson(os.path.join(out_dir, "module.json"), meta)
    mod = Module(out_dir)
    mod.write_all_previews()
    return mod


# ====================================================================== previews
WALL_COLORS = ["#000000", "#c0c0c0", "#4fa3ff", "#ffd75f", "#ff7f50", "#7fff7f", "#ff5fd7", "#a0a0ff",
               "#ffffff", "#d0a060", "#60d0d0", "#d06060", "#90d090", "#c080ff", "#ffaf00", "#808080"]


def render_map_png(g, path, cell=24):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (16 * cell + 1, 16 * cell + 1), (10, 10, 40))
    dr = ImageDraw.Draw(im)
    for y in range(16):
        for x in range(16):
            x0, y0 = x * cell, y * cell
            sq = g.square[y][x]
            if sq & 0x80:
                dr.rectangle([x0 + 1, y0 + 1, x0 + cell - 1, y0 + cell - 1], fill=(30, 30, 80))
            for d, (a, b) in {"N": ((x0, y0), (x0 + cell, y0)), "S": ((x0, y0 + cell), (x0 + cell, y0 + cell)),
                              "W": ((x0, y0), (x0, y0 + cell)), "E": ((x0 + cell, y0), (x0 + cell, y0 + cell))}.items():
                w = g.walls[d][y][x]
                if w:
                    inset = 2
                    ax, ay, bx, by = a[0], a[1], b[0], b[1]
                    if d == "N": ay += inset; by += inset
                    if d == "S": ay -= inset; by -= inset
                    if d == "W": ax += inset; bx += inset
                    if d == "E": ax -= inset; bx -= inset
                    dr.line([ax, ay, bx, by], fill=WALL_COLORS[w], width=2)
                if g.doors[d][y][x]:
                    mx, my = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2
                    dr.rectangle([mx - 3, my - 3, mx + 3, my + 3], fill=(255, 200, 0))
    im.save(path)
