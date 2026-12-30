"""
The event script language: simple English-like lines, one statement per line, blocks closed with
`end`.  Compiled to the engine's bytecode.

    # an innkeeper
    picture innkeeper
    say "Welcome, travellers! A room is 5 shillings."
    choose "Rent a room" "Leave"
    if choice 1
        take money 5s
        if paid
            rest
            say "You sleep soundly."
        else
            say "Come back when you have the coin."
        end
    end

Statements
    say "text" ["more text" ...]        text in the text window ("\\n" = new line)
    pause                               wait for a key        clear    clear the text window
    picture NAME   /  picture off       show a picture in the view window
    choose "A" "B" ...                  a menu (up to 9); then  if choice 2 ...
    shop NAME                           a shop made in the shop editor
    set flag NAME   /   clear flag NAME
    counter NAME = N  /  counter NAME + N  /  counter NAME - N
    give money £1 5s 6d  /  take money 15s (the player counts it out; then: if paid)  /  give xp N
    give notes 3 £5  /  give note £1  /  give forged notes 2 £5   (bank notes: weigh nothing)
    tavern The Green Dragon             a tavern: roll up new characters, take on characters who
                                        wait there, leave characters there (saved to the drive,
                                        with their things)
    tavern The Green Dragon transfer out          ... a transfer tavern: those left here are
    tavern The Green Dragon transfer in and out   marked as free to go to another adventure;
                                        "in and out": characters from other adventures may
                                        arrive here (an ordinary tavern only takes back its own)
    bank                                the bank: the player hands in money, then takes the same
                                        back (less the fee) in the coins and notes they pick;
                                        no till; it refuses forged notes
    detect forgeries                    the party's forged notes are known for what they are;
                                        then  if result 1  (some were found)
                                        (money: pounds, shillings, pence - 12d = 1s, 20s = £1;
                                        a bare number is shillings; "gold" works like "money")
    give item NAME  /  take item NAME   give item NAME to 2  (the party's 2nd character: a
                                        spellbook makes them a caster of its magic)
    till N                              (shops) trade using shop N's till (shops are numbered
                                        from 0 in the shop editor's order)
    trade buy ITEM for 15s              the party buys: they pay in coins and the till gives change
    trade sell ITEM for 7s 6d           the party sells: the till pays, if it has the coins
                                        (result 1 sold, 0 not theirs, 2 no money, 3 they kept
                                        it: they wanted coin, the till had only notes)
                                        then  if result 1 (done)  0 (no money / hasn't got it)
                                        2 (no change / the till can't pay)  3 (no room to carry it)
    basket add ITEM for 15s             (shops) put it in the basket: result 1 in, 3 no room
                                        for it in the packs, 4 the basket is full (8 things)
    basket buy                          pay for everything in the basket at once (results as
                                        trade buy); the basket is emptied either way
    basket empty                        put it all back
    pawnbroker 1 40 120                 pawnbroker 1's screens (1-6, in Shops' order): he buys
                                        anything the party carries at 40% of its worth and sells
                                        his own shelf at 120% (the shelves are kept on the drive
                                        and in each saved game; set up in Shops)
    sell list ITEM = 7s 6d; ITEM = 1s   (shops) the party sells: a screen of what they carry of
                                        these, lettered, at these prices; a letter sells one
                                        (the till pays, as trade sell), X goes back
    fight 3 Orc, 1 Ogre Chief           tactical combat; then  if won / if fled
    damage party 2d6   /   damage someone 1d4+1
    heal party   /   heal party 10
    check strength 20 [best|each|one]   a skill check: d20 + STR (DEX, CON, INT, CHA) against 20 - by the
                                        party's best at it, by everyone, or by one the player
                                        picks; a 20 always passes, a 1 always fails.  Then
                                        if passed / if failed;  result N (how many failed);
                                        say "{who} forces the door."  (who tried / first failed)
                                        damage failed 1d6  /  damage who 1d4
    raise dead                          the party's dead live again (1 hit point): a temple's work
    graveyard   /  graveyard with Spade the graveyard plane: read the stones of the fallen; with a
                                        Shovel (or the item named) dig one up: the body joins
    rest                                8 hours' rest: everyone eats a meal of food from the packs,
                                        and those who aren't hungry heal fully
    feed party                          a good meal that uses no food (an inn's supper)
    feed party fully                    a magic feast: the meal, and all hunger gone at once
    pass 2 hours  /  pass 30 minutes    time passes (also: pass 1 day, wait 1 hour 15 minutes)
    teleport X Y [facing N|E|S|W]       go to map NAME X Y [facing N|E|S|W]
    turn left|right|around|randomly     face north|east|south|west     (the party turned round)
    push forward|back|left|right [N]    moved N squares (1) that way, relative to its facing;
                                        a wall stops it (doors don't); nothing happens on the way
    reputation up 1 / reputation down 2 / reputation = Honest   (raise / lower reputation 1 too)
                                        the party's name, 1-10 (ADVENTURE SETTINGS: the names);
                                        a forged note spotted when paying lowers it by itself
    if reputation >= Respected          (or at least / at most / above / below / is, a name or 1-10)
    say "They call you {reputation}."   the reputation's name now
    afflict someone poison              (party / someone / who / failed; poison or disease)
                                        poison takes 1 hit point an hour (never the last);
                                        the afflicted don't heal by resting
    cure party / cure who poison        (cure alone: everyone, of everything)
    if someone is poisoned              (diseased / sick: either); they count as failed, {who}
    rumour  /  rumour MAPNAME           a tavern rumour of this map (EDIT RUMOURS), at random:
                                        says the map's lead line with its journal entry's number
    ask "What is the word?"             the player types an answer (12 letters at most) ...
    if answer "GRAIL", "THE GRAIL"      ... and the script checks it: any of these, exactly
    if party has light                  someone carries a light (an item of type light)
    if A and B / if A or B              conditions joined ('and' before 'or')
    block                               step back to where the party came from
    stop                                end the event          win game  /  lose game
    if quest NAME is STAGE              STAGE: a number or a stage's name (0 not begun); also >= < ...
    set quest NAME to STAGE             (stages begin by themselves at the events the quest names)
    say "READ JOURNAL ENTRY {journal NAME}."   the printed journal's entry number
    say "Chalked by the door: {mark thief SAFE}"   a class's secret marks - a pair, read with the
                                        code wheel; nobody of that class in the party: a pair that
                                        spells nothing to that class
    if someone is a thief               (fighter, priest, mage, thief: someone standing)
    if someone carries more than 100 lb   a standing character's load (pack, worn things, coins)
    if party carries more than 300 lb     the standing characters' loads together
                                        - those carrying too much (for the party: everyone standing)
                                        count as failed:  damage failed 1d4,  {who}
    if searched                         the party searched the square (L) rather than stepped onto
                                        it - for an event that happens on both
    pick someone ["WHO DRINKS?"]        the player picks a standing character (1-6); then {who},
                                        damage who 1d4, afflict who poison, cure who
    sub NAME ... end   /   call NAME    a part of the script used from several places (return
                                        leaves it early)
Loops (closed with `end`; `break` leaves the loop, `next` goes round again at once):
    while CONDITION ... end             as long as the condition holds
    for NAME from 1 to 5 ... end        counter NAME counts 1, 2 ... 5 (0-255; `down to` counts down)
    repeat 3 ... end                    three times
Conditions (if / while / else / end; `not` in front of any):
    choice N   flag NAME   has ITEM   money >= £1 10s   counter NAME >= N   chance N   won   fled   paid
    passed   failed (the last check)   result N   hungry (someone is)   hour >= 18 (the clock: 0-23)
"""
import re

