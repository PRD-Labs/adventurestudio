; ============================================================================
;  magic: memorising and casting spells  (the third part of the engine: GAME3)
; ============================================================================
; The adventure's spells (file SPELLS, at SPHEAD):
;   +0 number of spells, +1 kind of magic of each class (255 none), +9 4 kind names x 12,
;   +$40 slot points: 4 kinds x 12 caster levels (a spell takes its level in points), +$130 the spells x 24.
; Each character memorises up to 16 spells (S_MEM); a memorised spell is ready (S_RDY) after
; a rest without hunger, and used up when cast.

SPHEAD  = $7900
SP_N    = SPHEAD
SP_CK   = SPHEAD+1
SP_KN   = SPHEAD+9
SP_SL   = SPHEAD+$40
SPTAB   = SPHEAD+$130
MEMN    = 14                    ; (S_MEM keeps 16 a character)

SP_KIND = 12
SP_LVL  = 13
SP_WHEN = 14                    ; bit 0 in combat, bit 1 out of combat
SP_EFF  = 15                    ; 0 damage, 1 heal, 2 sleep, 3 bless, 4 curse, 5 only the extras
SP_TGT  = 16                    ; 0 one enemy, 1 area (3 x 3), 2 all enemies, 3 one friend,
                                ; 4 the whole party, 5 no target
SP_DN   = 17                    ; dice: hit points, or rounds (sleep)
SP_DS   = 18
SP_DP   = 19
SP_AMT  = 20                    ; bless / curse: how much
SP_FLAG = 21                    ; extras: a flag ...
SP_FACT = 22                    ; ... 0 nothing, 1 set, 2 clear
SP_ITEM = 23                    ; ... and an item given (+$40: taken away; 0 none)

spp     = $3f                   ; the spell (zero page, 2)

mg_ch   = VARS+450              ; the character
mg_sp   = VARS+451              ; the spell
mg_kind = VARS+452
mg_lv   = VARS+453              ; caster level, 1-12
mg_i    = VARS+454
mg_j    = VARS+455
mg_pg   = VARS+456
mg_cb   = VARS+457              ; 1 in combat
mg_tx   = VARS+458              ; aimed square
mg_ty   = VARS+459
mg_k    = VARS+460
mg_slot = VARS+461
mg_amt  = VARS+462
mg_any  = VARS+463
mg_list = VARS+464              ; 16 spells on show
mg_cnt  = VARS+480

; spell A -> spp
spptr:
        sec
        sbc #1
        ldx #24
        jsr mul8
        lda num
        clc
        adc #<SPTAB
        sta spp
        lda num+1
        adc #>SPTAB
        sta spp+1
        rts

; character X: mg_ch, mg_kind (C set if they have no magic), mg_lv
; (the kind is their spellbook's: 255 without one; then C set unless they still have
; spells memorised)
mg_setup:
        stx mg_ch
        jsr charptr
        ldy #C_LEVEL
        lda (p5),y
        cmp #13
        bcc @l
        lda #12
@l:     sta mg_lv
        ldx mg_ch
        jsr findbook
        bcs @nob
        jsr itemptr
        ldy #I_KIND
        lda (p1),y
        sta mg_kind
        clc
        rts
@nob:   lda #255
        sta mg_kind
        jsr memy
        ldx #MEMN
@m:     lda S_MEM,y
        bne @some
        iny
        dex
        bne @m
        sec
        rts
@some:  clc
        rts

; slot points of mg_kind at caster level mg_lv -> A
slotpool:
        lda mg_kind
        ldx #12
        jsr mul8
        lda num
        clc
        adc mg_lv
        tay
        lda SP_SL-1,y
        rts

; slots spell A takes for mg_ch: its level, or half (rounded up) when a copy is
; among their first X memorised -> A
spcost:
        sta t3
        stx t4
        lda #0
        sta mg_i
        jsr memy
        ldx t4
        beq @c
@f:     lda S_MEM,y
        cmp t3
        bne @nf
        sta mg_i
@nf:    iny
        dex
        bne @f
@c:     lda t3
        jsr spptr
        ldy #SP_LVL
        lda (spp),y
        ldx mg_i
        beq @r
        clc
        adc #1
        lsr a
@r:     rts

