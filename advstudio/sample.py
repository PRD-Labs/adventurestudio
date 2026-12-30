"""
The sample adventure every new project can start from: "The Goblin Crown".
A village, the wilderness around it and a goblin cave - with an inn, a quest, a locked door,
fights, treasure, random encounters and an ending.
"""
from .project import new_dungeon, new_overworld

DIRS = {"N": (0, 0, -1), "E": (1, 1, 0), "S": (2, 0, 1), "W": (3, -1, 0)}


def set_wall(m, x, y, d, v=1):
    """Wall value v (0 open, 1 wall, 2 door, 3 secret) on side d of square x,y and the matching
    side of the neighbour."""
    k, dx, dy = DIRS[d]
    m["walls"][y][x] = (m["walls"][y][x] & ~(3 << (2 * k))) | (v << (2 * k))
    nx, ny = x + dx, y + dy
    if 0 <= nx < 16 and 0 <= ny < 16:
        k2 = (k + 2) % 4
        m["walls"][ny][nx] = (m["walls"][ny][nx] & ~(3 << (2 * k2))) | (v << (2 * k2))


def from_ascii(m, rows):
    """'#' rock, anything else open: walls go between open squares and rock."""
    m["walls"] = [[0] * 16 for _ in range(16)]
    solid = lambda x, y: not (0 <= x < 16 and 0 <= y < 16) or rows[y][x] == "#"
    for y in range(16):
        for x in range(16):
            if solid(x, y):
                continue
            for d, (k, dx, dy) in DIRS.items():
                if solid(x + dx, y + dy):
                    m["walls"][y][x] |= 1 << (2 * k)


# The sample is also the tutorial: each event's script starts with a note (# lines are notes,
# not compiled) saying what it shows, so an author can open any event and learn from it.
TIPS = {
    "Welcome": "A text the first time the party arrives. ONLY ONCE is ticked, and it stands on the\n"
               "start square: a new game begins with the start square's step events.",
    "Market": "A shop: say sets the scene, then  shop NAME  opens one made in EDIT SHOPS.\n"
              "This one sells food and simple gear, takes no bank notes, and has a small till.",
    "Innkeeper": "A picture, a thieves' secret mark ({mark CLASS WORD}, read with the code wheel),\n"
                 "a choice, a named price (EDIT PRICES) and a rest.  if paid  checks the money changed hands.\n"
                 "rumour  tells one of Elmshire's tavern rumours (EDIT RUMOURS) at random: the game gives\n"
                 "the journal entry's number, and the rumour - true or false - is read in the journal.",
    "Elder": "The quest giver. Flags remember what happened (quest_given, crown_returned);\n"
             "reputation up 3: the party's name rises (ADVENTURE SETTINGS: its ten levels);\n"
             "set quest moves the quest on (EDIT QUESTS); {journal NAME} sends the player to the\n"
             "printed journal; stop ends the event early; win game ends the adventure.",
    "Weapon shop": "A second shop: this one takes bank notes, so it can give notes in change.",
    "Temple": "heal party, and priced services:  take money price NAME  then  if paid.\n"
              "cure party  ends poison and disease (they stay until cured: poison takes a hit point\n"
              "an hour, never the last, and the afflicted don't heal by resting).",
    "Churchyard": "has checks the party's packs; graveyard opens the graveyard plane, where fallen\n"
                  "parties are buried (dig with a shovel).",
    "East gate": "choose gives the player a choice;  go to map  moves the party to another map.",
    "Well": "Happens on BOTH: stepping on gives a hint, searching (L) finds the coin.\n"
            "if searched  tells the two apart; the flag makes the coin a one-time find.",
    "Elmshire": "An overworld town tile: entering it takes the party into the town map.",
    "Goblin Cave": "if quest NAME is STAGE  checks where the quest has got to.  The cave map is\n"
                   "PITCH BLACK (map settings): without a light the view is black.  if party has light\n"
                   "checks for one (an item of kind light: a torch or lantern; it never runs out).",
    "Swamp": "A fixed fight on the overworld, once only.",
    "Bog": "How much the party carries:  if someone carries more than N lb  (pack, worn things and\n"
           "coins). The ones carrying too much count as failed, so  damage failed  hurts only them\n"
           "and {who} names the first. (if party carries more than N lb  adds up everyone.)\n"
           "afflict failed disease: the bog water makes them sick, until cured.",
    "Way out": "The way back to the overworld.",
    "Goblin guards": "A fight with mixed monsters (one shoots), and  if won  afterwards.",
    "The old gate": "A locked gate: has checks for the key, block stops the party stepping through.",
    "Spider nest": "A once-only fight with one big monster; then  afflict someone poison  and {who}\n"
                   "names the one bitten. The temple in Elmshire cures it.",
    "Treasure": "A picture, money and an item, once only.",
    "Trap": "damage someone: one character, chosen at random, takes 1d6.",
    "Talking skull": "A riddle: ask lets the player type an answer, and  if answer  checks it.\n"
                     "List every answer you'll take; different answers can lead different ways.",
    "Spinner": "A dungeon trick: turn randomly, without a word. turn left/right/around and\n"
               "face north/east/south/west turn the party too.",
    "Slime": "push back 2 slides the party two squares back from the way it faces (walls stop it).\n"
             "push forward/left/right work the same way.  chance 50  makes it happen half the time.",
    "Throne room": "The boss fight; pause waits for a key; winning sets a flag, moves the quest on\n"
                   "(the journal entry) and gives the crown and a scroll that teaches a spell.",
}


