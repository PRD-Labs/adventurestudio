; ---- time and food -------------------------------------------------------------
; A clock (day, hour, minute) moves on with every step: S_TPS minutes a step in a dungeon or
; town, S_TPS+1 on the overworld.  Every hour each character gets an hour hungrier (S_FED:
; hours since they last ate).  Resting takes 8 hours; at the start of a rest everyone who
; hasn't eaten in the last few hours eats a meal of food from their own pack, else from a
; friend's.  Only those who aren't hungry heal.

fm      = VARS+438              ; 2
fx      = VARS+440
fy      = VARS+441
fy2     = VARS+442
fk      = VARS+443

; pass A minutes
pass_min:
        clc
        adc S_MIN
        sta fm
        lda #0
        adc #0
        sta fm+1
@l:     lda fm+1
        bne @h
        lda fm
        cmp #60
        bcc @d
@h:     lda fm
        sec
        sbc #60
        sta fm
        bcs @n
        dec fm+1
@n:     jsr pass_hour
        jmp @l
@d:     sta S_MIN
        rts

; pass A hours
pass_hours:
        sta fk
@l:     jsr pass_hour
        dec fk
        bne @l
        rts

pass_hour:
        jsr affltick
        lda S_HUNG
        beq @clk
        ldx #5
@c:     lda S_FED,x             ; hours since they ate ...
        cmp #255
        beq @n
        inc S_FED,x
        lda S_FED,x
        sec                     ; ... each 24 of them: one level hungrier (3 at most)
@m:     sbc #HUNGRY
        beq @up
        bcs @m
        bcc @n
@up:    lda S_HUNGER,x
        cmp #3
        bcs @n
        inc S_HUNGER,x
        cpx S_NPC
        bcs @n
        inc hungmsg
@n:     dex
        bpl @c
@clk:   inc S_HOUR
        lda S_HOUR
        cmp #24
        bcc @r
        lda #0
        sta S_HOUR
        inc S_VARS+59           ; (the counter "days": one more each midnight, to 255 - scripts set it back)
        bne @d
        dec S_VARS+59
@d:     inc S_DAY
        bne @r
        inc S_DAY+1
@r:     rts

; X = character: a meal from their pack, else from a friend's -> C clear if they ate
eat:
        stx fx
        lda S_HUNG              ; no hunger in this adventure: always fed
        beq @ok
        lda S_FED,x             ; ate a little while ago (an inn's supper)
        cmp #4
        bcc @ok
        jsr packy
        jsr @find
        bcc @got
        ldx #0
@o:     cpx S_NPC
        bcs @none
        stx fy
        jsr packy
        jsr @find
        bcc @fr
        ldx fy
        inx
        bne @o
@none:  ldx fx
        sec
        rts
@fr:    inc shared              ; (a friend's food: the rest says so)
@got:   lda S_USES,y
        sec
        sbc #1
        sta S_USES,y
        bne @ok
        sta S_PACK,y            ; all eaten
        tya
        lsr a
        lsr a
        lsr a
        tax
        jsr charload
@ok:    ldx fx
        lda #0
        sta S_FED,x
        clc
        rts
@find:  lda #PACKN
        sta fk
@f:     lda S_PACK,y
        beq @nx
        sty fy2
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        ldy fy2
        cmp #6
        bne @nx
        lda S_USES,y
        bne @yes
@nx:    iny
        dec fk
        bne @f
        sec
        rts
@yes:   clc
        rts

; ---- raise dead: the party's dead come back with 1 hit point ----
op_raise:
        ldx #0
@l:     cpx S_NPC
        bcs @e
        jsr charstat
        cmp #2
        bne @n
        lda #0
        sta (p5),y
        ldy #C_HP
        lda #1
        sta (p5),y
@n:     inx
        bne @l
@e:     jsr roster
        jsr status
        clc
        rts

; ---- if searched: did the party search the square (L) rather than step onto it? -> reg
op_searched:
        lda evtrig
        beq @n
        jmp setreg1
@n:     jmp setreg0

txt_pois: .scr " POISONED"
        .byte $ff
txt_dis: .scr " DISEASED"
        .byte $ff

; the bitmap-screen font came in with the FONT file (at characters 64-127): keep a copy
mcfont:
        ldx #0
@l:     lda CHARSET+$200,x
        sta MCFONT,x
        lda CHARSET+$300,x
        sta MCFONT+$100,x
        inx
        bne @l
        rts