; slots taken by mg_ch's memorised spells -> A (and mg_amt)
used:
        lda #0
        sta mg_amt
        sta mg_j
@l:     jsr memy
        tya
        clc
        adc mg_j
        tay
        lda S_MEM,y
        beq @n
        ldx mg_j
        jsr spcost
        clc
        adc mg_amt
        sta mg_amt
@n:     inc mg_j
        lda mg_j
        cmp #MEMN
        bne @l
        lda mg_amt
        rts

; Y = mg_ch * 16
memy:
        lda mg_ch
        asl a
        asl a
        asl a
        asl a
        tay
        rts

; ready bit of slot A -> Y index into S_RDY, A mask
rdybit:
        tax
        lda mg_ch
        asl a
        tay
        txa
        cmp #8
        bcc @lo
        iny
        sbc #8
@lo:    tax
        lda bits,x
        rts

; ---- the magic screen (camp) -------------------------------------------------
magic:
        jsr clsayi
        .word txt_whose
        jsr getkey
        sec
        sbc #$31
        cmp S_NPC
        bcs @out
        tax
        jsr mg_setup
        bcc @has
        jsr clsayi
        .word txt_nomagic
@out:   jmp mainmenu
@has:   lda #0
        sta mg_cb
mg_show:
        jsr showmem
        lda #<txt_mkeys
        ldx #>txt_mkeys
        jsr mg_menu
@k:     jsr getkey
        cmp #'M'
        beq @mem
        cmp #'F'
        beq @fgt
        cmp #'C'
        beq @cast
        cmp #'S'
        beq @scr
        cmp #'X'
        bne @k
        jsr cleartext
        jmp mainmenu
@mem:   jmp memorise
@scr:   jmp scribe
@fgt:   jmp forget
@cast:  jsr cast
        bcs @nc
        jsr pause
@nc:    jmp mg_show

; the menu line
mg_menu:
        sta p1
        stx p1+1
        jsr menuat
        lda #C_CYAN
        sta tcol
        jmp puts

; name of the spell in A (12 letters) at the cursor
spname:
        jsr spptr
        lda spp
        sta p1
        lda spp+1
        sta p1+1
        ldx #12
        jmp putn

; the place of list entry A (0-15): two columns of 8 below the heading, letter first
mg_at:
        pha
        ldx #0
        cmp #7
        bcc @r
        sbc #7
        ldx #19
@r:     clc
        adc #TXT_TOP+2
        tay
        txa
        clc
        adc #TXT_L
        tax
        jsr at
        lda #C_WHITE
        sta tcol
        pla
        clc
        adc #1                  ; A, B, C ...
        jsr putc
        lda #32
        jmp putc

; heading: the character's name and kind of magic, and slots used / slots
mg_head:
        jsr cleartext
        ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        ldx mg_ch
        jsr charptr
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #10
        jsr putn
        jsr putsp
        lda #C_CYAN
        sta tcol
        lda mg_kind
        bpl @bk
        jsr putsi
        .word txt_nobook
        rts
@bk:    ldx #12
        jsr mul8
        lda num
        clc
        adc #<SP_KN
        sta p1
        lda #>SP_KN
        adc #0
        sta p1+1
        ldx #12
        jsr putn
        ldx #TXT_L
        ldy #TXT_TOP+1
        jsr at
        lda #C_WHITE
        sta tcol
        jsr putsi
        .word txt_slots
        jsr putsp
        jsr used                ; slots used / slots
        jsr putb
        lda #47
        jsr putc
        jsr slotpool
putb:   jsr setnum8
        jmp putnum

; the memorised spells, * = ready
showmem:
        jsr mg_head
        lda #0
        sta mg_slot
@l:     lda mg_slot
        jsr mg_at
        jsr memy
        tya
        clc
        adc mg_slot
        tay
        lda S_MEM,y
        beq @e
        jsr spname
        lda mg_slot
        jsr rdybit
        and S_RDY,y
        beq @n
        lda #42
        jsr putc
        jmp @n
@e:     lda #45
        jsr putc
@n:     inc mg_slot
        lda mg_slot
        cmp #MEMN
        bne @l
        rts

; a letter A-P -> A 0-15, C set if not one
pickletter:
        jsr getkey
        sec
        sbc #'A'
        cmp #MEMN
        rts

