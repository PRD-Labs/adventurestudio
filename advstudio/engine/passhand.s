; ---- paying: the payer passes what they have counted out (o_hand) to character A, who goes on
; counting with it - the party pools its money.  Each note passed is forged as likely as the
; payer's notes are (forged ones go on being forged, unknown).
ph_to   = o_t
ph_k    = o_t+1
ph_n    = o_t+2
ph_a    = o_t+3
ph_c    = o_t+4
ph_b    = o_t+5
passhand:
        sta ph_to
        ldx #1                  ; kind 1 (£5: o_hand+0), then 0 (£1: o_hand+2)
@k:     stx ph_k
        txa
        eor #1
        asl a
        tax
        lda o_hand,x
        sta ph_n
@one:   lda ph_n
        beq @nk
        dec ph_n
        ldx o_who
        jsr ph_col
        sty ph_a
        lda S_NOTES+2,y         ; forged ones among them?
        beq @g
        clc
        adc S_NOTES,y
        bcc @r
        lda #255
@r:     jsr rnd_n
        ldy ph_a
        cmp S_NOTES+2,y
        lda #2
        bcc @f
@g:     lda #0
@f:     sta ph_c
        clc
        adc ph_a
        tay
        lda S_NOTES,y
        sbc #0                  ; (C clear: -1)
        sta S_NOTES,y
        ldx ph_to
        jsr ph_col
        tya
        clc
        adc ph_c
        tay
        lda S_NOTES,y
        adc #1
        sta S_NOTES,y
        bne @one
@nk:    ldx ph_k
        dex
        bpl @k
        ldx o_who               ; the coins
        jsr pursey
        sty ph_a
        ldx ph_to
        jsr pursey
        ldx #0
@c:     lda S_PURSE,y
        clc
        adc o_hand+4,x
        sta S_PURSE,y
        lda S_PURSE+1,y
        adc o_hand+5,x
        sta S_PURSE+1,y
        sty ph_b
        ldy ph_a
        lda S_PURSE,y
        sec
        sbc o_hand+4,x
        sta S_PURSE,y
        lda S_PURSE+1,y
        sbc o_hand+5,x
        sta S_PURSE+1,y
        iny
        iny
        sty ph_a
        ldy ph_b
        iny
        iny
        inx
        inx
        cpx #6
        bne @c
        ldx o_who
        jsr charload
        ldx ph_to
        jmp charload
; character X's genuine notes of kind ph_k -> Y (S_NOTES offset)
ph_col: jsr pursey
        tya
        clc
        adc ph_k
        tay
        rts
