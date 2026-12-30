"""
Test play: the compiled game in the built-in C64 emulator, with a tester's controls.

The emulator runs the real engine on the real compiled files, so what happens here is what
happens on a C64.  Between keys (while the game waits for one) the tester can look at and change
the game: where the party is, the party, the flags, counters and quest stages by their names,
and can jump the party anywhere, heal it, give it money, and keep snapshots to go back to.

    t = Tester(disk, builder)          # builder: the Builder that compiled the game (its names)
    t.keys("n")                        # a new game
    t.warp("Goblin Cave", 3, 4)        # (only while the party is on a map, waiting for a key)
    t.where(), t.party(), t.flags(), t.counters(), t.quests()
"""
from .c64emu import C64

STATE = 0x6000
S_MAP, S_X, S_Y, S_FACE, S_NPC, S_LASTX, S_LASTY = 1, 2, 3, 4, 7, 9, 10
S_FLAGS, S_VARS, S_CHARS, S_PURSE, S_NOTES = 16, 48, 128, 512, 716
S_HUNGER, S_FED, S_MIN, S_HOUR, S_DAY = 801, 816, 870, 871, 872
S_CHA, S_INT = 112, 118                  # charisma, intelligence (6 each)
S_AFFL, REP = 710, 60                    # afflictions (6); the reputation's counter
CLASSES = ["FIGHTER", "PRIEST", "MAGE", "THIEF"]
FACES = "NESW"
STATUS = ["OK", "DOWN", "DEAD"]


def sc_text(b):
    """Screen codes -> text."""
    out = ""
    for c in b:
        c &= 127
        out += chr(c + 64) if 1 <= c <= 26 else (" " if c == 0 else chr(c) if 32 <= c < 64 else "?")
    return out.rstrip()


