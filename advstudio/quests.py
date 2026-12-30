"""
Quests and the journal: all on the studio's side.  The C64 only sees a counter per quest.

adventure.json
  "quests": [{"name": "Goblin Crown", "notes": "...",
              "stages": [{"name": "Asked", "notes": "...",            (stage 1, 2, ... in order)
                          "begins": [["Elmshire", 3], ...],             events (map, event id)
                          "journal": ["elder's plea", ...]}],          entries that go with it
              "gates": [["Goblin Cave", 7, 2, 3]]}]                   event runs only at stages 2-3
  "journal": {"entries": [{"name": "elder's plea", "text": "...", "false": false,
                           "quest": "Goblin Crown"},
                          {"name": "rumour: Elmshire 1", "text": "...", "false": true,
                           "rumour": "Elmshire"}],                     a tavern rumour of that map
              "numbers": {"elder's plea": 7, ...}}
  "rumour_lead": {"Elmshire": "A carter leans close... READ JOURNAL ENTRY {entry}."}

Tavern rumours are journal entries that belong to a map (EDIT RUMOURS).  The script statement
`rumour` (in an event on that map) tells one of them at random: it says the map's lead line with
the entry's number, so the rumour itself is read in the printed journal, as in the Gold Box games.

A quest's stage starts at 0 (not begun).  When an event that begins stage N runs while the
quest is at stage N-1, the quest goes to stage N - before the event's own script, so the script
can answer it (`if quest Goblin Crown is Done`).  A gate wraps the event's script: outside its
stages the event does nothing.

Scripts:  if quest Goblin Crown is 3   /   >= Crown taken   /   set quest Goblin Crown to 2
          say "READ JOURNAL ENTRY {journal elder's plea}."   (the entry's number)

The journal is printed for the player (Gold Box style: the game only says which entry to read).
Its numbers are shuffled, and false entries - lies, rumours, red herrings - are mixed in, so the
player can't read ahead or trust an entry they weren't sent to.
"""
import html
import random
import re


def quests(doc):
    return doc.setdefault("quests", [])


def journal(doc):
    j = doc.setdefault("journal", {})
    j.setdefault("entries", [])
    j.setdefault("numbers", {})
    return j


DEFAULT_LEAD = "You hear a tale over the ale. READ JOURNAL ENTRY {entry}."


def rumours(doc, mapname):
    """The journal entries that are the map's tavern rumours, in the order they were made."""
    k = (mapname or "").strip().lower()
    return [e for e in journal(doc)["entries"] if (e.get("rumour") or "").strip().lower() == k and k]


def rumour_lead(doc, mapname):
    return (doc.get("rumour_lead", {}) or {}).get(mapname) or DEFAULT_LEAD


def rumour_lines(doc, mapname):
    """[(entry number, the lead line with {entry} in it)] for each of the map's rumours."""
    nums = numbers(doc)
    lead = " ".join(rumour_lead(doc, mapname).replace('"', "'").split())
    if not re.search(r"\{entry\}", lead, re.I):
        lead = lead + " READ JOURNAL ENTRY {entry}."
    return [(nums[e["name"].strip().lower()], lead) for e in rumours(doc, mapname)]


def new_rumour_name(doc, mapname):
    names = {e["name"].strip().lower() for e in journal(doc)["entries"]}
    n = 1
    while ("rumour: %s %d" % (mapname, n)).lower() in names:
        n += 1
    return "rumour: %s %d" % (mapname, n)


def rename_map(doc, old, new):
    """A map was renamed: its rumours and lead go with it."""
    for e in journal(doc)["entries"]:
        if e.get("rumour") == old:
            e["rumour"] = new
    lead = doc.get("rumour_lead", {})
    if old in lead:
        lead[new] = lead.pop(old)


def counter_name(qname):
    return "quest " + qname.strip().lower()


