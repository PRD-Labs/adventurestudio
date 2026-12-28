; ---- typed answers, the second half (in the magic part, for room): see tricks.s

; if answer "WORD" -> reg: the answer typed is exactly that (operands: length, screen codes)
op_answer:
        jsr fetch
        sta t9
        ldx #0
        stx t10                 ; (letters that differ)
@l:     cpx t9
        beq @e
        jsr fetch
        cmp ansbuf,x
        beq @n
        inc t10
@n:     inx
        bne @l
@e:     lda t9
        cmp anslen
        bne @no
        lda t10
        bne @no
        jmp setreg1
@no:    jmp setreg0
anslen: .byte 0
ansbuf: .fill 12, 0

; if party has light -> reg
op_light:
        jsr haslight
        sta reg
        clc
        rts

; after camp and the character screens (a light dropped, traded or given): draw the view again
relight:
        lda MP_ENCN
        bpl @r
        jmp drawview
@r:     rts

; X = character: POISONED / DISEASED on the character sheet (X kept)
putaffl:
        lda S_AFFL,x
        beq @r
        stx t12
        ldy #C_GREEN
        sty tcol
        lsr a
        lda #<txt_pois
        ldy #>txt_pois
        bcs @p
        lda #<txt_dis
        ldy #>txt_dis
@p:     sta p1
        sty p1+1
        jsr puts
        ldx t12
@r:     rts
