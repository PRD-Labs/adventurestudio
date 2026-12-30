"""
An adventure project: a folder of JSON files and PNG artwork.

    adventure.json   title, start, starting party, money (pence), list of maps, tile settings
    maps/*.json      one per map (dungeon: walls; overworld: tiles), its events and encounters
    monsters.json    items.json    spells.json
    art/font.png  art/walls/<set>/wall.png door.png  art/tiles/NN_name.png
    art/icons/*.png  art/pictures/*.png

Saving writes everything that changed (JSON and edited images) at once.  Every save keeps the
previous files in .backup/ (the last 10 saves), an autosave copy is kept in .autosave/ while
working, and a whole project can be packed into one .c64adv file.
"""
import copy
import datetime
import json
import os
import re
import shutil
import zipfile

from PIL import Image

FORMAT = "advstudio/1"
CLASSES = ["fighter", "priest", "mage", "thief"]
CLASS_LETTERS = "FPMT"                    # who may use an item, who casts a kind of magic


def class_letters(s):
    """An item's or kind of magic's classes, as letters (C, the old cleric, is P)."""
    return (s or "").upper().replace("C", "P")
# what a thing weighs (lb) when its maker hasn't said
DEFAULT_WEIGHT = {"thing": 1, "weapon": 5, "armour": 30, "shield": 10, "key": 0, "hidden": 0, "food": 2,
                  "book": 3, "scroll": 0, "light": 2}


def item_meals(it):
    """A food's meals, or ammunition's shots (at least 1); 0 for anything else."""
    if it.get("type") not in ("food", "ammo"):
        return 0
    try:
        return max(1, min(255, int(it.get("meals", 12 if it.get("type") == "ammo" else 1) or 1)))
    except ValueError:
        return 1


RATIONS = {"name": "Trail Rations", "type": "food", "damage": "", "hit": 0, "ac": 0, "value_d": 6,
           "weight": 7, "meals": 7, "classes": "FPMT"}


def item_weight(it):
    w = it.get("weight", "")
    if w in ("", None):
        return DEFAULT_WEIGHT.get(it.get("type", "thing"), 1)
    return max(0, min(255, int(round(float(w)))))


ITEM_TYPES = ["thing", "weapon", "armour", "shield", "key", "hidden", "food", "book", "scroll", "ammo", "light"]
FACINGS = ["N", "E", "S", "W"]
TRIGGERS = ["step", "search", "both"]


def slug(name):
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").lower() or "map"