class Tester:
    def __init__(self, disk, builder, cart=None, seed=None, reu=False, disks1541=None, reu_all=False,
                 swap_by_itself=True, reu_size=128 * 1024):
        """disks1541: the folders of a set of 1541 disks (disk1541/1, 2, ...): started with BOOT
        from disk 1, and each "INSERT DISK n" answered with that disk (swaps counts them)."""
        import random
        self.b = builder
        self.disks = disks1541
        self.swap_by_itself = swap_by_itself         # (False: the tester puts the disks in - insert())
        self.swaps = []
        if disks1541:
            disk = disks1541[0]
        self.pr = builder.pr
        self.sym = builder.symbols
        self.emu = C64(disk, seed if seed is not None else random.randrange(1 << 30))
        if cart:
            self.emu.attach_easyflash(cart["flash"])
            self.emu.boot_easyflash(cart["coldstart"])
            self.emu.keyq.append(13)           # (its drive question: drive 8, the test drive)
        elif reu:                              # the REU start (file REU), with an REU (reu_size)
            self.emu.attach_reu(reu_size)
            self.emu.boot("BOOT" if disks1541 else "REU")
            self.emu.keyq.append(65 if reu_all else 13)    # (its question: A everything now, RETURN
        elif disks1541:                                    #  each file when it's needed)
            self.emu.boot("BOOT")
        else:
            self.emu.boot()
        self.maps = list(self.pr.maps)
        self.ended = False
        self.run()

    # ------------------------------------------------------------------ running
    def run(self, budget=400_000_000):
        r = self.emu.run(budget)
        while r == "key" and (self.emu.keyq or self._swap()):
            r = self.emu.run(budget)
        if r == "halt":
            self.ended = True
        return r

    def keys(self, k):
        self.emu.keys(k)
        return self.run()

    def insert(self, n):
        """1541 disks: put disk n (1-) in the drive."""
        self.emu.disk = self.disks[n - 1]

    def disk_in(self):
        return self.disks.index(self.emu.disk) + 1 if self.disks and self.emu.disk in self.disks else 0

    def _swap(self):
        """1541 disks: the game (or the start) asks for a disk - put it in, press a key."""
        import re
        if not self.disks or not self.swap_by_itself:
            return False
        txt = self.emu.screen_text().split("\n")[-1] + self.emu.printed[-40:].decode("latin1")
        m = re.search(r"INSERT DISK (\d), THEN PRESS A KEY", txt)
        if not m:
            return False
        n = int(m.group(1))
        self.swaps.append(n)
        if len(self.swaps) > 200:
            raise RuntimeError("asked for a disk over and over: %s" % self.swaps[-10:])
        self.emu.disk = self.disks[n - 1]
        self.emu.printed += b"(swapped)"
        self.emu.keyq.append(32)
        return True

    def ram(self, off, n=1):
        a = STATE + off
        return self.emu.ram[a] if n == 1 else bytes(self.emu.ram[a:a + n])

    def poke(self, off, v):
        self.emu.ram[STATE + off] = v & 0xFF

    def w16(self, off):
        return self.ram(off) | self.ram(off + 1) << 8

    def poke16(self, off, v):
        self.poke(off, v)
        self.poke(off + 1, v >> 8)

    # ------------------------------------------------------------------ where
    def _explore_jsr(self):
        """The address of explore's  jsr getkey."""
        e, g = self.sym["explore"], self.sym["getkey"]
        for a in range(e, e + 24):
            if self.emu.ram[a] == 0x20 and self.emu.ram[a + 1] == g & 255 and self.emu.ram[a + 2] == g >> 8:
                return a
        return None

    def on_map(self):
        """Is the party on a map, the game waiting for a move?"""
        e = self.emu
        if self.ended or not (self.sym["getkey"] <= e.pc < self.sym["getkey"] + 8):
            return False
        sp = e.sp
        ret = e.ram[0x100 + ((sp + 1) & 255)] | e.ram[0x100 + ((sp + 2) & 255)] << 8
        return ret - 2 == self._explore_jsr()

    def where(self):
        m = self.ram(S_MAP)
        return {"map": self.maps[m] if m < len(self.maps) else "#%d" % m, "x": self.ram(S_X), "y": self.ram(S_Y),
                "facing": FACES[self.ram(S_FACE) & 3], "day": self.w16(S_DAY), "hour": self.ram(S_HOUR),
                "minute": self.ram(S_MIN), "on_map": self.on_map()}

    def events_here(self):
        w = self.where()
        m = self.pr.maps.get(w["map"]) or {}
        return [e for e in m.get("events", []) if (e.get("x"), e.get("y")) == (w["x"], w["y"])]

    def warp(self, mapname=None, x=None, y=None, facing=None):
        """Put the party at x, y on a map (and draw it all again).  Only while on_map()."""
        if not self.on_map():
            raise RuntimeError("the party isn't on a map waiting for a move (finish the menu or fight first)")
        if mapname is not None:
            if mapname not in self.maps:
                raise KeyError("no map called %r" % mapname)
            m = self.pr.maps[mapname]
            x = self.ram(S_X) if x is None else int(x)
            y = self.ram(S_Y) if y is None else int(y)
            if not (0 <= x < int(m.get("width", 16)) and 0 <= y < int(m.get("height", 16))):
                raise ValueError("%s is %d x %d" % (mapname, m.get("width", 16), m.get("height", 16)))
            self.poke(S_MAP, self.maps.index(mapname))
        if x is not None:
            self.poke(S_X, int(x))
            self.poke(S_LASTX, int(x))
        if y is not None:
            self.poke(S_Y, int(y))
            self.poke(S_LASTY, int(y))
        if facing is not None:
            self.poke(S_FACE, FACES.index(facing.upper()[0]))
        self.redraw()

    def redraw(self):
        """allstats, enter_map (loads the map if it changed), then back to exploring."""
        e = self.emu
        e.sp = (e.sp + 2) & 255                  # leave getkey
        for a in (self.sym["explore"] - 1, self.sym["enter_map"] - 1):
            e.push(a >> 8)
            e.push(a & 255)
        e.pc = self.sym["allstats"]
        self.run()

    # ------------------------------------------------------------------ the party
    def party(self):
        out = []
        for i in range(min(6, self.ram(S_NPC))):
            c = self.ram(S_CHARS + 32 * i, 32)
            p = [self.w16(S_PURSE + 6 * i + 2 * k) for k in range(3)]
            nt = self.ram(S_NOTES + 6 * i, 6)
            out.append({"name": sc_text(c[0:10]), "class": CLASSES[c[10]] if c[10] < 4 else "#%d" % c[10],
                        "hp": c[12], "hpmax": c[13], "status": STATUS[c[14]] if c[14] < 3 else "?",
                        "str": c[15], "dex": c[16], "con": c[17], "int": self.ram(S_INT + i), "cha": self.ram(S_CHA + i), "coins": p,
                        "notes": (nt[0] + nt[2] + nt[4], nt[1] + nt[3] + nt[5]),
                        "hunger": self.ram(S_HUNGER + i), "meals": self.meals(i),
                        "fed": self.ram(S_FED + i),
                        "affl": " ".join(w for b_, w in ((1, "POISONED"), (2, "DISEASED"))
                                         if self.ram(S_AFFL + i) & b_)})
        return out

    def meals(self, i):
        """Meals of food in character i's pack."""
        n = 0
        for k in range(8):
            it = self.ram(548 + 8 * i + k)
            if it and it <= len(self.pr.items) and self.pr.items[it - 1].get("type") == "food":
                n += self.ram(822 + 8 * i + k)
        return n

    def heal(self):
        for i in range(min(6, self.ram(S_NPC))):
            o = S_CHARS + 32 * i
            self.poke(o + 12, self.ram(o + 13))
            self.poke(o + 14, 0)

    def feed(self):
        for i in range(6):
            self.poke(S_HUNGER + i, 0)
            self.poke(S_FED + i, 0)

    def give(self, pounds=0, shillings=0, pence=0):
        for i in range(min(6, self.ram(S_NPC))):
            for k, n in enumerate((pounds, shillings, pence)):
                o = S_PURSE + 6 * i + 2 * k
                self.poke16(o, min(65535, self.w16(o) + n))

    # ------------------------------------------------------------------ flags, counters, quests
    def flag_label(self, name):
        """'__once_2_5' -> 'done once: Goblin Cave / Throne room'"""
        if name.startswith("__once_"):
            try:
                mi, eid = (int(x) for x in name[7:].split("_"))
                mn = self.maps[mi]
                ev = [e for e in self.pr.maps[mn]["events"] if e["id"] == eid]
                return "done once: %s / %s" % (mn, ev[0]["name"] if ev else "#%d" % eid)
            except (ValueError, IndexError):
                pass
        return name

    def flags(self):
        """{flag name: on} - named flags first, then the events that happen only once."""
        items = sorted(self.b.names.flags.items(), key=lambda kv: (kv[0].startswith("__"), kv[0]))
        return {name: bool(self.ram(S_FLAGS + n // 8) & (1 << (n & 7))) for name, n in items}

    def set_flag(self, name, on):
        n = self.b.names.flags[name.lower()]
        v = self.ram(S_FLAGS + n // 8)
        self.poke(S_FLAGS + n // 8, v | (1 << (n & 7)) if on else v & ~(1 << (n & 7)))

    def counters(self):
        out = {name: self.ram(S_VARS + n) for name, n in sorted(self.b.names.counters.items())
               if not name.startswith("quest ")}
        on, names = self.b.names.reputation()
        if on:
            out["reputation"] = self.ram(S_VARS + REP)
        return out

    def reputation(self):
        """(1-10, its name) - (0, '') if the adventure has none."""
        on, names = self.b.names.reputation()
        v = self.ram(S_VARS + REP)
        return (v, names[v - 1]) if on and 1 <= v <= 10 else (0, "")

    def set_counter(self, name, v):
        if name.lower() == "reputation":
            self.poke(S_VARS + REP, max(1, min(10, int(v))))
            return
        self.poke(S_VARS + self.b.names.counters[name.lower()], int(v))

    def cure(self):
        """Every affliction gone."""
        for i in range(6):
            self.poke(S_AFFL + i, 0)

    def quests(self):
        """{quest: (stage number, stage name)}"""
        from .quests import quests
        out = {}
        for q in quests(self.pr.doc):
            k = ("quest " + q["name"]).lower()
            n = self.ram(S_VARS + self.b.names.counters[k]) if k in self.b.names.counters else 0
            st = q.get("stages", [])
            out[q["name"]] = (n, st[n - 1]["name"] if 1 <= n <= len(st) else "not begun" if n == 0 else "?")
        return out

    def set_quest(self, qname, n):
        k = ("quest " + qname).lower()
        if k not in self.b.names.counters:
            raise KeyError("no script mentions the quest %r, so the game doesn't track it" % qname)
        self.poke(S_VARS + self.b.names.counters[k], int(n))

    # ------------------------------------------------------------------ starting
    def start_new(self, at=None):
        """A new game; leave the start tavern; then (at=(map, x, y[, facing])) jump there."""
        self.keys("n")
        for _ in range(3):
            if self.on_map():
                break
            self.keys("x")
        if at and self.on_map():
            self.warp(*at)