def ev(m, name, x, y, script, trigger="step", once=False):
    eid = max([e["id"] for e in m["events"]] + [0]) + 1
    tip = TIPS.get(name)
    note = "".join("# %s\n" % line for line in tip.split("\n")) if tip else ""
    m["events"].append({"id": eid, "name": name, "x": x, "y": y, "trigger": trigger, "once": once,
                        "script": note + script.strip("\n")})


VILLAGE = [
    "################",
    "#....#.........#",
    "#....#.........#",
    "#....#..####...#",
    "##.###..#..#...#",
    "#.......#..#....",
    "#.......##.#...#",
    "#..............#",
    "#.####.........#",
    "#.#..#..######.#",
    "#.#..#..#....#.#",
    "#.##.#..#....#.#",
    "#....#..##.###.#",
    "#..............#",
    "#..............#",
    "################"]

CAVE = [
    "################",
    "#......#.......#",
    "#.####.#.####..#",
    "#.#..#.....#...#",
    "#.#..#####.#.###",
    "#...........#..#",
    "#######.########",
    "#.............##",
    "#.###########..#",
    "#.#.........#..#",
    "#.#.#######.#.##",
    "#...#.....#....#",
    "###.#.###.######",
    "#.....#.......##",
    "#.#####.######.#",
    "################",
]


