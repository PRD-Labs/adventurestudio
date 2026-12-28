"""
Meaningful names for ECL variables.

Gold Box event scripts address everything as numbered memory: var_C04B is the party's X square,
var_4BC9 the hour of the day, var_7F79 a scratch value.  This module knows what the engine
keeps where and works out the rest from how the scripts use each variable:

  1. engine variables   - the map position, facing, colours, the clock, encounter settings,
                          the selected character's stats ... named from the Gold Box engine's
                          memory layout (the area/party blocks, shared by all six games, found
                          at a different base in Pool of Radiance) and per-game knowledge.
  2. quest variables    - persistent game memory a script writes: named from what the script does
                          with it (flags / count / stage / done / x / y / text ...) and the words
                          of the messages printed around the writes ("nomad_flags", "kobold_stage").
  3. scratch variables  - the 10 shared temporaries, the per-level variables and the script work
                          area: global fallback names (temp_3, level_var_2) and, where one script
                          uses one for a single purpose, a name local to that script ("choice").
  4. subroutines        - local label names from what the routine does (wait_for_key, ask_yes_no,
                          set_sky_colours, fight_..., encounter_...).

Names the user gave are never replaced.  Generated names are listed in names.json "_auto" so
running the namer again can refresh them; notes go to "_desc" and appear in each script's header.
"""
import re
from collections import Counter, defaultdict

from .formats import ECL_DIALECTS
from .eclc import decompile, ENTRY_NAMES

# ------------------------------------------------------------------------- reserved words
RESERVED = {"if", "else", "goto", "on", "call", "return", "exit", "also", "flags", "entry", "data",
            "w", "mem3", "text", "str", "menu", "vmenu", "random", "compare"} | set(ENTRY_NAMES)
for _ops in ECL_DIALECTS.values():
    for _v in _ops.values():
        RESERVED.add(_v[0].lower())

# ------------------------------------------------------------------------- engine knowledge
# Fixed engine variables of the C64 Gold Box engine.
ENGINE = {
    0xC04B: ("party_x", "party X square on the current map (0-15)"),
    0xC04C: ("party_y", "party Y square on the current map (0-15)"),
    0xC04D: ("facing", "party facing: 0 north, 1 east, 2 south, 3 west"),
    0xC04E: ("wall_type", "wall in front of the party on the current square"),
    0xC04F: ("square_info", "map byte of the current square (area / roof bits, high bit special)"),
    0xC059: ("view_colour", "3D view colour (C64 colour 0-15); set it, then redraw"),
    0xC05A: ("view_colour_2", "second 3D view colour (C64 colour 0-15)"),
    0x03DE: ("sound_effect", "sound number for the play-sound routine"),
    0x033D: ("map_direction", "wilderness direction 0-7 (N, NE, E ...)"),
    0x035F: ("terrain", "terrain type at the wilderness square"),
}

# Layout of the area block ("area 1"; byte offset in the DOS engine's block -> name).  Variable
# address = area base + offset / 2.  Base $4B00 in most games, $4900 in Pool of Radiance.
AREA1 = {
    0x180: ("saved_x", "party X kept while resting / during a scene"),
    0x182: ("saved_y", "party Y kept while resting / during a scene"),
    0x184: ("saved_facing", "party facing kept while resting / during a scene"),
    0x186: ("overland_x", "party X on the overland / wilderness map"),
    0x188: ("overland_y", "party Y on the overland / wilderness map"),
    0x18A: ("dungeon_map", "number of the 3D map block in use"),
    0x18E: ("time_minutes", "game clock: minutes (ones)"),
    0x190: ("time_minutes_tens", "game clock: minutes (tens)"),
    0x192: ("time_hour", "game clock: hour 0-23"),
    0x194: ("time_day", "game clock: day"),
    0x196: ("time_year", "game clock: year"),
    0x1CA: ("no_item_use", "non-zero stops characters using items in combat"),
    0x1CC: ("in_dungeon", "1 = 3D map, 0 = wilderness map (changing it switches mode)"),
    0x1CE: ("walldef_a", "wall-set loading switch"),
    0x1D0: ("walldef_b", "wall-set loading switch"),
    0x1E0: ("last_x", "party X before the last move (step back here)"),
    0x1E2: ("last_y", "party Y before the last move (step back here)"),
    0x1E4: ("last_area", "event script (area) the party came from"),
    0x1F6: ("area_view_block", "view mode of the area (1 = 3D view)"),
    0x1F8: ("game_speed", "message speed"),
    0x1FA: ("sky_colour", "outdoor sky colour (C64 colour 0-15; changes redraw the view)"),
    0x1FC: ("ground_colour", "indoor / ground colour (C64 colour 0-15; changes redraw the view)"),
    0x1FE: ("pics_on", "pictures shown"),
    0x342: ("current_city", "current city / town"),
    0x3FA: ("game_won", "255 after the end-game"),
    0x3FE: ("picture_fade", "picture fades in"),
}
LEVEL_VARS = (0x200, 0x240)     # per-level variables: cleared whenever a new event script loads