def find(doc, qname):
    k = qname.strip().lower()
    for q in doc.get("quests", []):
        if q.get("name", "").strip().lower() == k:
            return q
    return None


def stage_number(doc, qname, stage):
    """`3` or a stage's name -> its number (0: not begun).  KeyError if there's no such thing."""
    q = find(doc, qname)
    if q is None:
        raise KeyError("no quest called %r" % qname)
    s = str(stage).strip()
    if re.fullmatch(r"\d+", s):
        n = int(s)
        if n > len(q.get("stages", [])):
            raise KeyError("quest %r has %d stages" % (q["name"], len(q.get("stages", []))))
        return n
    for i, st in enumerate(q.get("stages", []), 1):
        if st.get("name", "").strip().lower() == s.lower():
            return i
    if s.lower() in ("not begun", "none", "nothing"):
        return 0
    raise KeyError("quest %r has no stage %r" % (q["name"], s))


# ---- what the build adds to an event's script ----------------------------------------------
def wrap(doc, mapname, event):
    """(script text with the quests' stage changes and gates, number of lines put before it)."""
    src = event.get("script", "")
    eid = event.get("id")
    pre, post = [], []
    gate_conds = []
    for q in doc.get("quests", []):
        cn = counter_name(q["name"])
        stages = q.get("stages", [])
        for n in range(len(stages), 0, -1):              # (from the last: one step a visit)
            if [mapname, eid] in [list(b) for b in stages[n - 1].get("begins", [])]:
                pre += ["if counter %s = %d" % (cn, n - 1), "    counter %s = %d" % (cn, n), "end"]
        for g in q.get("gates", []):
            if len(g) >= 4 and g[0] == mapname and g[1] == eid:
                lo, hi = int(g[2]), int(g[3])
                gate_conds.append("counter %s >= %d and counter %s <= %d" % (cn, lo, cn, hi))
    if gate_conds:
        pre.append("if " + " and ".join(gate_conds))
        post.append("end")
    if not pre:
        return src, 0
    return "\n".join(pre + [src] + post), len(pre)


def quest_events(doc, mapname, eid):
    """What the quests do at this event: [(quest name, 'begins stage 2 (Cave)' / 'only at 2-3')]."""
    out = []
    for q in doc.get("quests", []):
        for n, st in enumerate(q.get("stages", []), 1):
            if [mapname, eid] in [list(b) for b in st.get("begins", [])]:
                out.append((q["name"], "begins stage %d (%s)" % (n, st.get("name", ""))))
        for g in q.get("gates", []):
            if len(g) >= 4 and g[0] == mapname and g[1] == eid:
                out.append((q["name"], "runs only at stages %d-%d" % (int(g[2]), int(g[3]))))
    return out


# ---- the journal's numbers ---------------------------------------------------------------
def numbers(doc, shuffle=False, seed=None):
    """Every entry its own number (true and false entries alike).  New entries get the next
    numbers; shuffle=True deals them all out again at random (a printed journal then no longer
    matches the game: print it again)."""
    j = journal(doc)
    names = [e["name"].strip().lower() for e in j["entries"]]
    nums = {k: v for k, v in j["numbers"].items() if k in names}
    if shuffle:
        order = list(range(1, len(names) + 1))
        random.Random(seed).shuffle(order)
        nums = dict(zip(names, order))
    else:
        used = set(nums.values())
        nxt = 1
        for k in names:
            if k not in nums:
                while nxt in used:
                    nxt += 1
                nums[k] = nxt
                used.add(nxt)
    j["numbers"] = nums
    return nums


def entry_number(doc, name):
    k = name.strip().lower()
    nums = numbers(doc)
    if k not in nums:
        raise KeyError("no journal entry called %r" % name)
    return nums[k]


def substitute(doc, text):
    """{journal NAME} -> the entry's number."""
    return re.sub(r"\{journal\s+([^}]+)\}", lambda m: str(entry_number(doc, m.group(1))), text, flags=re.I)


