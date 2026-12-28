; ---- a character's money, load and things ------------------------------------
vsel    = VARS+430              ; the character being looked at
vslot   = VARS+431
vitem   = VARS+432
vto     = VARS+433
vuses   = VARS+445              ; meals left in the food being listed

; the line under a character's statistics: their coins, load and combat movement
viewmoney:
        ldx #TXT_L
        ldy #TXT_TOP+3
        jsr at
        lda #C_YELLOW
        sta tcol
        ldx vsel
        jsr pursey              ; their coins, as they are
        ldx #0
@c:     lda S_PURSE,y
        sta tP,x
        lda S_PURSE+1,y
        sta tP+1,x
        iny
        iny
        inx
        inx
        cpx #6
        bne @c
        lda tS+1                ; (more than 255 shillings or pence: shown normalised)
        ora tD+1
        beq @p
        jsr normalise
@p:     jsr putmoney
        lda #C_WHITE
        sta tcol
        jsr putsi
        .word txt_load
        ldx vsel
        jsr charload
        jsr loady
        lda S_LOAD,y
        sta num
        lda S_LOAD+1,y
        sta num+1
        jsr putnum
        lda #47
        jsr putc
        ldx vsel
        jsr charptr
        ldy #C_STR
        lda (p5),y
        ldx #10
        jsr mul8
        jsr putnum
        jsr putsi
        .word txt_mv
        ldx vsel
        jsr loady
        lda S_LOAD+2,y
        jsr @n8
        ldx vsel                ; their bank notes (forgeries they know of apart)
        jsr pursey
        lda S_NOTES,y
        ora S_NOTES+1,y
        ora S_NOTES+2,y
        ora S_NOTES+3,y
        ora S_NOTES+4,y
        ora S_NOTES+5,y
        beq @r
        sty vslot
        ldx #TXT_L
        ldy #TXT_TOP+8
        jsr at
        lda #C_YELLOW
        sta tcol
        jsr putsi
        .word txt_notes
        ldy vslot
        lda S_NOTES,y
        clc
        adc S_NOTES+2,y
        jsr @n8
        jsr putsi
        .word txt_n5
        ldy vslot
        lda S_NOTES+1,y
        clc
        adc S_NOTES+3,y
        jsr @n8
        ldy vslot
        lda S_NOTES+4,y
        clc
        adc S_NOTES+5,y
        beq @r
        pha
        lda #C_RED
        sta tcol
        jsr putsi
        .word txt_forg
        pla
@n8:    jsr setnum8
        jmp putnum
@r:     rts

; after the statistics: what next?
viewkeys:
        jsr viewmoney
        jsr menuat
        lda #C_CYAN
        sta tcol
        jsr putsi
        .word txt_vkeys
@k:     jsr getkey
        cmp #$49                ; I
        beq @items
        cmp #$50                ; P
        beq @pool
        cmp #$53                ; S
        beq @share
        cmp #$4e                ; N
        beq @next
        jsr cleartext
        jmp mainmenu
@items: jmp viewitems
@pool:  jsr pool
        jmp @again
@share: jsr share
@again: jsr status
        ldx vsel
        jmp viewshow
@next:  ldx vsel
        inx
        cpx S_NPC
        bcc @n
        ldx #0
@n:     jmp viewshow

; everyone's coins (and notes) to the character looked at
pool:
        ldx vsel                ; the notes
        jsr pursey
        sty vslot
        ldy #0
@nl:    cpy vslot
        beq @nn
        tya
        pha
        ldx #0
@nk:    lda S_NOTES,y
        pha
        lda #0
        sta S_NOTES,y
        sty vitem
        txa
        clc
        adc vslot
        tay
        pla
        clc
        adc S_NOTES,y
        bcc @ns
        lda #255
@ns:    sta S_NOTES,y
        ldy vitem
        iny
        inx
        cpx #6
        bne @nk
        pla
        tay
@nn:    tya
        clc
        adc #6
        tay
        cpy #36
        bne @nl
        jsr party_sum
        ldy #6*6-1
        lda #0
@z:     sta S_PURSE,y
        dey
        bpl @z
        ldx vsel
        jsr pursey
        ldx #0
@s:     lda tP,x
        sta S_PURSE,y
        lda tP+1,x
        sta S_PURSE+1,y
        iny
        iny
        inx
        inx
        cpx #6
        bne @s
        jmp allloads

; the coins shared out evenly among the living (what is left over to the first of them)
share:
        jsr party_sum
        lda #0                  ; how many are standing
        sta mk
        ldx #0
@n:     cpx S_NPC
        bcs @cnt
        jsr charstat
        cmp #2
        bcs @nn
        inc mk
@nn:    inx
        bne @n
@cnt:   lda mk
        bne @go
        rts
@go:    lda #0
        sta vslot               ; coin kind: 0, 2, 4
@k:     ldx vslot
        lda tP,x
        sta num
        lda tP+1,x
        sta num+1
        lda mk
        jsr div8
        sta vitem               ; left over
        lda #255
        sta vto                 ; not given the rest yet
        lda #0
        sta mx2