; ---- memorise ----------------------------------------------------------------
memorise:
        lda mg_kind
        bpl @bk
        jmp nobook
@bk:    ldx mg_ch               ; the hungry can't study
        lda S_HUNGER,x
        beq @fed
        jsr menumsgi
        .word txt_hstudy
        jmp mg_show
@fed:   lda #0
        sta mg_pg
@page:  jsr mg_head
        ldx #0                  ; clear the list
        lda #0
@c:     sta mg_list,x
        inx
        cpx #MEMN
        bne @c
        lda #0
        sta mg_cnt                ; on show
        lda mg_pg
        sta mg_i                ; spell index
@s:     lda mg_i
        cmp SP_N
        bcs @shown
        lda mg_cnt
        cmp #MEMN
        bcs @shown
        ldx mg_i
        inx
        txa
        jsr spptr
        ldy #SP_KIND
        lda (spp),y
        cmp mg_kind
        bne @nx
        lda mg_i                ; in their book?
        clc
        adc #1
        jsr inbook
        beq @nx
        lda mg_i
        clc
        adc #1
        jsr spptr
        jsr slotpool                ; a spell bigger than all their slots isn't shown
        ldy #SP_LVL
        cmp (spp),y
        bcc @nx
        ldx mg_cnt
        lda mg_i
        clc
        adc #1
        sta mg_list,x
        txa
        jsr mg_at
        ldx mg_cnt
        lda mg_list,x
        jsr spname
        jsr putsp
        ldy #SP_LVL
        lda (spp),y
        ora #48
        jsr putc
        inc mg_cnt
@nx:    inc mg_i
        jmp @s
@shown: lda mg_i
        sta mg_j                ; where the next page starts
        lda #<txt_memkeys
        ldx #>txt_memkeys
        jsr mg_menu
@k:     jsr getkey
        cmp #32
        beq @more
        cmp #'X'
        beq @back
        sec
        sbc #'A'
        cmp #MEMN
        bcs @k
        tax
        lda mg_list,x
        beq @k
        sta mg_sp
        jsr used
        lda mg_sp
        ldx #MEMN
        jsr spcost
        clc
        adc mg_amt
        sta mg_amt
        jsr slotpool                ; room for it?
        cmp mg_amt
        bcc @full
        jsr memy                ; the first empty slot
        ldx #0
@f:     lda S_MEM,y
        beq @put
        iny
        inx
        cpx #MEMN
        bne @f
@full:  jsr menumsgi
        .word txt_noslot
        jmp @page
@put:   lda mg_sp
        sta S_MEM,y
        txa                     ; not ready until a rest
        jsr rdybit
        eor #$ff
        and S_RDY,y
        sta S_RDY,y
        jmp @page
@more:  lda mg_j
        cmp SP_N
        bcc @m
        lda #0
@m:     sta mg_pg
        jmp @page
@back:  jmp mg_show

; ---- forget ------------------------------------------------------------------
forget:
        lda #<txt_fgt
        ldx #>txt_fgt
        jsr mg_menu
        jsr pickletter
        bcs @b
        sta mg_slot
        jsr memy
        tya
        clc
        adc mg_slot
        tay
        lda #0
        sta S_MEM,y
@b:     jmp mg_show

; ---- casting -----------------------------------------------------------------
; mg_ch casts one of their ready spells (mg_cb: in combat, caster cb_cur)
; -> C clear if a spell was cast
cast:
        lda mg_cb
        beq @list
        jsr cbpick
        bcc @rdy
        rts
@list:  jsr showmem
        lda #<txt_castwhich
        ldx #>txt_castwhich
        jsr mg_menu
        jsr pickletter
        bcs @no
        sta mg_slot
        jsr memy
        tya
        clc
        adc mg_slot
        tay
        lda S_MEM,y
        beq @no
        sta mg_sp
        lda mg_slot
        jsr rdybit
        and S_RDY,y
        bne @rdy
        jsr menumsgi
        .word txt_notready
@no:    sec
        rts
@rdy:   lda mg_sp
        jsr spptr
        ldy #SP_WHEN
        lda (spp),y
        ldx mg_cb
        bne @inc
        lsr a
@inc:   and #1
        bne @now
        jsr menumsgi
        .word txt_notnow
        sec
        rts
@now:   jsr spx_load
        lda mg_cb
        beq @camp
        jsr cb_spell
        bcs @no
        jmp @used