def _wjson(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def new_dungeon(name, wallset="stone"):
    walls = [[0] * 16 for _ in range(16)]
    for i in range(16):                    # closed all round
        walls[0][i] |= 1
        walls[15][i] |= 1 << 4
        walls[i][0] |= 1 << 6
        walls[i][15] |= 1 << 2
    from .assets import DEFAULT_BACKDROP
    return {"name": name, "type": "dungeon", "width": 16, "height": 16, "wallset": wallset,
            "backdrop": DEFAULT_BACKDROP.get(wallset, ""), "walls": walls, "ceiling": 0, "floor": 1, "events": [],
            "encounters": {"chance": 0, "groups": []}}


def new_overworld(name, w=32, h=32, fill=1):
    return {"name": name, "type": "overworld", "width": w, "height": h,
            "tiles": [[fill] * w for _ in range(h)], "events": [],
            "encounters": {"chance": 0, "groups": []}}


class Project:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.images = {}          # relative path -> PIL image edited in memory
        self.dirty_images = set()
        self.dirty = False
        self.load()

    # ---------------------------------------------------------------- files
    def adventure_id(self):
        """This adventure's mark (8 hex digits), made once: taverns write it into the characters
        left in them, to tell their own characters from other adventures'."""
        if not self.doc.get("adventure_id"):
            import secrets
            self.doc["adventure_id"] = secrets.token_hex(4)
            if os.path.exists(self.p("adventure.json")):    # kept at once: it must never change
                d = json.load(open(self.p("adventure.json")))
                d["adventure_id"] = self.doc["adventure_id"]
                _wjson(self.p("adventure.json"), d)
        return self.doc["adventure_id"]

    def p(self, *a):
        return os.path.join(self.root, *a)

    def load(self):
        self.doc = json.load(open(self.p("adventure.json")))
        self.maps = {}
        for name in self.doc.get("maps", []):
            path = self.p("maps", slug(name) + ".json")
            if os.path.exists(path):
                self.maps[name] = json.load(open(path))
        self.monsters = json.load(open(self.p("monsters.json"))) if os.path.exists(self.p("monsters.json")) else []
        self.items = json.load(open(self.p("items.json"))) if os.path.exists(self.p("items.json")) else []
        self.spells = json.load(open(self.p("spells.json"))) if os.path.exists(self.p("spells.json")) else []
        self.dirty = False
        self.upgrade()

    def upgrade(self):
        """Projects from the first studio version: bring the art up to the Gold Box sizes."""
        from . import assets
        self.upgraded = []
        for m in self.monsters:                        # (the to-hit number's old name)
            if "thac0" in m:
                m.setdefault("to_hit", m.pop("thac0"))
                self.dirty = True
        if self.doc.get("gfx", 1) < 2:
            self.upgraded = assets.upgrade_project_art(self.root)
            for m in self.maps.values():
                if m.get("type") == "dungeon" and "backdrop" not in m:
                    m["backdrop"] = assets.DEFAULT_BACKDROP.get(m.get("wallset", "stone"), "")
            self.doc.setdefault("combat", {"floor": "floor", "obstacle": "rock"})
            self.doc["gfx"] = 2
        if self.doc.get("gfx", 1) < 3:
            self.upgraded += assets.refresh_default_art(self.root)
            self.doc["gfx"] = max(3, self.doc.get("gfx", 1))
            self.dirty = True
        if "magic" not in self.doc:
            # spells came in: the usual two kinds of magic and the starter spells
            from . import magic as MG
            self.doc["magic"] = [dict(k) for k in MG.DEFAULT_KINDS]
            if not self.spells:
                self.spells = [dict(s) for s in MG.DEFAULT_SPELLS]
            self.upgraded.append("magic: Arcane (mages) and Divine (priests), with %d spells" % len(self.spells))
            self.dirty = True
        if self.doc.get("books", 0) < 1:
            # spellbooks came in: one for each kind of magic, given to its casters
            from . import magic as MG
            MG.add_books(self.doc, self.items, self.spells)
            self.upgraded.append("spellbooks: each caster carries one (Edit items)")
            self.dirty = True
        if self.doc.get("food", 0) < 1:
            # food and hunger came in: older adventures get trail rations, one for each character
            self.doc.setdefault("time", {"start_hour": 8, "dungeon": 1, "overworld": 60})
            self.doc.setdefault("hunger", True)
            if not any(it.get("type") == "food" for it in self.items):
                self.items.append(dict(RATIONS))
                food = RATIONS["name"]
            else:
                food = next(it["name"] for it in self.items if it.get("type") == "food")
            if not any(n == food for n in self.doc.get("pack", [])):
                self.doc.setdefault("pack", [])
                self.doc["pack"] += [food] * max(1, len(self.doc.get("party", [])[:6]))
            self.doc["food"] = 1
            self.upgraded.append("food and hunger: %s added to the party's pack" % food)
            self.dirty = True
        if self.doc.get("money", 1) < 2:
            # pounds, shillings and pence: what was 'gold' is taken as shillings
            if "money_d" not in self.doc:
                self.doc["money_d"] = int(self.doc.pop("gold", 0) or 0) * 12
            for it in self.items:
                if "value_d" not in it:
                    it["value_d"] = int(it.pop("value", 0) or 0) * 12
            for sh in self.doc.get("shops", []):
                sh.setdefault("cash_d", 5 * 240)
                for w in sh.get("items", []):
                    if "price_d" not in w:
                        w["price_d"] = int(w.pop("price", 0) or 0) * 12
            self.doc["money"] = 2
            self.upgraded.append("money is now in pounds, shillings and pence (old gold pieces became shillings)")
            self.dirty = True
        if self.doc.get("names", 0) < 1:
            # the cleric became the priest (class letter P)
            n = 0
            for c in self.doc.get("party", []):
                if c.get("class") == "cleric":
                    c["class"] = "priest"
                    n += 1
            for it in self.items:
                if "C" in (it.get("classes") or "").upper():
                    it["classes"] = class_letters(it["classes"])
            for kd in self.doc.get("magic", []):
                kd["classes"] = class_letters(kd.get("classes"))
            # (the art is the author's: an icon called cleric keeps its name, and stays the
            #  priest's icon in taverns while the adventure has no icon called priest)
            if n:
                self.upgraded.append("the cleric is now the priest (items' and magic's class letter P)")
            self.doc["names"] = 1
            self.dirty = True

    def save(self):
        """Write everything; the previous version goes to .backup/."""
        self.backup()
        self.doc["maps"] = list(self.maps)
        self.doc["saved"] = datetime.datetime.now().isoformat(timespec="seconds")
        _wjson(self.p("adventure.json"), self.doc)
        keep = set()
        for name, m in self.maps.items():
            fn = slug(name) + ".json"
            keep.add(fn)
            _wjson(self.p("maps", fn), m)
        for f in os.listdir(self.p("maps")) if os.path.isdir(self.p("maps")) else []:
            if f.endswith(".json") and f not in keep:
                os.remove(self.p("maps", f))
        _wjson(self.p("monsters.json"), self.monsters)
        _wjson(self.p("items.json"), self.items)
        _wjson(self.p("spells.json"), self.spells)
        for rel in list(self.dirty_images):
            if rel not in self.images:              # (dropped before it was saved)
                continue
            path = self.p(*rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            self.images[rel].save(path)
        self.dirty_images.clear()
        self.dirty = False
        shutil.rmtree(self.p(".autosave"), ignore_errors=True)

    def backup(self, keep=10):
        if not os.path.exists(self.p("adventure.json")):
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        dst = self.p(".backup", stamp)
        os.makedirs(dst, exist_ok=True)
        for f in ("adventure.json", "monsters.json", "items.json", "spells.json"):
            if os.path.exists(self.p(f)):
                shutil.copy2(self.p(f), dst)
        if os.path.isdir(self.p("maps")):
            shutil.copytree(self.p("maps"), os.path.join(dst, "maps"), dirs_exist_ok=True)
        olds = sorted(os.listdir(self.p(".backup")))
        for o in olds[:-keep]:
            shutil.rmtree(self.p(".backup", o), ignore_errors=True)

    def autosave(self):
        """A copy of the unsaved work in .autosave/ (offered back when the project is opened)."""
        d = self.p(".autosave")
        os.makedirs(d, exist_ok=True)
        doc = dict(self.doc)
        doc["maps"] = list(self.maps)
        _wjson(os.path.join(d, "adventure.json"), doc)
        for name, m in self.maps.items():
            _wjson(os.path.join(d, "maps", slug(name) + ".json"), m)
        _wjson(os.path.join(d, "monsters.json"), self.monsters)
        _wjson(os.path.join(d, "items.json"), self.items)
        _wjson(os.path.join(d, "spells.json"), self.spells)
        for rel in self.dirty_images:
            path = os.path.join(d, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            self.images[rel].save(path)
        open(os.path.join(d, "stamp"), "w").write(datetime.datetime.now().isoformat(timespec="seconds"))

    def has_autosave(self):
        return os.path.exists(self.p(".autosave", "stamp"))

    def restore_autosave(self):
        d = self.p(".autosave")
        for dirpath, _dirs, files in os.walk(d):
            for f in files:
                if f == "stamp":
                    continue
                src = os.path.join(dirpath, f)
                rel = os.path.relpath(src, d)
                dst = self.p(rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        shutil.rmtree(d, ignore_errors=True)
        self.images.clear()
        self.dirty_images.clear()
        self.load()

    def save_as(self, new_root):
        if os.path.exists(new_root) and os.listdir(new_root):
            raise ValueError("%s is not empty" % new_root)
        shutil.copytree(self.root, new_root, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".autosave", ".backup", "build"))
        self.root = os.path.abspath(new_root)
        self.save()

    def export_file(self, path):
        """The whole project in one .c64adv file (a zip)."""
        self.save()
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for dirpath, dirs, files in os.walk(self.root):
                rel = os.path.relpath(dirpath, self.root)
                if rel.split(os.sep)[0] in (".autosave", ".backup", "build"):
                    continue
                for f in files:
                    full = os.path.join(dirpath, f)
                    z.write(full, os.path.relpath(full, self.root))
        return path

    @staticmethod
    def import_file(path, dest):
        if os.path.exists(dest) and os.listdir(dest):
            raise ValueError("%s is not empty" % dest)
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.startswith("/") or ".." in n.split("/"):
                    raise ValueError("unsafe name in project file: %s" % n)
            if "adventure.json" not in z.namelist():
                raise ValueError("not an adventure project file")
            z.extractall(dest)
        return Project(dest)

    # ---------------------------------------------------------------- art
    def image(self, rel):
        """An art file as a PIL image (the edited copy if there is one)."""
        if rel in self.images:
            return self.images[rel]
        im = Image.open(self.p(*rel.split("/"))).convert("RGBA")
        self.images[rel] = im
        return im

    def set_image(self, rel, im):
        self.images[rel] = im
        self.dirty_images.add(rel)
        self.dirty = True

    def list_art(self, kind):
        d = self.p("art", kind)
        if not os.path.isdir(d):
            return []
        if kind == "walls":
            return sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
        names = {os.path.splitext(f)[0] for f in os.listdir(d) if f.lower().endswith(".png")}
        names |= {os.path.splitext(r.split("/")[-1])[0] for r in self.dirty_images if r.startswith("art/%s/" % kind)}
        return sorted(names)

    def tiles(self):
        """{index: (name, rel path)} of the overworld tiles."""
        out = {}
        for n in self.list_art("tiles"):
            m = re.match(r"(\d+)_(.*)$", n)
            if m:
                out[int(m.group(1))] = (m.group(2), "art/tiles/%s.png" % n)
        return out

    def tile_blocked(self, idx):
        return idx in set(self.doc.get("blocked_tiles", []))

    # ---------------------------------------------------------------- lookups
    def map_names(self):
        return list(self.maps)

    def monster(self, name):
        for m in self.monsters:
            if m["name"].lower() == name.lower():
                return m
        return None

    def item(self, name):
        for it in self.items:
            if it["name"].lower() == name.lower():
                return it
        return None

    def mark(self):
        self.dirty = True


def create(root, title="MY ADVENTURE", sample=True):
    """A new project folder with the starter art (and, with sample, a small playable adventure)."""
    from . import assets
    if os.path.exists(root) and os.listdir(root):
        raise ValueError("%s is not empty" % root)
    os.makedirs(root, exist_ok=True)
    assets.write_defaults(root)
    from . import magic as MG
    doc = {"format": FORMAT, "gfx": 3, "money": 2, "food": 1, "names": 1, "magic": [dict(k) for k in MG.DEFAULT_KINDS], "hunger": True,
           "time": {"start_hour": 8, "dungeon": 1, "overworld": 60}, "combat": {"floor": "floor", "obstacle": "rock"}, "title": title.upper(), "author": "", "maps": [],
           "start": {"map": "", "x": 1, "y": 1, "facing": "N"}, "money_d": 600,
           "blocked_tiles": [i for i, (_n, b) in enumerate(assets.TILES) if b],
           "party": [
               {"name": "BRUNO", "class": "fighter", "level": 1, "hp": 10, "str": 17, "dex": 12, "con": 15, "int": 9, "cha": 11,
                "weapon": "Long Sword", "armour": "Chain Mail", "shield": "Shield", "icon": "fighter"},
               {"name": "SELWYN", "class": "priest", "level": 1, "hp": 8, "str": 13, "dex": 10, "con": 14, "int": 12, "cha": 14,
                "weapon": "Mace", "armour": "Leather", "shield": "", "icon": "priest"},
               {"name": "ILYRA", "class": "mage", "level": 1, "hp": 5, "str": 9, "dex": 15, "con": 11, "int": 17, "cha": 10,
                "weapon": "Staff", "armour": "", "shield": "", "icon": "mage"},
               {"name": "DUNCAN", "class": "thief", "level": 1, "hp": 6, "str": 12, "dex": 17, "con": 12, "int": 13, "cha": 15,
                "weapon": "Short Sword", "armour": "Leather", "shield": "", "icon": "thief"}],
           "pack": ["Trail Rations"] * 4}
    monsters = [
        {"name": "Giant Rat", "hd": 1, "ac": 7, "to_hit": 20, "attacks": 1, "damage": "1d3", "move": 4, "icon": "rat", "xp": 10, "loot_d": 0},
        {"name": "Goblin", "hd": 1, "ac": 6, "to_hit": 20, "attacks": 1, "damage": "1d6", "move": 3, "icon": "goblin", "xp": 15, "loot_d": 4},
        {"name": "Goblin Archer", "hd": 1, "ac": 7, "to_hit": 20, "attacks": 1, "damage": "1d4", "move": 3, "icon": "goblin",
         "xp": 20, "loot_d": 3, "range": 6, "shot": "1d6", "shots": 6},
        {"name": "Orc", "hd": 1, "ac": 6, "to_hit": 19, "attacks": 1, "damage": "1d8", "move": 3, "icon": "orc", "xp": 20, "loot_d": 6},
        {"name": "Skeleton", "hd": 1, "ac": 7, "to_hit": 19, "attacks": 1, "damage": "1d6", "move": 3, "icon": "skeleton", "xp": 25, "loot_d": 0},
        {"name": "Zombie", "hd": 2, "ac": 8, "to_hit": 18, "attacks": 1, "damage": "1d8", "move": 2, "icon": "zombie", "xp": 30, "loot_d": 0},
        {"name": "Wolf", "hd": 2, "ac": 7, "to_hit": 18, "attacks": 1, "damage": "1d6", "move": 5, "icon": "wolf", "xp": 35, "loot_d": 0},
        {"name": "Bandit", "hd": 1, "ac": 7, "to_hit": 19, "attacks": 1, "damage": "1d6", "move": 3, "icon": "bandit", "xp": 20, "loot_d": 18},
        {"name": "Giant Spider", "hd": 3, "ac": 4, "to_hit": 17, "attacks": 1, "damage": "2d4", "move": 4, "icon": "spider", "xp": 60, "loot_d": 0},
        {"name": "Ogre", "hd": 4, "ac": 5, "to_hit": 15, "attacks": 1, "damage": "2d6", "move": 3, "icon": "ogre", "xp": 150, "loot_d": 12},
        {"name": "Goblin King", "hd": 3, "ac": 4, "to_hit": 16, "attacks": 2, "damage": "1d8", "move": 3, "icon": "goblin", "xp": 200, "loot_d": 120}]
    from . import equipment as EQ
    items = EQ.defaults() + [                # the arms, armour and gear of the old game, at 1300s prices
        {"name": "Magic Sword", "type": "weapon", "damage": "1d8+2", "hit": 2, "ac": 0, "value_d": 6000, "weight": 4, "classes": "F"},
        {"name": "Shovel", "type": "thing", "damage": "", "hit": 0, "ac": 0, "value_d": 6, "weight": 5, "classes": "FPMT"},
        {"name": "Iron Key", "type": "key", "damage": "", "hit": 0, "ac": 0, "value_d": 0, "weight": 0, "classes": "FPMT"},
        dict(RATIONS),
        {"name": "Golden Crown", "type": "thing", "damage": "", "hit": 0, "ac": 0, "value_d": 12000, "weight": 3, "classes": "FPMT"}]
    from . import prices as PR
    spells = [dict(x) for x in MG.DEFAULT_SPELLS]
    MG.add_books(doc, items, spells)
    PR.apply(doc, items)                     # the prices of the 1300s
    _wjson(os.path.join(root, "adventure.json"), doc)
    _wjson(os.path.join(root, "monsters.json"), monsters)
    _wjson(os.path.join(root, "items.json"), items)
    _wjson(os.path.join(root, "spells.json"), spells)
    os.makedirs(os.path.join(root, "maps"), exist_ok=True)
    pr = Project(root)
    if sample:
        from .sample import build_sample
        build_sample(pr)
    else:
        m = new_dungeon("Start")
        pr.maps["Start"] = m
        pr.doc["start"] = {"map": "Start", "x": 1, "y": 1, "facing": "E", "tavern": "The Tavern"}
    pr.save()
    return pr
