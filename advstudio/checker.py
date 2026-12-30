"""
Check a whole adventure for things that can't work or will never happen:

  errors    what the build refuses (script mistakes, missing art, things too big ...)
  warnings  events on squares nobody can reach, maps nobody can get to, flags and counters that
            are tested but never set, things a script needs (has / take item) that nobody can get
  notes     flags and counters set but never tested, items, monsters, shops and spells never
            used, events with nothing in them

check(project) -> a list of Finding(level, where, text, map, event).  `map` and `event` (its id)
say where to go to fix it, when it is an event.
"""
import re
from collections import deque, namedtuple

Finding = namedtuple("Finding", "level where text map event")
ERROR, WARNING, NOTE = "error", "warning", "note"
D = [(0, -1), (1, 0), (0, 1), (-1, 0)]


def _lines(src):
    for ln in (src or "").splitlines():
        ln = ln.split("#", 1)[0].strip()
        if ln:
            yield ln


def _scripts(pr):
    """(where, map name or None, event id or None, script text) for every script."""
    for mname, m in pr.maps.items():
        for e in m.get("events", []):
            yield ("%s, event %s (%d,%d)" % (mname, e.get("name") or e.get("id"), e.get("x", 0), e.get("y", 0)),
                   mname, e.get("id"), e.get("script", ""))
    for sp in pr.spells:
        if (sp.get("script") or "").strip():
            yield ("spell %s" % sp.get("name"), None, None, sp["script"])


def _norm(s):
    return re.sub(r"\s+", " ", s.strip().strip('"').lower())


def _reach(pr, mname, starts):
    """Squares of map mname the party can walk to from the given squares."""
    m = pr.maps[mname]
    dung = m.get("type", "dungeon") == "dungeon"
    W, H = (16, 16) if dung else (m.get("width", 16), m.get("height", 16))
    blocked = set(pr.doc.get("blocked_tiles", []))
    seen = set()
    q = deque()
    for s in starts:
        if 0 <= s[0] < W and 0 <= s[1] < H and s not in seen:
            seen.add(s)
            q.append(s)
    while q:
        x, y = q.popleft()
        for d in range(4):
            nx, ny = x + D[d][0], y + D[d][1]
            if not (0 <= nx < W and 0 <= ny < H) or (nx, ny) in seen:
                continue
            if dung:
                try:
                    if ((m["walls"][y][x] >> (2 * d)) & 3) == 1:
                        continue
                except (IndexError, KeyError, TypeError):
                    continue
            else:
                try:
                    if m["tiles"][ny][nx] in blocked:
                        continue
                except (IndexError, KeyError, TypeError):
                    continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return seen


