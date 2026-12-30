; ============================================================================
;  Adventure engine for the Commodore 64 - definitions
;  Runs from any disk drive the KERNAL can load from (CMD HD, 1581, 1541, SD2IEC)
; ============================================================================

; ---- KERNAL
SETLFS  = $ffba
SETNAM  = $ffbd
OPEN    = $ffc0
CLOSE   = $ffc3
CLRCHN  = $ffcc
LOAD    = $ffd5
SAVE    = $ffd8
GETIN   = $ffe4
READST  = $ffb7

; ---- memory map
CHARSET = $4000         ; 256 characters (VIC bank 1)
VIEWCH  = $4400         ; characters 128-248: the 11x11 view window
FRAMECH = $47c8         ; characters 249-255: frame pieces
TILECH  = $4200         ; characters 64-247: overworld tiles / combat icons
SCREEN  = $4800
SPRPTR  = $4bf8
SPRDATA = $4c00
COLRAM  = $d800
PICBUF  = $5000         ; picture file (968 + 121 colours + 2)
BACKB   = $e000         ; backdrop picture (under the KERNAL ROM)
ICONB   = $a000         ; combat icons, loaded over the wall set for each fight
BMAP    = $e000         ; combat screen: multicolour bitmap (VIC bank 3, under the KERNAL ROM)
BMSCR   = $c000         ; combat screen: its screen colours
BMSPR   = $c400         ; combat cursor sprite
MCFONT  = $4c80         ; the font for the bitmap screen (64 x 8)
SPLASH  = $c000         ; the boot splash: screen $c000, colours $c3e8, code $c7d0 (SPLASH);
SPLASH_SHOW = $c7d0     ;   its bitmap at $e000 (SPLASHB) - gone once the game is under way
SPLASH_HOLD = $c7d3
SPLASH_BOOT = $c7d6
TILEB   = $f800         ; overworld tiles and the party sprite (under the KERNAL ROM)
STATE   = $6000         ; the game state (saved and loaded as one file, 1024 bytes)
MONTAB  = $6200         ; 64 monsters x 32
ITEMTAB = $6a00         ; 64 items x 24
TILEINF = $7000         ; tile flags (46), $7040 tile colours (46 x 4), $7100 mc1, $7101 mc2
CB      = $7300         ; combat state
VARS    = $7700         ; engine variables
MAPB    = $8000         ; current map
WALLB   = $a000         ; current wall set ($a000-$cfff)