OP = {"end": 0, "say": 1, "pause": 2, "clear": 3, "pic": 4, "menu": 5, "jmp": 6, "jz": 7, "jnz": 8,
      "setf": 9, "clrf": 10, "testf": 11, "setv": 12, "addv": 13, "cmpv": 14, "goldp": 15, "goldm": 16,
      "itemp": 17, "itemm": 18, "hasitem": 19, "tele": 20, "gomap": 21, "combat": 22, "damage": 23,
      "heal": 24, "random": 25, "not": 26, "xp": 27, "block": 28, "rest": 29, "endgame": 30, "chance": 31,
      "cmpgold": 32, "call": 33, "ret": 34, "setreg": 35, "till": 36, "shopsells": 37, "shopbuys": 38,
      "feed": 39, "pass": 40, "hungry": 41, "cmphour": 42, "itemto": 43, "bank": 44, "notes": 45,
      "detect": 46, "tavern": 47, "graveyard": 48, "raise": 49,
      "check": 50, "sayw": 51, "isclass": 52, "searched": 53, "heavy": 54,
      "move": 55, "light": 56, "ask": 57, "answer": 58,
      "rumour": 59, "basket": 60, "sellmode": 61}
ATTRS = {"strength": 15, "str": 15, "dexterity": 16, "dex": 16, "constitution": 17, "con": 17,
         "charisma": 0, "cha": 0, "intelligence": 1, "int": 1}   # (0, 1: beside the record - S_CHA, S_INT)
CHECK_WHO = {"": 0, "best": 0, "each": 1, "everyone": 1, "all": 1, "one": 2, "pick": 2, "chosen": 2}
CMP = {"=": 0, "==": 0, "is": 0, "!=": 1, "<>": 1, "<": 2, ">": 3, "<=": 4, ">=": 5}
REP_COUNTER = 60                                # the party's reputation (counter 60: 1-10, 0 none)
REP_NAMES = ["Outlaw", "Villain", "Knave", "Suspect", "Stranger", "Honest", "Trusted", "Respected",
             "Renowned", "Heroic"]
AFFL = {"poison": 1, "poisoned": 1, "disease": 2, "diseased": 2, "sick": 3, "afflicted": 3,
        "affliction": 3, "afflictions": 3, "all": 3, "everything": 3}
