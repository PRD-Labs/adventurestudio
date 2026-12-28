"""
All monsters of a module as one table: export to CSV / JSON, edit in a spreadsheet, import back.

Columns: slot, then every decoded field of the game's monster layout.  On import:
  * a row whose slot holds a monster updates that monster's fields;
  * a row for a free slot creates a monster there, copied from the slot in column 'copy_of'
    (or from raw_hex in JSON exports) and then given the row's fields.
Blank cells leave a field as it is.
"""
import csv
import json

from .formats import monster_decode, monster_encode, monster_layout


def _engine(m):
    return m.meta.get("monster_layout", m.meta.get("ecl_dialect"))


def rows(m):
    out = []
    for ch in sorted(m.container("MONXX")["chunks"], key=lambda c: c["id"]):
        raw = m.read_chunk_raw("MONXX", ch)
        r = {"slot": ch["id"]}
        r.update(monster_decode(raw, _engine(m)))
        r["raw_hex"] = raw.hex()
        out.append(r)
    return out


def export(m, path):
    data = rows(m)
    if path.lower().endswith(".json"):
        json.dump({"format": "goldbox-bestiary/1", "layout": _engine(m), "monsters": data}, open(path, "w"), indent=1)
        return len(data)
    keys = ["slot", "copy_of"] + [f[2] for f in monster_layout(_engine(m))[0]]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in data:
            w.writerow(r)
    return len(data)


def import_(m, path):
    if path.lower().endswith(".json"):
        data = json.load(open(path))["monsters"]
    else:
        data = list(csv.DictReader(open(path, newline="")))
    eng = _engine(m)
    kinds = {f[2]: f[4] for f in monster_layout(eng)[0]}
    done, created = 0, 0
    for r in data:
        slot = int(r["slot"])
        fields = {}
        for k, kind in kinds.items():
            v = r.get(k)
            if v is None or v == "":
                continue
            fields[k] = v if kind == "str" else int(v)
        ch = m.chunk_by_id("MONXX", slot)
        if ch is None:
            if slot not in m.free_slots("MONXX"):
                raise ValueError("monster slot %d does not exist in this game" % slot)
            if r.get("raw_hex"):
                base = bytes.fromhex(r["raw_hex"])
            elif r.get("copy_of") not in (None, ""):
                src = m.chunk_by_id("MONXX", int(r["copy_of"]))
                if src is None:
                    raise ValueError("row %d: copy_of %s is not a monster" % (slot, r["copy_of"]))
                base = m.read_chunk_raw("MONXX", src)
            else:
                raise ValueError("row %d: a new monster needs copy_of (the monster to start from)" % slot)
            hdr = m.container("MONXX")["chunks"][0].get("header", "4000")
            ch = m.add_chunk("MONXX", slot, base, hdr)
            created += 1
        raw = m.read_chunk_raw("MONXX", ch)
        new = monster_encode(fields, raw, eng)
        if new != raw:
            m.write_chunk_raw("MONXX", ch, new)
            done += 1
    return done, created