@camp:  jsr camp_spell
        bcs @no
@used:  lda mg_slot             ; used up
        jsr rdybit
        eor #$ff
        and S_RDY,y
        sta S_RDY,y
        clc
        rts

; in combat: go through the ready spells that work in combat on the menu line
; -> mg_slot, mg_sp, spp; C set if none chosen
cbpick:
        lda #0
        sta mg_any
        sta mg_slot
@l:     jsr memy                ; is slot mg_slot ready and for combat?
        tya
        clc
        adc mg_slot
        tay
        lda S_MEM,y
        beq @nx
        sta mg_sp
        lda mg_slot
        jsr rdybit
        and S_RDY,y
        beq @nx
        lda mg_sp
        jsr spptr
        ldy #SP_WHEN
        lda (spp),y
        and #1
        beq @nx
        inc mg_any
        jsr menuat
        lda #C_YELLOW
        sta tcol
        lda mg_sp
        jsr spname
        lda #C_CYAN
        sta tcol
        jsr putsi
        .word txt_cbkeys2
@k:     jsr getkey
        cmp #13
        beq @yes
        cmp #'X'
        beq @no
        cmp #32
        bne @k
@nx:    inc mg_slot
        lda mg_slot
        cmp #MEMN
        bcc @l
        lda #0                  ; round again, if there was any
        sta mg_slot
        lda mg_any
        beq @none
        lda #0
        sta mg_any
        jmp @l
@none:  jsr menumsgi
        .word txt_noready
@no:    sec
        rts
@yes:   clc
        rts

; "NAME CASTS SPELL." into the text window
mg_casts:
        jsr cleartext
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        ldx mg_ch
        jsr charptr
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldy #10
        jsr trimput
        lda SCRBUF              ; the spell's own words?
        cmp #$ff
        beq @def
        jsr putsp
        jsr mbstri
        .word SCRBUF
        jmp mb_say
@def:   jsr mbstri
        .word txt_casts
        lda spp
        sta p1
        lda spp+1
        sta p1+1
        ldy #12
        jsr trimput
        lda #46
        jsr putc
        jmp mb_say

; Y letters at p1, trailing spaces left out
trimput:
@t:     dey
        bmi @r
        lda (p1),y
        cmp #32
        beq @t
        iny
        sty t8
        ldy #0
@c:     lda (p1),y
        sty t7
        jsr putc
        ldy t7
        iny
        cpy t8
        bne @c
@r:     rts

; the extras: a flag set or cleared, an item given or taken
extras:
        ldy #SP_FACT
        lda (spp),y
        beq @it
        tax
        ldy #SP_FLAG
        lda (spp),y
        cpx #1
        bne @clr
        jsr setflag
        jmp @it
@clr:   jsr clrflag
@it:    lda mg_sp               ; (the calls above may move spp)
        jsr spptr
        ldy #SP_ITEM
        lda (spp),y
        beq @r
        cmp #$40
        bcs @take
        jsr giveitem
        jmp @done
@take:  and #$3f
        jsr lose_item
@done:  lda mg_sp
        jmp spptr
@r:     rts

; dice of the spell -> mg_amt (1-255)
spdice:
        ldy #SP_DN
        lda (spp),y
        sta dn
        iny
        lda (spp),y
        sta ds
        iny
        lda (spp),y
        sta dp
        jsr dice
        lda res+1
        beq @l
        lda #255
        sta res
@l:     lda res
        bne @ok
        lda #1
@ok:    sta mg_amt
        sta res
        lda #0
        sta res+1
        rts

; ---- out of combat: heal or the extras ---------------------------------------
camp_spell:
        lda sx_tgt
        cmp #3
        bne @nt
        lda #<txt_onwhom
        ldx #>txt_onwhom
        jsr mg_menu
        jsr getkey
        sec
        sbc #$31
        cmp S_NPC
        bcc @t
        rts                     ; (C set: not cast)
@t:     sta mg_i
@nt:    jsr mg_casts
        lda sx_eff
        cmp #1
        bne @ex
        jsr spdice
        lda sx_tgt
        cmp #3
        bne @all
        ldx mg_i
        jsr healchar
        jmp @ex
