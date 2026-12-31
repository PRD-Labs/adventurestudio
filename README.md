# C64 Adventure Studio

**A PRD Labs release.** *AI wrote the code. You write the adventure.*

> The year is 1348. In Elmshire the harvest feast is over, the church bell has gone quiet, and
> the crown of Saint Elm is gone - over the wall with a dozen goblins in the night. The elder
> presses an iron key into your hand. The inn is selling rumours for the price of an ale, and
> half of them are lies. The cave has no light in it at all.
>
> Now make your own.

Remember the box on the shelf: the cloth map, the thick journal you weren't allowed to read
ahead in, the first time the screen said **READ JOURNAL ENTRY 12** and the hair stood up on your
arms? C64 Adventure Studio is a workshop for building that kind of game - a party of six, a
first-person dungeon, tactical fights on a grid, shops and inns and temples - and compiling it
into a real Commodore 64 game that loads from a CMD HD, a 1581, 1571 or 1541 disks, a
datasette, an SD2IEC, an EasyFlash cartridge or VICE.

It is not a remake and not a ROM hack. The engine is new 6502 code; nothing from SSI is needed
or included, so what you make is yours to share. It plays like the Gold Box games, but its
world has its own rules:

- **Money you can feel.** Pounds, shillings and pence, counted out coin by coin. Shops keep
  tills and run short of change. Forged notes go round, and a party caught passing one finds
  its good name slipping.
- **A journal worth printing.** The long texts live in a printed journal with shuffled numbers
  and false entries mixed in. Taverns sell rumours - some true. Nobody reads ahead.
- **Secrets for the right people.** Thieves chalk marks by doors that only a thief can read,
  with a three-disc code wheel you print, cut out and pin together.
- **A world that pushes back, gently.** Hunger, poison, disease and darkness never kill by
  attrition; they make the party plan. Carry food. Carry a light. Find a priest.
- **Dungeon tricks.** Spinners, slime slides, riddles with more than one right answer.
- **Characters that travel.** Leave them in a tavern, pick them up in the next adventure. Bury
  the fallen, and dig them up again if someone brought a shovel.
- **Art the way it was done.** 88 x 88 pictures, wall sets and combat icons laid out like the
  C64 Gold Box games' (the studio's own code, written to the same layout - so art from your own
  cartridges drops straight in), with an editor that keeps you inside the C64's colour rules as
  you draw.

You don't need a C64 to start: the studio has its own emulator, a tester's panel that can jump
the party anywhere, and a checker that tells you which event nobody can reach. When you're ready,
one compile gives you a 1581 disk, sets of 1571 and 1541 disks, a game tape, a CMD HD
archive, an REU-accelerated start and an EasyFlash cartridge of the same game.

The machinery is done. The world is empty. Write the adventure.

**Status: bug hunt.** Every feature of 1.1 is in; the builds now being made are for finding
bugs, on real hardware and in emulators, and are marked *BUG HUNT* in the studio. A build will be
marked *RELEASE CANDIDATE* when it is ready to be one. Bug-hunt builds don't keep backwards compatibility in the C64
game: saved games, tavern and graveyard files from one build may not load in the next. The studio
still opens and upgrades adventures made with earlier builds.

---

Write a Gold Box style role-playing adventure from scratch - maps, overworld, events, monsters,
items, artwork - in a designer in the spirit of *Unlimited Adventures*, and compile it into a
Commodore 64 game that loads and runs from a **CMD HD** (or a 1581, 1541 disks, SD2IEC, or VICE).

The C64 engine is new code written for this studio (6502 assembly, included), so the games you
make are yours to share. Nothing from SSI is needed or included.

## Running

    pip install pillow
    python3 adventure_studio.py                    # then NEW ADVENTURE
    python3 adventure_studio.py my_adventure       # open a project folder
    python3 adventure_studio.py my_adventure.c64adv

Python 3.8+ with Tkinter (included with the python.org installers on Windows and macOS; on
Linux install `python3-tk`).

**NEW ADVENTURE** asks whether to start from the example adventure *Example: The Goblin Crown*
(a village, a wilderness and a goblin cave with an inn, a quest, a locked gate, fights, treasure
and an ending) or from an empty map. The example is part of this manual - everything in it, its
story, text, journal and the example gravestones, journal false entries and code-wheel words, is
a worked example to learn from and replace, not an adventure in its own right. It is a tutorial: every event's script begins with `#` notes
saying what it shows (a shop, a quest stage, a journal entry, a secret mark, a search, a fight ...),
so open any event in the map editor to see how it's done. A new game starts with the events on the
start square, as if the party had just stepped onto it (the sample's welcome).

## The screens

| Screen | What you do there |
|---|---|
| Adventure settings & party | Title, starting map / square / facing, starting money (£ s d), up to 6 characters (class, level, hit points, abilities, weapon, armour, shield, combat icon) and the items the party starts with. |
| Maps & events | Dungeon maps (16 x 16 squares, first-person 3D on the C64): click a square's edge to draw a wall, a door or a secret door. Overworld maps (up to 64 x 64): paint tiles. Choose the wall set, the backdrop (sky / ceiling and ground / floor behind the walls) and random encounters. Place events on squares: name, *step* or *search* trigger, *only once*, and the script of what happens. **Insert** adds ready-made event scripts (text, question, combat, treasure, locked door, teleporter, stairs, inn, temple, shop, trap, quest steps, win the game). The script box colours the script as you type (statements yellow, text in quotes green, numbers and money cyan, `#` comments grey) and checks it a moment after each change: the first mistake's line turns red and is told under the box. **Check** does the same at once. **3D view from here** shows what the C64 will draw. |
| Monsters | Hardiness (d8s of hit points), armour class, to-hit number (the d20 roll needed against AC 0; hidden from players), attacks, damage, moves, combat icon, experience, money carried (in pounds, shillings and pence, up to 21s 3d: a goblin has 4d, a bandit 1s 6d, the Goblin King 10s). |
| Check adventure | The whole adventure checked at once. **Errors**: what the build refuses. **Warnings**: what can never happen - events on squares nobody can reach, maps nobody can get to, flags and counters tested but never set, things a script needs (`has`, `take item`) that nobody can get. **Notes**: what nothing uses - flags set but never tested, items nobody can get, monsters never fought, shops never opened, spells in no book. **Go to** (or a double click) opens the event or map. |
| Prices | Every item's price, named prices for scripts (a bed at the inn, raising the dead), the money the party, new characters and shops' tills start with, the bank's fee - and **Period prices** for England in the 1300s. |
| Gravestones | The words on the graveyard plane's stones, grave by grave. |
| Spells & kinds of magic | Spells (damage, heal, sleep / hold, bless, curse, flags and items), the kinds of magic, which classes cast them and their spell slots. |
| Items | Weapons, armour, shields, keys, food, other things and hidden items; who can use them; value (£ s d) and weight (lb). |
| Draw art | A pixel editor with the 16 C64 colours: pen, fill, line, box, colour picker, undo, left / right colours. Pictures (88 x 88), wall sets (a wall and a door, 88 x 88), backdrops (88 x 88), overworld tiles (16 x 16, with *party can't walk here*; tile 45 is the party's marker), combat icons (24 x 24, black is see-through) and the font. Import any PNG (it is snapped to the C64 palette) or export to PNG. The right panel shows how it will look on the C64, cell by cell. |
| Compile game | Builds the game: a `.d81` disk image, `.d71` and `.d64` images for 1571 and 1541 disks, a zip of PRG files and a folder of the same files - each on its own, so one that fails doesn't stop the rest. Problems are listed in plain words (an unknown monster in a script, a map that is too full ...). |
| Test play | Runs the compiled game in the studio's built-in C64 emulator, with a tester's panel (below). *Play from here* in the map editor starts a new game on the selected square. |

## Saving

* **Save (Ctrl+S)** writes everything: the JSON files and every picture you drew. Each save keeps
  the previous version in `.backup/` (the last 10).
* Unsaved work is **autosaved** every two minutes to `.autosave/`; if the studio closes without
  saving, the next time you open the adventure it offers to bring the work back.
* **Save as new folder** copies the adventure. **Export project file** packs it into one
  `.c64adv` file to keep or share; *Open project file* unpacks it again.
* Everything is plain files: `adventure.json`, `maps/*.json`, `monsters.json`, `items.json` and
  `art/**.png`. Art is stored as PNG and converted to C64 data only when compiling.

## The script language

One statement per line; `if ... else ... end` blocks; `#` starts a comment.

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

| Statement | Meaning |
|---|---|
| `say "text" ["more"]` | Text in the text window (word-wrapped; `\n` for a new line). |
| `pause` / `clear` | Wait for a key / clear the text window. |
| `picture NAME` / `picture off` | Show a picture in the view window. |
| `choose "A" "B" ...` | A menu of up to 9 choices; then `if choice 2`. |
| `set flag NAME` / `clear flag NAME` | Remember something (256 flags). |
| `counter NAME = 3` / `+ 1` / `- 1` | Count things (60 counters, 0-255). |
| `give money £1 5s 6d` / `take money 15s` | Pounds, shillings and pence (a bare number is shillings; `gold` means the same as `money`). `take` only works if the party has enough: then `if paid`. |
| `give item NAME` / `take item NAME` | Weapons and armour are worn at once by someone who can use them. |
| `give xp 100` | Experience for everyone standing (levels go up automatically). |
| `fight 3 Orc, 1 Ogre` | Tactical combat; then `if won` / `if fled`. |
| `damage party 2d6` / `damage someone 1d4+1` | Hurt everyone / one character. |
| `heal party` / `heal party 10` / `rest` | Heal fully / by 10 / fully (rest). |
| `teleport 3 4 facing north` | Move on this map. |
| `go to map NAME 1 1 facing east` | Move to another map (ends the event). |
| `turn left` / `turn right` / `turn around` / `turn randomly` | Dungeon tricks: the party is turned (a spinner is just `turn randomly`, said or not). |
| `face north` (east, south, west) | The party faces that way. |
| `push back 2` (forward, left, right; 1 if no number) | The party slides that many squares, relative to the way it faces; a wall or the map's edge stops it (doors don't). Nothing happens on the squares it passes. |
| `reputation up 1` / `reputation down 2` / `reputation = Honest` | The party's reputation (also `raise reputation 1`, `lower reputation 2`); it stays within its ten levels. |
| `afflict someone poison` / `afflict party disease` | A lasting affliction (`party`, `someone`, `who`, `failed`). |
| `cure party` / `cure who poison` / `cure disease` | Ends afflictions (`cure` alone: everyone, of everything). |
| `rumour` | Tells one of this map's tavern rumours at random (*Edit tavern rumours*): the map's line with the journal entry's number. |
| `ask "What is the word?"` | The player types an answer (12 letters at most): then `if answer ...`. |
| `block` | Push the party back to where it came from (locked doors, guards). |
| `stop` | End the event. |
| `win game` / `lose game` | End the adventure. Winning leaves the party in the win tavern first (see *The win tavern*). |