# Layout of the party block ("area 2"); base $7C00 ($6B00 in Pool of Radiance).
AREA2 = {
    0x550: ("training_classes", "classes the training hall here can train (bit mask)"),
    0x580: ("max_encounter_distance", "largest encounter distance"),
    0x582: ("encounter_distance", "encounter distance (squares)"),
    0x58C: ("monster_morale", "monster morale for the next combat (100 = fight to the end)"),
    0x58E: ("combat_result", "result of the last combat (128 / 129 = party fled ...)"),
    0x590: ("enemies_left", "enemies that left the last combat alive"),
    0x592: ("map_reloaded", "cleared when a 3D map loads"),
    0x594: ("search_flags", "1 = searching, 2 = looking"),
    0x596: ("first_strike", "teams that act first in the next combat (bits: 1 party, 2 monsters)"),
    0x5A4: ("rest_encounter_period", "minutes between random-encounter checks while resting"),
    0x5A6: ("rest_encounter_chance", "percent chance of an encounter at each check while resting"),
    0x5AA: ("tried_to_exit_map", "set when the party walks off the map edge"),
    0x5C2: ("head_picture", "portrait shown beside the text (255 = none)"),
    0x5C4: ("enter_temple", "temple entry switch"),
    0x5C6: ("keep_items", "1 = monsters' items are not dropped as treasure"),
    0x5CC: ("is_duel", "next combat is a duel"),
    0x624: ("game_area", "area (event script) number the game returns to"),
    0x666: ("combat_flag", "combat state flag"),
    0x67C: ("party_size", "characters in the party"),
    0x67E: ("remainder", "remainder of the last division"),
    0x6D8: ("enter_shop", "shop entry switch"),
    0x6DA: ("sell_rate", "shop: item value divisor when selling"),
    0x6E0: ("monster_hit_bonus", "to-hit bonus for monsters in the next combat"),
    0x6E2: ("party_hit_bonus", "to-hit bonus for the party in the next combat"),
    0x6E4: ("bonus_moves", "extra movement in the next combat"),
}
TEMPS = (0x6F2, 0x704)          # the 10 shared scratch variables: cleared when a script loads

# The selected character (address = party block base + offset, no halving).
PC = {
    0x00: ("pc_name", "selected character: name (text)"),
    0x15: ("pc_int", "selected character: intelligence"),
    0x18: ("pc_con", "selected character: constitution"),
    0x72: ("pc_race", "selected character: race"),
    0x73: ("pc_class", "selected character: class"),
    0x9B: ("pc_save_petrify", "selected character: saving throw vs petrification"),
    0xA0: ("pc_hit_dice", "selected character: hit dice"),
    0xA5: ("pc_pick_pockets", "selected character: thief skill 1"),
    0xA6: ("pc_open_locks", "selected character: thief skill 2"),
    0xA7: ("pc_find_traps", "selected character: thief skill 3"),
    0xA8: ("pc_move_silently", "selected character: thief skill 4"),
    0xA9: ("pc_hide_shadows", "selected character: thief skill 5"),
    0xAA: ("pc_hear_noise", "selected character: thief skill 6"),
    0xAB: ("pc_climb_walls", "selected character: thief skill 7"),
    0xAC: ("pc_read_languages", "selected character: thief skill 8"),
    0xB8: ("pc_control", "selected character: control (178 = joined NPC, >128 NPC)"),
    0xBB: ("pc_copper", "selected character: copper"),
    0xBD: ("pc_electrum", "selected character: electrum"),
    0xBF: ("pc_silver", "selected character: silver"),
    0xC1: ("pc_gold", "selected character: gold"),
    0xC3: ("pc_platinum", "selected character: platinum"),
    0xC9: ("pc_mu_level", "selected character: magic-user level"),
    0xD6: ("pc_sex", "selected character: sex"),
    0xD8: ("pc_alignment", "selected character: alignment"),
    0x10C: ("pc_side", "selected character: combat side (128 = with the party, 129 = against it)"),
}

# What earlier reverse engineering established for single games (overworld / travel code).
GAMES = {
    "por": {0x4A9E: ("view_mode", "255 = 3D area, otherwise wilderness"),
            0x00FB: ("map_x", "wilderness square X for the map routines"),
            0x00FC: ("map_y", "wilderness square Y for the map routines"),
            0x00B1: ("map_value", "value for / from the wilderness square routine"),
            0xC018: ("map_square", "engine routine: wilderness square at map_x, map_y"),
            0xC01B: ("read_terrain", "engine routine: terrain at the wilderness position")},
    "cok": {0x4C24: ("entry_point", "where the party enters the next area"),
            0x4C25: ("destination", "area the party travels to")},
    "dkk": {0x4C24: ("entry_point", "where the party enters the next area")},
    "cab": {0x4C9B: ("current_town", "town the party is in (travel menu)"),
            0x4C9C: ("destination", "town the party travels to"),
            0x4C9D: ("route", "index of the chosen route")},
    "ssb": {0x4C4B: ("sector", "space sector"),
            0x4CFD: ("world_x", "position on the system map: X"),
            0x4CFE: ("world_y", "position on the system map: Y"),
            0x4CFF: ("rotation", "system map rotation")},
    "buck": {},
}