@c:     ldx mx2
        cpx S_NPC
        bcs @kn
        jsr charstat
        sta mres
        ldx mx2
        jsr pursey
        tya
        clc
        adc vslot
        tay
        lda mres
        cmp #2
        bcs @dead
        lda num
        sta S_PURSE,y
        lda num+1
        sta S_PURSE+1,y
        lda vto
        cmp #255
        bne @nx
        lda #0
        sta vto
        lda S_PURSE,y
        clc
        adc vitem
        sta S_PURSE,y
        bcc @nx
        lda S_PURSE+1,y
        adc #0
        sta S_PURSE+1,y
        jmp @nx
@dead:  lda #0
        sta S_PURSE,y
        sta S_PURSE+1,y
@nx:    inc mx2
        jmp @c
@kn:    lda vslot
        clc
        adc #2
        sta vslot
        cmp #6
        bne @k
        jmp allloads

; ---- the things a character carries -------------------------------------------
; W A S: what is worn; 1-8: the pack.  T trade, R ready (wear), D drop.
viewitems:
        jsr cleartext
        ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        ldx vsel
        jsr charptr
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #10
        jsr putn
        lda #C_WHITE
        sta tcol
        ldx #0                  ; worn: W A S
@w:     stx vslot
        txa
        clc
        adc #TXT_TOP+1
        tay
        ldx #TXT_L
        jsr at
        ldx vslot
        lda wornkey,x
        jsr putc
        jsr putsp
        ldx vsel
        jsr charptr
        lda vslot
        clc
        adc #C_WEAP
        tay
        lda (p5),y
        jsr itemline
        ldx vslot
        inx
        cpx #3
        bne @w
        ldx #0                  ; the pack: 1-8 in two columns
@p:     stx vslot
        txa
        and #3
        clc
        adc #TXT_TOP+5
        tay
        lda vslot
        and #4
        beq @c0
        lda #19
@c0:    clc
        adc #TXT_L
        tax
        jsr at
        lda vslot
        clc
        adc #$31
        jsr putc
        jsr putsp
        ldx vsel
        jsr packy
        tya
        clc
        adc vslot
        tay
        lda S_USES,y
        sta vuses
        lda S_PACK,y
        jsr itemline
        ldx vslot
        inx
        cpx #PACKN
        bne @p
        jsr menuat
        lda #C_CYAN
        sta tcol
        jsr putsi
        .word txt_ikeys
@k:     jsr getkey
        cmp #$54                ; T
        beq @trade
        cmp #$52                ; R
        beq @ready
        cmp #$44                ; D
        beq @drop
        ldx vsel
        jmp viewshow
@trade: jmp trade
@ready: jmp ready
@drop:  jmp drop
wornkey: .byte 23, 1, 19        ; W A S

; item A's name and weight (or a dash)
itemline:
        sta vitem
        cmp #0
        bne @i
        lda #45
        jmp putc
@i:     jsr itemname
        ldx #12
        jsr putn
        lda vitem
        jsr itemptr
        ldy #I_TYPE             ; food: meals left; ammunition: shots
        lda (p1),y
        cmp #6
        beq @cnt
        cmp #9
        bne @wt
@cnt:
        jsr putsp
        lda #24                 ; X
        jsr putc
        lda vuses
        jmp @nm
@wt:    ldy #I_WT
        lda (p1),y
        beq @r
        pha
        jsr putsp
        pla
@nm:    jsr setnum8
        jsr putnum
@r:     rts

; which thing?  -> vslot (0-7 pack, 8-10 worn), vitem; C set if none
pickthing:
        jsr menuat
        lda #C_YELLOW
        sta tcol
        jsr putsi
        .word txt_which2
        jsr getkey
        cmp #$31
        bcc @l
        cmp #$39
        bcs @l
        sec
        sbc #$31
        sta vslot
        ldx vsel
        jsr packy
        tya
        clc
        adc vslot
        tay
        lda S_PACK,y
        jmp @got
@l:     sec                     ; W A S (PETSCII letters minus $40 = screen codes)
        sbc #$40
        ldx #2
@f:     cmp wornkey,x
        beq @wk
        dex
        bpl @f
        sec
        rts
@wk:    txa
        clc
        adc #8
        sta vslot
        ldx vsel
        jsr charptr
        lda vslot
        sec
        sbc #8-C_WEAP
        tay
        lda (p5),y
@got:   sta vitem
        cmp #1                  ; C set if there is something
        bcc @none
        clc
        rts
@none:  sec
        rts

; take the thing at vslot away from character vsel
clearthing:
        lda vslot
        cmp #8
        bcs @worn
        ldx vsel
        jsr packy
        tya
        clc
        adc vslot
        tay
        lda #0
        sta S_PACK,y
        rts
@worn:  ldx vsel
        jsr charptr
        lda vslot
        sec
        sbc #8-C_WEAP
        tay
        lda #0
        sta (p5),y
        rts

; a message on the menu line, then a key
menumsg:
        sta p1
        stx p1+1
        jsr menuat
        lda #C_RED
        sta tcol
        jsr puts
        jmp getkey
