; ============================================================================
;  Adventure engine for the Commodore 64
;  main program: start-up, title, exploring
; ============================================================================
        .include "defs.s"

        * = $0801
        .word basic_end, 2026
        .byte $9e
        .text "2064"
        .byte 0
basic_end:
        .word 0
        .fill $0810-*, 0

start:
        lda #0                  ; the engine's variables start at 0 (a real C64's RAM doesn't)
        tax
@z:     sta VARS,x
        sta VARS+256,x
        inx
        bne @z
zf_imm = *+1
        lda #C_CYAN             ; the adventure's colours (the studio sets these two numbers)
        sta zfram
zh_imm = *+1
        lda #C_CYAN
        sta zhead
        lda $ba                 ; the drive the game was loaded from
        bne @d
        lda #8
@d:     sta device
        lda #$36                ; BASIC ROM off (RAM at $a000-$bfff), KERNAL and I/O on
        sta $01
        jsr init_screen
        ; safe interrupt vectors in the RAM under the KERNAL (it is switched out while copying)
        sei
        lda #$35
        sta $01
        lda #<nmistub
        sta $fffa
        sta $fffe
        lda #>nmistub
        sta $fffb
        sta $ffff
        lda #$36
        sta $01
        cli
        jsr ldfix               ; the boot splash (its picture, colours and code: splash.s)
        .word n_splash, SPLASH
        jsr SPLASH_SHOW         ; (on screen while the rest loads)
        lda #TXT_TOP
        sta txtop
        lda #TXT_BOT
        sta txbot
        lda #255
        sta lastwall
        sta lastback
        ; the parts of the game that stay in memory
        jsr ldfix
        .word n_game2, engine2
        jsr ldfix
        .word n_game3, engine3
        jsr ldfix
        .word n_game4, engine4
        jsr ldfix
        .word n_game5, engine5
        jsr ldfix
        .word n_spells, SPHEAD
        jsr ldfix
        .word n_game6, engine6
        jsr ldfix
        .word n_game7, engine9
        jsr spx_init
        jsr ldfix
        .word n_font, CHARSET
        jsr defchars
        jsr mcfont
        jsr ldfix
        .word n_items, ITEMTAB
        jsr SPLASH_HOLD         ; (its time up, or a key: the game's screen; before TILES, at $f800)
        jsr ldfix
        .word n_tiles, TILEB
        jmp title

nmistub:
        rti

init_screen:
        lda $dd02
        ora #3
        sta $dd02
        lda $dd00
        and #$fc
        ora #2                  ; VIC bank 1: $4000-$7fff
        sta $dd00
        lda #$20                ; screen $4800, characters $4000
        sta $d018
        lda #$18                ; multicolour characters
        sta $d016
        lda #$1b
        sta $d011
        lda #0
        sta $d020
        sta $d021
        sta $d015
        lda #$48
        sta $0288
        jmp clearscreen

; frame characters and the combat cursor sprite
defchars:
        ldx #7*8-1
@f:     lda framechars,x
        sta FRAMECH,x
        dex
        bpl @f
        ldx #63
@s:     lda cursor_sprite,x
        sta SPRDATA,x
        dex
        bpl @s
        lda #SPRDATA/64 & $ff
        sta SPRPTR
        lda #7
        sta $d027
        rts

; ---- title ---------------------------------------------------------------
title:
        lda #0
        sta $d015
        lda #15                 ; (the overlay: the title, a new game or a saved one)
        jsr tavrun
        lda ovres
        bne title
        ; STATE already holds the start
begin:
        lda #0
        sta gameover
        lda #255
        sta curmap
        sta S_SHOP
        sta bkfrom
        jsr allstats
        jsr enter_map
        jmp startev             ; (a new game: the start square's step event)

; load the map in S_MAP (and its wall set) and draw everything
enter_map:
        lda S_MAP
        cmp curmap
        beq @have
        sta curmap
        jsr mapname
        jsr ldat
        .word MAPB
@have:  lda MP_BACK
        cmp #255
        beq @nb
        cmp lastback
        beq @nb
        sta lastback
        jsr backname
        jsr ldat
        .word BACKB
@nb:    lda MP_TYPE
        bne @over
        lda MP_WALL
        cmp lastwall
        beq @draw
        sta lastwall
        jsr wallname
        jsr ldat
        .word WALLB
        jmp @draw
@over:  jsr tilechars
@draw:  jmp drawall

drawall:
        lda #0
        sta $d015
        lda MP_TYPE
        beq @d
        jsr tilechars           ; combat used the tile characters for its icons
@d:     jsr clearscreen
        jsr drawframe
        jsr drawview
        jsr roster
        jsr status
        jsr cleartext
        jmp mainmenu

; the menu line while exploring
mainmenu:
        jsr menuat
        lda zhead
        sta tcol
        jsr putsi
        .word txt_keys
        rts

; ---- the party list (right of the view) -----------------------------------
roster:
        lda zhead
        sta tcol
        ldx #14
        ldy #1
        jsr at
        jsr putsi
        .word txt_head
        ldx #0
@c:     cpx S_NPC
        bcc @go
        rts
@go:    stx t9
        jsr charptr             ; p5 = character x
        txa
        clc
        adc #2
        tay
        ldx #14
        jsr at
        lda #C_WHITE
        sta tcol
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #10
        jsr putn
        ldx #27
        ldy t9
        iny
        iny
        jsr at
        ldy #C_AC
        lda (p5),y
        jsr putsigned
        ldx #32
        ldy t9
        iny
        iny
        jsr at
        ldy #C_STAT
        lda (p5),y
        beq @hp
        lda #C_RED
        sta tcol
        jsr putsi
        .word txt_down
        jmp @n
@hp:    ldy #C_HP
        lda (p5),y
        jsr setnum8
        jsr putnum
        jsr putsp
        jsr putc
@n:     ldx t9
        inx
        jmp @c

; map name, position, gold
status:
        lda #C_YELLOW
        sta tcol
        ldx #14
        ldy #0
        jsr at
        lda #<MP_NAME
        sta p1
        lda #>MP_NAME
        sta p1+1
        ldx #16
        jsr putn
        lda #C_WHITE
        sta tcol
        ldx #14
        ldy #9
        jsr at
        jsr party_value         ; the party's money, in pounds, shillings and pence
        jsr normalise
        jsr putmoney
        ldx #6
@sp:    jsr putsp
        dex
        bne @sp
        ldx #14
        ldy #11
        jsr at
        lda S_X
        jsr setnum8
        jsr putnum
        lda #44
        jsr putc
        lda S_Y
        jsr setnum8
        jsr putnum
        jsr putsp
        lda MP_TYPE
        bne @nf
        ldx S_FACE
        lda facechar,x
        jsr putc
@nf:    jsr putsp
        jsr puttime
        jsr putsp
        jmp putc

; p5 = address of character X
charptr:
        txa
        asl a
        asl a
        asl a
        asl a
        asl a
        clc
        adc #<S_CHARS
        sta p5
        lda #>S_CHARS
        adc #0
        sta p5+1
        rts

; ---- exploring -----------------------------------------------------------
explore:
        lda gameover
        beq @k
        cmp #2
        bne @t
        lda #18                 ; the party fell: the world goes on, with a new party
        jsr tavrun
        jmp begin
@t:     jmp title
@k:     jsr getkey
        ldx MP_TYPE
        bne @ow
        cmp #'W'
        beq @fwd
        cmp #145                ; cursor up
        beq @fwd
        cmp #'A'
        beq @left
        cmp #157
        beq @left
        cmp #'D'
        beq @right
        cmp #29
        beq @right
        cmp #'S'
        beq @turn
        cmp #17
        beq @turn
        jmp @other
@fwd:   jsr forward
        jmp explore
@left:  lda S_FACE
        sec
        sbc #1
        and #3
        sta S_FACE
        jmp @turned
@right: lda S_FACE
        clc
        adc #1
        and #3
        sta S_FACE
        jmp @turned
@turn:  lda S_FACE
        eor #2
        sta S_FACE
@turned:
        jsr drawview
        jsr status
        jmp explore
        ; overworld: W A S D / cursor keys move north, west, south, east
@ow:    ldx #0
        cmp #'W'
        beq @mv
        cmp #145
        beq @mv
        ldx #1
        cmp #'D'
        beq @mv
        cmp #29
        beq @mv
        ldx #2
        cmp #'S'
        beq @mv
        cmp #17
        beq @mv
        ldx #3
        cmp #'A'
        beq @mv
        cmp #157
        beq @mv
        jmp @other
@mv:    stx S_FACE
        jsr forward
        jmp explore
@other: cmp #'C'
        bne @o2
        jsr camp
        jsr relight
        jmp explore
@o2:    cmp #'L'
        bne @o3
        lda #1                  ; look around: search events here
        jsr events
        jmp explore
@o3:    cmp #'V'
        bne @o4
        jsr viewchar
        jsr relight
        jmp explore
@o4:    jmp explore

; move one square the way the party faces
forward:
        lda S_X
        sta t1
        lda S_Y
        sta t2
        lda MP_TYPE
        bne @free               ; overworld: no walls, tiles decide
        jsr square
        ldx S_FACE
        ldy shift2,x
        beq @s0
@sh:    lsr a
        dey
        bne @sh
@s0:    and #3
        cmp #1
        bne @free
@bump:  jsr cleartext
        lda #<txt_bump
        ldx #>txt_bump
        jmp sayconst
@free:  ldx S_FACE
        lda S_X
        clc
        adc dirx,x
        sta t1
        lda S_Y
        clc
        adc diry,x
        sta t2
        lda t1
        cmp MP_W
        bcs @edge
        lda t2
        cmp MP_H
        bcs @edge
        lda MP_TYPE
        beq @go
        jsr square              ; overworld: is the tile passable?
        and #63
        tax
        lda TILEINF,x
        and #1
        bne @bump
        jmp @go
@edge:  lda S_FACE               ; off the edge: into the neighbouring map, if there is one
        asl a
        asl a
        tax
        lda MP_NB,x
        cmp #255
        bne @nb
        jmp @bump
@nb:    sta S_MAP
        lda S_X
        sta S_LASTX
        lda S_Y
        sta S_LASTY
        ldx S_FACE
        lda edgex,x
        bmi @ky
        sta S_X
@ky:    lda edgey,x
        bmi @kk
        sta S_Y
@kk:    jsr enter_map
        lda #0
        jmp events
@go:    lda S_X
        sta S_LASTX
        lda S_Y
        sta S_LASTY
        lda t1
        sta S_X
        lda t2
        sta S_Y
        inc S_STEPS
        jsr refill_tills
        ldx MP_TYPE             ; time passes
        lda S_TPS,x
        jsr pass_min
        jsr cleartext
        jsr drawview
        jsr status
        jsr roster              ; (hit points poison took)
        lda hungmsg
        beq @fed
        lda #0
        sta hungmsg
        jsr sayi
        .word txt_gethun
@fed:
        ; a random encounter?
        lda MP_ENC
        beq @ev
        lda MP_ENCN
        and #$7f                ; (bit 7: the map is pitch black)
        beq @ev
        lda #100
        jsr rnd_n
        cmp MP_ENC
        bcs @ev
        jsr random_encounter
        lda gameover
        bne @r
@ev:    lda #0
        jmp events
@r:     rts

edgex:  .byte $ff, 0, $ff, 15       ; where the party comes in, by facing ($ff = keep)
edgey:  .byte 15, $ff, 0, $ff

; run the events at the party's square whose trigger matches A (0 step, 1 search)
events:
        sta evtrig
        lda MP_EV
        sta p6
        lda MP_EV+1
        sta p6+1
        ldx MP_NEV
        beq @none
@l:     stx t9
        ldy #0
        lda (p6),y
        cmp S_X
        bne @n
        iny
        lda (p6),y
        cmp S_Y
        bne @n
        iny
        lda (p6),y              ; trigger: 0 step, 1 search, 2 both
        cmp #2
        beq @t
        cmp evtrig
        bne @n
@t:     iny
        lda (p6),y              ; once-flag (255 none)
        cmp #255
        beq @run
        sta t1
        jsr testflag
        bne @n
        lda t1
        jsr setflag
@run:   ldy #4
        lda (p6),y
        sta spc
        iny
        lda (p6),y
        sta spc+1
        jmp runevent
@n:     lda p6
        clc
        adc #6
        sta p6
        bcc @m
        inc p6+1
@m:     ldx t9
        dex
        bne @l
@none:  lda evtrig
        beq @r
        jsr cleartext
        lda #<txt_nothing
        ldx #>txt_nothing
        jmp sayconst
@r:     rts

; run the script at spc, then bring the screen back
runevent:
        lda #0
        sta mapchg
        lda #1
        sta inevent
        lda #0
        sta callsp
        jsr script
        lda #0
        sta inevent
        lda gameover
        beq @a
        rts
@a:     lda mapchg
        beq @v
        jsr enter_map
        rts
@v:     lda MP_ENCN
        bmi @dv                 ; pitch black: the event may have given or taken the light
        lda vmode
        cmp #2
        bne @s
@dv:    jsr drawview            ; a picture was shown: back to the view
@s:     jsr roster
        jsr status
        jmp mainmenu

random_encounter:
        lda MP_ENCN
        and #$7f
        jsr rnd_n
        asl a
        asl a
        tax
        lda MP_ENCT,x           ; monster
        sta encbuf+1
        lda MP_ENCT+2,x         ; max
        sec
        sbc MP_ENCT+1,x
        clc
        adc #1
        jsr rnd_n
        clc
        adc MP_ENCT+1,x         ; min + random(max-min+1)
        bne @ok
        lda #1
@ok:    sta encbuf+2
        lda #1
        sta encbuf
        jsr clsayi
        .word txt_ambush
        lda #30
        jsr delay
        lda #<encbuf
        sta spc
        lda #>encbuf
        sta spc+1
        jsr combat
        lda gameover
        bne @e
        jsr enter_map
@e:     rts

; ---- flags ---------------------------------------------------------------
; A = flag number -> Z clear (A != 0) if set
testflag:
        jsr flagbit
        and S_FLAGS,x
        rts
setflag:
        jsr flagbit
        ora S_FLAGS,x
        sta S_FLAGS,x
        rts
clrflag:
        jsr flagbit
        eor #$ff
        and S_FLAGS,x
        sta S_FLAGS,x
        rts
flagbit:
        pha
        lsr a
        lsr a
        lsr a
        tax
        pla
        and #7
        tay
        lda bits,y
        rts
bits:   .byte 1,2,4,8,16,32,64,128

; ---- camp ----------------------------------------------------------------
camp:
        jsr clsayi
        .word txt_camp
        lda #<m_camp
        ldx #>m_camp
        ldy #6
        jsr menuconst
        cmp #1
        bne @c2
        lda #9                  ; (the overlay: which save, and saving)
        jsr tavrun
        jmp mainmenu
@c2:    cmp #2
        bne @c3
        lda #12
        jsr tavrun
        lda ovres
        beq @ld
        jmp mainmenu
@ld:    lda #255
        sta curmap
        jsr allstats
        jmp enter_map
@c3:    cmp #3
        bne @c4
        jsr clsayi
        .word txt_rested
        jsr restparty
        jsr restnote
        jsr roster
        jsr status
        jmp mainmenu
@c4:    cmp #4
        bne @c5
        jmp viewchar
@c5:    cmp #5
        bne @c6
        jmp magic
@c6:    jsr cleartext
        jmp mainmenu

; eight hours' rest: everyone eats first; those not hungry heal (and, when spells come,
; only those not hungry get their spells back: the same test)
restparty:
        lda #0
        sta noeat
        sta shared
        ldx #0
@l:     cpx S_NPC
        bcs @e
        stx t9
        jsr charstat
        cmp #2
        beq @n
        jsr eat                 ; a meal and a full rest: one level less hungry
        bcc @ate
        inc noeat
        bcs @chk
@ate:   ldx t9
        lda S_HUNGER,x
        beq @chk
        dec S_HUNGER,x
@chk:   ldx t9                  ; only the fed heal and get their spells back
        lda S_HUNGER,x
        bne @n
        txa                     ; spells ready again
        asl a
        tay
        lda #$ff
        sta S_RDY,y
        sta S_RDY+1,y
        lda S_AFFL,x            ; the poisoned and diseased don't heal
        bne @n
        jsr charptr
        ldy #C_STAT
        lda #0
        sta (p5),y
        ldy #C_HPMAX
        lda (p5),y
        ldy #C_HP
        sta (p5),y
@n:     ldx t9
        inx
        bne @l
@e:     lda #8
        jmp pass_hours

restnote:
        lda shared
        beq @n
        jsr sayi
        .word txt_shared
@n:     lda noeat
        beq @r
        lda #<txt_noeat
        ldx #>txt_noeat
        jmp sayconst
@r:     rts

; ---- character sheet -------------------------------------------------------
viewchar:
        jsr clsayi
        .word txt_which
        jsr getkey
        sec
        sbc #$31
        cmp S_NPC
        bcc @ok
        jsr cleartext
        jmp mainmenu
@ok:    tax
viewshow:
        stx vsel
        jsr charptr
        jsr cleartext
        ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #10
        jsr putn
        jsr putsp
        ldy #C_CLASS
        lda (p5),y
        asl a
        asl a
        asl a
        clc
        adc #<classnames
        sta p1
        lda #>classnames
        adc #0
        sta p1+1
        lda #C_WHITE
        sta tcol
        ldx #8
        jsr putn                ; (the level is never shown: the party just grows stronger)
        ldx vsel
        jsr puthunger
        lda #C_WHITE
        sta tcol
        ; line 2: HP, AC (the to-hit number is never shown, like the level)
        ldx #TXT_L
        ldy #TXT_TOP+1
        jsr at
        jsr putsi
        .word txt_hp
        ldy #C_HP
        jsr @num8
        lda #47
        jsr putc
        ldy #C_HPMAX
        jsr @num8
        jsr putsi
        .word txt_ac
        ldy #C_AC
        lda (p5),y
        jsr putsigned
        ; line 3: STR DEX CON XP
        ldx #TXT_L
        ldy #TXT_TOP+2
        jsr at
        jsr putsi
        .word txt_str
        ldy #C_STR
        jsr @num8
        jsr putsi
        .word txt_dex
        ldy #C_DEX
        jsr @num8
        jsr putsi
        .word txt_con
        ldy #C_CON
        jsr @num8
        jsr putsi
        .word txt_xp
        jsr putxp               ; (GAME7: 3 bytes)
        ; weapon, armour, shield
        lda #TXT_TOP+4
        sta t11
        lda #C_WEAP
        sta t12
@eq:    ldx #TXT_L
        ldy t11
        jsr at
        ldy t12
        lda (p5),y
        beq @none
        jsr itemname
        ldx #12
        jsr putn
@none:  inc t11
        inc t12
        lda t12
        cmp #C_SHLD+1
        bne @eq
        jmp viewkeys
@num8:  lda (p5),y
        jsr setnum8
        jmp putnum

; p1 = name of item A
itemname:
        ldx #24
        jsr mul8
        lda num
        clc
        adc #<ITEMTAB
        sta p1
        lda num+1
        adc #>ITEMTAB
        sta p1+1
        rts

; ---- character statistics from equipment ---------------------------------

; work out AC, damage and to-hit of character X
charstats:
        stx csx
        jsr charptr
        ldy #C_BASEAC
        lda (p5),y
        sta t5                  ; AC
        lda #1
        sta t6                  ; damage 1d2 (fists)
        lda #2
        sta t7
        lda #0
        sta t8
        sta t11                 ; to-hit bonus
        ldy #C_ARMOR
        jsr @armour
        ldy #C_SHLD
        jsr @armour
        ldy #C_WEAP
        lda (p5),y
        beq @nw
        jsr itemptr
        ldy #I_RANGE            ; a bow or a sling: hand to hand only as a fist
        lda (p1),y
        bne @nw
        ldy #I_DMGN
        lda (p1),y
        sta t6
        iny
        lda (p1),y
        sta t7
        iny
        lda (p1),y
        sta t8
        ldy #I_HIT
        lda (p1),y
        sta t11
@nw:    ; strength bonus: 17 -> +1 damage, 18 -> +2
        ldy #C_STR
        lda (p5),y
        cmp #17
        bcc @st
        inc t8
        cmp #18
        bcc @st
        inc t8
        inc t11
@st:    ; hidden items (blessings, curses ...) act on everybody in the party
        lda #1
        sta t12
@hi:    lda t12
        lsr a
        lsr a
        lsr a
        tay
        lda t12
        and #7
        tax
        lda S_HID,y
        and bits,x
        beq @hn
        lda t12
        jsr itemptr
        ldy #I_HIT
        lda t11
        clc
        adc (p1),y
        sta t11
        ldy #I_AC
        lda t5
        sec
        sbc (p1),y
        sta t5
@hn:    inc t12
        lda t12
        cmp #64
        bne @hi
        ldy #C_AC
        lda t5
        sta (p5),y
        ldy #C_DMGN
        lda t6
        sta (p5),y
        iny
        lda t7
        sta (p5),y
        iny
        lda t8
        sta (p5),y
        iny
        lda t11
        sta (p5),y
        ldx csx                 ; and what they carry
        jmp charload
@armour:
        lda (p5),y
        beq @na
        jsr itemptr
        ldy #I_AC
        lda t5
        sec
        sbc (p1),y
        sta t5
@na:    rts

; everybody's statistics again (after a hidden item came or went)
allstats:
        ldx #0
@l:     cpx S_NPC
        bcs @e
        stx t9
        jsr charstats
        ldx t9
        inx
        bne @l
@e:     rts

; hidden item A: X = its byte in S_HID, A = its bit
hidbit:
        pha
        lsr a
        lsr a
        lsr a
        tax
        pla
        and #7
        tay
        lda bits,y
        rts

; p1 = item record A
itemptr:
        ldx #24
        jsr mul8
        lda num
        clc
        adc #<ITEMTAB
        sta p1
        lda num+1
        adc #>ITEMTAB
        sta p1+1
        rts

        .include "pay.s"
        .include "inv.s"
        .include "util.s"
        .include "text.s"
        .include "view.s"
        .include "disk.s"
        .include "script.s"
        .include "combat.s"
        .include "data.s"
        .include "passhand.s"
        .include "tricks.s"
engine_end:
        .assert engine_end <= CHARSET, "the engine is too big"

; ---- the second part of the engine: loaded at $6400 (file GAME2) ---------------
        .org $6400
engine2:
        .include "money.s"
        .include "food.s"
engine2_end:
        .assert engine2_end <= ITEMTAB, "the second part of the engine is too big"

; ---- the third part: magic, loaded at $5444 (file GAME3) -----------------------
        .org $5444
engine3:
        .include "magic.s"
        .include "tricks2.s"
engine3_end:
        .assert engine3_end <= STATE, "the magic part of the engine is too big"

; ---- the fourth part: spellbooks and scrolls, loaded at $7E00 (file GAME4) --------
        .org $7e00
engine4:
        .include "books.s"
engine4_end:
        .assert engine4_end <= MAPB, "the spellbook part of the engine is too big"

; ---- the fifth part: loaded at $4E80, after the bitmap font (file GAME5) ---------
        .org $4e80
engine5:
        .include "books2.s"
engine5_end:
        .assert engine5_end <= PICBUF, "the fifth part of the engine is too big"

; ---- the sixth part: the spells' words and scripts, at $0334 (file GAME6) ------------
        .org $0334
engine6:
        .include "spx.s"
engine6_end:
        .assert engine6_end <= $0400, "the sixth part of the engine is too big"

; ---- paying: an overlay, run at OVL (kept under the I/O chips: file SPX) ---------------
        .org OVL
engine7:
        .include "paying.s"
engine7_end:
        .assert engine7_end <= OVL+OVLSZ, "the paying overlay is too big"
        .org OVLB
engine8:
        .include "paying2.s"
engine8_end:
        .assert engine8_end <= OVLB+OVLBSZ, "the paying overlay's second part is too big"

; ---- in the spells file's header: bytes the spells don't use (put into file SPELLS) -------
        .org SPHEAD+$70
engine10:
        .include "heavy.s"
engine10_end:
        .assert engine10_end <= SPTAB, "the code in the spells file's header is too big"

; ---- the seventh part, at $cb00 (file GAME7): above the wall set, the gravestones' words ----
        .org $cb00
engine9:
        .include "inv2.s"
engine9_end:
        .assert engine9_end <= $d000, "the seventh part of the engine is too big"