@all:   ldx #0
@a:     cpx S_NPC
        bcs @ex
        stx mg_i
        jsr healchar
        ldx mg_i
        inx
        bne @a
@ex:    jsr extras
        jsr allstats
        jsr roster
        jsr spx_run
        clc
        rts

; character X gets mg_amt hit points (up to their most; not the dead)
healchar:
        jsr charstat
        cmp #2
        beq @r
        lda #0
        sta (p5),y
        ldy #C_HP
        lda (p5),y
        clc
        adc mg_amt
        bcs @max
        ldy #C_HPMAX
        cmp (p5),y
        bcc @set
@max:   ldy #C_HPMAX
        lda (p5),y
@set:   ldy #C_HP
        sta (p5),y
@r:     rts

; ---- in combat ---------------------------------------------------------------
; combatant cb_cur casts; X = its character
cb_cast:
        jsr mg_setup
        bcc @has
        jsr clsayi
        .word txt_nomagic
        lda #25
        jsr delay
        sec
        rts
@has:   lda #1
        sta mg_cb
        jsr cast
        php
        lda #0
        sta mg_cb
        plp
        rts

cb_spell:
        ldx cb_cur
        lda cb_x,x
        sta mg_tx
        lda cb_y,x
        sta mg_ty
        lda sx_tgt
        cmp #2
        beq @go
        cmp #4
        bcs @go
        jsr aim                 ; one enemy, area, one friend: choose the square
        bcc @aimed
        rts
@aimed: lda sx_rng             ; within range?
        beq @inr
        ldx cb_cur
        lda cb_x,x
        sec
        sbc mg_tx
        bcs @p1
        eor #$ff
        adc #1
@p1:    cmp sx_rng
        beq @dy
        bcs @far
@dy:    lda cb_y,x
        sec
        sbc mg_ty
        bcs @p2
        eor #$ff
        adc #1
@p2:    cmp sx_rng
        beq @inr
        bcc @inr
@far:   jsr menumsgi
        .word txt_far
        sec
        rts
@inr:   lda sx_tgt
        cmp #1
        beq @go                 ; an area may be anywhere
        lda mg_tx
        sta t1
        lda mg_ty
        sta t2
        jsr occupant
        bcs @bad
        beq @bad
        tax
        dex
        stx mg_k                ; the one chosen
        lda sx_tgt
        cmp #3                  ; a friend must be one of the party, an enemy a monster
        lda cb_kind,x
        bcs @fr
        bne @go
        beq @bad
@fr:    beq @go
@bad:   jsr menumsgi
        .word txt_notarget
        sec
        rts
@go:    jsr mg_casts
        lda #0
        sta mg_i
        sta mg_any
@each:  ldx mg_i
        cpx cb_n
        bcs @fin
        lda cb_alive,x
        beq @nx
        jsr istarget
        bcs @nx
        jsr affect
@nx:    inc mg_i
        bne @each
@fin:   jsr extras
        jsr cb_roster
        jsr spx_run
        lda #7                  ; the cursor's own colour
        sta $d027
        ldx cb_cur
        jsr cb_cursor
        lda #20
        jsr delay
        clc
        rts

; is combatant X a target? C clear if so
istarget:
        lda sx_tgt
        beq @one
        cmp #3
        beq @one
        cmp #2
        beq @mon
        cmp #4
        beq @pc
        cmp #1
        bne @no
        lda cb_x,x              ; area: within one square of the aim
        sec
        sbc mg_tx
        clc
        adc #1
        cmp #3
        bcs @no
        lda cb_y,x
        sec
        sbc mg_ty
        clc
        adc #1
        cmp #3
        rts
@one:   cpx mg_k
        beq @yes
@no:    sec
        rts
@mon:   lda cb_kind,x
        bne @yes
        sec
        rts
@pc:    lda cb_kind,x
        bne @no
@yes:   clc
        rts

; the spell's effect on combatant mg_i
affect:
        ldx mg_i                ; the cursor on the target, in the spell's colour
        lda cb_x,x
        sta t5
        ldy cb_y,x
        jsr sqcur
        lda sx_col
        sta $d027
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        ldx mg_i
        stx def
        jsr mb_name
        lda sx_eff
        bne @nd
        ; damage: a save halves it, or stops it
        jsr spdice
        jsr saveroll
        bcs @hit
        lda sx_none
        bne @res
        lsr res