def _holds(src, check):
    """Does the script's text hold the words that `check` (n words, SHA-1 prefix) stands for?"""
    if not check:
        return True
    import hashlib
    n, want = check
    for s in re.findall(r'"([^"]*)"', src):
        w = s.upper().split()
        for i in range(len(w) - n + 1):
            if hashlib.sha1(" ".join(w[i:i + n]).encode("latin1", "replace")).hexdigest().startswith(want):
                return True
    return False


# Hand-checked meanings (from reading the scripts).  "check" is (n, hash): the script's text must
# hold a run of n words whose SHA-1 starts with that hash (the game's own words are not kept
# here), so a modded script with different content keeps only the generated names.
CURATED = {
    "por": {
        "vars": {
            0x4A7C: ("nomad_flags", "nomad camp (ECL 17) bits: 1 guests of the tribe (accepted the feast), "
                                    "2 tribe hostile (party attacked / insulted them), 4 headman's battle fought, "
                                    "8 kobold raid over (camp finished)"),
            0x4A7D: ("nomad_visit", "nomad camp: 0 new, 1 lodged the first night, 2 feast night, 3 asked to stay"),
            0x4A7E: ("kobold_wave", "nomad camp: kobold raid wave reached (0-3)"),
            0x4A7F: ("nomad_battles", "nomad camp: battles fought against the nomads (the 4th brings the headman)"),
            0x4AD2: ("left_nomad_camp", "1 once the party has left the nomad camp (wilderness ECL 26 checks it)"),
            0x4AB7: ("nomad_quest", "council's nomad commission (ECL 8): 254 = nomads dealt with, 255 = done"),
        },
        "scripts": {
            17: {"check": (3, "74d819eceb08585d"),
                 "vars": {0x6E79: "situation", 0x6E82: "result", 0x6E81: "kobolds",
                          0x6E7E: "box_y2", 0x6E7F: "box_x2", 0x6E80: "box_y1", 0x9800: "when_text",
                          0x9890: "sky_by_hour"},
                 "labels": {0x9914: "encounter_kobolds", 0x9934: "encounter_nomads", 0x9960: "camp_situation",
                            0x9A12: "set_rest_encounters", 0x9A74: "add_nomad_allies",
                            0x9AB8: "check_betrayal", 0x9AD3: "roll_kobolds", 0x9B1E: "kobold_strength",
                            0x9B48: "retreat", 0x9C24: "war_cries", 0x9C59: "turn_to_sound",
                            0x9CC5: "walk_to_hut", 0x9CFD: "walk_to_clearing", 0x9D35: "step_toward",
                            0x9D63: "ask_yes_no", 0x9D7D: "wait_for_key", 0x9DA5: "set_sky_by_hour",
                            0x9DC6: "show_nomads", 0xA1AB: "leave_if_fled", 0xA1B3: "leave_camp",
                            0xA1B9: "to_wilderness", 0xAC7A: "rest_encounters_by_situation",
                            0xAC82: "retreat_box_x2", 0xAC8E: "retreat_box_y2", 0xAC9A: "retreat_box_x1",
                            0xACA6: "retreat_box_y1", 0xACB2: "retreat_to_x", 0xACBE: "retreat_to_y",
                            0xACC6: "path_to_hut", 0xAD86: "path_to_clearing", 0xAE4A: "kobold_raid"}},
        },
    },
}

STOP = set("""A AN THE AND OR OF TO IN ON AT IS ARE WAS WERE BE BEEN YOU YOUR YOURS HE HIS HIM SHE HER
THEY THEM THEIR IT ITS WE US OUR I ME MY THIS THAT THESE THOSE WITH FROM FOR AS BY INTO OUT UP DOWN
OVER THERE HERE THEN THAN WHAT WHO WHICH WHEN WHERE HOW ALL ANY SOME NO NOT YES DO DOES DID HAVE HAS
HAD WILL WOULD CAN COULD SHALL SHOULD MAY MIGHT MUST JUST ONLY VERY MORE MOST MANY MUCH ONE TWO
THREE FOUR FIVE ABOUT AFTER BEFORE AGAIN BACK AWAY OTHER EACH SUCH SEEMS SEEM LIKE ALSO BUT IF SO
SEE SEES SAYS SAY SAID TELLS TELL ASKS ASK COME COMES GOES GO GET GETS MAKE MAKES TAKE TAKES LOOK
LOOKS PRESS BUTTON RETURN CONTINUE LEAVE STAY ENTER EXIT FIND FOUND PARTY GROUP AREA ROOM WALL WAY
WHILE STILL EVEN WELL BOTH THROUGH ACROSS AROUND TOWARD TOWARDS ALONG NEAR LEFT RIGHT FRONT BEHIND
YOURSELF YOURSELVES ITSELF HIMSELF THEMSELVES ANOTHER EVERY NOTHING SOMETHING ANYTHING SOMEONE
NONE BEING HAVING DOING SINCE UNTIL UPON WITHIN WITHOUT AGAINST BETWEEN BENEATH BELOW ABOVE
TIME TIMES MOMENT LONG LITTLE LARGE SMALL GREAT GOOD BAD NEW OLD FIRST LAST NEXT FEW HUGE
TONIGHT TOMORROW TODAY APPEARS APPEAR SPOT SPOTS LOOKING CHARGE CHARGES ARRIVALS WORD WORDS
LETS LET EXCEPT POSSIBLE OCCASIONAL WEAK GIVE GIVES TOUGH GENERATE NOTICE EXAMINE OVERHEAR IDENTIFY
WAIT DELAY REGISTER FORGOTTEN TRUST WANT WANTS KNOW KNOWS THINK SURE READY ABLE UNABLE PLEASE
OKAY ENOUGH QUITE RATHER ALMOST ALREADY NEVER ALWAYS OFTEN SOON LATER NOW ONCE TWICE OPEN CLOSED
SUDDENLY QUICKLY SLOWLY CAREFULLY REALLY TRULY INDEED HOWEVER THOUGH ALTHOUGH BECAUSE UNLESS""".split())


