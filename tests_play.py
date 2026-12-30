"""Play-test helper: drive the engine in the emulator with keys and look at the screen."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from advstudio.c64emu import C64


class Player:
    REU = False                     # (tests can set Player.REU = True: start with an REU, file REU)

    def __init__(self, disk, seed=1):
        self.e = C64(disk, seed)
        if self.REU:
            self.e.attach_reu(128 * 1024)
            self.e.boot("REU")
            self.e.keyq.append(13)
        else:
            self.e.boot()
        self.e.run(50_000_000)
        self.shot = 0

    def keys(self, k, show=False):
        self.e.keys(k)
        r = self.e.run(200_000_000)
        while r == "key" and self.e.keyq:
            r = self.e.run(200_000_000)
        if show:
            print(self.text())
        return r

    def text(self):
        return self.e.screen_text()

    def lines(self, a=14, b=25):
        return "\n".join(l for l in self.text().split("\n")[a:b] if l.strip())

    def png(self, path):
        return self.e.screenshot(path)


def path_keys(pr, map_name, start, face, goal, avoid=()):
    """Keys that walk the party from start (x,y) facing face (0-3) to goal on a map of project pr."""
    from collections import deque
    m = pr.maps[map_name]
    dung = m.get("type", "dungeon") == "dungeon"
    W, H = (16, 16) if dung else (m["width"], m["height"])
    D = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    blocked_tiles = set(pr.doc.get("blocked_tiles", []))

    def ok(x, y, d):
        nx, ny = x + D[d][0], y + D[d][1]
        if not (0 <= nx < W and 0 <= ny < H):
            return False
        if (nx, ny) in avoid and (nx, ny) != goal:
            return False
        if dung:
            return ((m["walls"][y][x] >> (2 * d)) & 3) != 1
        return m["tiles"][ny][nx] not in blocked_tiles
    prev = {start: None}
    q = deque([start])
    while q:
        c = q.popleft()
        if c == goal:
            break
        for d in range(4):
            if ok(c[0], c[1], d):
                n = (c[0] + D[d][0], c[1] + D[d][1])
                if n not in prev:
                    prev[n] = (c, d)
                    q.append(n)
    if goal not in prev:
        raise ValueError("no way to %s" % (goal,))
    dirs = []
    c = goal
    while prev[c]:
        c, d = prev[c]
        dirs.append(d)
    dirs.reverse()
    keys = ""
    f = face
    for d in dirs:
        if not dung:
            keys += "wdsa"[d]
            continue
        turn = (d - f) % 4
        keys += {0: "", 1: "d", 2: "s", 3: "a"}[turn]
        f = d
        keys += "w"
    return keys, f


def backtrace(emu, symbols, depth=8):
    """Return addresses on the 6502 stack, named by the nearest engine label."""
    out = []
    labs = sorted((v, k) for k, v in symbols.items() if 0x800 <= v < 0x4000)
    sp = emu.sp
    for i in range(depth):
        a = sp + 1 + 2 * i
        if a + 1 > 0xFF:
            break
        ret = (emu.ram[0x100 + a] | emu.ram[0x100 + a + 1] << 8) + 1
        name = max((v, k) for v, k in labs if v <= ret) if ret >= labs[0][0] else (0, "?")
        out.append("%04X %s+%d" % (ret, name[1], ret - name[0]))
    return out


CB = 0x7300


def cb(emu):
    n = emu.ram[CB]
    rows = []
    for i in range(n):
        rows.append(dict(kind=emu.ram[CB + 1 + i], x=emu.ram[CB + 33 + i], y=emu.ram[CB + 49 + i],
                         hp=emu.ram[CB + 65 + i], alive=emu.ram[CB + 209 + i]))
    return rows


GW, GH = 9, 7


def step_toward(e, cs, me, mons):
    """First key of a shortest path (round obstacles and other combatants) to a square next to a monster."""
    from collections import deque
    blocked = {(x, y) for y in range(GH) for x in range(GW) if e.ram[CB + 600 + y * GW + x]}
    taken = {(c["x"], c["y"]) for c in cs if c["alive"]}
    targets = {(c["x"], c["y"]) for c in mons}
    start = (me["x"], me["y"])
    prev = {start: None}
    q = deque([start])
    while q:
        cur = q.popleft()
        for k, (dx, dy) in (("d", (1, 0)), ("a", (-1, 0)), ("s", (0, 1)), ("w", (0, -1))):
            n = (cur[0] + dx, cur[1] + dy)
            if n in targets:
                while prev[cur] is not None and prev[cur][0] != start:
                    cur = prev[cur][0]
                return k if prev[cur] is None else prev[cur][1]
            if 0 <= n[0] < GW and 0 <= n[1] < GH and n not in blocked and n not in taken and n not in prev:
                prev[n] = (cur, k)
                q.append(n)
    return "g"


def autofight(p, cur_addr, max_turns=200, log=False):
    """Fight with the party: each member walks to the nearest monster and attacks."""
    e = p.e
    for _ in range(max_turns):
        txt = p.text()
        if "YOUR MOVE" not in txt:
            return txt
        cs = cb(e)
        me = cs[e.ram[cur_addr]]
        mons = [c for c in cs if c["kind"] == 1 and c["alive"]]
        if not mons:
            p.keys("g")
            continue
        k = step_toward(e, cs, me, mons)
        before = (me["x"], me["y"])
        p.keys(k)
        cs2 = cb(e)
        if "YOUR MOVE" in p.text() and e.ram[cur_addr] < len(cs2) and cs2[e.ram[cur_addr]]["x"] == before[0] \
                and cs2[e.ram[cur_addr]]["y"] == before[1] and cs2 == cs:
            p.keys("g")      # could not move: end the turn
        if log:
            print(p.lines(14, 23))
    return p.text()
