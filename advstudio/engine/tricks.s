; ============================================================================
; tricks.s - dungeon tricks, darkness and typed answers, for scripts
; ============================================================================

; ---- turn and push: the party turned or moved without walking ---------------------------
; operand: 0-3 face north/east/south/west, 4 turn right, 5 turn around, 6 turn left,
;          7 a random way;  8-11 pushed (forward, right, back, left of the way it faces) by the
;          next operand's number of squares - a wall (or the map's edge) stops it
op_move:
        jsr fetch
        cmp #8
        bcs @push
        cmp #4
        bcc @set
        cmp #7
        beq @rnd
        sbc #2                  ; (C clear: minus 3) 1 right, 2 around, 3 left
        clc
        adc S_FACE
        bcc @and
@rnd:   lda #4
        jsr rnd_n
@and:   and #3
@set:   sta S_FACE
        jmp teledraw
@push:  clc
        adc S_FACE
        and #3
        sta t9                  ; the way it goes
        jsr fetch
        sta t10                 ; how far
@l:     dec t10
        bmi @d
        lda S_X
        sta t1
        lda S_Y
        sta t2
        lda MP_TYPE
        bne @free               ; (the overworld: only its edge stops it)
        jsr square
        ldx t9
        ldy shift2,x
        beq @s0
@sh:    lsr a
        dey
        bne @sh
@s0:    and #3
        cmp #1                  ; a wall (doors and secret doors let it through)
        beq @d
@free:  ldx t9
        lda S_X
        clc
        adc dirx,x
        cmp MP_W
        bcs @d
        sta t1
        lda S_Y
        clc
        adc diry,x
        cmp MP_H
        bcs @d
        sta S_Y
        lda t1
        sta S_X
        jmp @l
@d:     jmp teledraw

; ---- darkness -------------------------------------------------------------------------
; A = 1 (and Z clear) if someone carries a light: an item of type 10 in a pack
haslight:
        ldx #0
@c:     cpx S_NPC
        bcs @no
        stx t11
        jsr packy
        lda #PACKN
        sta t12
@p:     lda S_PACK,y
        beq @n
        sty t10
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        ldy t10
        cmp #10
        beq @yes
@n:     iny
        dec t12
        bne @p
        ldx t11
        inx
        bne @c
@no:    lda #0
        rts
@yes:   lda #1
        rts

; is the view black?  A = 1 (Z clear) on a pitch black map with no light; kept in dark
isdark: lda #0                  ; A = dark (and Z set when it isn't)
        ldx MP_ENCN
        bpl @s                  ; (bit 7 of the encounter groups: the map is pitch black)
        jsr haslight
        eor #1
@s:     sta dark
        and #1
        rts
dark:   .byte 0



; ---- typed answers --------------------------------------------------------------------
; ask: the player types an answer (up to 12 letters, digits or spaces) on the bottom line
op_ask:
        jsr clearmenu
        lda #MENUROW
        sta crow
        lda #1
        sta ccol
        lda #62                 ; >
        jsr putc
        lda #0
        sta anslen
@k:     jsr getkey
        and #$7f                ; (a shifted letter is the letter)
        cmp #13
        beq @d
        cmp #20                 ; DEL
        beq @del
        cmp #$41
        bcc @o
        cmp #$5b
        bcs @k
        and #$3f
        bne @add
@o:     cmp #$20
        bcc @k
        cmp #$40
        bcs @k
@add:   ldx anslen
        cpx #12
        bcs @k
        cmp #32                 ; no space first, nor two together
        bne @put
        cpx #0
        beq @k
        cmp ansbuf-1,x
        beq @k
@put:   sta ansbuf,x
        inc anslen
        jsr putc
        jmp @k
@del:   ldx anslen
        beq @k
        dec anslen
        dec ccol
        jsr putsp
        dec ccol
        jmp @k
@d:     ldx anslen              ; (spaces at the end don't count)
        beq @e
        lda ansbuf-1,x
        cmp #32
        bne @e
        dec anslen
        bne @d
@e:     jsr clearmenu
        clc
        rts