# ------------------------------------------------------------------------- helpers
def game_of(module):
    """Which of the six games a module was unpacked from (or None)."""
    t = " ".join(str(module.meta.get(k, "")) for k in ("title", "source", "game")).lower()
    for g in ("dkk", "cok", "por", "cab", "ssb", "buck"):
        if re.search(r"(^|[^a-z])%s([^a-z]|$)" % g, t):
            return g
    dia, base = module.ecl_args()
    if base == 0x9900:
        return "por"
    if dia == "buck":
        return "buck"
    if dia == "krynn":
        return "dkk"
    return None


def layout(module, sources):
    """(area1 base, party block base) measured from the scripts: the menu result variable is the
    first shared temporary."""
    menus = Counter()
    for src in sources.values():
        for m in re.finditer(r"\bvar_([0-9A-F]{4}) = v?menu\(", src):
            menus[int(m.group(1), 16)] += 1
    t1 = 0x7F79
    for a, _ in menus.most_common():
        if (a - 0x379) & 0xFF == 0:
            t1 = a
            break
    area2 = t1 - 0x379
    area1 = 0x4900 if area2 == 0x6B00 else 0x4B00
    return area1, area2


def _words(text):
    for w in re.findall(r"[A-Z][A-Z']+", text.upper()):
        w = w.strip("'")
        if w.endswith("'S"):
            w = w[:-2]
        if len(w) < 4 or w in STOP:
            continue
        if w in ("BODIES", "ENEMIES", "ALLIES", "PARTIES", "CITIES", "ARMIES", "SUPPLIES", "FAMILIES",
                 "LADIES", "BABIES", "SPIES", "FLIES", "BELLIES", "STORIES", "COPIES", "BERRIES"):
            w = w[:-3] + "Y"
        elif w.endswith("IES"):
            w = w[:-1]
        elif w.endswith("VES") and w not in ("GLOVES", "MOVES", "CAVES", "GRAVES", "SLAVES", "WAVES"):
            w = w[:-3] + "FE" if w.endswith(("IVES",)) else w[:-3] + "F"
        elif w.endswith("ES") and w[:-2].endswith(("SH", "CH", "X")):
            w = w[:-2]
        elif w.endswith("S") and not w.endswith(("SS", "US", "IS")) and len(w) > 4:
            w = w[:-1]
        if w in STOP or len(w) < 3:
            continue
        yield w.lower()


_STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
_VAR = re.compile(r"\bvar_([0-9A-F]{4})\b")


def _clean(name):
    name = re.sub(r"[^a-z0-9_]", "", name.lower())
    return name if name and not name[0].isdigit() else ("v_" + name)


