; ---- the party's arrays, and taking a character out (in both overlays) ----
; ---- the party's arrays: what a character has, wherever it is kept ----------------
; arr_tab: base, size of each
arr_n   = 16
arr_lo: .byte <S_CHARS, <S_PURSE, <S_NOTES, <S_PACK, <S_USES, <S_LOAD, <S_FED, <S_MEM, <S_RDY, <S_BOOK, <S_HUNGER
        .byte <S_UIDLO, <S_UIDHI, <S_AFFL, <S_CHA, <S_INT
arr_hi: .byte >S_CHARS, >S_PURSE, >S_NOTES, >S_PACK, >S_USES, >S_LOAD, >S_FED, >S_MEM, >S_RDY, >S_BOOK, >S_HUNGER
        .byte >S_UIDLO, >S_UIDHI, >S_AFFL, >S_CHA, >S_INT
arr_sz: .byte 32, 6, 6, 8, 8, 4, 1, 16, 2, 5, 1, 1, 1, 1, 1, 1

; p2 = array tv_j's entry for character X
arrp:   lda tv_j
        tay
        txa
        ldx arr_sz,y
        jsr mul8
        ldy tv_j
        lda num
        clc
        adc arr_lo,y
        sta p2
        lda num+1
        adc arr_hi,y
        sta p2+1
        ldx arr_sz,y
        rts

partyrm:stx tv_ch               ; (an NPC going: their flag cleared)
        jsr npcflag
        bcs @nf
        jsr clrflag
@nf:    lda #0
        sta tv_j
@a:     ldx tv_ch
        jsr arrp                ; p2 = theirs, X = size
        stx tv_n
        lda #5                  ; bytes to move: (5 - ch) * size
        sec
        sbc tv_ch
        ldx tv_n
        jsr mul8
        ldy tv_n
@m:     lda num
        ora num+1
        beq @z
        lda (p2),y
        ldy #0
        sta (p2),y
        inc p2
        bne @d
        inc p2+1
@d:     ldy tv_n
        lda num
        bne @dl
        dec num+1
@dl:    dec num
        jmp @m
@z:     ldy #0                  ; the last place empty
        tya
@zl:    sta (p2),y
        iny
        cpy tv_n
        bne @zl
        inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        dec S_NPC
        rts


; character X: an NPC? carry clear: yes, A = their flag
npcflag:lda S_UIDHI,x
        cmp #$ff
        bne @no
        lda S_UIDLO,x
        and #15
        ora #240
        clc
        rts
@no:    sec
        rts