@hit:   lda #<txt_takes
        ldx #>txt_takes
        jsr hitmsg
        ldx mg_i
        lda #0
        sta cb_sleep,x
        jmp cb_harm
@nd:    cmp #1
        bne @nh
        ; heal (a party member: up to their most)
        jsr spdice
        ldx mg_i
        lda cb_kind,x
        bne @hs
        lda cb_ref,x
        tax
        jsr charptr
        ldx mg_i
        lda cb_hp,x
        clc
        adc mg_amt
        bcs @hm
        ldy #C_HPMAX
        cmp (p5),y
        bcc @hset
@hm:    ldy #C_HPMAX
        lda (p5),y
@hset:  sta cb_hp,x
@hs:    lda #<txt_healed
        ldx #>txt_healed
        jmp @say
@nh:    cmp #2
        bne @nsl
        ; sleep / hold: not those with more hit dice than twice the spell's level
        ldx mg_i
        lda cb_kind,x
        bne @mhd
        lda cb_ref,x
        tax
        jsr charptr
        ldy #C_LEVEL
        lda (p5),y
        jmp @hd
@mhd:   lda cb_ref,x
        ldx #32
        jsr mul8
        lda num
        clc
        adc MP_MON
        sta p1
        lda num+1
        adc MP_MON+1
        sta p1+1
        ldy #12
        lda (p1),y
@hd:    sta mg_k+0
        ldy #SP_LVL
        lda (spp),y
        asl a
        cmp mg_k
        bcc @res
        jsr saveroll
        bcc @res
        jsr spdice
        ldx mg_i
        lda mg_amt
        sta cb_sleep,x
        lda #<txt_asleep
        ldx #>txt_asleep
        jmp @say
@res:   lda #<txt_resists
        ldx #>txt_resists
        jsr savmsg
        jmp @said
@nsl:   cmp #5
        bcs @r                  ; only the extras: nothing to say for each
        ; bless (3) / curse (4): to-hit and armour class
        cmp #4
        bne @bl
        jsr saveroll
        bcc @res
@bl:    lda sx_amt
        sta mg_amt
        lda sx_eff
        cmp #3
        bne @cu
        lda #0
        sec
        sbc mg_amt
        sta mg_amt
@cu:    ldx mg_i
        lda cb_th,x
        clc
        adc mg_amt
        sta cb_th,x
        lda cb_ac,x
        clc
        adc mg_amt
        sta cb_ac,x
        lda sx_eff
        cmp #4
        beq @cm
        lda #<txt_blessed
        ldx #>txt_blessed
        jmp @say
@cm:    lda #<txt_cursed
        ldx #>txt_cursed
@say:   jsr hitmsg
@said:  jsr mb_say
        lda #10
        jmp delay
@r:     lda #0
        sta tobuf
        rts

; a saving throw: C clear if the target saves
saveroll:
        lda #100
        jsr rnd_n
        cmp sx_save
        rts

; the spell's own hit / save words (" " + them), else the usual ones at A/X
savmsg: pha
        txa
        pha
        lda #<SCRBUF
        clc
        adc sx_ent+5
        jmp cmsg
hitmsg: pha
        txa
        pha
        lda #<SCRBUF
        clc
        adc sx_ent+4
cmsg:   sta p1
        lda #>SCRBUF
        sta p1+1
        ldy #0
        lda (p1),y
        cmp #$ff
        beq @def
        pla
        pla
        jsr putsp
        lda p1
        ldx p1+1
        jmp mb_str
@def:   pla
        tax
        pla
        jmp mb_str

; the cursor sprite on square t5, Y
sqcur:  lda t5
        asl a
        asl a
        asl a
        sta t9
        asl a
        clc
        adc t9
        clc
        adc #24
        sta $d000
        tya
        asl a
        asl a
        asl a
        sta t9
        asl a
        clc
        adc t9
        clc
        adc #50
        sta $d001
        rts

; choose a square with the cursor -> mg_tx, mg_ty; C set if given up
aim:
        lda #<txt_aim
        ldx #>txt_aim
        jsr mg_menu
@show:  lda mg_tx
        sta t5
        ldy mg_ty
        jsr sqcur