def check(pr, build_errors=True):
    out = []

    def add(level, where, text, m=None, e=None):
        out.append(Finding(level, where, text, m, e))

    # ---- what the build refuses
    if build_errors:
        from .build import Builder, BuildError
        b = Builder(pr, lambda *a: None)
        try:
            b.build()
        except BuildError as ex:
            for p in ex.problems:
                where, _, text = p.partition(": ")
                add(ERROR, where, text or p)
        except Exception as ex:                     # (an unexpected failure is reported, not raised)
            add(ERROR, "build", str(ex))

    flags_set, flags_test, ctr_set, ctr_test = {}, {}, {}, {}
    got_items, need_items, fought, shops_used = set(), {}, set(), set()
    goes = []                                          # (from map, to map, x, y)
    teles = {}                                         # map -> [(x, y)]
    for where, mname, eid, src in _scripts(pr):
        for ln in _lines(src):
            l = ln.lower()
            for m in re.finditer(r"\b(?:set|clear)\s+flag\s+(.+)$", l):
                flags_set.setdefault(_norm(m.group(1)), where)
            for m in re.finditer(r"\bflag\s+([a-z0-9 _'-]+?)\s*(?:$|\band\b|\bor\b)", l):
                if not re.search(r"\b(?:set|clear)\s+flag", l):
                    flags_test.setdefault(_norm(m.group(1)), (where, mname, eid))
            m = re.match(r"counter\s+(.+?)\s*([=+-])\s*\d+\s*$", l)
            if m and not l.startswith(("if ", "while ")):
                ctr_set.setdefault(_norm(m.group(1)), where)
            m = re.match(r"for\s+(.+?)\s+from\b", l)
            if m:
                ctr_set.setdefault(_norm(m.group(1)), where)
            if l.startswith(("if ", "while ", "else if")):
                for m in re.finditer(r"\bcounter\s+(.+?)\s*(?:>=|<=|<>|!=|=|<|>)", l):
                    ctr_test.setdefault(_norm(m.group(1)), (where, mname, eid))
                for m in re.finditer(r"\bhas\s+(.+?)\s*(?:$|\band\b|\bor\b)", l):
                    need_items.setdefault(_norm(m.group(1)), (where, mname, eid))
            m = re.match(r"give\s+item\s+(.+?)(?:\s+to\s+\d+)?$", l)
            if m:
                got_items.add(_norm(m.group(1)))
            m = re.match(r"take\s+item\s+(.+)$", l)
            if m:
                need_items.setdefault(_norm(m.group(1)), (where, mname, eid))
            m = re.match(r"trade\s+buy\s+(.+?)\s+for\b", l)
            if m:
                got_items.add(_norm(m.group(1)))
            m = re.match(r"graveyard\s+with\s+(.+)$", l)
            if m:
                need_items.setdefault(_norm(m.group(1)), (where, mname, eid))
            if l.startswith("fight "):
                for part in l[6:].split(","):
                    mm = re.match(r"\s*(?:\d+\s+)?(.+?)\s*$", part)
                    if mm:
                        fought.add(_norm(mm.group(1)))
            m = re.match(r"shop\s+(.+)$", l)
            if m:
                shops_used.add(_norm(m.group(1)))
            m = re.match(r"till\s+(\d+)$", l)
            if m:
                shops_used.add("#%s" % m.group(1))
            m = re.match(r"tavern\s+(.+?)(?:\s*[,:]?\s+transfer\b.*)?$", l)
            if m:
                long = re.sub(r"^the ", "", re.sub(r"[^a-z0-9 ]", "", m.group(1).strip()))
                if len(long) > 14:
                    add(NOTE, where, "the tavern's name is cut to 14 letters on the C64: %r" % long[:14].upper())
            m = re.match(r"go(?:to)?\s+(?:to\s+)?map\s+(.+?)\s+(\d+)\s+(\d+)", l)
            if m:
                goes.append((mname, _norm(m.group(1)), int(m.group(2)), int(m.group(3))))
            m = re.match(r"teleport\s+(\d+)\s+(\d+)", l)
            if m and mname:
                teles.setdefault(mname, []).append((int(m.group(1)), int(m.group(2))))
    # random encounters fight too
    for m in pr.maps.values():
        for g in (m.get("encounters") or {}).get("groups", []):
            for part in (g if isinstance(g, list) else [g]):
                if isinstance(part, dict):
                    fought.add(_norm(part.get("monster", part.get("name", ""))))
                elif isinstance(part, str):
                    for p in part.split(","):
                        mm = re.match(r"\s*(?:\d+\s+)?(.+?)\s*$", p)
                        if mm:
                            fought.add(_norm(mm.group(1)))

    stv = (pr.doc.get("start", {}).get("tavern") or "").strip()
    if stv and len(re.sub(r"^the ", "", re.sub(r"[^a-z0-9 ]", "", stv.lower()))) > 14:
        add(NOTE, "start", "the start tavern's name is cut to 14 letters on the C64")

    # ---- flags and counters
    for f, (where, mn, eid) in sorted(flags_test.items()):
        if f not in flags_set:
            add(WARNING, where, "tests flag %r, which nothing ever sets: it is never true" % f, mn, eid)
    for f, where in sorted(flags_set.items()):
        if f not in flags_test:
            add(NOTE, where, "sets flag %r, which nothing ever tests" % f)
    for c, (where, mn, eid) in sorted(ctr_test.items()):
        if c not in ctr_set and c not in ("shop selling", "shop basket", "shop stay"):
            add(WARNING, where, "tests counter %r, which nothing ever changes: it is always 0" % c, mn, eid)
    for c, where in sorted(ctr_set.items()):
        if c not in ctr_test and c not in ("shop selling", "shop basket", "shop stay"):
            add(NOTE, where, "changes counter %r, which nothing ever tests" % c)

    # ---- items: who can ever get them
    for c in pr.doc.get("party", []):
        for k in ("weapon", "armour", "shield"):
            if c.get(k):
                got_items.add(_norm(c[k]))
        for it in c.get("pack", []) or []:
            got_items.add(_norm(it))
    for it in pr.doc.get("pack", []) or []:
        got_items.add(_norm(it))
    for sh in pr.doc.get("shops", []):
        for w in sh.get("items", []):
            got_items.add(_norm(w.get("item", "") if isinstance(w, dict) else w))
    for sp in pr.spells:
        if sp.get("item") and sp.get("item_action", "give") == "give":
            got_items.add(_norm(sp["item"]))
    if pr.doc.get("books"):                            # casters start with their kind's book
        for it in pr.items:
            if it.get("type") == "book":
                got_items.add(_norm(it["name"]))
    names = {_norm(it["name"]): it for it in pr.items}
    for n, (where, mn, eid) in sorted(need_items.items()):
        if n in names and n not in got_items:
            add(WARNING, where, "needs %s, which nobody can get (no script, shop or character gives it)"
                % names[n]["name"], mn, eid)
    lights = [it for n, it in names.items() if it.get("type") == "light"]
    for mn, m in pr.maps.items():
        if m.get("dark") and m.get("type", "dungeon") == "dungeon":
            if not lights:
                add(WARNING, "map %s" % mn, "is pitch black, but no item is of kind light: "
                    "the party will see nothing there (make a torch or lantern of kind light)", mn)
            elif not any(_norm(it["name"]) in got_items for it in lights):
                add(WARNING, "map %s" % mn, "is pitch black, and nobody can get a light (%s)"
                    % ", ".join(it["name"] for it in lights), mn)
    for n, it in names.items():
        if n not in got_items and it.get("type") not in ("hidden",):
            add(NOTE, "item %s" % it["name"], "nobody can get it: no script, shop or character gives it")

    # ---- maps and squares the party can reach
    start = pr.doc.get("start", {})
    entries = {}                                       # map -> [(x, y)]
    if start.get("map") in pr.maps:
        entries.setdefault(start["map"], []).append((int(start.get("x", 1)), int(start.get("y", 1))))
    by_norm = {_norm(k): k for k in pr.maps}
    for frm, to, x, y in goes:
        if to in by_norm:
            entries.setdefault(by_norm[to], []).append((x, y))
    # the maps the party can get to: from the start, through the maps' "go to map" events
    reach_maps, todo = set(), deque([start.get("map")] if start.get("map") in pr.maps else [])
    squares = {}
    while todo:
        mn = todo.popleft()
        if mn in reach_maps:
            continue
        reach_maps.add(mn)
        sq = _reach(pr, mn, entries.get(mn, []) + teles.get(mn, []))
        # teleports from events the party can reach lead on (again, until nothing new)
        while True:
            more = set()
            for e in pr.maps[mn].get("events", []):
                if (e.get("x"), e.get("y")) in sq:
                    for ln in _lines(e.get("script", "")):
                        m = re.match(r"teleport\s+(\d+)\s+(\d+)", ln, re.I)
                        if m:
                            more.add((int(m.group(1)), int(m.group(2))))
            new = _reach(pr, mn, list(sq | more))
            if new == sq:
                break
            sq = new
        squares[mn] = sq
        for e in pr.maps[mn].get("events", []):
            if (e.get("x"), e.get("y")) in sq:
                for ln in _lines(e.get("script", "")):
                    m = re.match(r"go(?:to)?\s+(?:to\s+)?map\s+(.+?)\s+\d+\s+\d+", ln, re.I)
                    if m and _norm(m.group(1)) in by_norm:
                        todo.append(by_norm[_norm(m.group(1))])
    for mn, m in pr.maps.items():
        if mn not in reach_maps:
            add(WARNING, "map %s" % mn, "the party can never get here (no event they can reach goes to it)", mn)
            continue
        for e in m.get("events", []):
            if (e.get("x"), e.get("y")) not in squares[mn]:
                add(WARNING, "%s, event %s (%d,%d)" % (mn, e.get("name") or e.get("id"), e.get("x", 0), e.get("y", 0)),
                    "the party can never reach this square", mn, e.get("id"))
    for mn, m in pr.maps.items():
        for e in m.get("events", []):
            if not list(_lines(e.get("script", ""))):
                add(NOTE, "%s, event %s (%d,%d)" % (mn, e.get("name") or e.get("id"), e.get("x", 0), e.get("y", 0)),
                    "has nothing in it", mn, e.get("id"))

    # ---- quests and the journal
    from . import quests as Q
    set_by_script = set()                              # (quest, stage) set by `set quest ... to ...`
    journal_refs = set()
    for where, mname, eid, src in _scripts(pr):
        for ln in _lines(src):
            m = re.match(r"set\s+quest\s+(.+?)\s+to\s+(.+)$", ln, re.I)
            if m:
                try:
                    set_by_script.add((_norm(m.group(1)), Q.stage_number(pr.doc, m.group(1), m.group(2))))
                except KeyError:
                    pass
            for m in re.finditer(r"\{journal\s+([^}]+)\}", ln, re.I):
                journal_refs.add(_norm(m.group(1)))
    evids = {(mn, e.get("id")): e for mn, m in pr.maps.items() for e in m.get("events", [])}
    linked = set()
    for q in pr.doc.get("quests", []):
        qn = q.get("name", "?")
        for n, st in enumerate(q.get("stages", []), 1):
            here = "quest %s, stage %d (%s)" % (qn, n, st.get("name", ""))
            begins = [tuple(b) for b in st.get("begins", [])]
            for b in begins:
                if b not in evids:
                    add(WARNING, here, "begins at an event that isn't there any more (%s, event %s)" % b)
                elif b[0] in squares and (evids[b].get("x"), evids[b].get("y")) not in squares[b[0]]:
                    add(WARNING, here, "begins at an event nobody can reach", b[0], b[1])
            if not begins and (_norm(qn), n) not in set_by_script:
                add(WARNING, here, "nothing begins it: no event is linked, no script sets it")
            for jn in st.get("journal", []):
                linked.add(_norm(jn))
        for g in q.get("gates", []):
            if (g[0], g[1]) not in evids:
                add(WARNING, "quest %s" % qn, "a gate on an event that isn't there any more")
    told = set()                                       # maps whose rumours some script tells
    for where, mname, eid, src in _scripts(pr):
        for ln in _lines(src):
            m = re.match(r"(?:rumou?rs?|tales)\b\s*(.*)$", ln.strip(), re.I)
            if m:
                told.add(_norm(m.group(1).strip('" ') or (mname or "")))
    for mn in pr.maps:
        rs = Q.rumours(pr.doc, mn)
        if rs and _norm(mn) not in told:
            add(NOTE, "map %s" % mn, "has %d tavern rumour(s), but no event tells them (the statement: rumour)"
                % len(rs), mn)
    for e in Q.journal(pr.doc)["entries"]:
        if e.get("rumour") and e["rumour"] not in pr.maps:
            add(WARNING, "journal %s" % e.get("name"), "a rumour of map %r, which isn't there any more" % e["rumour"])
    ents = Q.journal(pr.doc)["entries"]
    for e in ents:
        if e.get("rumour") and _norm(e["rumour"]) in told:
            if not e.get("text", "").strip():
                add(WARNING, "journal %s" % e.get("name"), "the rumour has no words")
            continue
        k = _norm(e.get("name", ""))
        if not e.get("false") and not e.get("text", "").strip():
            add(WARNING, "journal %s" % e.get("name"), "the entry has no words")
        if not e.get("false") and k not in journal_refs:
            add(NOTE, "journal %s" % e.get("name"), "no event sends the player to read it ({journal %s})" % e.get("name"))
    if ents and not any(e.get("false") for e in ents):
        add(NOTE, "journal", "no false entries: a player can read the journal straight through")

    # ---- 'if searched' only means something in an event that happens on both
    for mname, m in pr.maps.items():
        for e in m.get("events", []):
            if e.get("trigger", "step") != "both" and any(
                    re.match(r"(if|while)\s+(not\s+)?search(ed|ing)\b", ln, re.I) for ln in _lines(e.get("script", ""))):
                add(WARNING, "%s, event %s (%d,%d)" % (mname, e.get("name"), e.get("x", 0), e.get("y", 0)),
                    "uses 'if searched' but happens only on %s: set Happens to both" % e.get("trigger", "step"),
                    mname, e.get("id"))

    # ---- secret marks and the code wheel
    from . import marks as MK
    used = False
    for where, mname, eid, src in _scripts(pr):
        for ln in _lines(src):
            if re.search(r"\{mark\b", ln, re.I):
                used = True
                for m in re.finditer(r"\{mark\s+(\w+)\s+([^}]+)\}", ln, re.I):
                    if m.group(1).lower().replace("cleric", "priest") not in MK.CLASSES:
                        add(ERROR, where, "{mark %s ...}: the class is fighter, priest, mage or thief" % m.group(1), mname, eid)
                    elif " ".join(m.group(2).upper().split()) not in MK.words_of(pr.doc):
                        add(ERROR, where, "{mark ... %s}: not a word on the code wheel" % m.group(2).strip(), mname, eid)
    if used:
        raw = (pr.doc.get("wheel") or {}).get("words") or []
        for x in raw:
            if len(" ".join(str(x).split())) > MK.L:
                add(WARNING, "code wheel", "%s is longer than %d letters: the wheel cuts it short" % (x, MK.L))
        for where, mname, eid, src in _scripts(pr):
            for ln in _lines(src):
                for t in re.findall(r'"([^"]*)"', re.sub(r"\{mark[^}]*\}", "", ln, flags=re.I)):
                    bad = MK.check_text_chars(t)
                    if bad:
                        add(WARNING, where, "%s in a text shows as a secret mark" % " ".join(bad), mname, eid)

    # ---- things never used
    for mo in pr.monsters:
        if _norm(mo["name"]) not in fought:
            add(NOTE, "monster %s" % mo["name"], "never fought (no fight or random encounter has it)")
    for i, sh in enumerate(pr.doc.get("shops", [])):
        if _norm(sh.get("name", "")) not in shops_used and "#%d" % i not in shops_used:
            add(NOTE, "shop %s" % sh.get("name"), "no event opens it (shop %s)" % sh.get("name"))
    in_books = set()
    for it in pr.items:
        if it.get("type") in ("book", "scroll"):
            for s in it.get("spells", []) or ([it.get("spell")] if it.get("spell") else []):
                in_books.add(_norm(s))
    for sp in pr.spells:
        if _norm(sp["name"]) not in in_books:
            add(NOTE, "spell %s" % sp["name"], "in no spellbook or scroll: nobody can learn it")
    # taverns: one name, one kind; written one way; at most 30
    from .script import tavern_id
    tline = re.compile(r"^\s*tavern\s+(.+?)(?:\s*[,:]?\s+transfer\s+(out|in\s+and\s+out|out\s+and\s+in|both))?\s*$", re.I)
    tv = {}
    for mname in pr.map_names():
        for e in pr.maps[mname].get("events", []):
            for line in (e.get("script") or "").split("\n"):
                m = tline.match(line)
                if m and tavern_id(m.group(1)):
                    k = 0 if not m.group(2) else (1 if m.group(2).lower() == "out" else 2)
                    t = tv.setdefault(tavern_id(m.group(1)), {"kinds": set(), "names": set(), "at": (mname, e.get("id"))})
                    t["kinds"].add(k)
                    t["names"].add(m.group(1).strip())
    for tid, t in tv.items():
        if len(t["kinds"]) > 1:
            add(WARNING, "tavern %s" % tid, "its events give it different kinds (plain / transfer out / transfer in "
                "and out): Edit taverns sets one everywhere", *t["at"])
        if len(t["names"]) > 1:
            add(NOTE, "tavern %s" % tid, "written as %s: one tavern" % " / ".join(sorted(t["names"])), *t["at"])
    if len(tv) > 30:
        add(WARNING, "taverns", "%d taverns: a loaded game looks in the first 30 for its characters" % len(tv))
    order = {ERROR: 0, WARNING: 1, NOTE: 2}
    out.sort(key=lambda f: order[f.level])
    return out
