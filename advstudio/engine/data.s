; ============================================================================
;  tables, texts and variables
; ============================================================================

dirx:     .byte 0, 1, 0, $ff
diry:     .byte $ff, 0, 1, 0
shift2:   .byte 0, 2, 4, 6
facechar: .scr "NESW"
hitdie:   .byte 10, 8, 4, 6                 ; fighter, priest, mage, thief
xpneed:   .byte 0, 8, 16, 32, 64, 96, 128, 160, 192, 224, 255   ; x 256 points for level n+1

classnames:
          .scr "FIGHTER PRIEST  MAGE    THIEF   "

cursor_sprite:
          .byte $ff,$ff,$00, $80,$01,$00, $80,$01,$00, $80,$01,$00
          .byte $80,$01,$00, $80,$01,$00, $80,$01,$00, $80,$01,$00
          .byte $80,$01,$00, $80,$01,$00, $80,$01,$00, $80,$01,$00
          .byte $80,$01,$00, $80,$01,$00, $80,$01,$00, $ff,$ff,$00
          .byte 0,0,0, 0,0,0, 0,0,0, 0,0,0, 0,0,0, 0

m_camp:   .scr "SAVE"
          .byte $ff
          .scr "LOAD"
          .byte $ff
          .scr "REST"
          .byte $ff
          .scr "VIEW"
          .byte $ff
          .scr "MAGIC"
          .byte $ff
          .scr "EXIT"
          .byte $ff

txt_keys:   .scr "WASD:MOVE L:LOOK V:VIEW C:CAMP"
            .byte $ff
txt_head:   .scr "NAME         AC   HP"
            .byte $ff
txt_down:   .scr "DOWN"
            .byte $ff
txt_gold:   .scr ""
            .byte $ff
txt_bump:   .scr "THE WAY IS BLOCKED."
            .byte $ff
txt_nothing:.scr "YOU FIND NOTHING SPECIAL."
            .byte $ff
txt_ambush: .scr "MONSTERS ATTACK!"
            .byte $ff
txt_camp:   .scr "THE PARTY MAKES CAMP."
            .byte $ff
txt_saved:  .scr "GAME SAVED."
            .byte $ff
txt_diskerr:.scr "DISK ERROR - NOTHING WAS DONE."
            .byte $ff
txt_rested: .scr "THE PARTY RESTS FOR EIGHT HOURS."
            .byte $ff
txt_shared: .scr "THE PARTY SHARES ITS FOOD: SOME ATE FROM A FRIEND'S PACK."
            .byte $ff
txt_noeat:  .scr "SOME HAD NOTHING TO EAT. THE HUNGRY DON'T HEAL."
            .byte $ff
txt_notes:  .scr "NOTES £1:"
            .byte $ff
txt_n5:     .scr " £5:"
            .byte $ff
txt_forg:   .scr "  KNOWN FORGERIES:"
            .byte $ff
txt_gethun: .scr "THE PARTY IS GETTING HUNGRY."
            .byte $ff
txt_day:    .scr "DAY "
            .byte $ff
txt_hungry: .scr " HUNGRY "
            .byte $ff
txt_which:  .scr "VIEW WHICH CHARACTER (1-6)?"
            .byte $ff
txt_hp:     .scr "HP "
            .byte $ff
txt_ac:     .scr "  AC "
            .byte $ff
txt_str:    .scr "STR "
            .byte $ff
txt_dex:    .scr " DEX "
            .byte $ff
txt_con:    .scr " CON "
            .byte $ff
txt_xp:     .scr "  XP "
            .byte $ff
txt_empty:  .scr "THE PACK IS EMPTY."
        .byte $ff
txt_load:   .scr "  LOAD "
        .byte $ff
txt_mv:     .scr " LB  MOVE "
        .byte $ff
txt_vkeys:  .scr "I:ITEMS P:POOL S:SHARE N:NEXT X:EXIT"
        .byte $ff
txt_ikeys:  .scr "T:TRADE R:WEAR/OFF D:DROP X:BACK"
        .byte $ff
txt_which2: .scr "WHICH? 1-8, OR W A S (WORN)"
        .byte $ff
txt_towhom: .scr "GIVE IT TO WHOM (1-6)?"
        .byte $ff
txt_noroom: .scr "NO ROOM IN THAT PACK."
        .byte $ff
txt_dropit: .scr "DROP IT FOR GOOD (Y/N)?"
        .byte $ff
txt_cantuse:.scr "THAT CAN'T BE WORN BY THIS ONE."
            .byte $ff
txt_whotry: .scr "WHO TRIES (1-6)?"
            .byte $ff
txt_fallen: .scr "THE PARTY HAS FALLEN. TO THE GRAVEYARD THEY GO."
            .byte $ff
txt_victory:.scr "VICTORY!"
            .byte $ff
txt_xpeach: .scr " EXPERIENCE EACH. "
            .byte $ff
txt_goldfound: .scr " FOUND."
        .byte $ff
txt_nomoney: .scr "NO MONEY"
            .byte $ff
txt_fled:   .scr "THE PARTY GETS AWAY."
            .byte $ff
txt_noescape: .scr "THERE IS NO ESCAPE!"
            .byte $ff
txt_yourturn: .scr ": YOUR MOVE."
            .byte $ff
txt_cbkeys: .scr "WASD:MOVE R:SHOOT C:CAST G:DONE F:FLEE"
            .byte $ff
txt_misses: .scr " MISSES "
            .byte $ff
txt_hits:   .scr " HITS "
            .byte $ff
txt_for:    .scr " FOR "
            .byte $ff
txt_isdown: .scr " IS DOWN!"
            .byte $ff



; ---- variables (not saved)
device  = VARS+0
curmap  = VARS+1
fnlen   = VARS+2
fname   = VARS+3        ; 16
evtrig  = VARS+19
encbuf  = VARS+20       ; 3
menun   = VARS+23
menui   = VARS+24
menukey = VARS+25       ; 10
slot    = VARS+35
viewcol = VARS+36
key     = VARS+37
ma      = VARS+38
mb      = VARS+39
ra      = VARS+40
rb      = VARS+41
rc      = VARS+42
dly     = VARS+43
tobuf   = VARS+44
mbpos   = VARS+45
atk     = VARS+46
def     = VARS+47
target  = VARS+48
callsp  = VARS+49
pchar   = VARS+58
rx      = VARS+59
mx      = VARS+60
bgline  = VARS+50       ; 8
callstk = VARS+64       ; 32
msgbuf  = VARS+128      ; 128
vcol    = VARS+256      ; 121 view cell colours
lastback= VARS+380
txtop   = VARS+381
txbot   = VARS+382
bmmode  = VARS+383       ; 1 while the combat bitmap screen is on
bmt     = VARS+384       ; 2
csx     = VARS+386
sf_end  = VARS+377              ; 2
sg_i    = VARS+379
ovres   = VARS+495              ; the overlay's answer (0 done)
sg_slot = VARS+496              ; the saved game: '1' or '2'
ck_who  = VARS+497              ; skill checks: who tried (255 nobody)
ck_fail = VARS+498              ;   a bit for each who failed
ck_at   = VARS+499              ;   the attribute
ck_n    = VARS+492              ;   how hard
ck_how  = VARS+493
hungmsg = VARS+436
noeat   = VARS+437
shared  = VARS+434              ; someone ate from a friend's pack
puses   = VARS+444              ; meals in a food being put in a pack (0: as it comes)