@k:     jsr getkey
        ldx #0
        cmp #'W'
        beq @d
        cmp #145
        beq @d
        inx
        cmp #'D'
        beq @d
        cmp #29
        beq @d
        inx
        cmp #'S'
        beq @d
        cmp #17
        beq @d
        inx
        cmp #'A'
        beq @d
        cmp #157
        beq @d
        cmp #13
        beq @ok
        cmp #32
        beq @ok
        cmp #'X'
        bne @k
        ldx cb_cur
        jsr cb_cursor
        sec
        rts
@ok:    clc
        rts
@d:     lda mg_tx
        clc
        adc dirx,x
        cmp #GW
        bcs @k
        sta mg_tx
        lda mg_ty
        clc
        adc diry,x
        cmp #GH
        bcs @nx
        sta mg_ty
        jmp @show
@nx:    lda mg_tx               ; (undo)
        sec
        sbc dirx,x
        sta mg_tx
        jmp @k

txt_whose:  .scr "WHOSE MAGIC (1-6)?"
            .byte $ff
txt_nomagic:.scr "THEY HAVE NO MAGIC."
            .byte $ff
txt_mkeys:  .scr "M:MEMORISE F:FORGET C:CAST S:SCRIBE X:EXIT"
            .byte $ff
txt_memkeys:.scr "A-N:MEMORISE SPACE:MORE X:BACK"
            .byte $ff
txt_noslot: .scr "NOT ENOUGH SLOTS LEFT."
            .byte $ff
txt_fgt:    .scr "FORGET WHICH (A-N)?"
            .byte $ff
txt_castwhich: .scr "CAST WHICH (A-N)?"
            .byte $ff
txt_notready: .scr "NOT READY: REST FIRST."
            .byte $ff
txt_notnow: .scr "THAT CAN'T BE CAST NOW."
            .byte $ff
txt_casts:  .scr " CASTS "
            .byte $ff
txt_onwhom: .scr "ON WHOM (1-6)?"
            .byte $ff
txt_notarget: .scr "NO ONE THERE TO CAST IT ON."
            .byte $ff
txt_takes:  .scr " TAKES "
            .byte $ff
txt_healed: .scr " IS HEALED."
            .byte $ff
txt_asleep: .scr " CAN'T ACT."
            .byte $ff
txt_resists:.scr " RESISTS."
            .byte $ff
txt_blessed:.scr " IS BLESSED."
            .byte $ff
txt_cursed: .scr " IS CURSED."
            .byte $ff
txt_aim:    .scr "WASD:AIM RETURN:GO X:CANCEL"
            .byte $ff
txt_hstudy: .scr "TOO HUNGRY TO STUDY SPELLS."
            .byte $ff
txt_far:    .scr "OUT OF RANGE."
            .byte $ff
txt_slots:  .scr "SLOTS"
            .byte $ff
txt_cbkeys2:.scr " SPACE:NEXT RETURN:CAST X:NO"
            .byte $ff
txt_noready:.scr "NO SPELL READY TO CAST."
            .byte $ff

; ---- the tavern: TAV loaded into the wall set's room and run; then the walls again --------
op_tavern:                      ; length, name (PETSCII)
        jsr fetch
        sta TVNAME
        lda #0
        sta mg_i
@c:     jsr fetch
        ldx mg_i
        sta TVNAME+1,x
        inc mg_i
        lda mg_i
        cmp TVNAME
        bne @c
        jsr fetch               ; 0 an ordinary tavern, 1 transfer out, 2 transfer in and out
        sta TVTYPE
        lda #0                  ; the overlay's entry: 0 tavern, 3 graveyard, 6 burial
tavrun: sta @go+1
        jsr ldfix
        .word n_tav, TAVOVL
        bcs @w
@go:    jsr TAVOVL
@w:     lda lastwall
        cmp #255
        beq @r
        jsr wallname
        jsr ldat
        .word WALLB
@r:     clc
        rts
op_sellmode:                    ; a shop buying from the party: sell.s, in the tavern overlay
        lda #$15
        bne tavrun
op_graveyard:                   ; the shovel's item number (0: none)
        jsr fetch
        sta TVTYPE
        lda #3
        bne tavrun
burial: lda #6                  ; the fallen party to the graveyard plane
        bne tavrun

TVNAME  = $b110
TVTYPE  = $b11f
TAVOVL  = $b200
n_tav:  .text "TAV"
        .byte 0