WHO = {"party": 0, "everyone": 0, "someone": 1, "one": 1, "who": 2, "tried": 2, "failed": 3}
FACE = {"N": 0, "E": 1, "S": 2, "W": 3, "NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}


class ScriptError(Exception):
    def __init__(self, line, msg):
        super().__init__("line %d: %s" % (line, msg))
        self.line, self.msg = line, msg


def screen_codes(text):
    out = bytearray()
    for ch in text.upper():
        o = ord(ch)
        if ch == "\n":
            out.append(0xFD)
        elif 65 <= o <= 90:
            out.append(o - 64)
        elif 32 <= o <= 63:
            out.append(o)
        elif ch == "@":
            out.append(0)
        elif ch == "£":
            out.append(28)
        else:
            out.append(32)
    return bytes(out)


def _strings(s, n):
    out, pos = [], 0
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', s):
        out.append(m.group(1).replace("\\n", "\n").replace('\\"', '"'))
    if not out:
        raise ScriptError(n, 'text must be in "quotes"')
    return out


class Compiler:
    """Compiles one event's script. `names` resolves the project's things:
    names.flag(name) names.counter(name) names.item(name) names.monster(name)
    names.picture(name) names.map(name) -> numbers (raise KeyError if unknown)."""

    def __init__(self, names, base=0x8000):
        self.names = names
        self.base = base

    def compile(self, text, at, common=None, last="end"):
        """-> bytes placed at absolute address `at`.  common: {"sub name": address} - the common
        scripts a `call` can reach when the script has no sub of that name.  last: "ret" for a
        common script itself (it returns to the script that called it)."""
        self.code = bytearray()
        self.at = at
        self.fix = []           # (offset in code, label)
        self.labels = {}
        self.nlab = 0
        lines = [(n + 1, l.strip()) for n, l in enumerate(text.split("\n"))]
        lines = [(n, l) for n, l in lines if l and not l.startswith("#") and not l.startswith("//")]
        self.lines = lines
        self.i = 0
        self.loops = []         # (label to go round again, label after the loop)
        self.nrep = 0
        self.calls = []
        self.block(top=True)
        self.emit(last)
        for ln, lab in self.calls:
            if lab not in self.labels:
                if common and lab in common:
                    self.labels[lab] = common[lab]
                elif common is None:
                    raise ScriptError(ln, "no 'sub %s' in this script" % lab[4:])
                else:
                    raise ScriptError(ln, "no 'sub %s' in this script, and no common script %s"
                                      % (lab[4:], lab[4:].upper()))
        for off, lab in self.fix:
            a = self.labels[lab]
            self.code[off] = a & 0xFF
            self.code[off + 1] = a >> 8
        return bytes(self.code)

    # ---------------------------------------------------------------- emitting
    def emit(self, op, *args):
        self.code.append(OP[op])
        for a in args:
            if isinstance(a, (bytes, bytearray)):
                self.code += a
            else:
                self.code.append(a & 0xFF)

    def emit16(self, v):
        self.code += bytes([v & 0xFF, (v >> 8) & 0xFF])

    def label(self):
        self.nlab += 1
        return "L%d" % self.nlab

    def place(self, lab):
        self.labels[lab] = self.at + len(self.code)

    def jump(self, op, lab):
        self.code.append(OP[op])
        self.fix.append((len(self.code), lab))
        self.code += b"\0\0"

    # ---------------------------------------------------------------- parsing
    def block(self, top=False):
        while self.i < len(self.lines):
            n, l = self.lines[self.i]
            w = l.split(None, 1)
            kw = w[0].lower()
            if kw in ("end", "else"):
                if top:
                    raise ScriptError(n, "'%s' without 'if', 'while', 'for' or 'repeat'" % kw)
                return kw
            self.i += 1
            self.statement(n, l, kw, w[1] if len(w) > 1 else "")
        if not top:
            raise ScriptError(self.lines[-1][0] if self.lines else 0, "'if', 'while', 'for' or 'repeat' without 'end'")
        return None

    def num(self, s, n, lo=0, hi=65535):
        try:
            v = int(s)
        except ValueError:
            raise ScriptError(n, "%r is not a number" % s)
        if not lo <= v <= hi:
            raise ScriptError(n, "%d is not between %d and %d" % (v, lo, hi))
        return v

    def look(self, kind, name, n):
        try:
            return getattr(self.names, kind)(name.strip().strip('"'))
        except KeyError as ex:
            raise ScriptError(n, "no %s called %r" % (kind, name.strip().strip('"')))

    def rep_info(self, n):
        info = getattr(self.names, "reputation", None)
        on, names = info() if info else (True, list(REP_NAMES))
        if not on:
            raise ScriptError(n, "this adventure has no reputation (ADVENTURE SETTINGS: reputation)")
        return names

    def rep_level(self, v, n):
        """'Respected' or '8' -> 8."""
        names = self.rep_info(n)
        v = v.strip().strip('"')
        if re.fullmatch(r"\d+", v):
            return self.num(v, n, 1, 10)
        for i, nm in enumerate(names, 1):
            if nm.strip().lower() == v.lower():
                return i
        raise ScriptError(n, "no reputation called %r (they are: %s)" % (v, ", ".join(names)))

    def rep_change(self, n, d):
        """The reputation up (d > 0) or down by |d|, staying within 1-10."""
        self.rep_info(n)
        k = abs(d)
        if not 1 <= k <= 9:
            raise ScriptError(n, "the reputation goes up or down 1 to 9 levels at a time")
        other, end = self.label(), self.label()
        if d > 0:                               # above 10 - k: to 10
            self.emit("cmpv", REP_COUNTER, CMP[">"], 10 - k)
            self.jump("jz", other)
            self.emit("setv", REP_COUNTER, 10)
        else:                                   # k or less: to 1
            self.emit("cmpv", REP_COUNTER, CMP["<="], k)
            self.jump("jz", other)
            self.emit("setv", REP_COUNTER, 1)
        self.jump("jmp", end)
        self.place(other)
        self.emit("addv", REP_COUNTER, d & 0xFF)
        self.place(end)

    def statement(self, n, l, kw, rest):
        r = rest.strip()
        lr = r.lower()
        if kw == "say":
            if "{journal" in r.lower():                  # {journal NAME}: that entry's number
                look = getattr(self.names, "journal", None)
                def num(m):
                    try:
                        return str(look(m.group(1))) if look else "?"
                    except KeyError:
                        raise ScriptError(n, "no journal entry called %r (Edit journal)" % m.group(1).strip())
                r = re.sub(r"\{journal\s+([^}]+)\}", num, r, flags=re.I)
            if "{mark" in r.lower():                     # {mark thief SAFE}: a class's secret sign
                self.say_marks(r, n)
                return
            if re.search(r"\{reputation\}", r, re.I):     # the reputation's name, as it is now
                names = self.rep_info(n)
                end = self.label()
                for i, nm in enumerate(names, 1):
                    nxt = self.label()
                    if i < len(names):
                        self.emit("cmpv", REP_COUNTER, CMP["="], i)
                        self.jump("jz", nxt)
                    self.statement(n, l, "say", re.sub(r"\{reputation\}", nm.replace('"', "'"), r, flags=re.I))
                    if i < len(names):
                        self.jump("jmp", end)
                        self.place(nxt)
                self.place(end)
                return
            for s in _strings(r, n):
                parts = re.split(r"\{who\}", s, flags=re.I)
                if len(parts) == 1:
                    self.emit("say", screen_codes(s) + b"\xff")
                    continue
                if len(s) + 10 * (len(parts) - 1) > 120:
                    raise ScriptError(n, "a text with {who} can be at most 120 letters with the name")
                self.emit("sayw", b"\xfc".join(screen_codes(x) for x in parts) + b"\xff")
        elif kw == "pause":
            self.emit("pause")
        elif kw == "clear":
            self.emit("clear")
        elif kw == "picture":
            if lr in ("off", "none", "view"):
                self.emit("pic", 255)
            else:
                self.emit("pic", self.look("picture", r, n))
        elif kw in ("choose", "menu"):
            opts = _strings(r, n)
            if not 1 <= len(opts) <= 9:
                raise ScriptError(n, "a choice has 1 to 9 options")
            self.code.append(OP["menu"])
            self.code.append(len(opts))
            for o in opts:
                self.code += screen_codes(o)[:20] + b"\xff"
        elif kw == "set" and lr.startswith("quest"):          # set quest NAME to STAGE
            m = re.match(r"quest\s+(.+?)\s+to\s+(.+)$", r, re.I)
            if not m:
                raise ScriptError(n, "write: set quest Goblin Crown to 2  (or to a stage's name)")
            self.emit("setv", self.look("counter", "quest " + m.group(1).strip(), n), self.stage(m.group(1), m.group(2), n))
        elif kw == "set" and lr.startswith("flag"):
            self.emit("setf", self.look("flag", r[4:], n))
        elif kw == "clear" and lr.startswith("flag"):
            self.emit("clrf", self.look("flag", r[4:], n))
        elif kw == "counter":
            m = re.match(r"(.+?)\s*([=+\-])\s*(\d+)$", r)
            if not m:
                raise ScriptError(n, "write: counter NAME = 3  (or + 1, - 1)")
            v = self.look("counter", m.group(1), n)
            k = self.num(m.group(3), n, 0, 255)
            if m.group(2) == "=":
                self.emit("setv", v, k)
            else:
                self.emit("addv", v, (k if m.group(2) == "+" else -k) & 0xFF)
        elif kw == "give" and re.match(r"(forged\s+)?notes?\b", r, re.I):
            m = re.match(r"(forged\s+)?notes?\s+(?:(\d+)\s*(?:x\s*)?)?[£l]?\s*(1|5)$", r, re.I)
            if not m:
                raise ScriptError(n, "write: give notes 3 £5  /  give note £1  /  give forged notes 2 £5")
            cnt = int(m.group(2) or 1)
            if not 1 <= cnt <= 255:
                raise ScriptError(n, "1 to 255 notes at a time")
            self.emit("notes", (1 if m.group(3) == "5" else 0) + (2 if m.group(1) else 0), cnt)
        elif kw == "take" and re.match(r"forged\s+notes?$", r, re.I):   # all of them, known or not
            self.emit("detect", 2)
        elif kw in ("give", "take"):
            m = re.match(r"(gold|money|item|xp|experience)\s+(.+)$", r, re.I)
            if not m:
                raise ScriptError(n, "write: %s money £1 5s / %s item NAME%s" % (kw, kw, " / give xp 100" if kw == "give" else ""))
            what, arg = m.group(1).lower(), m.group(2)
            if what in ("gold", "money"):
                pence = self.money(arg, n)
                if kw == "give":
                    # these very coins: £2 5s 6d is two sovereigns, five shillings and six pennies
                    pp, ss, dd = self.coins_written(arg, n)
                    self.code.append(OP["goldp"])
                    self.emit16(pp)
                    self.emit16(ss)
                    self.emit16(dd)
                else:
                    if pence > 65535:
                        raise ScriptError(n, "at most £273 1s 3d at a time")
                    self.code.append(OP["goldm"])
                    self.emit16(pence)
            elif what == "item":
                m2 = re.match(r"(.+?)\s+to\s+(?:character\s+)?([1-6])$", arg, re.I)
                if kw == "give" and m2:               # to one character: a spellbook makes them a caster
                    self.emit("itemto", self.look("item", m2.group(1), n), int(m2.group(2)) - 1)
                else:
                    self.emit("itemp" if kw == "give" else "itemm", self.look("item", arg, n))
            else:
                if kw == "take":
                    raise ScriptError(n, "experience can only be given")
                self.code.append(OP["xp"])
                self.emit16(self.num(arg, n))
        elif kw == "fight":
            groups = []
            for part in r.split(","):
                part = part.strip()
                if not part:
                    continue
                m = re.match(r"(\d+)\s*(?:x\s*)?(.+)$", part)
                cnt, name = (int(m.group(1)), m.group(2)) if m else (1, part)
                groups.append((self.look("monster", name, n), max(1, min(cnt, 16))))
            if not groups:
                raise ScriptError(n, "write: fight 3 Orc, 1 Ogre")
            self.code.append(OP["combat"])
            self.code.append(len(groups))
            for mid, c in groups:
                self.code += bytes([mid, c])
        elif kw == "damage":
            m = re.match(r"(party|everyone|someone|one|who|tried|checker|failed|those who failed)\s+(\d+)d(\d+)(?:\s*\+\s*(\d+))?$", r, re.I)
            if not m:
                raise ScriptError(n, "write: damage party 2d6  /  damage someone 1d4+1  /  damage failed 1d6  /  damage who 1d4")
            w = m.group(1).lower()
            who = 0 if w in ("party", "everyone") else 1 if w in ("someone", "one") else 3 if "failed" in w else 2
            self.emit("damage", who, self.num(m.group(2), n, 1, 255), int(m.group(3)), int(m.group(4) or 0))
        elif kw == "heal":
            m = re.match(r"(party|everyone)(?:\s+(\d+))?$", r, re.I)
            if not m:
                raise ScriptError(n, "write: heal party  /  heal party 10")
            self.emit("heal", 0, int(m.group(2) or 0))
        elif kw == "rest":
            self.emit("rest")
        elif kw == "feed":                            # an inn's supper: no food used
            m = re.match(r"(party|everyone)(\s+fully)?$", r, re.I)
            if not m:
                raise ScriptError(n, "write: feed party  /  feed party fully")
            self.emit("feed", 1 if m.group(2) else 0)
        elif kw in ("pass", "wait"):                  # pass 2 hours / pass 30 minutes / wait 1 hour 15 minutes
            t = re.sub(r"^time\s+", "", r.strip().lower())
            parts = re.findall(r"(\d+)\s*(hours?|hrs?|h|minutes?|mins?|m|days?)\b", t)
            if not parts or re.sub(r"(\d+)\s*(hours?|hrs?|h|minutes?|mins?|m|days?)\b|and|,|\s", "", t):
                raise ScriptError(n, "write: pass 2 hours  /  pass 30 minutes  /  pass 1 day")
            mins = sum(int(k) * (1440 if u.startswith("d") else 60 if u.startswith("h") else 1) for k, u in parts)
            if mins > 65535:
                raise ScriptError(n, "at most 45 days at a time")
            self.code.append(OP["pass"])
            self.emit16(mins)
        elif kw == "reputation" or (kw in ("raise", "lower", "set") and lr.startswith("reputation")):
            t = r if kw == "reputation" else r[len("reputation"):].strip()
            m = re.match(r"(?:(up|down|\+|-)\s*(\d+)?|(?:=|to|is)\s*(.+))$", t, re.I)
            if kw in ("raise", "lower"):
                m2 = re.match(r"(?:by\s+)?(\d+)?$", t, re.I)
                if not m2:
                    raise ScriptError(n, "write: raise reputation 1  /  lower reputation 2")
                k = int(m2.group(1) or 1)
                self.rep_change(n, k if kw == "raise" else -k)
            elif m and m.group(3):
                self.emit("setv", REP_COUNTER, self.rep_level(m.group(3), n))
            elif m and m.group(1):
                k = int(m.group(2) or 1)
                self.rep_change(n, k if m.group(1).lower() in ("up", "+") else -k)
            else:
                raise ScriptError(n, "write: reputation up 1  /  reputation down 2  /  reputation = Honest")
        elif kw == "afflict":                         # poison, disease: they stay until cured
            m = re.match(r"(party|everyone|someone|one|who|tried|failed)\s+(?:with\s+)?(poison|disease)$", lr)
            if not m:
                raise ScriptError(n, "write: afflict someone poison  /  afflict party disease  /  afflict who poison")
            self.emit("damage", WHO[m.group(1)], 0, 0xFF, AFFL[m.group(2)])
        elif kw == "cure":
            m = re.match(r"(?:(party|everyone|someone|one|who|tried|failed)\s*)?"
                         r"(?:of\s+)?(poison|disease|all|everything|afflictions?)?$", lr)
            if not m:
                raise ScriptError(n, "write: cure party  /  cure who poison  /  cure party disease")
            bits = AFFL[m.group(2) or "all"]
            self.emit("damage", WHO[m.group(1) or "party"], 0, 0xFF ^ bits, 0)
        elif kw == "teleport":
            x, y, f = self.place_args(r, n)
            self.emit("tele", x, y, f)
        elif kw in ("rumour", "rumor", "rumours", "rumors", "tales"):   # a tavern rumour, at random
            look = getattr(self.names, "rumours", None)
            try:
                tales = look(r.strip().strip('"') or None) if look else []
            except KeyError as ex:
                raise ScriptError(n, str(ex).strip('"'))
            if not tales:
                raise ScriptError(n, "this map has no rumours yet (EDIT RUMOURS)")
            if len(tales) > 60:
                raise ScriptError(n, "a map has at most 60 rumours")
            lead, nums = tales[0][1], [num for num, _ in tales]
            if "{entry}" not in lead.lower():
                lead = lead.rstrip() + " READ JOURNAL ENTRY {entry}."
            a, _, b = re.split(r"(\{entry\})", lead, maxsplit=1, flags=re.I)
            text = screen_codes(a) + b"\xfc" + screen_codes(b.replace("{entry}", "").replace("{ENTRY}", ""))
            if len(text) > 120:
                raise ScriptError(n, "the map's rumour lead line is too long (at most about 115 letters)")
            digits = b"".join(screen_codes(str(x)).rjust(3, b"\x80") for x in nums)
            self.emit("rumour", bytes([len(nums)]) + digits + text + b"\xff")
        elif kw == "turn":                            # dungeon tricks: the party turned round
            k = {"right": 4, "around": 5, "round": 5, "left": 6, "randomly": 7, "random": 7}.get(r.strip().lower())
            if k is None:
                raise ScriptError(n, "write: turn left / turn right / turn around / turn randomly")
            self.emit("move", k)
        elif kw == "face":
            k = FACE.get(r.strip().upper())
            if k is None:
                raise ScriptError(n, "write: face north / east / south / west")
            self.emit("move", k)
        elif kw == "push":                            # ... or moved, as far as the walls let it
            m = re.match(r"(forward|ahead|right|back|backward|backwards|left)(?:\s+(\d+))?(?:\s+squares?)?$",
                         r.strip(), re.I)
            if not m:
                raise ScriptError(n, "write: push back 2   (forward, back, left or right, and how many squares)")
            d = {"forward": 0, "ahead": 0, "right": 1, "back": 2, "backward": 2, "backwards": 2,
                 "left": 3}[m.group(1).lower()]
            self.emit("move", 8 + d, self.num(m.group(2) or "1", n, 1, 63))
        elif kw == "ask":                             # a typed answer: then  if answer "WORD"
            t = r.strip()
            if t:
                if not (t.startswith('"') and t.endswith('"')):
                    raise ScriptError(n, 'write: ask "What is the word?"')
                self.statement(n, l, "say", t)
            self.emit("ask")
        elif kw in ("go", "goto"):
            m = re.match(r"(?:to\s+)?map\s+(.+?)\s+(\d+)\s+(\d+)(.*)$", r, re.I)
            if not m:
                raise ScriptError(n, "write: go to map NAME 3 4 facing north")
            mid = self.look("map", m.group(1), n)
            x, y, f = self.place_args("%s %s %s" % (m.group(2), m.group(3), m.group(4)), n)
            self.emit("gomap", mid, x, y, f)
        elif kw == "block":
            self.emit("block")
        elif kw == "stop":
            self.emit("end")
        elif kw in ("win", "lose"):
            self.emit("endgame", 0 if kw == "win" else 1)
        elif kw == "if":
            self.if_(n, r)
        elif kw == "shop":
            # a shop from the shop editor: its script goes in here
            try:
                text = self.names.shop(r)
            except KeyError as ex:
                msg = ex.args[0] if ex.args and "isn't" in str(ex.args[0]) else "no shop called %r" % r
                raise ScriptError(n, msg)
            body = [(n, l.strip()) for l in text.split("\n") if l.strip()]
            self.lines[self.i:self.i] = body
        elif kw == "tavern":                          # tavern NAME [transfer out | transfer in and out]
            m = re.match(r"(.+?)(?:\s*[,:]?\s+transfer\s+(out|in\s+and\s+out|out\s+and\s+in|both))?\s*$", r, re.I)
            name = tavern_id(m.group(1)) if m else ""
            if not name:
                raise ScriptError(n, "write: tavern The Green Dragon  (or add: transfer out / transfer in and out)")
            kind = 0 if not m.group(2) else (1 if m.group(2).lower() == "out" else 2)
            tl = getattr(self.names, "taverns", None)
            if tl is not None and name not in tl:
                tl.append(name)
            self.code += bytes([OP["tavern"], len(name)]) + name.encode("ascii") + bytes([kind])
        elif kw in ("join", "npc", "hire", "dismiss") or (kw == "pay" and re.match(r"wages\b", r, re.I)):
            self.npc_statement(n, l, kw, r)
        elif kw == "pick":                            # pick someone ["WHO DRINKS?"]: the player picks
            m = re.match(r'(?:someone|a\s+character|one|who)\s*("(?:[^"\\]|\\.)*")?\s*$', r, re.I)
            if not m:
                raise ScriptError(n, 'write: pick someone   (or: pick someone "WHO DRINKS FROM THE CUP?")')
            if m.group(1):
                self.statement(n, l, "say", m.group(1))
            self.emit("check", ATTRS["str"], 1, 3)    # (a check that only asks who: then {who}, who)
        elif kw == "check":                           # check strength 20 [best|each|one] [with reputation]
            m = re.match(r"(\w+)\s+(\d+)\s*(\w*?)(\s*with\s+(?:the\s+)?reputation)?$", r, re.I)
            if not m or m.group(1).lower() not in ATTRS or m.group(3).lower() not in CHECK_WHO:
                raise ScriptError(n, "write: check strength 20  /  check dexterity 18 each  /  check charisma 15 one"
                                     "  (strength, dexterity, constitution, intelligence or charisma)")
            how = CHECK_WHO[m.group(3).lower()]
            if m.group(4):                            # the party's name helps (or hinders): 5 - level
                self.rep_info(n)
                how |= 0x80
            self.emit("check", ATTRS[m.group(1).lower()], self.num(m.group(2), n, 1, 60), how)
        elif kw == "graveyard":                       # graveyard [with ITEM]: the shovel
            m = re.match(r"(?:with\s+(.+))?$", r, re.I)
            if not m:
                raise ScriptError(n, "write: graveyard  /  graveyard with Spade")
            if m.group(1):
                tool = self.look("item", m.group(1), n)
            else:
                try:
                    tool = self.names.item("Shovel")
                except KeyError:
                    tool = 0                          # no shovel in this adventure: nobody can dig
            self.emit("graveyard", tool)
        elif kw == "raise":
            if not re.match(r"(the\s+)?dead$", r, re.I):
                raise ScriptError(n, "write: raise dead")
            self.emit("raise")
        elif kw == "bank":                            # the bank: money changed into notes or coins
            self.emit("bank")
        elif kw == "detect":                          # detect forgeries: then  if result 1  (some found)
            m = re.match(r"forger(y|ies)(\s+quietly)?$", r, re.I)
            if not m:
                raise ScriptError(n, "write: detect forgeries  (or: detect forgeries quietly)")
            self.emit("detect", 1 if m.group(2) else 0)
        elif kw == "till":                            # (shops) trade with shop N
            self.emit("till", self.num(r, n, 0, 15))
        elif kw == "trade":                           # (shops) trade buy|sell ITEM for MONEY
            m = re.match(r"(buy|sell)\s+(.+?)\s+for\s+(.+)$", r, re.I)
            if not m:
                raise ScriptError(n, "write: trade buy ITEM for 15s  /  trade sell ITEM for 7s 6d")
            pence = self.money(m.group(3), n)
            if pence > 65535:
                raise ScriptError(n, "prices go up to £273 1s 3d")
            self.code.append(OP["shopsells" if m.group(1).lower() == "buy" else "shopbuys"])
            self.code.append(self.look("item", m.group(2), n))
            self.emit16(pence)
        elif kw == "sell" and re.match(r"list\b", r, re.I):   # (shops) what the shop buys, at what
            body = r[4:].strip()                      # price: the party picks from what they carry
            pairs = [p.strip() for p in body.split(";") if p.strip()]
            if not pairs or len(pairs) > 255:
                raise ScriptError(n, "write: sell list ITEM = 7s 6d; ITEM = 1s ...")
            self.code += bytes([OP["sellmode"], len(pairs)])
            for pp in pairs:
                m = re.match(r"(.+?)\s*=\s*(.+)$", pp)
                if not m:
                    raise ScriptError(n, "write: sell list ITEM = 7s 6d; ITEM = 1s ...")
                pence = self.money(m.group(2), n)
                if pence > 65535:
                    raise ScriptError(n, "prices go up to £273 1s 3d")
                self.code.append(self.look("item", m.group(1), n))
                self.emit16(pence)
        elif kw == "pawnbroker":                      # pawnbroker N BUY% SELL%: his screens (sell.s)
            m = re.match(r"(\d+)\s+(\d+)%?\s+(\d+)%?$", r)
            if not m or not (1 <= int(m.group(1)) <= 6 and 1 <= int(m.group(2)) <= 255
                             and 1 <= int(m.group(3)) <= 255):
                raise ScriptError(n, "write: pawnbroker 1 40 120  (pawnbroker 1-6: pays 40% of a thing's "
                                     "worth, sells at 120%)")
            self.code += bytes([OP["sellmode"], 0, int(m.group(1)) - 1, int(m.group(2)), int(m.group(3))])
        elif kw == "basket":                          # (shops) several things bought at once
            m = re.match(r"add\s+(.+?)\s+for\s+(.+)$", r, re.I)
            if m:
                pence = self.money(m.group(2), n)
                if pence > 65535:
                    raise ScriptError(n, "prices go up to £273 1s 3d")
                self.code += bytes([OP["basket"], 0, self.look("item", m.group(1), n)])
                self.emit16(pence)
            elif re.match(r"(buy|pay)$", r, re.I):
                self.code += bytes([OP["basket"], 1])
            elif re.match(r"(empty|clear)$", r, re.I):
                self.code += bytes([OP["basket"], 2])
            else:
                raise ScriptError(n, "write: basket add ITEM for 15s  /  basket buy  /  basket empty")
        elif kw == "while":
            self.while_(n, r)
        elif kw == "for":
            self.for_(n, r)
        elif kw == "repeat":
            self.repeat_(n, r)
        elif kw == "sub":                             # sub NAME ... end: a part to call
            name = r.strip().lower()
            if not name:
                raise ScriptError(n, "write: sub NAME  ...  end")
            skip = self.label()
            self.jump("jmp", skip)
            self.place("sub " + name)
            saved, self.loops = self.loops, []
            kw2 = self.block()
            self.loops = saved
            if kw2 != "end":
                raise ScriptError(n, "'sub' without 'end'")
            self.i += 1
            self.emit("ret")
            self.place(skip)
        elif kw == "call":
            name = r.strip().lower()
            if not name:
                raise ScriptError(n, "write: call NAME")
            self.calls.append((n, "sub " + name))
            self.jump("call", "sub " + name)
        elif kw == "return":
            self.emit("ret")
        elif kw in ("break", "next"):
            if not self.loops:
                raise ScriptError(n, "'%s' outside a loop" % kw)
            again, after = self.loops[-1]
            self.jump("jmp", after if kw == "break" else again)
        else:
            raise ScriptError(n, "I don't know '%s'" % kw)

    def place_args(self, r, n):
        m = re.match(r"(\d+)\s+(\d+)(?:\s+facing\s+(\w+))?\s*$", r.strip(), re.I)
        if not m:
            raise ScriptError(n, "write: X Y  or  X Y facing north")
        f = 255
        if m.group(3):
            k = m.group(3).upper()
            if k not in FACE:
                raise ScriptError(n, "facing is north, east, south or west")
            f = FACE[k]
        return self.num(m.group(1), n, 0, 63), self.num(m.group(2), n, 0, 63), f

    def say_marks(self, r, n):
        """say with {mark CLASS WORD}: if someone of that class is in the party, the mark that means
        WORD to them (a pair: first, second); if not, a pair that spells nothing to them."""
        from . import marks as MK
        doc = getattr(self.names, "pr", None)
        doc = doc.doc if doc is not None else {}
        texts = _strings(r, n)
        classes = {m.group(1).lower().replace("cleric", "priest")
                   for t in texts for m in re.finditer(r"\{mark\s+(\w+)\s+([^}]+)\}", t, re.I)}
        if len(classes) != 1 or not classes <= set(MK.CLASSES):
            raise ScriptError(n, "write: {mark thief SAFE} - one class (fighter, priest, mage or thief) in a say")
        cls = classes.pop()

        lay = MK.layout(doc)

        def build(t, true):
            out = bytearray()
            pos = 0
            for m in re.finditer(r"\{mark\s+(\w+)\s+([^}]+)\}", t, re.I):
                out += screen_codes(t[pos:m.start()])
                try:                            # a pair of marks: first, second
                    i, j = MK.pair_for(doc, cls, m.group(2), lay) if true else MK.decoy(doc, cls, m.group(2), t, lay)
                except KeyError as ex:
                    raise ScriptError(n, str(ex).strip("\"'"))
                out.append(MK.code(i))
                out.append(MK.code(j))
                pos = m.end()
            return bytes(out + screen_codes(t[pos:]) + b"\xff")
        lab_else, lab_end = self.label(), self.label()
        self.emit("isclass", MK.CLASSES.index(cls))
        self.jump("jz", lab_else)
        for t in texts:
            self.emit("say", build(t, True))
        self.jump("jmp", lab_end)
        self.place(lab_else)
        for t in texts:
            self.emit("say", build(t, False))
        self.place(lab_end)

    def stage(self, qname, stage, n):
        look = getattr(self.names, "quest_stage", None)
        if look is None:
            return self.num(stage, n, 0, 255)
        try:
            return look(qname, stage)
        except KeyError as ex:
            raise ScriptError(n, str(ex).strip("\"'") + " (Edit quests)")

    def price(self, text, n):
        """`price NAME` / `price of ITEM` -> pence, or None if the text isn't one."""
        m = re.match(r"\s*price\s+(.+)$", text, re.I)
        if not m:
            return None
        look = getattr(self.names, "price", None)
        try:
            return look(m.group(1)) if look else None
        except KeyError:
            raise ScriptError(n, "no price called %r (Edit prices lists them)" % m.group(1).strip())

    def money(self, text, n):
        from . import money as M
        p = self.price(text, n)
        if p is not None:
            return p
        try:
            return M.parse(text)
        except ValueError as ex:
            raise ScriptError(n, str(ex))

    def coins_written(self, text, n):
        """The coins as written: '£2 15s' gives 2 sovereigns and 15 shillings (not normalised),
        a bare number is shillings."""
        t = text.strip().lower()
        if re.fullmatch(r"\d+", t):
            return 0, min(65535, int(t)), 0
        from . import money as M
        pr = self.price(text, n)
        if pr is not None:
            return M.coins(pr)
        p = s = d = 0
        for part in re.findall(r"(?<![a-z])[£l]\s*\d+|\d+\s*(?:£|l\b|pounds?|quid|sovereigns?|s\b|sh|shillings?|bob|d\b|pence|pennies|penny)", t):
            v = M.parse(part)
            if re.search(r"£|^l\s*\d|\d\s*l$|pound|quid|sovereign", part):
                p += v // 240
            elif re.search(r"s\b|sh|shilling|bob", part):
                s += v // 12
            else:
                d += v
        if (p, s, d) == (0, 0, 0) and M.parse(text):
            p, s, d = M.coins(M.parse(text))           # e.g. 2/6
        return min(p, 65535), min(s, 65535), min(d, 65535)

    def npc_look(self, n, name):
        try:
            return self.names.npc(name)
        except (KeyError, AttributeError):
            raise ScriptError(n, "no NPC or hireling called %r (Edit NPCs and hirelings)" % name.strip())

    def npc_op(self, k, mode):
        """the tavern op on file NPCA.. : 3 join, 4 leave (result 1: done)."""
        nm = "NPC" + chr(65 + k)
        self.code += bytes([OP["tavern"], len(nm)]) + nm.encode("ascii") + bytes([mode])

    def npc_statement(self, n, l, kw, r):
        """join npc NAME / npc NAME joins / npc NAME leaves / dismiss NAME / hire NAME /
        pay wages [NAME] - the last two written out as script lines here (they use take money)."""
        from . import money as M
        lr = r.strip()
        m = None
        if kw == "join":
            m = re.match(r"(?:npc\s+|hireling\s+)?(.+)$", lr, re.I)
            k, _c = self.npc_look(n, m.group(1))
            return self.npc_op(k, 3)
        if kw == "npc":
            m = re.match(r"(.+?)\s+(joins|leaves|goes)$", lr, re.I)
            if not m:
                raise ScriptError(n, "write: npc Old Tam joins  /  npc Old Tam leaves")
            k, _c = self.npc_look(n, m.group(1))
            return self.npc_op(k, 3 if m.group(2).lower() == "joins" else 4)
        if kw == "dismiss":
            k, _c = self.npc_look(n, re.sub(r"^(?:npc|hireling)\s+", "", lr, flags=re.I))
            return self.npc_op(k, 4)
        if kw == "hire":                              # the fee, then they join (not twice)
            name = re.sub(r"^(?:npc|hireling)\s+", "", lr, flags=re.I)
            k, c = self.npc_look(n, name)
            fee = int(c.get("fee_d", 0) or 0)
            body = ["if not npc %s is with us" % name, "join npc %s" % name]
            if fee:
                body += ["if result 1", "take money %dd" % fee, "if not paid", "npc %s leaves" % name, "end", "end"]
            body += ["end"]
        else:                                         # pay wages [NAME]: each hireling with the party
            m = re.match(r"wages(?:\s+(?:to\s+|of\s+)?(.+))?$", lr, re.I)
            if m.group(1):
                k, c = self.npc_look(n, m.group(1))
                who = [c]
            else:
                who = [c for c in self.names.pr.doc.get("npcs", [])[:16]
                       if c.get("kind") == "hireling" and int(c.get("wage_d", 0) or 0)]
            body = []
            for c in who:
                nm, w = c.get("name", ""), int(c.get("wage_d", 0) or 0)
                if not w:
                    continue
                body += ["if npc %s is with us" % nm,
                         'say "%s WANTS THE WAGES: %s."' % (nm.upper().replace('"', "'"), M.fmt(w).upper()),
                         "take money %dd" % w, "if not paid",
                         'say "%s LEAVES THE PARTY."' % nm.upper().replace('"', "'"),
                         "npc %s leaves" % nm, "end", "end"]
            if not m.group(1):
                body += ["counter days = 0"]          # (the game's own pay day counts from here)
        self.lines[self.i:self.i] = [(n, b) for b in body]

    def condition(self, n, c):
        """Emit code leaving the result in the engine's register; returns True if negated."""
        c = c.strip()
        neg = False
        if c.lower().startswith("not "):
            neg = True
            c = c[4:].strip()
        lc = c.lower()
        m = re.match(r"choice\s+(?:is\s+|=\s*)?(\d)$", lc)
        if m:
            self.emit("cmpv", 0, 0, int(m.group(1)))
            return neg
        if lc.startswith("flag "):
            self.emit("testf", self.look("flag", c[5:], n))
            return neg
        m = re.match(r"(?:npc|hireling)\s+(.+?)\s+is\s+(not\s+)?(?:with\s+(?:us|the\s+party)|here|in\s+the\s+party)$", c, re.I)
        if m:                                       # the NPC's flag: 240 + their number
            k, _c = self.npc_look(n, m.group(1))
            self.emit("testf", 240 + k)
            return neg != bool(m.group(2))
        m = re.match(r"(someone|(?:the\s+)?party)\s+carr(?:y|ies)\s+(?:more\s+than|over)\s+(\d+)\s*(?:lb|lbs|pounds?)?$", lc)
        if m:                                       # how much is carried: one character, or all
            v = self.num(m.group(2), n, 0, 65535)
            self.emit("heavy", 0 if m.group(1) == "someone" else 1, v & 255, v >> 8)
            return neg
        if re.match(r"(?:the\s+)?(?:party|someone)\s+(?:has|carries)\s+(?:a\s+)?light$", lc):
            self.emit("light")                      # a lantern, torch ... (an item of type light)
            return neg
        m = re.match(r"answer\s+(?:is\s+)?(.+)$", c, re.I)
        if m:                                       # the typed answer: one of these words
            words = re.findall(r'"([^"]*)"', m.group(1))
            if not words or re.sub(r'"[^"]*"|[\s,/]|\bor\b', "", m.group(1), flags=re.I):
                raise ScriptError(n, 'write: answer "GRAIL"   or   answer "GRAIL", "THE GRAIL"')
            yes = self.label()
            for k, w in enumerate(words):
                w = " ".join(w.upper().split())
                if len(w) > 12:
                    raise ScriptError(n, "an answer is at most 12 letters: %s" % w)
                self.emit("answer", bytes([len(w)]) + screen_codes(w))
                if k < len(words) - 1:
                    self.jump("jnz", yes)
            self.place(yes)
            return neg
        if lc in ("searched", "searching"):          # the party searched (L) rather than stepped on
            self.emit("searched")
            return neg
        m = re.match(r"(?:someone|anyone)\s+is\s+(poisoned|diseased|sick|afflicted)$", lc)
        if m:                                       # those afflicted count as failed; who: the first
            self.emit("heavy", 2, AFFL[m.group(1)], 0)
            return neg
        m = re.match(r"reputation\s*(>=|<=|!=|==|=|<|>|is\s+at\s+least|is\s+at\s+most|at\s+least|at\s+most|"
                     r"is\s+above|is\s+below|above|below|is\s+not|is)?\s*(.+)$", c, re.I)
        if m and lc.startswith("reputation"):
            op = " ".join((m.group(1) or "=").lower().split())
            op = {"is at least": ">=", "at least": ">=", "is at most": "<=", "at most": "<=", "is above": ">",
                  "above": ">", "is below": "<", "below": "<", "is not": "!=", "is": "=", "==": "="}.get(op, op)
            self.emit("cmpv", REP_COUNTER, CMP[op], self.rep_level(m.group(2), n))
            return neg
        m = re.match(r"someone\s+is\s+an?\s+(fighter|priest|cleric|mage|thief)$", lc)
        if m:                                       # someone standing in the party is of that class
            self.emit("isclass", ["fighter", "priest", "mage", "thief"].index(m.group(1).replace("cleric", "priest")))
            return neg
        if lc.startswith("has "):
            self.emit("hasitem", self.look("item", c[4:], n))
            return neg
        m = re.match(r"(?:gold|money)\s*(>=|<=|!=|==|=|<|>)\s*(.+)$", lc)
        if m:
            from . import money as M
            p_, s_, d_ = M.coins(self.money(m.group(2), n))
            self.code += bytes([OP["cmpgold"], CMP[m.group(1)]])
            self.emit16(min(p_, 65535))
            self.code += bytes([s_, d_])
            return neg
        m = re.match(r"result\s+(\d)$", lc)                # after a trade: 0 1 2 3
        if m:
            self.emit("cmpv", 61, 0, int(m.group(1)))
            return neg
        m = re.match(r"quest\s+(.+?)\s+(is not|is|>=|<=|!=|=|<|>)\s+(.+)$", c, re.I)
        if m:                                       # quest NAME is STAGE (a number or a stage's name)
            op = {"is": "=", "is not": "!="}.get(m.group(2).lower(), m.group(2))
            self.emit("cmpv", self.look("counter", "quest " + m.group(1).strip(), n), CMP[op],
                      self.stage(m.group(1), m.group(3), n))
            return neg
        m = re.match(r"counter\s+(.+?)\s*(>=|<=|!=|==|=|<|>|is)\s*(\d+)$", c, re.I)
        if m:
            self.emit("cmpv", self.look("counter", m.group(1), n), CMP[m.group(2).lower()], self.num(m.group(3), n, 0, 255))
            return neg
        m = re.match(r"chance\s+(\d+)\s*%?$", lc)
        if m:
            self.emit("chance", self.num(m.group(1), n, 0, 100))
            return neg
        if lc in ("won", "victory"):
            self.emit("cmpv", 62, 0, 1)          # counter 62 holds the last fight's result
            return neg
        if lc == "fled":
            self.emit("cmpv", 62, 0, 2)
            return neg
        if lc in ("passed", "check passed"):
            self.emit("cmpv", 63, 0, 1)          # counter 63: did the last check pass
            return neg
        if lc in ("failed", "check failed"):
            self.emit("cmpv", 63, 0, 0)
            return neg
        if lc == "paid":
            self.emit("cmpv", 61, 0, 1)          # counter 61: did the last "take gold" work
            return neg
        if lc in ("hungry", "anyone hungry", "someone hungry", "party hungry"):
            self.emit("hungry")
            return neg
        m = re.match(r"(?:hour|time)\s*(>=|<=|!=|==|=|<|>)\s*(\d+)$", lc)
        if m:
            self.emit("cmphour", CMP[m.group(1)], self.num(m.group(2), n, 0, 23))
            return neg
        raise ScriptError(n, "I don't understand the condition '%s'" % c)

    @staticmethod
    def split_words(c, word):
        """c split at ' word ' outside quotes."""
        parts, cur, q, i = [], "", False, 0
        pat = " %s " % word
        while i < len(c):
            ch = c[i]
            if ch == '"':
                q = not q
            if not q and c[i:i + len(pat)].lower() == pat:
                parts.append(cur)
                cur = ""
                i += len(pat)
                continue
            cur += ch
            i += 1
        parts.append(cur)
        return [x.strip() for x in parts]

    def cond_jump(self, n, cond, false_lab):
        """Code that goes on when cond holds and jumps to false_lab when it doesn't.  Conditions
        can be joined with 'and' and 'or' ('and' binds closer: a and b or c = (a and b) or c)."""
        terms = self.split_words(cond.strip(), "or")
        if any(not t for t in terms):
            raise ScriptError(n, "an 'or' with nothing on one side")
        true_lab = self.label()
        for k, term in enumerate(terms):
            last = k == len(terms) - 1
            nxt = false_lab if last else self.label()
            atoms = self.split_words(term, "and")
            if any(not a for a in atoms):
                raise ScriptError(n, "an 'and' with nothing on one side")
            for a in atoms:
                neg = self.condition(n, a)
                self.jump("jnz" if neg else "jz", nxt)
            if not last:
                self.jump("jmp", true_lab)
                self.place(nxt)
        self.place(true_lab)

    def if_(self, n, cond):
        lab_else, lab_end = self.label(), self.label()
        self.cond_jump(n, cond, lab_else)
        kw = self.block()
        if kw == "else":
            self.i += 1
            self.jump("jmp", lab_end)
            self.place(lab_else)
            kw = self.block()
            if kw != "end":
                raise ScriptError(n, "'if' without 'end'")
            self.i += 1
            self.place(lab_end)
        else:
            self.i += 1
            self.place(lab_else)
            self.place(lab_end)


    def loop_body(self, n, what, again, after):
        self.loops.append((again, after))
        kw = self.block()
        self.loops.pop()
        if kw != "end":
            raise ScriptError(n, "'else' belongs to an 'if', not to '%s'" % what)
        self.i += 1

    def while_(self, n, cond):
        if not cond.strip():
            raise ScriptError(n, "write: while CONDITION   (for example  while not flag door open)")
        top, after = self.label(), self.label()
        self.place(top)
        self.cond_jump(n, cond, after)
        self.loop_body(n, "while", top, after)
        self.jump("jmp", top)
        self.place(after)

    def for_(self, n, r):
        m = re.match(r"(.+?)\s+(?:from|=)\s*(\d+)\s+(down\s+)?to\s+(\d+)$", r.strip(), re.I)
        if not m:
            raise ScriptError(n, "write: for NAME from 1 to 5   (or: for NAME from 5 down to 1)")
        v = self.look("counter", m.group(1), n)
        a, b = self.num(m.group(2), n, 0, 255), self.num(m.group(4), n, 0, 255)
        down = bool(m.group(3))
        top, step, after = self.label(), self.label(), self.label()
        self.emit("setv", v, a)
        self.place(top)
        self.emit("cmpv", v, CMP[">=" if down else "<="], b)
        self.jump("jz", after)
        self.loop_body(n, "for", step, after)
        self.place(step)
        self.emit("cmpv", v, CMP["="], b)        # the last time round (works up to 255 and down to 0)
        self.jump("jnz", after)
        self.emit("addv", v, (-1 if down else 1) & 0xFF)
        self.jump("jmp", top)
        self.place(after)

    def repeat_(self, n, r):
        k = self.num(r.strip().split()[0] if r.strip() else "", n, 1, 255)
        self.nrep += 1
        try:
            v = self.names.counter("repeat %d" % (len(self.loops) + 1))
        except KeyError:
            raise ScriptError(n, "no room for another counter")
        top, step, after = self.label(), self.label(), self.label()
        self.emit("setv", v, k)
        self.place(top)
        self.loop_body(n, "repeat", step, after)
        self.place(step)
        self.emit("addv", v, 0xFF)
        self.emit("cmpv", v, CMP["="], 0)
        self.jump("jz", top)
        self.place(after)


def tavern_id(name):
    """A tavern's name as its characters' files carry it: T<name><0-9>, 16 letters at most."""
    t = re.sub(r"[^A-Z0-9 ]", "", (name or "").upper())
    t = re.sub(r"^THE ", "", t.strip())
    return re.sub(r" +", " ", t)[:14]


TAVERN_LINE = re.compile(r"^(\s*)tavern\s+(.+?)(?:\s*[,:]?\s+transfer\s+(out|in\s+and\s+out|out\s+and\s+in|both))?\s*$",
                         re.I)


def find_taverns(pr):
    """Every tavern line in the adventure's events: {tavern id: {"names": {as written},
    "places": [(map, event id, event name, x, y, kind)]}} in the order they come, and the start
    tavern (from the settings) marked."""
    out = {}
    for mname in pr.map_names():
        for e in pr.maps[mname].get("events", []):
            for line in (e.get("script") or "").split("\n"):
                m = TAVERN_LINE.match(line)
                if not m:
                    continue
                tid = tavern_id(m.group(2))
                if not tid:
                    continue
                k = 0 if not m.group(3) else (1 if m.group(3).lower() == "out" else 2)
                t = out.setdefault(tid, {"names": set(), "places": [], "start": False})
                t["names"].add(m.group(2).strip())
                t["places"].append((mname, e.get("id"), e.get("name", ""), e.get("x", 0), e.get("y", 0), k))
    st = (pr.doc.get("start", {}) or {}).get("tavern") or ""
    if st.strip():
        tid = tavern_id(st)
        t = out.setdefault(tid, {"names": set(), "places": [], "start": False})
        t["names"].add(st.strip())
        t["start"] = True
    w = pr.doc.get("win_tavern", "Heroes Rest")
    if (w or "").strip() and tavern_id(w):
        t = out.setdefault(tavern_id(w), {"names": set(), "places": [], "start": False})
        t["names"].add(w.strip())
        t["win"] = True
    return out


def common_scripts(doc):
    """{name (lower case): script} of the adventure's common scripts."""
    return {(c.get("name") or "").strip().lower(): c.get("script", "")
            for c in doc.get("common_scripts", []) if (c.get("name") or "").strip()}


CALL_LINE = re.compile(r"(?im)^\s*call\s+(.+?)\s*$")
SUB_LINE = re.compile(r"(?im)^\s*sub\s+(.+?)\s*$")


def calls_out(text):
    """The names a script calls without a sub of its own of that name (lower case)."""
    mine = {m.group(1).lower() for m in SUB_LINE.finditer(text or "")}
    return {m.group(1).lower() for m in CALL_LINE.finditer(text or "")} - mine


def common_needed(texts, commons):
    """The common scripts the scripts `texts` use, and the ones those use, in a fixed order."""
    want, todo = [], [t for t in texts]
    while todo:
        for nm in sorted(calls_out(todo.pop())):
            if nm in commons and nm not in want:
                want.append(nm)
                todo.append(commons[nm])
    return want


def check(text, names, common=True):
    """[(line, message)] of the errors in a script (empty when it compiles).  common: whether a
    `call` may reach the adventure's common scripts (events: yes; spells: no)."""
    pr = getattr(names, "pr", None)
    ext = {"sub " + k: 0x8000 for k in common_scripts(pr.doc)} if (common and pr is not None) else None
    try:
        Compiler(names).compile(text, 0x8000, ext)
        return []
    except ScriptError as ex:
        return [(ex.line, ex.msg)]


# ---- for the studio's script editor: what to colour --------------------------------------
KEYWORDS = set("""say pause clear picture choose shop set flag counter give take money gold xp notes
note forged tavern transfer bank detect forgeries item to till trade basket add empty buy sell for fight damage heal
check raise dead graveyard with rest feed party fully pass wait teleport go goto map facing block
stop win lose game if else end while from repeat break next not and or choice has chance won fled
paid passed failed result hungry hour price of best each one quest journal is searched
someone carries carry more than over lb pounds light answer left right around randomly forward back
poisoned diseased sick afflicted poison disease up down at least most above below quietly""".split())
STARTERS = set("""say pause clear picture choose shop set counter give take tavern bank detect till
trade fight damage heal check raise graveyard rest feed pass wait teleport go goto block stop win lose
if else end while for repeat break next sub call return turn face push ask rumour rumor tales
reputation afflict cure lower pick join hire dismiss npc wages""".split())


def spans(text):
    """(tag, line, start column, end column) to colour: "kw" a statement or condition word,
    "str" text in quotes, "sub" a {mark ...} / {journal ...} / {who} in a text, "num" numbers and
    money, "cmt" a # comment.  Lines count from 1."""
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        code, hashpos = line, None
        inq = False
        for i, ch in enumerate(line):           # a # outside quotes starts a comment
            if ch == '"':
                inq = not inq
            elif ch == "#" and not inq:
                hashpos = i
                break
        if hashpos is not None:
            out.append(("cmt", n, hashpos, len(line)))
            code = line[:hashpos]
        for m in re.finditer(r'"[^"]*"?', code):
            out.append(("str", n, m.start(), m.end()))
            for k in re.finditer(r"\{(mark|journal|who)\b[^}]*\}?", m.group(0), re.I):
                out.append(("sub", n, m.start() + k.start(), m.start() + k.end()))
        quoted = [(a, b) for t, _, a, b in out if t in ("str", "sub") and _ == n]
        inside = lambda i: any(a <= i < b for a, b in quoted)
        first = True
        for m in re.finditer(r"[A-Za-z]+|£?\d+[sd]?", code):
            if inside(m.start()):
                continue
            w = m.group(0)
            if w[0].isdigit() or w[0] == "£":
                out.append(("num", n, m.start(), m.end()))
            elif (first and w.lower() in STARTERS) or (not first and w.lower() in KEYWORDS):
                out.append(("kw", n, m.start(), m.end()))
            first = False
    return out