; ---- game state
S_MAGIC = STATE+0
S_MAP   = STATE+1
S_X     = STATE+2
S_Y     = STATE+3
S_FACE  = STATE+4
S_CW    = STATE+5       ; coins weigh this many quarter-lb a pound (4: £1 of coin weighs 1 lb)
S_FEE   = STATE+6       ; the bank's fee: pence for each pound changed
S_NPC   = STATE+7       ; characters in the party
S_STEPS = STATE+8
S_LASTX = STATE+9
S_LASTY = STATE+10
S_FLAGS = STATE+16      ; 32 bytes = 256 flags
S_VARS  = STATE+48      ; 64 counters (0 = last menu choice)
S_CHA   = STATE+112     ; 6: each character's charisma (not in the 32-byte record: it is full)
S_INT   = STATE+118     ; 6: each character's intelligence (beside charisma)
S_CHARS = STATE+128     ; 6 x 32
S_TITLE = STATE+448     ; 40 screen codes
S_TPIC  = STATE+488     ; title picture (255 none)
S_SPIC  = STATE+495     ; the start tavern's picture (255 none)
S_HID   = STATE+496     ; hidden items the party has (a bit for each of the 64 items)
S_OWED  = STATE+504     ; 8: pay days owed to each NPC hireling while dead (a nibble each, 0-15)
S_PURSE = STATE+512     ; 6 x (pounds, shillings, pence: 16 bits each)
S_PACK  = STATE+548     ; 6 x 8 things carried
S_LOAD  = STATE+596     ; 6 x (load in lb: 16 bits, combat movement, spare)
S_TILL  = STATE+620     ; 15 shops x (pounds, shillings, pence) in the till
S_AFFL  = STATE+710     ; 6: each character's afflictions (bit 0 poisoned, bit 1 diseased)
S_REP   = S_VARS+60     ; the party's reputation, 1-10 (0: the adventure has none) - counter 60
S_NOTES = STATE+716     ; 6 x bank notes: £1, £5, forged £1, £5 (unknown), forged £1, £5 (known)
S_TNOTE = STATE+752     ; 16 shops x the till's notes: £1, £5
S_TVM   = STATE+784     ; taverns: how new characters are rolled (0 3d6, 1 4d6 drop the lowest,
S_TVPOOL= STATE+785     ;   2 point-buy from 8s with this many points),
S_TVMON = STATE+786     ;   the money they start with (pounds, shillings, pence: 16 bits each),
S_TVICON= STATE+792     ;   each class's combat icon,
S_TVMOVE= STATE+796     ;   and their moves
S_ADVID = STATE+797     ; 4: this adventure (taverns mark the characters left in them)
S_HUNGER= STATE+801     ; 6: how hungry each character is: 0 fed, 1-3 hungry
S_TRAIN = STATE+807     ; 4: the level a new character may start at (the adventure's; 0/1 none),
                        ;    and the experience that takes (3 bytes)
S_NSHOP = STATE+812
S_SHOP  = STATE+813     ; the shop being traded with (255 none)
S_FED   = STATE+816     ; 6 x hours since the character last ate (255 most)
S_USES  = STATE+822     ; 6 x 8: meals left in each food in the packs
S_MIN   = STATE+870     ; the clock
S_HOUR  = STATE+871
S_DAY   = STATE+872     ; 2 bytes
S_TPS   = STATE+874     ; minutes a step: dungeon, overworld
S_HUNG  = STATE+876     ; 1 if the adventure has hunger
HUNGRY  = 24            ; hours without food: one level hungrier each time
S_MEM   = STATE+880     ; 6 x 16 spells memorised
S_RDY   = STATE+976     ; 6 x 2: which are ready (a bit each)
S_UIDLO = STATE+489     ; 6: with S_UIDHI each character's 2 random bytes: with their name they
S_UIDHI = STATE+1018    ; 6: tell one character from another (taverns, graves, saved games)
S_BOOK  = STATE+988     ; 6 x 5: the spells in each character's spellbook (a bit each)
STATESZ = 1024
PACKN   = 8

; ---- character record (32 bytes)
C_NAME  = 0
C_CLASS = 10
C_LEVEL = 11
C_HP    = 12
C_HPMAX = 13
C_STAT  = 14            ; 0 ok, 1 down, 2 dead
C_STR   = 15
C_DEX   = 16
C_CON   = 17
C_TOHIT = 18
C_BASEAC= 19
C_WEAP  = 20
C_ARMOR = 21
C_SHLD  = 22
C_XPLO  = 23
C_XPHI  = 24
C_ICON  = 25
C_MOVE  = 26
C_AC    = 27            ; worked out from the armour (signed)
C_DMGN  = 28
C_DMGS  = 29
C_DMGP  = 30
C_HITB  = 31

; ---- monster record (32 bytes)
M_NAME  = 0
M_HD    = 12
M_AC    = 13
M_TOHIT = 14
M_ATT   = 15
M_DMGN  = 16
M_DMGS  = 17
M_DMGP  = 18
M_MOVE  = 19
M_ICON  = 20
M_XPLO  = 21
M_XPHI  = 22
M_GOLD  = 23                    ; money carried, in pence (0-255)
M_RANGE = 24                    ; how far it shoots (squares; 0 it doesn't)
M_SDN   = 25                    ; its shot's damage: dice, sides, plus
M_SHOTS = 28                    ; shots it has in a fight (0: as many as it likes)

; ---- item record (24 bytes)
I_NAME  = 0
I_TYPE  = 12            ; 0 thing, 1 weapon, 2 armour, 3 shield, 4 key, 5 hidden, 6 food,
                        ; 7 book, 8 scroll, 9 ammunition
I_DMGN  = 13
I_DMGS  = 14
I_DMGP  = 15
I_AC    = 16
I_HIT   = 17
I_CLASS = 20            ; classes that can use it (bit 0 fighter, 1 priest, 2 mage, 3 thief)
I_WT    = 21            ; weight (lb)
I_MEALS = 22            ; food: meals in it; ammunition: shots in it
I_RANGE = 22            ; a weapon: how far it shoots (squares; 0 hand to hand)
I_AMMO  = 23            ; a weapon that shoots: what it shoots (an item; 0 needs nothing)

; ---- map header
MP_TYPE = MAPB+0        ; 0 dungeon (16x16 with walls), 1 overworld (tiles)
MP_W    = MAPB+1
MP_H    = MAPB+2
MP_WALL = MAPB+3        ; wall set number
MP_MON  = MAPB+4        ; address of the map's monster table (32 bytes each)
MP_CFLR = MAPB+6        ; combat floor icon (255 = the adventure's)
MP_CWAL = MAPB+7        ; combat wall icon (bit 7: no walls - open ground; $80+n its obstacle figure, $fe none, $ff the adventure's)
MP_ENC  = MAPB+8        ; random encounter chance per step (percent)
MP_ENCN = MAPB+9        ; groups (bit 7: the map is pitch black - see isdark)
MP_ENCT = MAPB+10       ; 4 x (monster, min, max, -)
MP_NB   = MAPB+13       ; neighbouring maps N, E, S, W at +13 +17 +21 +25 (255 none)
MP_NAME = MAPB+26       ; 16 screen codes
MP_SQ   = MAPB+42       ; address of the squares
MP_EV   = MAPB+44       ; address of the event list
MP_NEV  = MAPB+46       ; number of events
MP_BACK = MAPB+47       ; backdrop picture (255 none)

; ---- zero page
p1      = $02
p2      = $04
p3      = $06
p4      = $08
t1      = $0a
t2      = $0b
t3      = $0c
t4      = $0d
t5      = $0e
t6      = $0f
t7      = $10
t8      = $11
spc     = $12           ; script program counter
num     = $14           ; 16-bit work value
num2    = $16
reg     = $18           ; script result register
rnds    = $19           ; random seed (2)
tx      = $1b           ; text window cursor column
ty      = $1c           ; text window cursor row
tcol    = $1d           ; text colour
dn      = $1e
ds      = $1f
dp      = $20
res     = $21           ; dice result (2)
mapchg  = $23
vmode   = $24           ; 0 3D view, 1 overworld, 2 picture shown
scrp    = $25           ; screen pointer (2)
colp    = $27           ; colour pointer (2)
ccol    = $29           ; print column
crow    = $2a
cb_cur  = $2b           ; combatant whose turn it is
gameover= $2c
p5      = $2d
p6      = $2f
t9      = $31
t10     = $32
t11     = $33
t12     = $34
lastwall= $35           ; wall set in memory (255 none)
inevent = $36
bmp     = $37           ; bitmap pointer (2)
ip      = $39           ; icon pointer (2)
sqp     = $3b           ; square pointer (2)
icp     = $3d           ; combat icon pointer (2)

; ---- text window
TXT_TOP = 14
TXT_BOT = 22
CTX_TOP = 21            ; the text lines in combat
CTX_BOT = 23
TXT_L   = 1
TXT_R   = 38
MENUROW = 24

; ---- colours for text (hires characters use 0-7)
C_WHITE = 1
C_YELLOW= 7
C_CYAN  = 3
zfram   = $44           ; the adventure's colours (zero page, set at start; the studio puts them
zhead   = $45           ;   in): the frame and its lines, and headings and the key lines
C_RED   = 2
C_GREEN = 5
C_BLUE  = 6