Conditions (any can start with `not`): `choice N`, `flag NAME`, `has ITEM`, `money >= £1 10s`,
`counter NAME >= N`, `chance 30` (percent), `won`, `fled`, `paid`, `result N` (after `trade`),
`someone is a thief` (any class), `someone carries more than 60 lb` / `party carries more than
300 lb` (what a standing character carries - pack, worn things and coins - or all of them
together; those carrying too much count as *failed*, so `damage failed 1d3` hurts only them and
`{who}` names the first: the example's bog in the wilderness sinks whoever carries over 50 lb),
`party has light` (someone carries an item of kind *light*), `reputation >= Respected` (or `is`,
`at least`, `at most`, `above`, `below`; a level's name or 1-10), `someone is poisoned` /
`diseased` / `sick` (either; those afflicted count as *failed*, and `{who}` names the first), `answer "GRAIL", "THE GRAIL"`
(after `ask`: any of the answers listed, ignoring capitals, spaces at the ends and doubled
spaces), and `searched`: in an event that happens on **both**, true when
the party searched the square (**L**) and false when it stepped on - so one event can hint on the
step and reward the search (the sample's well does this; CHECK ADVENTURE warns if an event uses
`searched` but doesn't happen on both).

Conditions can be joined: `if has Iron Key and not flag gate_open`, `if answer "MOSS" or chance 10`
(`and` binds closer than `or`).

A riddle or a password. Different answers can lead different ways, and anything else falls through:

    ask "The gatekeeper: 'The word?'"
    if answer "ELDERBERRY", "ELDER BERRY"
        say "The gate swings open."
        set flag gate_open
    else
        if answer "PLEASE"
            say "'Manners will not open this gate.'"
        else
            say "'Wrong.' The hatch slams."
            block
        end
    end

**Loops** (closed with `end`, and they can sit inside each other and inside `if`s):

| Loop | Meaning |
|---|---|
| `while CONDITION` ... `end` | Round and round as long as the condition holds (any condition above). |
| `for NAME from 1 to 5` ... `end` | Counter NAME counts 1, 2 ... 5; `for NAME from 5 down to 1` counts down (0-255). The counter can be tested inside the loop like any other. |
| `repeat 3` ... `end` | Three times (1-255). |
| `break` / `next` | Leave the loop now / go round again now. |

A loop that never waits for the player (no `choose`, `say` + `pause`, `fight` ...) and never
ends stops the game, as on any computer: make sure something in it changes the condition or
`break`s out. The *Help* button by the script lists all of this.

**Shops.** *Main menu -> Edit shops* sets them up: the sign over the door, a greeting and a
farewell, a picture of the shopkeeper, what the shop sells and the price of each (the item's value
to start with), and whether it buys things back and at what part of the price. An event opens a
shop with one line:

    shop Brom's Smithy

So that shops don't all charge the same, *Prices at ... % of worth* and **Set every price** (under
the wares) price every ware from its item's worth: 150 for the only shop for miles, 80 for a
village market. It is a starting point - each price can still be changed on its own (pick the
ware, type the price, *Change*) - and the shop keeps the % for the wares added after. What it pays
back (*Pays*) is a part of its own prices, so a dear shop pays more too unless that is lowered.

**The pawnbroker.** Set a shop's *Kind* to *pawnbroker* and it becomes one: he buys anything
the party carries, at *Pays (% of price)* of its worth, and sells what he has bought at
*Pawnbroker sells at* % of its worth, from a shelf of 16 places ("FOR SALE": a letter buys one,
SPACE the shelf's other half, S his offer for what's in the packs, X leaves). *What it sells* is
his shelf when the adventure starts. When the shelf is full the oldest thing on it goes. An
adventure can have **up to 6 pawnbrokers, each with his own shelf**: the game keeps the shelves
in a file of their own on the save drive (PW + the adventure's id, written back after each visit;
a new game starts from the studio's shelves), and every saved game keeps its own copy of it
(the P file of each saved game) - load a game and the shelves are as they were then, so nothing can be sold,
reloaded and sold again. His till, notes and *Dishonest %* work as any shop's: a shady
pawnbroker pays in forged notes now and then. (The script line is `pawnbroker 1 40 120`:
pawnbroker 1 of the adventure's, in Shops' order.)

In the game the wares are listed in the text window, numbered, a page at a time: the number keys
put a ware in the **basket** (up to 8 things, as long as the party has room to carry them), M
turns the page, S sells (if the shop buys: a screen of what the party carries that the shop
deals in, lettered, at the shop's price - a letter sells one, X goes back), L leaves - and the
party pays for the whole basket at once on the way out. One bigger sum
means bigger coins and notes come out of the purse, and the till gives the change; if the party
can't or won't pay, it all goes back on the shelf and they stay in the shop. Every shop has a **till** (*Cash in the
till*, £5 to start with): what the party pays goes into it, change comes out of it, and the shop
can only buy things back while it has the coins - a village smithy can't buy a magic sword. As the
party walks about the till slowly fills back up to that cash. Written in pounds alone (`£2`) the
cash is split the usual way: half in sovereigns, most of the rest in shillings, a little in pence.
Name the coins to choose them: `300d` is a till of 300 pennies (a pie shop that can always give
change in pence but never takes a sovereign's worth back), `£1 10s 60d` is exactly that.
*Notes in the till* says which bank notes it holds, on top of the cash: `2 x £5, 4 x £1`
(`0 x £1` for none). Left empty, a shop that takes notes keeps half its pounds as £1 notes.
Notes aren't topped up as the till refills. When the adventure is compiled the line
becomes an ordinary script - *Show the script* in the shop editor shows it - so a shop can sit
inside an `if` (a shop that only opens after a quest, say).


### Money: pounds, shillings and pence

Money is old British coin: 12 pence (d) to the shilling (s), 20 shillings to the pound (£, a gold
sovereign). Write it in the studio and in scripts as `£2 5s 6d`, `15s`, `6d` or `2/6` (two
shillings and sixpence); a bare number is shillings. No £ key? Type L instead: `L2 5s 6d` (or `2l`). Every character carries their own coins -
so many sovereigns, shillings and pennies - and **bank notes** (£1 and £5). The starting money is
shared among the party.

**Coins weigh by their value**: £1 of coins weighs 1 lb (*Adventure settings*: "£1 of coins
weighs"), a shilling a twentieth of that, a penny 1/240. **Notes weigh nothing.** Everything else
has a weight too (each item's, in lb; empty means the usual: weapon 5, armour 30, shield 10,
thing 1). A character can carry 10 lb for each point of strength; carrying more than a third of
that slows them in combat (3/4 of their moves up to a half, 1/2 up to two thirds, 1/4 up to the
limit, a single square beyond).

**Paying is counted out.** At a shop, or wherever a script says `take money 2s 6d`, the game
shows the price and what the payer has; the player hands money over: **L** a sovereign, **S** a
shilling, **D** a penny, **N** a £1 note, **F** a £5 note - shifted, the same key takes one back;
**1-6** someone else pays, and what has been counted out so far is passed to them, so the party can pool its money (the change goes to whoever pays at the end; press X and the money stays with them); **RETURN** pays. Paying a pound in 240 pennies is fine. The change
comes out of the shop's till, and the game says what it was (*CHANGE: 18S*). If the till can't make the change the shop says so and asks
*NO CHANGE. LOSE 12S 6D? Y/N*: **Y** pays anyway - the party gets the goods, the shop keeps
everything handed over, and there's no change; **N** goes back to counting (pay closer to the
price, or in other coins).

**Change in notes.** A shop that takes notes may give them in change. When it does, the game
asks *CHANGE IN NOTES? Y/N* first: **N** insists on real coin. If the till hasn't the coins it
says *NO COINS. N:NOTES L:LOSE X:BACK* - take the notes after all (and the risk that one is
forged, at a dishonest shop), give up the change and keep the goods, or go back and count again. But
shopkeepers know the old game of a forged note handed over for good coin in change: if the
party refuses notes when it paid with notes itself, the shop says *COIN FOR COIN, THEN: NO
NOTES.*, hands the notes back and takes only coin for the rest of that payment.

**Shops** (*Edit shops*): *Takes bank notes* - yes or no; *Spots forged notes %* - the chance it
notices each forged note it is handed (100: always; the ones it misses are taken as good money);
*Dishonest %* - the chance that each note in its change is a forgery. An adventure has at most 15
shops with tills. Every shop keeps a **till** (*Cash in the till*, £5 to start
with): what the party pays goes into it, change comes out of it, and the shop can only buy things
back while it has the money. As the party walks the till slowly fills back up.

**The bank**: a script's `bank` opens it, in two steps. First the player hands in whatever coins
and notes they choose (forged notes are always caught and refused), and RETURN sets the sum: what
was handed in, less the bank's fee (*Adventure settings*: pence a pound, 2 to start with). Then
they take that sum back in whatever they choose - £5 and £1 notes, sovereigns, shillings,
pence - up to the sum, and 1-6 picks who takes it. RETURN (or X) ends it: whatever they haven't
picked comes back as coins. So the party can change its money into the coins and notes it wants.
A bank has no till: it always has whatever it is asked for, and it never gives forgeries.

**Forged notes** come from scripts (`give forged notes 2 £5`) and from dishonest shops' change.
They look like real ones - until a bank (always) or a shop (its *Spots forged notes %*) catches
one: "A FORGED NOTE! IT IS REFUSED." - and the party's **reputation** drops a level. From then on the party knows them for forgeries (the character sheet shows *known
forgeries*). A spell can find them first: a script line `detect forgeries` (then `if result 1`
- some were found). The sample adventure's *Detect Coin* (Divine, level 1) does just that:

    detect forgeries
    if result 1
        say "Some of your notes are false!"
    end

`detect forgeries quietly` only asks: `if result 1` when the party carries forged notes it
**doesn't know** are false - and nothing is shown or changed, so the party still doesn't know.
The thieves' guild can know what the party doesn't:

    detect forgeries quietly
    if result 1
        say "THE FENCE GLANCES AT YOUR PURSE AND SMIRKS."
        set flag guild knows our false coin
    end

Notes the party has found out (a bank, a shop, a plain `detect forgeries`) don't count.

`take forged notes` takes every forged note the party carries, known or not (`if result 1`: it
had some) - the guild relieving them of the evidence, a magistrate's men, a pickpocket with taste.

**In camp, the party deals with the false notes it knows of** (*NOTES* on the camp menu):

* **Pass them off** - back into the purse, unmarked, to be spent like good ones: each shop's
  *Spots forged notes %* decides whether it is caught (and a catch costs reputation, as ever);
  a bank always catches it.
* **Burn them** - gone.
* **Keep them** - as they are, known for forgeries (they can't be spent).

Only the notes the party knows are false are offered: the ones it hasn't found out about are
already in the purse.

In the game **V** (view) shows a character: money, notes, load and moves. There **I** shows what
they wear and their pack of 8 things (**T** trade, **R** ready, **D** drop), **P** pools the
party's money (notes too) with this character, **S** shares the coins out, **N** goes to the next.

For scripts that trade by themselves: `till N` chooses shop N's till (shops count from 0 in the
shop editor), then `trade buy ITEM for 15s` (the player counts the money out) / `trade sell ITEM
for 7s 6d`, then `if result 1` (done), `0` (not paid / the party hasn't got it), `2` (the till
can't pay), `3` (nobody has room to carry it). A basket does the same for several things: `basket
add ITEM for 15s` (`result 1` in, `3` no room for it, `4` the basket is full), `basket buy` (one
payment for everything, results as `trade buy`; the basket is emptied either way), `basket empty`.
`sell list Dagger = 1s; Shield = 5s` shows the party what they carry of those, at those prices,
to sell (what a shop's S does). `give notes 3 £5` and `give note £1` give the party notes.

Projects made before this keep working: their gold pieces become shillings.


**The equipment list.** New adventures come with the arms, armour and gear of the classic
fantasy role-playing game, priced as in 1300s England - 19 weapons (club 1d to great sword £1,
with the old damage dice: long sword 1d8, halberd 1d10, morning star 2d4 ...), 9 armours
(gambeson AC+2 4s, chain mail AC+5 £2, plate mail AC+7 £8, full plate AC+9 £25), 3 shields and
12 pieces of gear (rope, torches, lantern and oil, tinderbox, crowbar, grapnel, iron spikes,
lock picks, holy symbol, holy water, backpack). Priests take blunt weapons, mages only a dagger
or a staff and no armour, thieves light weapons and leather. 27 more (sickle, glaive, war pick,
splint, banded and field plate, bows and crossbows, a tent, a cloak ...) wait in **Edit items ->
Add from list**: an adventure holds 64 items and should keep some free for characters who
arrive from a tavern with things of their own. Bows, crossbows and slings are things until
there is ranged combat, and the gear has no rules of its own - scripts ask for it
(`if has Rope`). In the sample, Old Hamm the smith sells the arms and armour and the market
the gear; both are shops of the shop editor.

**Shooting.** Bows, crossbows and slings shoot. In combat **R** (on a character's turn) aims
like a spell: move the cursor onto a monster and press RETURN. It must be within the weapon's
**range** (long bow 7 squares, crossbow 6, short bow 5, sling 4), and the shot is an attack with
the weapon's own damage (no strength bonus). A bow uses up its **ammunition**: a sheaf of
Arrows (24 shots) or Quarrels (12) in the shooter's own pack - the pack shows what's left
(`ARROWS X23`), and the last shot uses the sheaf up; with none, *NOTHING LEFT TO SHOOT.* A
sling needs nothing. Hand to hand, someone holding a bow fights with a fist (1d2). In the
item editor: *Range in squares*, *Shoots (ammunition item)*, and an *ammo* kind with its
*shots*.

Monsters shoot too. In the monster editor: *Shoots: range in squares*, *Shot damage* (empty:
its ordinary damage) and *Shots in a fight* (0: as many as it likes). On its turn a monster
that shoots and has a party member within range, but nobody next to it, stays where it is and
shoots at the nearest; next to someone, or out of shots, it fights hand to hand like any other.
The new **Goblin Archer** (range 6, a 1d6 shot, 6 arrows, a 1d4 knife up close) guards the
sample's cave with the goblins and stands behind the Goblin King.

**Scripts share parts:** `sub NAME ... end` and `call NAME` (shops use it for what the
shopkeeper says, so a big shop fits on a map).

**NPCs and hirelings** (*Main menu -> Edit NPCs and hirelings*) are characters you make in the
studio - name, class, level, abilities, gear, money, what they carry - who join and leave the
party by script. Up to 16. Once in the party they are ordinary characters: the player plays them,
and they save, fight, level and can die like anyone.

```
join npc Old Tam                 he joins (result 1: he did; 0: the party is full)
npc Old Tam leaves               he goes, with what he carries   (also: dismiss Old Tam)
if npc Old Tam is with us        (or: is not with us)
```

A **hireling** also has a **fee** and **wages**. `hire Gorm` asks the fee on the paying screen and
he joins if it is paid (not again if he is already with you).

**Paid on leaving.** Any NPC or hireling can also *pay the party on leaving*: when a script says
`npc Mercer leaves` and he is alive (down will do), he pays - MERCER PAYS THE PARTY AND LEAVES. -
and the coins go to whoever can carry them. Not when he quits unpaid, is left in a tavern, or is
dead. With the fee and the wages that makes three amounts, enough for an escort: a merchant who
pays nothing to come along and £5 to be brought home alive, a guide who costs 2s to hire and 1s
a week, or a sellsword with a fee, wages and nothing at the end.

**Pay day.** The game pays its hirelings by itself: *Hirelings are paid every 7 days* (on the
NPCs screen). On the first step after the wages fall due, each hireling in the party asks -
GORM WANTS THE WAGES. - the paying screen comes up, and whoever isn't paid (X) leaves:
LARK LEAVES THE PARTY, UNPAID. Then the days count again from 0. Set it to 0 and the game never
asks by itself; scripts do it with `pay wages` (everyone, and the days start again) or
`pay wages Gorm` (one).

**False money in the wages.** Each hireling has an eye for forged notes: *Spots forged notes %*
(100 unless set). On pay day a forged note in their wages is caught that often - *A FORGED NOTE!
IT IS REFUSED.*, the party learns it is false, and its name suffers a level - and otherwise it
passes, and the hireling goes off none the wiser. A sharp-eyed scout at 100, a dim brute at 10.
(The fee to hire is counted as carefully as a bank does.)

**Employers: the party for hire.** The third kind, an **employer**, turns it round: they join
(`join npc Mercer`) and pay **the party** - *Employer: pays the party each pay day* - on the same
pay day: MERCER PAYS THE PARTY'S WAGES. A bodyguard job, an escort, a caravan to guard. For an
employer (and a plain NPC) the eye for forged notes becomes their **honesty %**: each pound they
pay that fails it comes as a forged £1 note the party doesn't know is false - and that holds for
their payment on leaving too. An honest merchant at 100; a shady one at 60 pays in good coin and
false paper, and the party only finds out at the bank. (A dead employer pays nobody.)

**Wages while dead.** A dead hireling isn't asked on pay day. What happens to those wages is up to
each hireling (*Wages while dead* on the NPCs screen): **no** - they aren't paid while dead;
**yes - owed** - they were hired to travel with the party, alive or not, so each pay day they
miss is put down as owed (up to 15), and at the first pay day after they are raised they want
the lot: GORM WANTS THE WAGES, AND THE WAGES OWED. Paid, the slate is clean; unpaid, they go.
Raising them from the dead is the temple's price; keeping them is theirs. The counter `days` is the game's count of the days since pay day (one
more each midnight, to 255): `if counter days >= 5` warns that wages are near. An NPC left in a tavern can be taken on again there; a dead one is
buried with the rest.

**Common scripts** (*Main menu -> Edit common scripts*) are written once and run from any event
with `call NAME` - the debt collector's leg breakers turning up in five alleys, a speech the
captain makes wherever he is met. The event carries on after it (`return` leaves it early, `stop`
ends the event as usual). A common script is written like any event's and may call other common
scripts (16 calls deep at most); an event's own `sub` of the same name comes first. Each map that
uses one holds one copy, shared by all its events, so it saves room as soon as two events on a
map use it. The screen shows which events call each one, and *Rename everywhere* changes their
`call` lines too. Spells' scripts can't call them.

**Prices of the period.** New adventures are priced like England in the 1300s, when a labourer
earned 2-3d a day (about £2-3 a year): a bed at the inn 2d, a dagger 6d, a spear 8d, a gambeson
4s, a long sword 6s 8d, mail £2, a knight's plate £8, a week of trail rations 6d. A new
character from a tavern starts with 15s - a gambeson, a spear and food, and a little over - so
mail is something to save for or take from the Goblin King. *Main menu -> Edit prices* shows
every price in one place: the items (with the period price beside each), the **services** - named
prices for scripts:

```
take money price Bed at the inn
take money price of Plate Mail      (an item's own price)
```

- and the money the party, new tavern characters and new shops' tills start with, and the
bank's fee. **Period prices (England, 1300s)** puts the period's prices on every item of a known
name in any adventure (an imported one too).
### Magic

*Main menu -> Edit kinds of magic* sets up to 4 kinds of magic (the sample has **Arcane** and
**Divine**): a name and the **memorisation slots** a caster of each level (1-12) has. There are
no spell levels to climb through: whatever a caster can memorise, they can cast. A spell's
level (1-5) is simply **how many slots it takes**, and memorising a spell again costs half its
level, rounded up, for each extra copy:

| Memorised | Slots |
|---|---|
| a level 1 spell twice | 1 + 1 = 2 |
| a level 3 spell twice | 3 + 2 = 5 |
| a level 4 spell twice | 4 + 2 = 6 |

The magic screen shows *SLOTS used/all*. The sample's casters have 1 slot at level 1, 2 at 2, 4 at
3, 7 at 4, 11-12 at 5 ... up to 44 at level 12; 14 spells memorised at most. (Adventures made
before this keep their old table, turned into slots: each spell it allowed counted at its level.)

**Spellbooks.** Whoever carries a spellbook is a caster of its kind of magic, at their own level.
A book is an item (*Edit items*, kind *book*): its kind of magic and the spells in it (click to
tick). Each character in *Adventure settings & party* can start with one (the sample's mage and
priest do). The book's spells are the ones its owner can memorise:

* Lose the book (dropped, sold, taken by a script) and there's no more memorising - spells
  already memorised can still be cast until they're used.
* Hand the book to someone else (or find one) and they become a caster, with what's in it.
* A character keeps one book: a second one that comes to them is copied into the first and is
  gone (only the spells of their own book's kind can be memorised).
* `give item Arcane Book to 2` gives an item to the party's 2nd character - a found spellbook
  makes them a caster.

**Scrolls** (kind *scroll*) hold one spell. On the magic screen **S** scribes a scroll in the
caster's pack into their book: the scroll is used up, and the spell goes in if the roll beats the
scroll's chance (empty: the adventure's *Scribing %* in the settings, 75 to start with). A scroll
of another kind of magic, or of a spell already in the book, is kept.

*Edit spells* makes the spells. Each has a kind, a level, when it can be cast (in combat, out of
combat, or any time), an effect and a target:

| Effect | What it does |
|---|---|
| damage | Hit points off by the dice (`2d4+1`). |
| heal | Hit points back by the dice (in combat or any time). |
| sleep | The target loses turns (the dice are rounds); monsters with more hardiness than twice the spell's level resist. Good for hold spells too. |
| bless / curse | To-hit and armour class better / worse by the amount, for the fight. |
| none | Only the extras. |

Targets: *one enemy*, *area* (the 3 x 3 squares around where you aim - friends too), *all
enemies*, *one friend*, *party*, *none*.

The spell editor shows only the fields that matter for the spell you're making, and says in
plain words what it does ("5d6 damage to everyone in a 3 x 3 area. Aimed up to 6 squares away.
Each target has a 25% chance to save (half damage)."). Besides the effect a spell can have:

| Field | |
|---|---|
| Range | How many squares from the caster it can be aimed (0: anywhere). |
| Save % / a save means | Each target's chance to save: half damage, or no effect (sleep and curse are always shrugged off). |
| Colour in combat | The cursor shows over each target in this colour as the spell lands. |
| Words when cast / on each target / when resisted | The spell's own words, up to 38 letters: "ILYRA **HURLS A BALL OF FIRE!**", "GOBLIN **IS SCORCHED FOR** 9", "ORC **SHAKES IT OFF.**". Empty: the usual words. |
| Script | Runs after the spell, like an event's script: say things, set flags, give or take items, test counters... A spell cast out of combat may also show a picture, teleport, go to another map, ask a question or rest; no spell can start a fight or open a shop. *Check the script* finds mistakes. | Any spell can also have **extras**: set or clear a flag,
give or take an item. Scripts react to them (`if flag light`, `if has Curse`): a *Light* spell, a
*Remove Curse*, a *Create Food* (the sample's makes trail rations).

In the game: *camp -> Magic* shows a caster's memorised spells (`*` = ready). **M** memorises
(new spells are ready after a rest), **F** forgets, **C** casts (healing and extras out of
combat), **S** scribes. Resting makes every memorised spell ready again - **but not for a hungry character**.
In combat **C** offers the ready spells one at a time (SPACE: next, RETURN: cast), then the
cursor aims (WASD, RETURN). Casters start the adventure with their slots filled from their book (each
spell in turn, cheapest first, while it fits) and ready. At most 40 spells in an adventure.

### Taverns: new characters, and the party's comings and goings

**A new game starts in a tavern** (Settings: *A new game starts in the tavern*; new adventures
and the sample - the Old Dragon in Elmshire - do; leave it empty to go straight to the map).
The ready-made party stands beside it: keep them (X), roll up your own (R), and leave any of
the ready-made ones there (L) - they wait in the tavern, with their things, and can be taken on
again later. X goes out into the adventure. The *picture* box beside the start tavern puts one
of the adventure's pictures in the view while the party is there (the sample's: the innkeeper).
In a tavern opened by an event, a `picture` line before `tavern` does the same.

A script line `tavern The Green Dragon` (*Insert -> Tavern*) opens a tavern:

* **R - roll up** a new character: a name, a class, then the stats - as the adventure says
  (*Adventure settings*: *4d6 drop the lowest* or *3d6 in order*, re-rolled as often as the
  player likes, or *point-buy*: everything from 8 with a pool of points, S D C I H to add, shifted to
  take back). Hit points by class (fighter d10, priest d8, mage d4, thief d6, more with high
  constitution), level 1, and only the money the adventure gives a recruit (£1 to start with) -
  they buy their own gear (a mage will want a spellbook).
* **L - leave**: a character stays behind at the tavern. They are saved to the drive as
  `T<tavern name><0-9>` (`TGREEN DRAGON0`) with everything they have - money and notes, what they
  wear and carry, their spellbook, memorised spells, hunger - **and the descriptions of their
  items, spells and kinds of magic**. Up to ten wait in each tavern.
* **J - join**: one of them comes back into the party (6 at most). Their file is removed.

**Edit taverns** (main menu) lists every tavern in the adventure - its kind, how many events
open it, which one a new game starts in - and for each: its events (map, square, event; *Go to
the event* opens it), **Rename everywhere** (every tavern line, and the start tavern), and
**Set everywhere** for its kind. A tavern in red has two kinds in different events, or is
written two ways (*The Red Lion* / *Red Lion* - the same tavern); *Check adventure* warns about
those too, and about more than 30 taverns. A new tavern is still a line in an event (*Insert ->
Tavern*).

**Transfer taverns.** An ordinary tavern only takes back the adventure's own characters (each
adventure has a mark of its own, made once, written into every character left in its taverns).
Two kinds of tavern let characters travel between adventures:

    tavern The Last Inn transfer out             those left here may go on to another adventure
    tavern The Red Lion transfer in and out      ... and characters from other adventures may
                                                 arrive here

A character left in either carries a **transfer marker** in their file (not shown to the
player). Only a *transfer in and out* tavern takes characters of another adventure - and only
those with the marker - so the writer decides where travellers arrive. Moving a character on is
copying their file to the next adventure's drive, named after its inbound tavern:
`tools/tavern_transfer.py` lists who may transfer and does the copying, and its notes describe
the file for other programs:

    T<tavern><0-9>   +2 "AC"  +4 version 5  +5 flags (bit 0: the transfer marker)
                     +6..9 the adventure's mark  +10 the character (name, class, level ...)

When characters do arrive, what they bring
that this adventure hasn't got is added to it, matched by name: new items (63 in all), new spells
(40) and new kinds of magic (4), kept in the saved game from then on (its I and S files are saved
with it). A spell brought in this way works as it did but has no words or script of its own.

**The win tavern.** `win game` leaves the whole party in the *win tavern* before the adventure
ends: a transfer tavern (with the marker), set in *Adventure settings -> Winning the game
leaves the party in* (new projects: **Heroes Rest**; empty: nowhere). It needn't be a tavern of
this adventure at all - the heroes wait there for the next adventure that has a *transfer in and
out* tavern of the same name. The tavern editor shows it as (WIN). Up to 10 wait in one tavern.

**XFER on a CMD drive.** The ARC package also holds **XFER**, a C64 program that does on a CMD
HD (RAMLink, FD) what one shared save disk does. Unpack each adventure into its own directory,
all side by side in one directory, then from any of them `LOAD"XFER",<device>` and `RUN`. Each
adventure's **TAVXFER** file (written by the studio) gives its mark, its title and its taverns
with their kinds - one adventure's *transfer out* tavern can be another's *transfer in and out*.
XFER finds the characters each adventure left in its transfer taverns (only its own: not ones
others put there) and puts them in the *transfer in and out* taverns of the same name in the
others:

    C - copy them to every such adventure (the originals stay: as on one shared save disk)
    M - move them: for each, pick the adventure; the original is scratched

A character already in a tavern isn't put there twice, a full tavern (10) is skipped, and the
drive is left in the directory XFER started in. On a 1581 or SD2IEC there is nothing to do: one
disk holding the adventures (or one save disk) already shares the taverns.

On an EasyFlash the tavern's characters are kept on the drive picked at start-up, like saved
games.

### Starting from scratch: RESTART

The game keeps things on its drive between plays: the saved games, the graveyard, the
pawnbrokers' shelves and the characters left in taverns. Every disk build (the .d81, the ARC,
the files) has **RESTART**: `LOAD"RESTART",<device>` and `RUN` asks about each - *the saved
games? the graveyard? the pawnbrokers' shelves? the characters waiting in taverns? the heroes who
won, in the win tavern?* - then once more (*they cannot be brought back*), and scratches what was
picked, of this adventure only: other adventures' saves and characters on the same disk stay,
and so do characters that came from other adventures. On an EasyFlash, RESTART is on the
cartridge: press **R** at the power-on drive question and it clears the drive shown there, then
comes back to the question.

### The graveyard plane

When the whole party falls ("THE PARTY HAS FALLEN. TO THE GRAVEYARD THEY GO."), every character
is buried: their body goes to the drive with everything they had - money, notes, what they
wear and carry, their spellbook and spells - in the same form a tavern keeps characters in, so
it can be read back. The graveyard is files on the drive (`GY<id>`, the list of stones, and
`G<id>00`-`G<id>19`, the bodies; `<id>` is the adventure's own id in hex), so a new game or
loading a saved one leaves it as it is. **The graveyard belongs to its adventure**: every
graveyard in the adventure opens onto the same graves, and other adventures on the same drive
have graves of their own.

**The adventure goes on.** After the burial the game says *ANOTHER PARTY TAKES UP THE TALE.*
and starts again at the beginning - the start tavern and the start square, as for a new game,
with the ready-made party and the reputation the adventure starts with - but the world stays as
the fallen left it: every flag (and so every *only once* event that has happened), counter and
quest stage, the shops' tills, and the clock. It is another party carrying on the same story;
and if they bring a shovel, they can dig up their predecessors and their gear.

`graveyard` in a script (the sample has one behind Elmshire's temple) shows the stones: who lies
there and their grave number. Read one (A-J; SPACE for more). Only if someone in the party has a
**Shovel** (an item of that name; `graveyard with Spade` names another) does the stone add *THE
SOIL LOOKS SOFT.*, with a plain **D:...** on the menu - and **D** digs it up: the body joins the
party - dead, but with all their money and things - and the grave is left open (grey) and saved.

**Burying your own.** One of the party's dead can be laid to rest without waiting for the whole
party to fall: in a graveyard, **L** (BURY) asks *WHO IS TO BE BURIED (1-6)?* - only the dead
can be - and, with a shovel and a free plot, they go into the ground with everything they carry,
leave the party, and get a stone like anyone's (*THEY ARE LAID TO REST.*). No shovel: *YOU NEED
A SHOVEL TO DIG A GRAVE.* No room: *THERE IS NO ROOM LEFT IN THE GRAVEYARD.* They can be dug up
again later like any grave. A tavern won't keep a body: *THE DEAD CAN'T STAY HERE.*
There are **20 plots**. A burial takes an empty plot first, then one that has been dug up, then
the grave of someone buried for the 255th time (there's no body in it); when none is left the
graveyard is full and the fallen aren't buried at all, and nothing is said.

Each time the same character is buried their grave number goes up, and the stone says
something new - 20 lines, ruder as they go (REST IN PEACE, BRAVE ADVENTURER, BACK SO SOON?,
HAS ANYONE TRIED NOT DYING?, PLEASE TAKE A NUMBER ...), then one line for graves 21-254 (WE
HAVE RUN OUT OF NICE THINGS TO SAY.) and one for grave 255 (WE HOPE YOU FINALLY FIND REST.).
*Main menu -> Edit gravestones* shows all 22 and lets you write your own (38 letters a line; an
empty line gets the standard words; *Standard words* puts them all back). They go to the file
STONES.

A character buried for the 255th time gets a stone but no body - nothing is willing to come
back - so they are gone for good, and whoever digs there finds THE GRAVE IS EMPTY.

`raise dead` brings the party's dead back with 1 hit point (the sample's temple does it for 100
gold). `heal party` doesn't help the dead.

### Saved games, and who is who

There are **two saved games** (camp -> save / load, and L on the title screen ask *WHICH SAVED
GAME (1 OR 2)?*). Their files are named after the adventure's own id (8 hex digits, made once
when the adventure is created): `S<id>1` and `S<id>2`, each with its I, S and P files - so one
save disk can serve any number of adventures, and an adventure never sees another's saved games
(loading one that isn't its own just says *NO SAVED GAME THERE*). The same goes for its graveyard
(`GY<id>`, `G<id>nn`), its pawnbrokers' shelves (`PW<id>`) and its checklist file (`D<id>`).
Taverns are files named after the tavern (`TGREEN DRAGON0`); each character in one carries the
adventure's id, and a plain tavern only shows its own adventure's characters.

Every character carries **2 random bytes**: with their name they say who the character is. A
new game gives the starting party new ones, a rolled-up character gets theirs in the tavern,
and they go with the character into tavern and grave files. So when a game is loaded, any
tavern or grave file holding one of its party (someone who left or was buried after the game
was saved) is thrown away - nobody can be in two places, and saving before a fatal fight
no longer doubles the party. To keep loading quick the drive keeps a little file, D<id>: a
flag for taverns and one for the graveyard for each saved game, set when someone is left in a
tavern or buried, cleared when that game is saved or has been checked. Loading only looks at
the taverns (the studio writes their names to the file TAVERNS) and graves that might hold
someone.

Tavern and grave files are version 5 (with the 2 bytes, the afflictions, and a kind of magic's
slot counts). Bug-hunt builds keep no backwards compatibility in the C64 game: files written by
an older build's game are not read, so start new games after updating.

### Quests and the printed journal

Quests live in the studio (*Edit quests*); the C64 only keeps a counter for each. A quest has
**stages** in order (0: not begun), and for each stage:

* the **events that begin it** - when one runs while the quest is at the stage before, the
  quest moves on (before the event's own script, so the script can answer it);
* the **journal entries** that go with it - *New entry* makes one and opens it in the journal,
  *Open in journal* goes straight to it;
* your own **notes**.

**Gates** make an event run only at some stages (the guard who lets you past only once you've
been sent). Scripts ask and set quests by name, and by a stage's name or number:

```
if quest Goblin Crown is Crown taken
set quest Goblin Crown to Asked
say "READ JOURNAL ENTRY {journal the elder's plea}."
```

The event editor shows what the quests do at the event in front of you.

**The journal** (*Edit journal*) is printed for the player, as the Gold Box games printed theirs:
the game only says which entry to read, and the player keeps their own notes. Its numbers are
**shuffled**, and **false entries** - lies, rumours, red herrings, as true-sounding as the true
ones - are mixed in, so nobody can read ahead or trust an entry they weren't sent to. *Add
false starters* puts in five to rewrite; *Export journal* writes `journal.html` (two columns,
ready to print), `journal.txt` and **`journal.pdf`** into the adventure's folder. The PDF is for
the purists: every entry is hidden under a grey cover - *Entry 12 - click to read* - until it is
clicked, and a second click hides it again, so a reader sees only the entry the game sent them
to. It works in desktop PDF readers that do layers (Adobe Acrobat Reader, Foxit, PDF-XChange);
a web browser's built-in viewer may not open the covers, and a reader that ignores layers just
shows every entry. Hidden entries print hidden: print the HTML for a paper journal. Every entry shows its number and
what uses it (stages, and events that send the player there); *Go to quest* goes back. After
*Shuffle numbers*, print the journal again: the build puts the new numbers in the game.

**Tavern rumours** (*Edit tavern rumours*) are set map by map, and are journal entries too, so
they are printed and shuffled in with the rest, as the Gold Box games printed their tales. Pick a
map, write its rumours - true ones, and **false** ones (idle talk, lies, red herrings) - and the
line the game says when one is told, with `{entry}` where the number goes ("A carter leans over
his ale: 'Heard the talk? READ JOURNAL ENTRY {entry}.'"). The statement `rumour` in an event on
that map (an inn's *Hear the tales*, a drunk in the corner) tells one of them at random;
`rumour MAPNAME` tells another map's. The rumours of a map cost the map's file only 3 bytes
each. *Move to map* gives a rumour to another map; renaming a map takes its rumours with it.
In *Edit journal* they show as (RUMOUR). The example's Old Dragon inn tells Elmshire's eight:
three true (the dark cave, the talking skull, the slime) and the five false starters.

**Check adventure** knows about quests: a stage nothing begins, a stage begun at an event
nobody can reach or that has gone, an entry no event sends the player to, a journal with no
false entries, a map whose rumours no event tells, a rumour of a map that has gone.

### Test play

The studio's version, stage and build number (for example *v1.1.0 BUG HUNT BUILD 16*) show in the main menu, the
window title, the compile log and the test-play window: compare it with the newest package to be
sure you're running the latest.

No C64 needed: **TEST PLAY** (or *Play from here* in the map editor) compiles the adventure and
runs it in the studio's own C64 emulator. It is the real engine running the real compiled files,
so what happens there is what happens on a C64. Click the screen and the keys go to the game.
Beside it is the tester's panel:

- **Where**: the map, square, facing, day and time, and the events on this square. Pick a map,
  X, Y and facing and press *Go there* to jump (the events there don't happen until you step
  onto the square or search).
- **Party**: each character's HP, coins, notes and hunger; *Heal all*, *Feed all*, *Each +£1 /
  +1s / +6d*.
- **Flags, counters, quests**: everything the scripts name, by name, with each quest's stage and
  which "only once" events have happened. Double-click to turn a flag on or off, set a counter,
  or put a quest at any stage.
- **Snapshots**: *Snapshot* keeps the moment; *Back to last* returns to it (try the fight again,
  or the other answer). *Restart* starts over; *Screenshot* saves a PNG in the adventure folder.

The panel changes things only while the party is waiting on the map. In a menu, fight or
script it says to finish that first.

### Secret marks and the code wheel

Each class has its own secret signs: a thief's chalk mark by a door, a soldier's notch on a
milestone, a priest's sign on a lintel, a mage's sigil. They come from twelve marks, drawn in the
font editor over characters the game's own texts never use (`@ [ ] ^ ← # $ * ; < = >`), and a
message is a **pair** of marks, read with a printed code wheel of three discs:

- the **great disc**: the twelve marks round its rim, the **first** mark; under the other discs,
  a ring of letters;
- the **middle disc**: the twelve marks round its rim, the **second** mark, an arrow, more
  letters - and holes cut through it;
- the **reading disc**: a pointer, and a window for each class.

Turn the middle disc's arrow to the first mark, then the reading disc's pointer to the second, and
read your class's window outward from the centre. Some letters of the word lie on the middle disc
and some show through its holes from the great disc beneath, so neither disc spells anything on
its own; any other pair of marks, or another class's window, shows a jumble of letters. There are
no nonsense words to set up - a wrong reading is simply a jumble.

**EDIT SECRET MARKS & CODE WHEEL** is where the words live: up to twelve, at most 11 letters
each (SAFE, DANGER, TRAP, TREASURE, HIDDEN DOOR ...). You only ever choose words; which pair of
marks spells a word to a class is the studio's business. Beside each word is how many events use
it; renaming a word renames it in those events' scripts, and emptying one that's still used is
flagged in red. The preview shows a message as the game will show it (pick a class and a word)
and what the other classes' windows read. *Export wheel* writes `code_wheel.html`: three A4
pages to print at actual size (on thin card if you can; the middle disc has about fifty holes to
cut). *Shuffle the wheel* deals a new one - new pairs, holes and letters; scripts don't change,
but a wheel already printed for players no longer matches. *Draw default marks into font* puts
in a ready-made set of marks.

To use a word in an event, pick the class and the word under the script box (SECRET MARK) and
press **Insert mark**: with the cursor inside a text it adds the mark there, otherwise it adds a
`say` line of its own. In the script it reads `{mark thief SAFE}` (coloured orange):

    say "Chalked low on the door post: {mark thief SAFE}"
    if someone is a thief
       ...
    end

If someone standing in the party is a thief, the text shows the pair of marks that spells SAFE to
thieves. If not, it shows a pair that spells nothing to a thief, so the party sees scratches and
not a message. There is one class per say. The words are only a few, so the marks are keywords,
not a language. The example has a thieves' SAFE mark on the Old Dragon's door. CHECK ADVENTURE
flags unknown words or classes, words too long for the wheel, and any ordinary text that uses one
of the twelve mark characters.

### Skill checks

Scripts can test the characters' abilities:

```
check strength 22               the party's strongest tries
check dexterity 20 each         everyone standing tries
check constitution 21 one       the player picks who tries (WHO (1-6)?)
check charisma 25               the party's smoothest talker tries
check intelligence 22 one       the player picks who works it out
```

Each try is **d20 + the ability** (STR, DEX, CON, INT or CHA) against the number: a 20 always passes,
a 1 always fails. Strength 17 against 22 passes 4 times in 5; against 30, 2 times in 5.
Afterwards:

* `if passed` / `if failed` - for `each`, passed means everyone passed;
* `result N` - how many failed;
* `{who}` in a `say` text is the name of who tried (for `each`, the first who failed):
  `say "{who} heaves the door open."`
* `damage failed 1d6` hurts everyone who failed, `damage who 1d4` the one who tried.

**The player picks someone** - no roll, just a choice, for whatever comes next:

```
say "A GOLDEN CUP OF DARK WINE."
pick someone "WHO DRINKS?"
say "{who} DRINKS. IT BURNS!"
afflict who poison
damage who 1d2
```

`pick someone` (an optional question in quotes is said first) asks WHO (1-6)? and takes only a
standing character. Then `{who}` is their name, and `damage who`, `afflict who`, `cure who`
act on them - where `someone` alone would pick at random.

**Insert** in the event editor has three ready-made checks (a stuck door, a dart trap, a river
crossing).

**Charisma** is for talking: charming a guard, bluffing past a toll, haggling, lying to a
magistrate. The best talker speaks for the party, or `one` lets the player pick (send the thief
to talk to the fence, the priest to the abbot):

```
say "A GUARD BARS THE GATE. 'NOBODY IN AFTER DARK.'"
choose "Talk your way in" "Bribe him" "Leave"
if choice 1
    check charisma 25
    if passed
        say "{who} SPINS A TALE. THE GUARD WAVES YOU THROUGH."
    else
        say "'NICE TRY.'  {who} GETS A SHOVE BACK DOWN THE ROAD."
        reputation down 1
        block
    end
end
```

**With reputation.** Add `with reputation` to any check and the party's name counts: the
number is 5 lower for a Heroic party, 4 higher for Outlaws (5 minus the level - a Stranger, 5,
changes nothing):

```
check charisma 30 with reputation       the guard has heard of you
check charisma 25 one with reputation   ... the player picks who does the talking
```

With charisma 15 against 30: a Heroic party passes about half the time, Strangers 3 in 10,
Outlaws 1 in 10. (A sure test is still `if reputation >= Respected`.)

**Intelligence** is for thinking: a riddle, a cipher, a forged ledger that doesn't add up, a
trap's mechanism, an old tongue on a tomb door. `check intelligence 22` sends the cleverest.

Every character has intelligence and charisma (3-18): rolled with the others when a character is
rolled up, set for the ready-made party in *Adventure settings*, shown on the character sheet
(INT, CHA), and carried with the character into taverns, graves and other adventures.

### What a character wears

The inventory (V, a character, I) shows what is **worn** - W the weapon, A the armour, S the
shield - and the pack, 1-8. Only what is worn counts: a character can carry a sword, a spear
and a spare mail shirt and choose. **R** and a pack number wears that thing (what was worn
goes into the pack in its place); **R** and W, A or S takes it off, into the pack.

### Selling, and notes

A shop that takes notes pays for what it buys in notes first. The party is asked *PAID IN
NOTES? Y/N*; **N** asks for coin, and if the till hasn't it, *NO COINS. N:NOTES X:KEEP IT* -
take the notes after all, or keep the thing (`trade sell` then gives `result 3`; shops made in
the shop editor say "SUIT YOURSELF. KEEP IT, THEN.").

### Levels

Characters gain levels from experience (fights won, `give xp`), and are never told: no message,
and the level isn't shown anywhere in the game - not on the character sheet, not in a tavern.
Neither is the to-hit number (the d20 roll a character needs against armour class 0, falling as
they rise). The party just grows stronger: more hit points (a roll of the class's die each
level), better aim, and casters more memorisation slots.

**Levels have no cap** - characters may arrive from other adventures, seasoned. Level 2 takes
2,048 experience, 3 4,096, ... 10 57,344; after that each level takes 8,192 more (11: 65,536,
20: 139,264 ...), to level 255. Experience is counted to 16 million (the character sheet shows
it in thousands past 65,535: *XP 185K*). Hit points stop at 255 and the to-hit number at 1; casters past
level 12 have the slots of level 12. A ready-made character of a high level starts with the
experience their level took.

An adventure for seasoned characters can say so: *Settings -> Taverns - new characters: may
start at level* (1: no). After rolling a character up the tavern asks *START AT LEVEL 5? Y/N*:
**Y** gives them the experience that level takes, and the hit points (a roll of the class die
for each level) and the aim to go with it; **N** keeps them at level 1, to earn it.

### Food, hunger and time

The game keeps a clock (shown under the map: `DAY 3 14:05`). Every step takes time: 1 minute in
a dungeon or town and 60 on the overworld to start with (*Adventure settings*: minutes a step,
the starting hour, and whether the adventure has hunger at all - FRUA imports start without).

**Food** is an item kind of its own with a number of *meals* (the starter *Trail Rations*: 7
meals, 7 lb, 5s; the party starts with one each). Meals are taken **when the party rests**
(camp -> rest, or `rest` in a script, 8 hours): everyone who hasn't eaten in the last few hours
eats one meal from their own pack, or from a friend's, and the rest says so (*THE PARTY SHARES ITS
FOOD: SOME ATE FROM A FRIEND'S PACK.*), so it's no surprise when one pack empties first. The pack shows what's left (`TRAIL RATION
X5`), and a part-eaten food keeps its meals when traded.

**Hunger** (when the adventure has it) comes in three levels and never kills: every 24 hours
without a meal a character gets one level hungrier - *HUNGRY 1*, *2*, *3* at most (the
character sheet shows it; the game says "the party is getting hungry"). A **hungry character
can't heal by resting, doesn't get their spells back, and can't study (memorise) spells.** Each
full rest with a meal takes one level off; at 0 they are fed and heal and memorise again.

The priest spell **Create Food** is the cure: a magic feast that takes *all* the party's hunger
away at once (and leaves a pack of rations). In the sample it isn't in the priest's starting book -
its scroll lies under the Goblin King's throne, to be scribed (it takes 3 slots: a level 3
priest can memorise it).

In scripts: `feed party` (a meal that uses no food: an inn's supper - put it before `rest`),
`feed party fully` (a magic feast: the meal and all hunger gone, as Create Food does),
`pass 2 hours` / `pass 30 minutes` / `pass 1 day`, and the conditions `hungry` (someone is hungry, level 1 or more)
and `hour >= 20` (the clock, 0-23). *Insert* has examples (an inn with supper, a meal and
rations, gates shut at night, a long climb).

### Reputation

The party has a **reputation** of ten levels, set in *Adventure settings*: on or off, the level it
starts at, and the ten names (by default Outlaw, Villain, Knave, Suspect, Stranger, Honest,
Trusted, Respected, Renowned, Heroic; the party starts a Stranger). Scripts move it -
`reputation up 2`, `reputation down 1`, `reputation = Outlaw` - and it never goes past either
end. **Passing false coin lowers it by itself**: each time a forged note is spotted and refused
when the party pays, the reputation drops a level. Scripts test it by name or number
(`if reputation <= Knave` ... the guard won't let you in; `if reputation is at least Renowned`
... the lord receives you), and `{reputation}` in a `say` is its name now ("They call you
{reputation} here.") - that text is stored once for each level, so use it sparingly on a full
map. The example's elder raises it by three when the crown comes home. It is kept as counter 60,
so an adventure has 59 counters of its own (quests use them too). Test play lists it with the
counters, and it can be changed there.

### Poison and disease

Two **afflictions** last until they are cured. **Poison** takes a hit point every hour (never
the last one: like hunger, it weakens and doesn't kill); **disease** takes nothing, but the
afflicted - poisoned or diseased - **don't heal by resting** until they are cured. The character
sheet shows POISONED or DISEASED after the class. Scripts give them (`afflict someone poison`:
one standing character at random, and `{who}` names them; `afflict failed disease` after a
check or `if someone carries more than`), test them (`if someone is poisoned`) and cure them
(`cure party`, `cure who poison`). Afflictions go with a character into a tavern and out again.
The example's spider poisons whoever it bit, the bog's water makes the overloaded sick, and
Elmshire's temple cures both for 5s (the price *Curing the sick*); the divine spells
*Draw Poison* (level 2) and *Cure Disease* (level 3) cure them in camp. Test play shows
afflictions in the party list, and *Cure all* ends them.

Monsters don't poison by their blows: there was no room left in the combat code. Give poison
after a fight in the script instead (`if won` ... `afflict someone poison`), as the spider does.

### Darkness and light

Tick **Pitch black** in a dungeon map's settings and the 3D view there stays black unless someone
in the party carries an item of kind **light** (the starter *Torch* and *Lantern* are). A light
never runs out - like hunger, it is there to make the party plan, not to kill it. The party can
still move, fight, search and read the square's text in the dark; only the view is gone. Scripts
can test `if party has light` (the example's cave mouth warns a party without one). CHECK
ADVENTURE warns about a pitch-black map when no item is of kind light, or nobody can get one.

### Items, and hidden items

*Edit items* makes any item you like: things, weapons, armour, shields, keys, lights, and **hidden** items.
A hidden item is never shown and takes no room in the pack: a curse, a blessing, a secret the
story keeps. Its to-hit and armour bonus (they may be below 0) count for everybody in the party
while the party has it. Items come and go without a word - say something if you want to:

    if has Curse of the Crypt
        take item Curse of the Crypt
        say "The priest's prayer lifts the curse."
    else
        give item Curse of the Crypt
        say "A chill runs through you..."
    end

## Importing a FRUA module (Unlimited Adventures)

Main menu -> *IMPORT A FRUA MODULE*. Choose the design's `NAME.DSN` folder (or the FRUA folder that
holds it, or a .zip), then where the new adventure should go. The FRUA program folder (with
MONST.GLB) is found next to the design for the stock monsters.

What comes across:
* **Maps.** Every FRUA map. Dungeon maps bigger than 16 x 16 are cut into 16 x 16 pieces
  (*Keep A*, *Keep B* ...) that join up: walking off the edge of one piece leads into the next
  (see *neighbours* in the map's settings), so the map plays as one. Walls, doors and arches keep
  their places. Overland maps become overworld maps (blocked squares become mountains, squares
  with a way in become towns).
* **Events**, written out as ordinary event scripts you can read and change: every text page,
  combat (random combats pick one group), treasure (as gold), damage, stairs / teleporters /
  transfers (to the right piece of the right map), yes-no and button questions, encounters
  (Fight / Talk / Leave), special items (flags), quests (counters), temples and inns, experience,
  chains, conditions (special items, quests, chance, searching) and *once only*.
* **Monsters** that the combats use, with their FRUA statistics and an icon picked by name.
  Each map carries the monsters it uses, so an adventure can have any number of kinds
  (at most 40 on one map).
* **The title and the start.**

FRUA's pictures are PC artwork and stay behind: the maps get the studio's wall sets (chosen from
the map's name), the monsters its icons. Things the studio can't do (shops, training halls, NPCs
joining, item treasure, tavern tales ...) keep their text and are listed in
`import_report.txt` in the new adventure's folder, with where they are.

## The C64 game

### Graphics: like the Gold Box games

The engine's pictures are laid out like those of SSI's C64 Gold Box games - the same sizes and
cells, drawn by the studio's own code (none of the games' code is used):

* **3D view and pictures:** 88 x 88 multicolour characters, a colour of its own for every 8 x 8
  cell on top of the colours the picture shares - the layout of the games' event pictures, so
  pictures taken from a cartridge show exactly as they do in the game. A cell may also be hi-res.
* **Walls:** either a texture you draw, put in perspective by the compiler (with a backdrop of
  sky / ceiling and ground / floor behind it), or a wall set taken from a Gold Box game, whose own
  pieces are used as they are, position by position, as the game draws them.
* **Combat:** a multicolour bitmap screen in a 3/4 view, as in the Gold Box games on the PC:
  the grid stays square, walls stand up (a lit top, and a face where their front can be seen),
  the floor in front of a wall lies in its shadow, and the figures stand on the floor with a
  shadow at their feet. 24 x 24 pictures with three colours of their own in every 8 x 8 cell.
  In a dungeon the battlefield is the dungeon round the party (4 x 3 squares of the map, walls
  made from the map's wall set); outdoors it is open ground with a few obstacles. Each map sets
  its own **Combat floor** and **Combat obstacles** (in the map editor's properties: any icon,
  none, or the adventure's - *Adventure settings* hold the defaults), so a swamp can fight on
  mud among dead trees and a cave on stone among boulders. Monsters find their way round walls.
  These pictures are made from your icons, floors and wall sets when you compile.
* **Overworld:** 16 x 16 tiles; the party is a multicolour sprite.
* **Text:** a bold font for exploring and a font made for the bitmap screen in combat.

### Drawing within the C64's rules

The art editor knows what the C64 can show and keeps you to it while you draw:

| Art | The rule |
|---|---|
| pictures, walls, backdrops, overworld tiles | pixels two wide; in every 8 x 8 cell black, the two colours the set shares, and one colour of the cell's own from the first eight |
| combat icons | pixels two wide; in every 8 x 8 cell black (see-through) and any three colours |
| the party's marker (tile 45) | white, grey and one colour of its own |
| the font, the combat font | black and white |

* **Shared colours** are shown next to the palette. *Auto* lets the compiler choose them for the
  set (the picture; the wall set with its door; all the tiles). Click one of them to make it your
  left pen colour and pin the pair; the compiler then uses what you pinned.
* Colours that can't go anywhere in this kind of art are crossed out in the palette.
* **On a clash** the pen, line, box and fill either *refuse* (and say why), or *recolour the cell*:
  the cell's own colour becomes the new one (for icons, its least used colour).
* Cells that break the rules - from an imported picture, say - are outlined in red, with the
  reason underneath. *Make it C64-legal* turns the picture into exactly what the C64 will show.
* The combat font has its own editor now.

#### Art from your Gold Box cartridges

*Draw art -> From cartridge...* reads one of your EasyFlash cartridges (`.crt`, or a `.zip` with
one in it) and adds its event pictures, combat icons and wall sets to the project (names such as
`por_pic002`, `por_icon010`, `por_walls10`), and if you want the game's font. For a wall set taken
from a game, choose which of its wall types is the wall and which is the door. Only the pictures
and icons an adventure uses are compiled into it. The art belongs to SSI / its owners: use it for
your own adventures, don't hand it on.

#### Converting your own artwork

*Import PNG...* turns any picture - a drawing, a scan, a photo - into C64 art the way the Gold Box
artists worked: double-wide pixels, the colours each kind of art may use per cell, dithered
shading, a little sharpening. What you see after importing is what the C64 will show; touch it
up with the pen.

Starter art: wall sets *stone*, *wood*, *cave*, *forest*, *town*; backdrops *dungeon*, *inn*,
*cavern*, *woods*, *street*; 15 overworld tiles; 17 combat icons; 6 pictures. Projects made with
the first version of the studio are upgraded when opened.

### Playing on a CMD HD: the ARC package

*Compile for CMD HD* writes **NAME.ARC**, an ARC 2.50 archive (the C64 ARC, v4 with
subdirectories). Copy it to any native partition of the HD and unpack it there:

    ARC/X NAME              (it makes the directory "THE GOBLIN CROWN" and unpacks into it)
    CD:THE GOBLIN CROWN
    LOAD"GAME",<device>
    RUN

The game loads everything else - and saves - in that directory. The archive's first entry is a
directory entry (D) named after the adventure (16 letters at most), then every file, stored or
packed (ARC's RLE, whichever is smaller), then the "leave directory" entry. Each entry carries
ARC's checksum, which ARC/X checks as it unpacks.

The build also writes the same files as a `.d81` image (a 1581, VICE, or a CMD HD 1581
partition: `LOAD"GAME",8` / `RUN`), a zip and a folder (SD2IEC: copy the folder's files).

A 1581 disk holds 3,160 blocks and 296 files. If the adventure doesn't fit on one, with room left
for saved games, the graveyard and the taverns, the build makes a set of 1581 disks instead:
`NAME_1.d81`, `NAME_2.d81` and so on. They work exactly like the 1541 set described below.
Start with `LOAD"*",8` and `RUN` (BOOT is the first file on disk 1). The game asks for the disk it
needs and saves on disk 1. Most adventures fit on one 1581; it takes close to 100 full maps to
need two. *From 1581 disks* on the compile screen test-plays the set, with a button for each
disk. If an adventure can't be put on disks at all, the compile log says why, and the ARC,
the folder and the cartridge are still written.

### Each release on its own

One compile makes every release: the folder of files, the zip, the CMD HD ARC, the .d81 (or a
set), the 1571 and 1541 disk sets, the game tape and, from *Compile EasyFlash cartridge*, the
.crt. Each one is
made separately. If one can't be made, the compile log says which and why (NOT MADE - 1541 disks:
...), nothing half-made is left behind (not even disk 1 of a set whose disk 2 failed), and every
other release is still made. Only a game that doesn't compile at all stops everything. A set of
disks even starts without the REU start: BOOT then runs GAME itself.

### On tape (the datasette)

For the truly dedicated: the game on cassette. `NAME.tap` is the game tape, or `NAME_1.tap`,
`NAME_2.tap` ... if the adventure's **tape length** (minutes a side, on the compile screen) is
set; 0, the default, means one tape however long. Write the .TAP to a real tape (with a TAP
writer), or play it in VICE or on an Ultimate.

**Starting.** Put in the game tape and type `LOAD` and `RUN`. BOOT, the first file, is recorded
the KERNAL's way, so LOAD finds it with no help. Everything after it is in the studio's own turbo
recording, about 350 bytes a second, roughly seven times the KERNAL's. Each file is a header
packet with its name, then a data packet, each with its own check. The loader finds files by
name from wherever the tape is, and every name is the only one of its kind, so a file is always
found from the start of the tape. If the loader reaches the end of the tape, or reads a bad
packet, it asks for the tape to be wound back (`MAP03: REWIND, KEY`). With more than one game
tape it asks the same way, and the tape map in the compile log says which tape holds which file.

**The REU.** It is always used if there is one: the REU start reads the whole game tape into it
in one pass, in the tape's order. After that the game tape is only needed for files that didn't
fit. With 512K or more the game never asks for it again. Without an REU, every overlay (taverns,
camp, saving, the pawnbroker) is loaded from the tape each time it's used, so expect to rewind.
PRD Labs recommend an REU for this one.

**The save tape** is your own blank tape, recorded in the KERNAL's format, which is the safest
to record over in place. At the start BOOT asks *MAKE A NEW SAVE TAPE (Y/N)?*. Answer Y the
first time: it records, on the blank tape, every file the game will ever write, each at the
largest size it can have. That covers two saved games, the graveyard and its 20 graves, the
pawnbrokers' shelves and ten places in each tavern. A character's place is sized for this
adventure's kinds of magic, spells and items. Before each file it records a small marker
(the file's name with a left arrow first), and at the very end a file called END with the
KERNAL's end-of-tape block after it. The file names scroll past as they're recorded: note the
tape counter at each one. That takes a while, and the compile log says roughly how long.
**Rewind it afterwards.** The C64 can run the motor but only ever plays a tape forwards, so
every search goes from wherever the tape is towards the end. A search that reaches END comes
back "not found" and the game asks you to rewind (*<name>: REWIND, KEY*); from the start of
the tape every file is always found. After that:

- **Loading** from the save tape (a saved game, a tavern's places): *SAVE TAPE <name>: PLAY,
  KEY*. Wind to the file, press PLAY and a key.
- **Saving**: the same message, then the game plays the save tape until it has read that file's
  own marker. The tape stops exactly at the start of the file's place, and the game asks
  *RECORD, KEY*: press RECORD and PLAY, then a key, and the file is recorded over its own place
  at its full size, so it never runs into the next one. If the marker isn't found (wound past
  it), it asks to rewind; X gives up and nothing is recorded.
- **A character joining** from a tavern, or a grave dug up: their place is recorded over with an
  empty file (a disk would just delete the file).

How it works: BOOT leaves a 1K resident part at $0400-$07FF, the KERNAL's own screen, which the
game doesn't use. It hooks the KERNAL's LOAD and SAVE: game files go to the turbo loader, save
files to the KERNAL's own tape routines. The KERNAL's cassette buffer, normally at $033C where
the engine's GAME6 lives, is moved into the room above the TAV overlay; the save tape is only
used inside the overlays, and the wall set is loaded again after them. The turbo loader times the
pulses with CIA 1's timer and the screen off, then hands the interrupt timer back to the KERNAL.

**JiffyDOS:** a JiffyDOS KERNAL has no tape routines at all, so LOAD can't read BOOT and the save
tape can't be used. Switch to the stock KERNAL for the tape version, as for any tape.

### On 1571 disks

The 1571 set (`NAME.d71`, or `NAME_1.d71` ...) uses both sides of each disk: 1,328 blocks a
disk, twice a 1541's, so a big adventure needs about half as many disks. It works exactly like the
1541 set below, with `LOAD"*",8` and `RUN`. On a C64 a 1571 starts up as a 1541 and reads only
the first side. So BOOT sits on that side and sends the drive `U0>M1`, which switches it to both
sides, before anything else loads. A C128 in 64 mode is the same. *From 1571 disks* on the compile
screen test-plays the set.

### On 1541 disks

The build also puts the game on **1541 disks**: `NAME.d64`, or `NAME_1.d64`, `NAME_2.d64` ...
when it doesn't fit on one. Nothing is left out. It is the same game as the .d81, with the same
engine, the same REU start, saved games, taverns and graveyard. Start it with
**`LOAD"*",8`** and **`RUN`**: the first file on disk 1 is **BOOT**.

How the files are shared out:
- **Disk 1** holds the engine and every file that isn't one map's own: the start, the taverns,
  the shops' and title pictures, the NPCs. It also keeps room for what the game writes: two saved
  games, the graveyard and ten places in each tavern.
- **The maps** go on the disks nearest the start first, with neighbouring maps and the maps
  their events lead to kept together. Each map is on the same disk as its wall set, backdrop and
  pictures, so walking around a dungeon never asks for a disk.
- **Every other disk** also gets copies of the engine files that are loaded during play: the
  tavern and camp overlays, the combat icons, the paying screen, the gravestones and the start.
  So camping, fighting and shopping happen on whichever disk is in the drive.

When the game needs a file that isn't on the disk in the drive, it asks on its bottom line:
**INSERT DISK 2, THEN PRESS A KEY.** It checks that the right disk is in before it goes on. Each
disk has a small file `DISKn-<the adventure's id>`, so a wrong disk, or another adventure's
disk 2, just gets asked again. Saving goes to disk 1, with a prompt if another disk is in, and
then the game asks for the map's disk back when it next needs it. Swap disks only when asked:
the game remembers which disk is in the drive.

How it works: BOOT puts a small resident part where the KERNAL's own screen was ($0400-$07FF;
the game draws on its own screen at $4800). It points the KERNAL's LOAD, SAVE and OPEN vectors at
that part, then runs the REU start as usual. The engine itself is unchanged. The resident part
calls whatever those vectors held before, so JiffyDOS and fast-loader cartridges still speed up
the loading.

With an REU, **A** at the REU start's question loads every file from every disk at the start,
asking for each disk once. If the whole adventure fits in the REU, nothing asks for a disk again
and only saving touches the drive. A 512K 1750 holds most multi-disk adventures, and a 1 MB or
larger REU holds even an eight-disk set. If it doesn't all fit, the files that don't fit come from
their disks as usual.

An SD2IEC with a swap list, a 1571, an Ultimate or a Pi1541 all take the same images. *From
1541 disks* (the compile screen's test play) plays the set in the studio, with a button for each disk
to swap them yourself. Limits: 8 disks, 100 maps. Eight 1541 disks hold more than one 1581,
and an adventure too big for one 1581 becomes a set of 1581 disks too (above).

### With an REU (disk, CMD HD, SD2IEC, VICE)

Every disk build - the ARC package, the .d81, the files - also has a second way to start the
same game: **`LOAD"REU",<device>` and `RUN`** instead of `LOAD"GAME"`. With a RAM Expansion
Unit plugged in (a 1700, 1764 or 1750, an Ultimate's or a 1541U's REU, or VICE's), it asks
first: **A** loads every one of the game's own files into the REU straight away (a dot for each;
no drive waits after that), **RETURN** keeps a copy of each file the first time the game loads
it. Either way, from then on it comes straight from the REU: towns, dungeons, pictures, wall
sets and the parts of the engine come back at once instead of from the drive. Saved games, the taverns and the graveyard are always written
to and read from the drive, so nothing is lost when the power goes off. The REU start measures
the REU first and says how big it is (REU FOUND: 512K): a 1700's 128K, a 1764's 256K, a 1750's
512K, or an Ultimate's or a 1541U's up to 16 MB. Files are kept until it is full, and any that
don't fit are loaded from the drive as usual, so any REU will do and a bigger one keeps more.
Without one, REU simply starts the game from the drive, as GAME does.
It is the same engine and the same adventure - the REU start puts a small loader beside it - so
players choose: GAME for any C64, REU for one with an expansion. The EasyFlash cartridge has no
REU start: the cartridge and an REU can't share the expansion port, and the cartridge is quick
already. *Test play with an REU* (the compile screen) runs the game that way in the studio.


### The boot splash

Every compiled game shows a **boot splash** - a full-screen picture - while it loads, for at
least a few seconds (a key skips it). New adventures show the PRD Labs splash. In *Adventure
settings* choose another (**Boot splash**: the PRD Labs default, none, or one of your own) and
how long it stays at least (0-20 seconds). Draw your own in *Draw art -> SPLASH*: 320 x 200, a
multicolour bitmap (pixels two wide; in every 8 x 8 cell black and three colours of its own) -
*Import PNG* turns any picture into one. The splash is two files, SPLASH and SPLASHB (10 KB), and
works the same from disk, CMD HD, REU and EasyFlash.

### The screen's colours

*Adventure settings* also set two colours of the game screen: **Frame colour** - the border
round the view and the lines that divide the screen - and **Headings colour** - NAME / AC / HP
over the party, and the key lines at the bottom (WASD:MOVE ...). Both are cyan to start with;
either can be white, red, cyan, purple, green, blue or yellow (the screen's text is multicolour,
which only the first eight colours can be). The place name and the highlighted keys stay yellow.

### Missing files and the drive's light

The game often asks the drive for files that may not be there yet - a tavern's characters, the
graveyard, a saved game - and a drive answers "file not found" by flashing its light, which can
look like trouble to a player. With **Drive light after a missing file: clear it** (in *Adventure
settings*; the default) the game reads the drive's error channel straight away after any file
it couldn't load or save, and the light stops. *Leave it* compiles the game without that.

### EasyFlash cartridge

*Compile EasyFlash cartridge* writes **NAME.crt**: the same game in the cartridge's 1 MB of
flash (write it with EasyProg). It starts at power-on by asking which drive the saved games go
to - 8 unless the player picks another (+ and - change it, 8-30; RETURN plays, after checking a
drive answers to that number; R starts from scratch on that drive - see *RESTART*). Saves, the tavern's characters and the graveyard go there: the
cartridge looks for every file in flash first and asks that drive only for what it hasn't got.
(The disk, CMD HD and REU versions save to the drive the game was started from.)

Room: bank 0 holds the start-up code, the directory and the loader; the game's files fill banks
1-63 - **1008 KB, 319 files**. Every compile says how much of that the game takes ("EasyFlash:
62 KB of 1008 KB (6%)"), says *NEARLY FULL* past 90%, and *TOO BIG FOR AN EASYFLASH* past the
limit - then the cartridge build stops with how much too big it is, and the CMD HD build (no
such limit) is the way to play it. The sample takes 62 KB; the imported FRUA module 164 KB.
Wall sets (11 KB each) and pictures take the most room.

*Test play cartridge* runs the cartridge in the studio's emulator (with an empty drive for
saved games).

## How it was tested - and what wasn't

The studio contains a 6502 assembler, the engine source, and a C64 emulator (CPU, memory banking,
VIC-II character modes and sprites, with the KERNAL file and keyboard calls supplied by Python).
`tests_play.py` drives compiled games with keys: the sample adventure is played start to finish
automatically (quest, locked gate, three fights with the tactical combat, the boss, the ending),
and saving / loading is checked. Edits made in the studio were compiled and seen in the game.

Not tested: real hardware and VICE. The built-in emulator has no real disk drive, IEC bus or
KERNAL ROM, so the first run on a real CMD HD or in VICE is the real test of the loader - the
engine only uses the standard KERNAL calls (SETLFS, SETNAM, LOAD, SAVE, OPEN/CLOSE for the scratch
command, GETIN), which every drive supports. The studio's GUI was exercised by scripted tests
without a display, so expect some rough edges in layout.

## Inside

    adventure_studio.py        the designer (Tkinter)
    advstudio/project.py       project files, saving, backups, autosave, .c64adv files
    advstudio/script.py        the script language -> engine bytecode
    advstudio/build.py         the compiler: art, tables, maps, scripts -> C64 files, .d81, .zip
    advstudio/c64gfx.py        PNG -> C64: perspective wall pieces, pictures, tiles, icons, font
    advstudio/engine/*.s       the C64 engine (6502 assembly)
    advstudio/asm6502.py       the assembler (long branches made automatically)
    advstudio/c64emu.py        the test emulator
    advstudio/d81.py           1581 disk images            advstudio/d64.py  1541 and 1571 disk images
    advstudio/tape.py          .TAP images: the KERNAL's recording and the turbo
    advstudio/engine/boottape.s   the tape start (BOOT): the turbo loader, the save tape
    advstudio/engine/boot1541.s   the 1541 start (BOOT): asks for the disk a file is on
    advstudio/assets.py        the starter art (drawn by code)   advstudio/sample.py  the sample adventure
    advstudio/cartart.py       art from Gold Box cartridges      advstudio/goldbox/   cartridge / FRUA reader
    advstudio/fruastudio.py    FRUA module import
    tests_play.py              play-test helpers (paths, automatic fights, backtraces)

C64 memory while playing: engine $0801-$3FFF, characters $4000, screen $4800, sprites $4C00,
combat font $4C80, pictures $5000, game state $6000 (saved), monsters $6200, items $6A00, tile
colours $7000, combat $7300, map $8000-$9FFF, wall set $A000-$CFFF; under the KERNAL ROM:
backdrop $E000, overworld tiles $F800. In a fight the icons are loaded over the wall set and the
screen is a bitmap at $E000 (colours $C000, VIC bank 3); the wall set, backdrop and tiles are
loaded again afterwards. The 1541 start's resident part is at $0400-$07FF, the KERNAL's own
screen, which the game doesn't use; the REU start's loader is at $0118-$017F, $0200-$0258 and
$02A7-$02FF.

## Licence and trademarks

C64 Adventure Studio - the studio, its C64 engine and its tools - is free software: you can
redistribute it and/or modify it under the terms of the GNU General Public License, version 3
or (at your option) any later version, as published by the Free Software Foundation. It comes
with no warranty. See `LICENSE`.

The PRD Labs name and logo, and the files in `branding/` (the logo and the default boot splash
made from it), are trademarks of PRD Labs and are **not** covered by the GPL. Games made with the
studio may ship the default splash unaltered; see `TRADEMARKS.md` for what else is and isn't
allowed. The studio runs without the `branding/` folder.

Other names in this README - *Gold Box*, *SSI*, *Unlimited Adventures*, *FRUA*, *Commodore*,
*CMD HD*, *VICE*, *EasyFlash* and the rest - belong to their owners and are used only to describe
what the studio is like, imports or runs on. PRD Labs is not affiliated with or endorsed by any
of them, and the studio contains no code, art or data from their products.

What you write with the studio - maps, scripts, text, art - is your own. A compiled game also
carries the C64 engine, which is GPL code, so whoever passes a compiled game on passes on that
engine under the GPL's terms too.