# ------------------------------------------------------------------------- usage analysis
class Usage:
    """What one script does with each variable."""

    def __init__(self, src):
        self.src = src
        self.lines = src.split("\n")
        self.f = defaultdict(lambda: defaultdict(int))
        self.consts = defaultdict(set)      # constants written
        self.cmp = defaultdict(set)         # constants compared with
        self.write_lines = defaultdict(list)
        self.any_lines = defaultdict(list)
        self._scan()

    def _scan(self):
        for i, raw in enumerate(self.lines):
            l = _STR.sub('""', raw).strip()
            if l.startswith("//") or l.startswith("data {"):
                continue
            for m in _VAR.finditer(l):
                self.any_lines[int(m.group(1), 16)].append(i)
            for m in re.finditer(r"text\(var_([0-9A-F]{4})\)", l):
                self.f[int(m.group(1), 16)]["text"] += 1
            m = re.search(r"\bon \(var_([0-9A-F]{4})\)", l)
            if m:
                self.f[int(m.group(1), 16)]["on"] += 1
            for m in re.finditer(r"\b(load_character|party_strength)\(var_([0-9A-F]{4})", l):
                self.f[int(m.group(2), 16)][m.group(1)] += 1
            for m in re.finditer(r"\[var_([0-9A-F]{4})\]", l):
                self.f[int(m.group(1), 16)]["index"] += 1
            # comparisons
            for m in re.finditer(r"(\d+) *(?:==|!=|<=|>=|<|>) *var_([0-9A-F]{4})\b|var_([0-9A-F]{4}) *(?:==|!=|<=|>=|<|>) *(\d+)\b", l):
                a = int(m.group(2) or m.group(3), 16)
                self.cmp[a].add(int(m.group(1) or m.group(4)))
            for m in re.finditer(r"compare\(var_([0-9A-F]{4}), (\d+)\)|compare\((\d+), var_([0-9A-F]{4})\)", l):
                self.cmp[int(m.group(1) or m.group(4), 16)].add(int(m.group(2) or m.group(3)))
            for m in re.finditer(r"var_([0-9A-F]{4}) *(?:==|!=|<=|>=|<|>|,) *var_(C04B|C04C)\b|var_(C04B|C04C) *(?:==|!=|<=|>=|<|>|,) *var_([0-9A-F]{4})\b", l):
                a = int(m.group(1) or m.group(4), 16)
                self.f[a]["x" if (m.group(2) or m.group(3)) == "C04B" else "y"] += 1
            # assignments
            m = re.search(r"(?:^|[;{)] *)(?:text\()?(?:mem3\()?var_([0-9A-F]{4})\)?\)? = (.+?);", l)
            if not m:
                continue
            a = int(m.group(1), 16)
            rhs = m.group(2).strip()
            self.write_lines[a].append(i)
            self.f[a]["write"] += 1
            v = "var_%04X" % a
            if re.fullmatch(r"\d+|w\(.*\)", rhs):
                self.consts[a].add(int(re.sub(r"\D", "", rhs) or 0) if rhs.isdigit() else -1)
            elif re.match(r"v?menu\(", rhs):
                self.f[a]["menu"] += 1
            elif rhs.startswith("random("):
                self.f[a]["random"] += 1
            elif re.fullmatch(r"%s \+ 1|1 \+ %s" % (v, v), rhs):
                self.f[a]["inc"] += 1
            elif re.fullmatch(r"%s - 1" % v, rhs):
                self.f[a]["dec"] += 1
            elif re.fullmatch(r"%s [|&] \d+|\d+ [|&] %s" % (v, v), rhs):
                self.f[a]["bits"] += 1
            elif rhs in ("var_C04B", "var_C04C", "var_C04D"):
                self.f[a]["pos_" + rhs[-1]] += 1
            elif re.fullmatch(r'""', rhs):
                self.f[a]["text"] += 1
            else:
                self.f[a]["calc"] += 1
            for mm in re.finditer(r"var_([0-9A-F]{4}) [|&] \d+|\d+ [|&] var_([0-9A-F]{4})", rhs):
                b = int(mm.group(1) or mm.group(2), 16)
                if b != a:
                    self.f[b]["bittest"] += 1

    def role(self, a):
        f = self.f.get(a, {})
        consts = self.consts.get(a, set())
        cmp = self.cmp.get(a, set())
        if f.get("text"):
            return "text"
        if f.get("bits") or (f.get("bittest") and not f.get("write")):
            return "flags"
        if f.get("pos_B") or (f.get("x") and not f.get("y")):
            return "x"
        if f.get("pos_C") or (f.get("y") and not f.get("x")):
            return "y"
        if f.get("pos_D"):
            return "facing"
        if f.get("inc") or f.get("dec"):
            return "stage" if f.get("on") or len(cmp) >= 3 else "count"
        if f.get("menu") and not (f.get("random") or f.get("calc") or f.get("bittest")):
            return "choice"
        if f.get("random") and not (f.get("menu") or f.get("calc")):
            return "roll"
        if f.get("party_strength"):
            return "strength"
        if f.get("load_character"):
            return "index"
        if f.get("on") or len(consts | cmp) >= 3:
            return "stage"
        if consts and consts <= {0, 1} and cmp <= {0, 1}:
            return "done"
        if consts and consts <= {0, 1, 254, 255}:
            return "state"
        if f.get("write") and not f.get("calc"):
            return "value"
        return None

    def mixed(self, a):
        """True when a scratch variable serves several purposes in this script."""
        f = self.f.get(a, {})
        kinds = sum(1 for k in ("menu", "random", "calc", "bittest", "inc", "bits", "text", "index",
                                "load_character", "party_strength") if f.get(k))
        return kinds > 1

    def _label_row(self, name):
        if not hasattr(self, "_labrows"):
            self._labrows = {}
            for i, l in enumerate(self.lines):
                m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*):\s*$", l)
                if m:
                    self._labrows[m.group(1)] = i
        return self._labrows.get(name)

    def _block_rows(self, r, follow=1):
        """Rows of the straight-line block around row r (stops at labels and jumps); a closing
        'goto L' is followed once, so guard flags take the words of the code they guard."""
        rows = []
        i = r
        while i > 0 and r - i < 12:
            if re.match(r"\s*[A-Za-z_][A-Za-z0-9_]*:\s*$", self.lines[i]) and i != r:
                break
            rows.append(i)
            i -= 1
        i = r + 1
        while i < len(self.lines) and i - r < 20:
            l = self.lines[i].strip()
            if re.match(r"[A-Za-z_][A-Za-z0-9_]*:$", l):
                break
            rows.append(i)
            m = re.match(r"goto (\w+);", l)
            if m and follow:
                t = self._label_row(m.group(1))
                if t is not None:
                    rows += self._block_rows(t + 1, follow - 1) if t + 1 < len(self.lines) else []
                break
            if l in ("exit;", "return;") or l.startswith(("goto ", "new_ecl(")):
                break
            i += 1
        return rows

    def strings_near(self, rows, span=6):
        out = Counter()
        seen = set()
        for r in rows:
            for i in self._block_rows(r):
                if i in seen:
                    continue
                seen.add(i)
                for s in _STR.findall(self.lines[i]):
                    out.update(_words(s))
        if not out:                      # no text in the block: fall back to nearby lines
            for r in rows:
                for l in self.lines[max(0, r - span): r + span + 1]:
                    for s in _STR.findall(l):
                        out.update(_words(s))
        return out

    def all_words(self):
        out = Counter()
        for s in _STR.findall(self.src):
            out.update(_words(s))
        return out