FALSE_STARTERS = [
    ("false: the well", "The old well-keeper swears the village well runs down to the goblins' hall. "
                        "Climb down at midnight, he says, and you will come up behind them."),
    ("false: the bells", "Goblins cannot abide the sound of church bells. Ring the bell and they will "
                         "throw down their spears and flee."),
    ("false: the pedlar's map", "The pedlar's map shows a second way into the cave: behind the "
                                "waterfall on the eastern hill, where no goblin keeps watch."),
    ("false: the hearthstone", "The elder's brother whispers that the crown was never stolen at all. "
                               "It lies under the elder's own hearthstone, and he knows it."),
    ("false: the spider", "The great spider is blind. A man who stands perfectly still in its web "
                          "cannot be found, and may walk out when it sleeps."),
]


def add_false_starters(doc):
    """Some false entries to begin with (edit them: they should sound as true as the true ones)."""
    j = journal(doc)
    have = {e["name"].lower() for e in j["entries"]}
    n = 0
    for name, text in FALSE_STARTERS:
        if name not in have:
            j["entries"].append({"name": name, "text": text, "false": True, "quest": ""})
            n += 1
    numbers(doc)
    return n


def export_html(doc, path, title=None):
    """The printed journal: every entry, true and false, in number order."""
    nums = numbers(doc)
    j = journal(doc)
    ents = sorted(j["entries"], key=lambda e: nums[e["name"].strip().lower()])
    t = html.escape(title or doc.get("title", "The Adventure"))
    body = []
    for e in ents:
        n = nums[e["name"].strip().lower()]
        paras = "".join("<p>%s</p>" % html.escape(p) for p in e.get("text", "").split("\n\n") if p.strip())
        body.append('<div class="e"><h2>%d</h2>%s</div>' % (n, paras or "<p></p>"))
    page = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>%s - Journal</title>
<style>
 body { font-family: Georgia, 'Times New Roman', serif; max-width: 46em; margin: 2em auto; padding: 0 1.5em;
        color: #222; line-height: 1.5; }
 h1 { text-align: center; font-variant: small-caps; letter-spacing: .08em; margin-bottom: .2em; }
 .sub { text-align: center; font-style: italic; margin-bottom: 2.5em; }
 .cols { column-count: 2; column-gap: 2.5em; }
 .e { break-inside: avoid; margin-bottom: 1.4em; }
 .e h2 { font-size: 1.1em; margin: 0 0 .2em; }
 .e h2::before { content: "Entry "; font-weight: normal; font-variant: small-caps; }
 p { margin: 0 0 .5em; text-align: justify; }
 @media print { body { margin: 0; } }
</style></head><body>
<h1>%s</h1><div class="sub">The Journal. Read an entry only when the game tells you to.</div>
<div class="cols">%s</div>
</body></html>""" % (t, t, "\n".join(body))
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return len(ents)


def export_pdf(doc, path, title=None):
    """The journal as a PDF with every entry hidden until it is clicked (journalpdf.py)."""
    from .journalpdf import make_pdf
    nums = numbers(doc)
    ents = sorted(journal(doc)["entries"], key=lambda e: nums[e["name"].strip().lower()])
    data = make_pdf(title or doc.get("title", "The Adventure"),
                    [(nums[e["name"].strip().lower()], e.get("text", "")) for e in ents])
    with open(path, "wb") as f:
        f.write(data)
    return len(ents)


def export_text(doc, path):
    nums = numbers(doc)
    j = journal(doc)
    ents = sorted(j["entries"], key=lambda e: nums[e["name"].strip().lower()])
    with open(path, "w", encoding="utf-8") as f:
        f.write("%s - THE JOURNAL\n\n" % doc.get("title", "THE ADVENTURE"))
        for e in ents:
            f.write("ENTRY %d\n%s\n\n" % (nums[e["name"].strip().lower()], e.get("text", "").strip()))
    return len(ents)
