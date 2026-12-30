; ---- camp: the forged notes the party knows of - passed off (back among the good ones, unmarked:
; a shop may or may not spot them), burnt, or kept ------------------------------------------------
falsenotes:
        ldy #0
        sty t2
@c:     lda S_NOTES+4,y
        ora S_NOTES+5,y
        ora t2
        sta t2
        tya
        clc
        adc #6
        tay
        cpy #36
        bne @c
        lda t2
        bne @some
        jsr clsayi
        .word txt_nofg
        jmp pause
@some:  jsr clsayi
        .word txt_fg
        lda #<m_fg
        ldx #>m_fg
        ldy #3
        jsr menuconst
        sta t3
        sec                     ; (1 pass them off, 2 burn them; anything else: keep them)
        sbc #1
        cmp #2
        bcs @done
        ldy #0
@l:     lda t3                  ; 1: back among the unknown ones (which pass for good)
        cmp #1
        bne @burn
        lda S_NOTES+2,y
        clc
        adc S_NOTES+4,y
        sta S_NOTES+2,y
        lda S_NOTES+3,y
        clc
        adc S_NOTES+5,y
        sta S_NOTES+3,y
@burn:  lda #0
        sta S_NOTES+4,y
        sta S_NOTES+5,y
        tya
        clc
        adc #6
        tay
        cpy #36
        bne @l
        jsr showgold
@done:  jmp cleartext

m_fg:       .scr "PASS THEM OFF"
            .byte $ff
            .scr "BURN THEM"
            .byte $ff
            .scr "KEEP THEM"
            .byte $ff
txt_fg:     .scr "SOME OF YOUR NOTES ARE FALSE."
            .byte $ff
txt_nofg:   .scr "YOU KNOW OF NO FALSE NOTES."
            .byte $ff