# ------------------------------------------------------------------------- subroutines
def _sub_bodies(src):
    """{label: [lines]} for sub_XXXX labels, up to the first return/exit."""
    lines = src.split("\n")
    out = {}
    for i, l in enumerate(lines):
        m = re.match(r"\s*(sub_[0-9A-F]{4}):\s*$", l)
        if not m:
            continue
        body = []
        for l2 in lines[i + 1:i + 60]:
            s = l2.strip()
            if re.match(r"(sub|L)_[0-9A-F]{4}:$", s) and body:
                if s.startswith("sub_"):
                    break
            body.append(s)
            if s in ("return;", "exit;") or s.startswith("new_ecl("):
                break
        out[m.group(1)] = body
    return out


def sub_name(body, names):
    text = "\n".join(body)
    calls = re.findall(r"\b([a-z_0-9]+)\(", _STR.sub('""', text))
    strings = _STR.findall(text)
    menus = re.findall(r"v?menu\(([^;]*)\)", text)
    if menus and len(body) <= 6:
        opts = _STR.findall(menus[0])
        if opts == ["YES", "NO"]:
            return "ask_yes_no"
        if len(opts) == 1 and re.search(r"PRESS|RETURN|CONTINUE|KEY", opts[0]):
            return "wait_for_key"
    if "combat" in calls:
        return "fight"
    if "encounter_menu" in calls:
        return "encounter"
    w = set(re.findall(r"\b([a-z_0-9]+) = ", text))
    if w and w <= {"sky_colour", "ground_colour", "view_colour", "view_colour_2"} | {
            v for v in w if v.startswith("temp_")} and w & {"sky_colour", "ground_colour", "view_colour"}:
        return "set_view_colours"
    if "load_monster" in calls:
        return "load_monsters"
    if calls and set(calls) <= {"delay", "approach"}:
        return "approach"
    if "treasure" in calls:
        return "give_treasure"
    if "new_ecl" in calls or "load_files" in calls:
        return "change_area"
    if calls and set(calls) <= {"print", "printclear"} and strings:
        ws = list(_words(strings[0]))
        if ws:
            return "say_" + ws[0]
    return None


