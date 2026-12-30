; ============================================================================
;  A shop buying from the party (in the tavern overlay, TAV: op_sellmode)
;  op: n, then n x (item, price in pence) - what the shop buys.  The screen lists what the
;  party carries of those (up to 8), lettered, at the shop's price; a letter sells it (the
;  till pays, as trade sell), X or RETURN goes back to the shop.
; ============================================================================
se_n    = $b160                 ; how many on the list
se_it   = $b161                 ; 8 items
se_lo   = $b169                 ; 8 prices
se_hi   = $b171
se_k    = $b179

sellmode:
        jsr fetch               ; the shop's list: what the party has of it
        sta se_k
        lda #0
        sta se_n
@rd:    lda se_k
        beq @shown
        dec se_k
        jsr fetch
        pha
        jsr fetch16
        pla
        ldx se_n
        cpx #8
        bcs @rd
        sta se_it,x             ; (kept only if the party has one: hasitem uses num)
        lda num
        sta se_lo,x
        lda num+1
        sta se_hi,x
        lda se_it,x
        jsr hasitem
        bcc @rd
        inc se_n
        bne @rd
@shown: jsr clsayi              ; the list
        .word txt_slh
        ldx #0
@ln:    cpx se_n
        beq @none
        stx se_k
        txa
        clc
        adc #TXT_TOP+1
        tay
        ldx #1
        jsr at
        lda se_k
        clc
        adc #1                  ; A, B, ... (screen codes)
        jsr putc
        jsr putsp
        ldx se_k
        lda se_it,x
        jsr itemname
        ldx #12
        jsr putn
        jsr putsp
        ldx se_k
        lda se_lo,x
        sta tD
        lda se_hi,x
        sta tD+1
        lda #0
        sta tS
        sta tS+1
        sta tP
        sta tP+1
        jsr normalise
        jsr putmoney
        ldx se_k
        inx
        bne @ln
@none:  lda se_n
        bne @menu
        jsr clsayi
        .word txt_slno
        jsr menuat
        jmp getkey
@menu:  jsr menuat
        jsr putsi
        .word txt_slm
@key:   jsr getkey
        cmp #13
        beq @r
        cmp #'X'
        beq @r
        sec
        sbc #'A'
        cmp se_n
        bcs @key
        tax                     ; sell it: the till pays (shop_pays, as trade sell)
        stx se_k
        lda se_lo,x
        sta mr
        lda se_hi,x
        sta mr+1
        jsr shop_pays           ; -> 1 paid, 2 the till can't, 3 kept
        cmp #1
        bne @not
        ldx se_k
        lda se_it,x
        sta t1
        jsr take_item
        jsr showgold
        ldx se_k                ; still got another? if not, off the list
        lda se_it,x
        jsr hasitem
        bcs @shown
        ldx se_k
@sh:    lda se_it+1,x
        sta se_it,x
        lda se_lo+1,x
        sta se_lo,x
        lda se_hi+1,x
        sta se_hi,x
        inx
        cpx #7
        bcc @sh
        dec se_n
        jmp @shown
@not:   cmp #2
        bne @kept
        jsr clsayi
        .word txt_slnm
        jsr getkey
@kept:  jmp @shown
@r:     rts

txt_slh:  .scr "WE BUY:"
        .byte $ff
txt_slm:  .scr "LETTER:SELL IT  X:DONE"
        .byte $ff
txt_slno: .scr "YOU HAVE NOTHING I BUY."
        .byte $ff
txt_slnm: .scr "THE TILL CAN'T PAY THAT."
        .byte $ff