def build_sample(pr):
    pr.doc["title"] = "EXAMPLE: THE GOBLIN CROWN"     # (a worked example: part of the manual)
    # ---- the village
    v = new_dungeon("Elmshire", "town")
    from_ascii(v, VILLAGE)
    set_wall(v, 1, 4, "N", 2)        # inn door
    set_wall(v, 10, 4, "N", 2)       # elder's house
    set_wall(v, 3, 11, "S", 2)       # shop
    set_wall(v, 10, 12, "S", 2)      # temple
    v["walls"][5][15] &= ~(3 << 2)   # the east gate (open)
    # the market: what a freeman can afford (the shop editor's shop)
    from .shops import new_shop
    mk = new_shop("Elmshire Market")
    mk.update({"title": "THE MARKET", "greeting": "Good honest gear, at honest prices!",
               "farewell": "God keep you!", "notes": False, "cash_d": 240,
               "items": [{"item": n} for n in ("Club", "Staff", "Dagger", "Sling", "Hatchet", "Spear", "Gambeson",
                                               "Trail Rations", "Backpack", "Rope", "Torch", "Lantern",
                                               "Lamp Oil", "Tinderbox", "Crowbar", "Grapnel", "Iron Spikes",
                                               "Shovel", "Holy Symbol", "Holy Water", "Lock Picks")]})
    # Old Hamm the smith: arms and armour (he takes notes, and has more in his till)
    sm = new_shop("Hamm the Smith")
    sm.update({"title": "OLD HAMM, SMITH", "greeting": "Steel, lad. Good steel.", "farewell": "Mind the edge.",
               "cash_d": 10 * 240,
               "items": [{"item": n} for n in ("Short Sword", "Long Sword", "Broad Sword", "Falchion", "War Sword",
                                               "Great Sword", "Battle Axe", "Mace", "Morning Star", "Flail",
                                               "War Hammer", "Bill", "Halberd", "Short Bow", "Long Bow", "Crossbow",
                                               "Arrows", "Quarrels", "Leather", "Studded Jack",
                                               "Ring Mail", "Scale Mail", "Chain Mail", "Plate Mail",
                                               "Full Plate", "Buckler", "Shield", "Large Shield")]})
    pr.doc["shops"] = [mk, sm]
    ev(v, "Market", 5, 13, '''
say "Stalls crowd the square: cloth, iron, bread and cheese."
shop Elmshire Market
''')
    ev(v, "Welcome", 7, 7, '''
say "ELMSHIRE. Smoke rises from the chimneys and the villagers look worried."
''', once=True)
    ev(v, "Innkeeper", 2, 2, '''
picture innkeeper
say "Chalked low on the door post: {mark thief SAFE}"
say "Welcome to the Old Dragon! A bed for the night is tuppence."
choose "Rent a room" "Hear the tales" "Leave"
if choice 2
    rumour
end
if choice 1
    take money price Bed at the inn
    if paid
        rest
        say "You sleep soundly and wake refreshed."
    else
        say "No coin, no bed, friend."
    end
end
''')
    ev(v, "Elder", 10, 2, '''
if flag crown_returned
    say "The elder smiles. Elmshire is in your debt forever."
    stop
end
if has Golden Crown
    say "THE GOLDEN CROWN! You have saved us all."
    take item Golden Crown
    set flag crown_returned
    reputation up 3
    give money £5
    give xp 500
    pause
    say "The village celebrates long into the night. READ JOURNAL ENTRY {journal home again}."
    pause
    win game
end
if flag quest_given
    say "Please hurry. The goblins are in the cave to the east, past the river."
    stop
end
say "The village elder grips your hands."
say "Goblins stole our Golden Crown and fled to the cave in the eastern hills. Will you bring it back?"
choose "Yes" "No"
if choice 1
    set flag quest_given
    set quest Goblin Crown to Asked
    say "READ JOURNAL ENTRY {journal the elder's plea}."
    say "Bless you! Take this key - it opens the old gate deep in the cave."
    give item Iron Key
    give money 5s
else
    say "Then may the gods help us."
end
''')
    ev(v, "Weapon shop", 3, 12, '''
say "Old Hamm's smithy rings with the hammer. Arms and armour hang on every wall."
shop Hamm the Smith
''')
    ev(v, "Temple", 10, 13, '''
say "The priests of the temple heal your wounds."
heal party
choose "Raise the dead (£5)" "Cure the sick (5s)" "Leave"
if choice 1
    take money price Raise the dead
    if paid
        raise dead
        say "The priests pray over the fallen. They stir, and breathe again."
    end
end
if choice 2
    take money price Curing the sick
    if paid
        cure party
        say "Holy water and bitter herbs. The sickness passes."
    end
end
''')
    ev(v, "Churchyard", 13, 14, '''
say "The churchyard behind the temple. Old stones lean in the long grass. A gravedigger leans on his shovel."
if not has Shovel
    choose "Buy his spare shovel (6d)" "Just look"
    if choice 1
        take money price of Shovel
        if paid
            give item Shovel
        end
    end
end
graveyard
''')
    ev(v, "East gate", 15, 5, '''
say "The road leads east out of the village."
choose "Leave the village" "Stay"
if choice 1
    go to map Wilderness 4 9 facing east
end
''')
    ev(v, "Well", 12, 7, '''
if not searched
    say "An old well stands in the square. Something glints far below."
    stop
end
say "You peer down the old well."
if not flag well_coin
    set flag well_coin
    give money 4d
    say "You fish out four silver pennies!"
else
    say "Only cold water now."
end
''', trigger="both")
    pr.maps["Elmshire"] = v

    # ---- the wilderness
    w = new_overworld("Wilderness", 24, 18, 1)
    t = w["tiles"]
    for y in range(18):
        for x in range(24):
            if x in (0, 23) or y in (0, 17):
                t[y][x] = 4
    for y in range(1, 17):
        t[y][13] = 5                     # the river
    t[9][13] = 13                        # the bridge
    for x in range(4, 13):
        t[9][x] = 6
    for x in range(14, 20):
        t[9][x] = 6
    for y in range(4, 9):
        t[y][19] = 12
    t[9][19] = 14
    for (x, y) in [(6, 3), (7, 3), (8, 4), (6, 13), (7, 14), (9, 12), (16, 13), (17, 14), (18, 12), (15, 3), (5, 3), (7, 2), (8, 3), (10, 14), (2, 12), (3, 13), (16, 14)]:
        t[y][x] = 2
    for (x, y) in [(18, 2), (19, 2), (20, 2), (21, 3), (21, 4), (17, 3), (21, 5)]:
        t[y][x] = 4
    for (x, y) in [(16, 5), (17, 6), (20, 7), (21, 8)]:
        t[y][x] = 3
    t[9][3] = 7                          # Elmshire
    t[4][19] = 9                         # the cave
    t[15][5] = 11
    t[15][4] = 11                        # the bog beside the swamp
    w["encounters"] = {"chance": 8, "groups": [{"monster": "Wolf", "min": 1, "max": 3},
                                               {"monster": "Bandit", "min": 2, "max": 4},
                                               {"monster": "Giant Rat", "min": 2, "max": 5}]}
    ev(w, "Elmshire", 3, 9, '''
say "The village of Elmshire."
choose "Enter" "Pass by"
if choice 1
    go to map Elmshire 14 5 facing west
end
''')
    ev(w, "Goblin Cave", 19, 4, '''
say "A dark cave mouth. Goblin tracks lead inside."
if not party has light
    say "It is pitch black in there. You will want a torch or a lantern."
end
if quest Goblin Crown is The cave
    say "READ JOURNAL ENTRY {journal the cave mouth}."
end
choose "Enter the cave" "Not yet"
if choice 1
    go to map Goblin Cave 1 1 facing south
end
''')
    ev(w, "Swamp", 5, 15, '''
say "Something stirs in the swamp..."
fight 2 Zombie
''', once=True)
    ev(w, "Bog", 4, 15, '''
say "Black water sucks at your boots."
if someone carries more than 50 lb
    say "{who}, weighed down, sinks to the waist and swallows bog water!"
    damage failed 1d3
    afflict failed disease
end
''')
    pr.maps["Wilderness"] = w

    # ---- the goblin cave
    c = new_dungeon("Goblin Cave", "cave")
    from_ascii(c, CAVE)
    c["encounters"] = {"chance": 6, "groups": [{"monster": "Goblin", "min": 2, "max": 4},
                                               {"monster": "Giant Rat", "min": 3, "max": 6}]}
    c["dark"] = True                 # pitch black: bring a light
    set_wall(c, 7, 6, "S", 2)        # the gate
    ev(c, "Way out", 1, 1, '''
say "Daylight shines in from the cave mouth."
choose "Leave the cave" "Explore on"
if choice 1
    go to map Wilderness 19 5 facing south
end
''')
    ev(c, "Goblin guards", 3, 5, '''
say "Goblins leap from the shadows!"
fight 2 Goblin, 1 Goblin Archer
if won
    say "The guards lie still."
end
''', once=True)
    ev(c, "The old gate", 7, 7, '''
if not flag gate_open
    if has Iron Key
        say "The elder's key turns in the rusty lock. The gate swings open."
        set flag gate_open
    else
        say "A rusted iron gate bars the way south. It is locked."
        block
    end
end
''')
    ev(c, "Spider nest", 14, 9, '''
say "Webs everywhere. Something big moves above you!"
fight 1 Giant Spider
if won
    afflict someone poison
    say "{who} was bitten - the wound burns. POISON!"
end
''', once=True)
    ev(c, "Treasure", 14, 1, '''
picture treasure
say "An old chest full of coins and a gleaming blade!"
give money £1 10s
give item Magic Sword
''', once=True)
    ev(c, "Trap", 9, 3, '''
say "A stone gives way - darts fly from the walls!"
damage someone 1d6
''', once=True)
    ev(c, "Talking skull", 9, 9, '''
if flag skull_answered
    say "The skull in the niche grins at nothing."
    stop
end
say "A skull in a niche clacks its jaw: 'What goes on four legs at dawn, two at noon, three at dusk?'"
ask "Your answer?"
if answer "MAN", "A MAN", "MANKIND"
    say "'Rightly answered.' The jaw drops open and coins spill out!"
    give money 5s
    set flag skull_answered
else
    if answer "SPHINX", "THE SPHINX"
        say "'I asked the riddle, not who first asked it.'"
    else
        say "The skull says nothing more. Perhaps come back with a better answer."
    end
end
''')
    ev(c, "Spinner", 10, 5, '''
turn randomly
''')
    ev(c, "Slime", 3, 4, '''
if chance 50
    say "Slime! Your feet go from under you and you slide back."
    push back 2
end
''')
    ev(c, "Throne room", 1, 13, '''
if flag king_dead
    stop
end
picture goblin king
say "On a throne of bones sits the GOBLIN KING, the Golden Crown on his head!"
pause
fight 1 Goblin King, 2 Goblin, 2 Goblin Archer, 1 Ogre
if won
    set flag king_dead
    say "The Goblin King falls. You take the Golden Crown! READ JOURNAL ENTRY {journal the king's hall}."
    give item Golden Crown
    say "Under the throne, a scroll in a priest's hand: CREATE FOOD."
    give item Food Scroll
end
''')
    pr.maps["Goblin Cave"] = c
    pr.doc["start"] = {"map": "Elmshire", "x": 7, "y": 7, "facing": "N", "tavern": "The Old Dragon",
                       "tavern_picture": "innkeeper"}
    # ---- the quest and the printed journal (studio side: Edit quests, Edit journal)
    ids = {(mn, e["name"]): e["id"] for mn, m in pr.maps.items() for e in m["events"]}
    pr.doc["quests"] = [{
        "name": "Goblin Crown",
        "notes": "The elder sends the party for the crown; the cave; the king; home.",
        "stages": [
            {"name": "Asked", "notes": "The elder asks (his script sets it, when they say yes).",
             "begins": [], "journal": ["the elder's plea"]},
            {"name": "The cave", "notes": "They find the cave mouth in the hills.",
             "begins": [["Wilderness", ids[("Wilderness", "Goblin Cave")]]], "journal": ["the cave mouth"]},
            {"name": "Crown taken", "notes": "The king's hall: the king falls, the crown is theirs.",
             "begins": [["Goblin Cave", ids[("Goblin Cave", "Throne room")]]], "journal": ["the king's hall"]},
            {"name": "Done", "notes": "Back to the elder with the crown.",
             "begins": [["Elmshire", ids[("Elmshire", "Elder")]]], "journal": ["home again"]}],
        "gates": []}]
    from .quests import add_false_starters, numbers
    pr.doc["journal"] = {"entries": [
        {"name": "the elder's plea", "quest": "Goblin Crown", "false": False, "text":
         "\"It was the night of the harvest feast,\" the old man says, and his hands shake. \"They came "
         "over the wall like rats - goblins, a dozen or more - and took the crown from the church. It is "
         "the crown of Saint Elm; without it the harvest will fail, as it failed in my grandfather's day.\"\n\n"
         "He presses an iron key into your palm. \"Their cave has an old gate, built by men. This opens it.\""},
        {"name": "the cave mouth", "quest": "Goblin Crown", "false": False, "text":
         "The tracks are fresh: bare feet, and something heavier dragged between them. Bones lie in the "
         "grass at the cave mouth, picked clean. Somewhere inside a drum is beating, slow and steady, "
         "and a smell of smoke and old meat drifts out on the cold air."},
        {"name": "the king's hall", "quest": "Goblin Crown", "false": False, "text":
         "The crown is smaller than you thought, and heavier: old gold, worn smooth, set with a single "
         "green stone. Under the throne lie the gnawed remains of the goblins' feast, and a scroll in a "
         "priest's hand, wrapped in oilcloth as if someone meant to keep it."},
        {"name": "home again", "quest": "Goblin Crown", "false": False, "text":
         "They ring the church bell until the rope frays. The crown goes back on Saint Elm's head, the "
         "ale comes out of the cellars, and the elder weeps without shame. For one night at least, no "
         "one in Elmshire is afraid of the dark."}], "numbers": {}}
    add_false_starters(pr.doc)
    # the Old Dragon's rumours (EDIT RUMOURS): the false starters, and some true ones
    for e in pr.doc["journal"]["entries"]:
        if e["name"].startswith("false: "):
            e["name"] = "rumour: " + e["name"][7:]
            e["rumour"] = "Elmshire"
    pr.doc["journal"]["entries"] += [
        {"name": "rumour: the dark", "false": False, "quest": "", "rumour": "Elmshire", "text":
         "A charcoal-burner who sheltered in the goblins' cave from a storm says it is black as a "
         "sealed barrel in there. Goblins see in the dark; men do not. Take a torch, or a lantern."},
        {"name": "rumour: the skull", "false": False, "quest": "", "rumour": "Elmshire", "text":
         "The tinker swears there is a skull in the goblin cave that talks. It asks the riddle the "
         "Greeks told - what walks on four legs, then two, then three - and pays whoever answers it."},
        {"name": "rumour: the slime", "false": False, "quest": "", "rumour": "Elmshire", "text":
         "Mind the little side room near the cave's first bend, says the reeve's boy. The floor is "
         "green with slime, and he went down on his backside twice before he gave it up."}]
    pr.doc["rumour_lead"] = {"Elmshire": "A carter leans over his ale: 'Heard the talk? READ JOURNAL "
                                         "ENTRY {entry}.'"}
    numbers(pr.doc, shuffle=True, seed=1348)
    # the secret marks: the code wheel's words, and the marks drawn into the font
    from . import marks as MK
    pr.doc["wheel"] = {"words": list(MK.DEFAULT["words"]), "seed": 1348}
    try:
        pr.set_image("art/font.png", MK.draw_default_glyphs(pr.image("art/font.png").convert("RGB")))
    except Exception:
        pass
    pr.mark()