# ------------------------------------------------------------------------- the namer
def suggest(module, log=print):
    """Work out names for the module's variables.  Returns a names.json-style dict (generated
    names only): {'global': {addr: (name, note)}, 'scripts': {id: {'vars': {...}, 'labels': {...}}}}."""
    dia, base = module.ecl_args()
    raw_src = {}
    for ch in module.container("ECLXX")["chunks"]:
        try:
            code = module.read_chunk_raw("ECLXX", ch)
            raw_src[ch["id"]] = decompile(code, dia, base, {})
        except Exception as ex:      # noqa
            log("script %d skipped: %s" % (ch["id"], ex))
    a1, a2 = layout(module, raw_src)
    game = game_of(module)
    usage = {cid: Usage(s) for cid, s in raw_src.items()}

    glob = {}
    for a, (n, d) in ENGINE.items():
        glob[a] = (n, d)
    for off, (n, d) in AREA1.items():
        glob[a1 + off // 2] = (n, d)
    for k in range((LEVEL_VARS[1] - LEVEL_VARS[0]) // 2 + 1):
        glob[a1 + LEVEL_VARS[0] // 2 + k] = ("level_var_%d" % k, "per-level variable %d (cleared when an area loads)" % k)
    for off, (n, d) in AREA2.items():
        glob[a2 + off // 2] = (n, d)
    for k in range((TEMPS[1] - TEMPS[0]) // 2 + 1):
        glob[a2 + TEMPS[0] // 2 + k] = ("temp_%d" % (k + 1), "shared scratch variable %d (cleared when an area loads)" % (k + 1))
    for off, (n, d) in PC.items():
        glob[a2 + off] = (n, d)
    for a, nd in GAMES.get(game, {}).items():
        glob[a] = nd
    try:                                   # flags of the Design screen keep their design names
        import json as _json, os as _os
        dp = module.p("design", "design.json")
        if _os.path.exists(dp):
            for fn, fa in _json.load(open(dp)).get("flags", {}).items():
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", fn) and fn.lower() not in RESERVED:
                    glob[int(fa, 16)] = (fn, "design flag (Design screen)")
    except (ValueError, OSError):
        pass
    for a, (n, d) in list(glob.items()):          # never shadow a command of the dialect
        if n.lower() in RESERVED:
            glob[a] = (n + "_var", d)
    cur = CURATED.get(game, {})
    cur_scripts = {cid: c for cid, c in cur.get("scripts", {}).items()
                   if cid in raw_src and _holds(raw_src[cid], c.get("check"))}
    if cur_scripts or not cur.get("scripts"):
        glob.update(cur.get("vars", {}))

    # engine routines called with call(var_XXXX): the view redraw and the sound player
    calls = Counter()
    sound = Counter()
    for s in raw_src.values():
        lines = s.split("\n")
        for i, l in enumerate(lines):
            m = re.search(r"call\(var_([0-9A-F]{4})\)", l)
            if m:
                a = int(m.group(1), 16)
                calls[a] += 1
                if any("var_03DE = " in x for x in lines[max(0, i - 3):i]):
                    sound[a] += 1
    redraw = [a for a, _ in calls.most_common() if a < 0x3000]
    if redraw:
        glob[redraw[0]] = ("redraw_view", "engine routine: redraw the 3D view / screen")
    for a, c in sound.items():
        if c >= 2 and a not in glob:
            glob[a] = ("play_sound", "engine routine: play sound_effect")
            break
    if 0xC01E in calls and 0xC01E not in glob:
        glob[0xC01E] = ("move_forward", "engine routine: move the party one square forward")
    rep = Counter()
    for s in raw_src.values():
        for m in re.finditer(r"(call\(var_([0-9A-F]{4})\);\s*){3,}", s):
            rep[int(m.group(2), 16)] += 1
    for a, c in rep.items():
        if a not in glob and c >= 2:
            glob[a] = ("pause", "engine routine: short pause (called several times in a row)")

    # word rarity across all scripts (for topics)
    df = Counter()
    for u in usage.values():
        df.update(set(u.all_words()))
    nscripts = max(1, len(usage))

    def ranked(counter):
        out = []
        for w, c in counter.items():
            sc = c * (1.0 + (nscripts / (1.0 + df[w])) ** 0.5)
            if w.endswith(("ed", "ing", "ly")):
                sc *= 0.3
            out.append((sc, w))
        return [w for _sc, w in sorted(out, reverse=True)]

    def topic(counter):
        r = ranked(counter)
        return r[0] if r else None

    script_topic = {cid: topic(u.all_words()) for cid, u in usage.items()}

    def scratch(a):
        return (a1 + LEVEL_VARS[0] // 2 <= a <= a1 + LEVEL_VARS[1] // 2 or
                a2 + TEMPS[0] // 2 <= a <= a2 + TEMPS[1] // 2 or
                base - 0x100 <= a < base)

    # persistent game variables nobody named yet: role + topic
    writers = defaultdict(list)
    for cid, u in usage.items():
        for a in u.write_lines:
            writers[a].append(cid)
    used_names = {n for n, _ in glob.values()}
    quest = {}
    for a in sorted(writers):
        if a in glob or scratch(a) or not (0x4000 <= a < 0x8000):
            continue
        roles = Counter()
        near = Counter()
        spread = Counter()
        for cid in set(writers[a]):
            r = usage[cid].role(a)
            if r:
                roles[r] += 1
            nw = usage[cid].strings_near(usage[cid].write_lines[a])
            near.update(nw)
            spread.update(set(nw))
        if len(set(writers[a])) > 2:      # shared by many scripts: only a word most of them share
            near = Counter({w: c for w, c in near.items() if spread[w] * 2 > len(set(writers[a]))})
        role = roles.most_common(1)[0][0] if roles else "var"
        if role == "text":
            role = "name"
        single = len(set(writers[a])) == 1
        st = script_topic.get(writers[a][0]) if single else None
        cands = []
        if st and near.get(st):
            cands.append(st)
        t = topic(near)
        if t and (near[t] >= 2 or single):
            cands.append(t)
        cands += [w for w in ranked(near) if (near[w] >= 2 or single) and w not in cands][:6]
        if st and st not in cands:
            cands.append(st)
        name = None
        for t in cands:
            n = _clean("%s_%s" % (t, role))
            if n not in used_names and n not in RESERVED:
                name = n
                break
        if not name:
            if not cands:
                continue
            k = 2
            while "%s_%d" % (_clean("%s_%s" % (cands[0], role)), k) in used_names:
                k += 1
            name = "%s_%d" % (_clean("%s_%s" % (cands[0], role)), k)
        used_names.add(name)
        where = ", ".join("ECL %d" % c for c in sorted(set(writers[a]))[:6])
        quest[a] = (name, "%s set in %s (named from its use; rename freely)" % (
            {"flags": "bit flags", "count": "counter", "stage": "progress stage", "done": "yes/no flag",
             "state": "state", "x": "X square", "y": "Y square", "name": "text", "choice": "menu choice",
             "roll": "random roll", "value": "value", "facing": "facing"}.get(role, role), where))
    glob.update(quest)

    # script-local names: scratch variables with one purpose, and subroutines
    scripts = {}
    for cid, u in usage.items():
        loc = {}
        taken = set()
        for a in sorted(set(u.any_lines)):
            if not scratch(a) or u.mixed(a):
                continue
            r = u.role(a)
            if r in (None, "value", "state"):
                continue
            if r in ("flags", "count", "stage", "done") and a < a2:
                t = topic(u.strings_near(u.write_lines.get(a) or u.any_lines[a]))
                if t:
                    r = "%s_%s" % (t, r)
            if r == "text":
                r = "text_buffer"
            nm = _clean(r)
            k = 2
            b = nm
            while nm in taken or nm in used_names or nm in RESERVED:
                nm = "%s_%d" % (b, k)
                k += 1
            taken.add(nm)
            loc[a] = nm
        # subroutines
        lab = {}
        named_src = _VAR.sub(lambda m: glob.get(int(m.group(1), 16), ("var_" + m.group(1),))[0], raw_src[cid])
        for l, body in _sub_bodies(named_src).items():
            nm = sub_name(body, glob)
            if not nm:
                continue
            nm = _clean(nm)
            k = 2
            b = nm
            while nm in taken or nm in used_names or nm in RESERVED:
                nm = "%s_%d" % (b, k)
                k += 1
            taken.add(nm)
            lab[int(l[4:], 16)] = nm
        if cid in cur_scripts:
            cs = cur_scripts[cid]
            for a, n in cs.get("vars", {}).items():
                loc = {k: v for k, v in loc.items() if v != n}
                loc[a] = n
            for a, n in cs.get("labels", {}).items():
                lab = {k: v for k, v in lab.items() if v != n}
                lab[a] = n
        if loc or lab:
            scripts[cid] = {"vars": loc, "labels": lab}
    return {"global": glob, "scripts": scripts, "layout": (a1, a2), "game": game, "topics": script_topic}


def apply(module, refresh=True, log=print):
    """Name the module's variables: keeps every name the user chose, adds (or refreshes) generated
    ones, rewrites the .c scripts and checks each compiles back to the same bytes."""
    if module.meta.get("ecl_format") != "c":
        module.convert_events_to_c()
    # analyse with no names so the user's names cannot hide usage
    s = suggest(module, log=log)
    data = module.names_data()
    auto = set(data.get("_auto", []))
    user = {k for k in data if not k.startswith("_") and k not in auto}
    user_names = {data[k] for k in user}
    desc = data.setdefault("_desc", {})
    if refresh:
        for k in auto:
            data.pop(k, None)
        auto = set()
    added = 0
    for a, (n, d) in sorted(s["global"].items()):
        key = "%04X" % a
        if key in user or n in user_names:
            continue
        if key in data and key not in auto:
            continue
        if data.get(key) != n:
            added += 1
        data[key] = n
        auto.add(key)
        if d and (key not in desc or refresh):
            desc[key] = d
    data["_auto"] = sorted(auto)
    sc_all = data.setdefault("_scripts", {})
    used_global = {v for k, v in data.items() if not k.startswith("_")}
    for cid, sc in s["scripts"].items():
        cur = sc_all.setdefault(str(cid), {})
        cauto = set(cur.get("auto", []))
        for part in ("vars", "labels"):
            tbl = cur.setdefault(part, {})
            if refresh:
                for k in [k for k in tbl if k in cauto]:
                    del tbl[k]
            for a, n in sc[part].items():
                key = "%04X" % a
                if key in tbl or n in tbl.values() or n in used_global:
                    continue
                tbl[key] = n
                cauto.add(key)
        cur["auto"] = sorted(cauto)
        for part in ("vars", "labels", "auto"):
            if not cur.get(part):
                cur.pop(part, None)
        if not cur:
            sc_all.pop(str(cid))
    module.rewrite_events(data)
    log("named %d variables and routines (game %s, area block $%04X, party block $%04X)" % (
        added, s["game"] or "?", s["layout"][0], s["layout"][1]))
    return s


def clear(module, only_auto=True):
    """Remove generated names (or all names)."""
    data = module.names_data()
    auto = set(data.get("_auto", []))
    for k in [k for k in data if not k.startswith("_") and (k in auto or not only_auto)]:
        data.pop(k)
        data.get("_desc", {}).pop(k, None)
    data["_auto"] = []
    for cid, cur in list(data.get("_scripts", {}).items()):
        ca = set(cur.get("auto", []))
        for part in ("vars", "labels"):
            for k in [k for k in cur.get(part, {}) if k in ca or not only_auto]:
                del cur[part][k]
        cur["auto"] = []
    module.rewrite_events(data)
