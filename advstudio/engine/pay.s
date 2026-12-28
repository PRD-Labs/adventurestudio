; ---- paying: the counting-out screen, the bank and a shop paying are an overlay (paying.s),
; kept under the I/O chips and copied to OVL when needed (never in combat: it covers CB)
; under the I/O chips: $d000 the spells' words and scripts (to $d56f), then these
SHOPT   = $d570                 ; 16 shops x (till target: pounds, shillings, pence; takes notes,
                                ;  dishonest %)
OVLSRC  = $d5f0                 ; the overlay's first part, run at OVL ...
OVL     = $7110
OVLSZ   = 1520                  ; (to $7700: the combat state's room, unused while paying)
OVLBSRC = $dbe0                 ; ... and its second part, run at OVLB (to $dfff)
OVLB    = $5000
OVLBSZ  = 1056                  ; (to $5420: the picture buffer's room, unused while paying)
o_e     = VARS+102
o_jv    = VARS+103              ; 2

pay:    lda #0                  ; pay mr pence: the player counts it out -> A 1 paid, 0 not
        .byte $2c
shop_pays:
        lda #3                  ; shop S_SHOP pays the party mr pence -> A 1, 2 it can't
        .byte $2c
bank:   lda #6                  ; the bank
        .byte $2c
op_basket:
        lda #9                  ; a shop's basket (basket, paying2.s)
ovl:    sta o_e
        jsr setp1i
        .word OVLSRC
        jsr setp2i
        .word OVL
        lda #<OVLSZ
        sta num
        lda #>OVLSZ
        sta num+1
        jsr iocopy
        jsr setp1i
        .word OVLBSRC
        jsr setp2i
        .word OVLB
        lda #<OVLBSZ
        sta num
        lda #>OVLBSZ
        sta num+1
        jsr iocopy
        lda o_e
        clc
        adc #<OVL
        sta o_jv
        lda #>OVL
        adc #0
        sta o_jv+1
        jmp (o_jv)

; every 32 steps the shops' tills fill up a little toward what they started with
refill_tills:
        lda S_STEPS
        and #31
        bne @r
        jsr setp1i
        .word SHOPT
        jsr setp2i
        .word OVL
        lda #128
        jsr setnum8
        jsr iocopy
        ldx #0
@s:     cpx S_NSHOP
        bcs @r
        stx S_SHOP
        txa
        asl a
        asl a
        asl a
        sta mx2                 ; target: OVL + shop * 8
        jsr tilly
        lda #3
        sta mk
@c:     ldx mx2
        lda S_TILL+1,y          ; below the target?
        cmp OVL+1,x
        bne @d
        lda S_TILL,y
        cmp OVL,x
@d:     bcs @n
        lda OVL,x               ; add a quarter of what is missing, and one
        sec
        sbc S_TILL,y
        sta mt
        lda OVL+1,x
        sbc S_TILL+1,y
        lsr a
        ror mt
        lsr a
        ror mt
        cmp #0
        beq @q
        lda #255
        sta mt
@q:     lda mt
        sec                     ; (+1)
        adc S_TILL,y
        sta S_TILL,y
        bcc @n
        lda S_TILL+1,y
        adc #0
        sta S_TILL+1,y
@n:     iny
        iny
        inc mx2
        inc mx2
        dec mk
        bne @c
        ldx S_SHOP
        inx
        bne @s
@r:     lda #255
        sta S_SHOP
        rts

; party_sum, and each character's notes (as they look: forgeries unknown count) in tP
party_value:
        jsr party_sum
        ldx #0
@c:     cpx S_NPC
        bcs @e
        jsr pursey
        lda S_NOTES+1,y         ; £5 notes
        clc
        adc S_NOTES+3,y
        sta num
        lda #0
        rol a
        sta num+1
        lda #5
        jsr m16
        lda S_NOTES,y           ; + £1 notes
        clc
        adc S_NOTES+2,y
        bcc @a
        inc num+1
@a:     clc
        adc num
        sta num
        bcc @b
        inc num+1
@b:     lda num
        clc
        adc tP
        sta tP
        lda num+1
        adc tP+1
        sta tP+1
        inx
        bne @c
@e:     rts

; num = num * A (C set, and num = $ffff, if it overflows)  (X, Y kept)
m16:    sta mmul
        lda num
        sta mmb
        lda num+1
        sta mmb+1
        lda #0
        sta num
        sta num+1
        sta movf
        txa
        pha
        ldx #8
@l:     asl num
        rol num+1
        bcc @a
        inc movf
@a:     asl mmul
        bcc @n
        lda num
        clc
        adc mmb
        sta num
        lda num+1
        adc mmb+1
        sta num+1
        bcc @n
        inc movf
@n:     dex
        bne @l
        pla
        tax
        lda movf
        cmp #1
        bcc @r
        lda #$ff
        sta num
        sta num+1
@r:     rts

; ---- the packs ---------------------------------------------------------------
; put item A in character X's pack -> C set if it is full
pack_add:
        sta mitem
        stx mx2
        jsr packy
        lda #PACKN
        sta mk
@f:     lda S_PACK,y
        beq @put
        iny
        dec mk
        bne @f
        ldx mx2
        sec
        rts
@put:   lda mitem
        sta S_PACK,y
        sty mk                  ; meals in a food: as given, else a whole one
        lda puses
        bne @u
        lda mitem
        jsr itemptr
        ldy #I_MEALS
        lda (p1),y
@u:     ldy mk
        sta S_USES,y
        lda #0
        sta puses
        ldx mx2
        ldy mk
        jsr book_in             ; a spellbook: its spells
        jsr charload
        clc
        rts

; is there room in anybody's pack?  C clear if so
pack_room:
        ldy #0
@l:     cpy #6*PACKN
        bcs @no
        tya
        lsr a
        lsr a
        lsr a
        cmp S_NPC
        bcs @no
        lda S_PACK,y
        beq @yes
        iny
        bne @l
@no:    sec
        rts
@yes:   clc
        rts
