; ---- paying, the second part (at OVLB, the picture buffer's room): the screen and words ----

; the forgeries that passed: back to being forgeries (the payment didn't happen)
unpass: lda #1
        sta o_t+6
@k:     ldx o_who
        jsr pursey
        tya
        clc
        adc o_t+6
        sta o_t+5
        ldx o_t+6
        lda o_pf,x
        ldx #0
        jsr pfmove
        dec o_t+6
        bpl @k
        rts

; A notes at o_t+5 (genuine) / +2 (forged): X 1 forged -> genuine, 0 back
pfmove: sta o_t
        ldy o_t+5
        txa
        bne @fg
        lda S_NOTES,y
        sec
        sbc o_t
        sta S_NOTES,y
        lda S_NOTES+2,y
        clc
        adc o_t
        sta S_NOTES+2,y
        rts
@fg:    lda S_NOTES+2,y
        sec
        sbc o_t
        sta S_NOTES+2,y
        lda S_NOTES,y
        clc
        adc o_t
        sta S_NOTES,y
        rts

; too much to count, or (the bank's second step) more than is owed -> C set
hvalm:  jsr hval
        bcs @r
        lda o_mode
        cmp #2
        clc
        bne @r
        lda mr
        cmp o_v
        lda mr+1
        sbc o_v+1               ; C clear: more than is owed
        lda #0
        rol a
        eor #1
        lsr a
@r:     rts

drawpay:
        jsr cleartext
        ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        lda o_mode
        cmp #1
        bne @pay                ; (0 paying, 2 the bank's second step: taking)
        lda #<txt_bank
        ldx #>txt_bank
        jsr o_puts
        lda S_FEE
        sta num
        lda #0
        sta num+1
        jsr putnum
        lda #<txt_fee
        ldx #>txt_fee
        jsr o_puts
        jmp @who
@pay:   lda #<txt_topay
        ldx #>txt_topay
        ldy o_mode
        beq @p
        lda #<txt_totake
        ldx #>txt_totake
@p:     jsr o_puts
        lda mr
        sta num
        lda mr+1
        sta num+1
        jsr ptot
@who:   ldx #TXT_L
        ldy #TXT_TOP+1
        jsr at
        lda #C_WHITE
        sta tcol
        ldx o_who
        jsr charptr
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #10
        jsr putn
        lda #<txt_has
        ldx #>txt_has
        jsr o_puts
        ldy #TXT_TOP+2
        ldx #o_have-o_hand
        jsr row
        ldx #TXT_L
        ldy #TXT_TOP+5
        jsr at
        lda #C_YELLOW
        sta tcol
        lda #<txt_handed
        ldx #>txt_handed
        ldy o_mode
        cpy #2
        bne @h
        lda #<txt_taking
        ldx #>txt_taking
@h:     jsr o_puts
        jsr hval
        lda o_v
        sta num
        lda o_v+1
        sta num+1
        jsr ptot
        ldy #TXT_TOP+6
        ldx #0
        jsr row
        lda #<txt_paykeys
        ldx #>txt_paykeys
menuline:
        sta p1
        stx p1+1
        jsr clearmenu
        ldx #1
        ldy #MENUROW
        jsr at
        lda #C_CYAN
        sta tcol
        jmp puts

; the shop is short of change: the change owed (o_amt) is lost if the player says yes
; -> C clear yes
shortask:
        jsr owed                ; (mkchange used o_amt up)
        lda o_amt
        sta tD
        lda o_amt+1
        sta tD+1
        lda #0
        sta tP
        sta tP+1
        sta tS
        sta tS+1
        jsr normalise
        lda #<txt_short
        ldx #>txt_short
        jsr menuline
        jsr putmoney
        lda #<txt_shortq
        ldx #>txt_shortq
        jsr o_puts
yn:     jsr getkey
        cmp #'Y'
        beq @y
        cmp #'N'
        bne yn
        sec
        rts
@y:     clc
        rts
; the change owed (o_amt), made up again: A 1 notes may be in it -> C set if it can't be
mkchg:  sta o_notes
        jsr owed
        jmp mkchange
owed:   lda o_v
        sec
        sbc mr
        sta o_amt
        lda o_v+1
        sbc mr+1
        sta o_amt+1
        rts

; the party won't take notes in change: then the shop won't take theirs either (the old game of
; a forged note for good coin).  -> C set if they had handed notes over: back to counting, the
; notes back in the purse, and none taken for the rest of this payment
coin4coin:
        lda o_hand
        ora o_hand+2
        beq @r                  ; (C clear: paid in coin)
        lda #0
        sta o_acc
        sta o_hand
        sta o_hand+1
        sta o_hand+2
        sta o_hand+3
        lda #<txt_c4c
        ldx #>txt_c4c
        jsr menumsg
        sec
@r:     rts

; a question (text at A/X) on the menu line; Y or N -> C clear yes
ask_yn: jsr menuline
        jmp yn

o_puts: sta p1
        stx p1+1
        jmp puts

; the five amounts at o_hand+X on rows Y and Y+1:  NOTES £5:1 £1:2 / COINS £1:3 S:12 D:4
row:    stx o_k
        sty o_t+7
        ldx #TXT_L
        jsr at
        lda #0
        sta o_t+6
@k:     ldx o_t+6
        cpx #2
        bne @l
        ldx #TXT_L
        ldy o_t+7
        iny
        jsr at
        ldx o_t+6
@l:     txa
        asl a
        tax
        lda labs,x
        sta p1
        lda labs+1,x
        sta p1+1
        jsr puts
        ldx o_k
        lda o_hand,x
        sta num
        lda o_hand+1,x
        sta num+1
        jsr putnum
        inc o_k
        inc o_k
        inc o_t+6
        lda o_t+6
        cmp #5
        bne @k
        rts

; num pence, printed as money
ptot:   lda #240
        jsr div8
        sta o_t
        lda num
        sta tP
        lda num+1
        sta tP+1
        lda o_t
        sta num
        lda #0
        sta num+1
        lda #12
        jsr div8
        sta tD
        lda num
        sta tS
        lda #0
        sta tS+1
        sta tD+1
        jmp putmoney

keytab: .byte 'F', 'N', 'L', 'S', 'D'
txt_c4c:.scr "COIN FOR COIN, THEN: NO NOTES."
        .byte $ff
vlo:    .word 1200, 240, 240, 12, 1
vhi = vlo+1
labs:   .word txt_l5, txt_l1, txt_lp, txt_ls, txt_ld
txt_l5: .scr "NOTES £5:"
        .byte $ff
txt_l1: .scr " £1:"
        .byte $ff
txt_lp: .scr "COINS £1:"
        .byte $ff
txt_ls: .scr " S:"
        .byte $ff
txt_ld: .scr " D:"
        .byte $ff
txt_topay:  .scr "TO PAY "
            .byte $ff
txt_bank:   .scr "THE BANK: CHANGES MONEY FOR "
            .byte $ff
txt_fee:    .scr "D A POUND"
            .byte $ff
txt_has:    .scr " HAS"
            .byte $ff
txt_handed: .scr "HANDED OVER "
            .byte $ff
txt_paykeys:.scr "L S D N F:ADD SHIFT:BACK 1-6 RETURN X"
            .byte $ff
txt_totake: .scr "TAKE BACK "
            .byte $ff
txt_nonotes:.scr "NO BANK NOTES TAKEN HERE."
            .byte $ff
txt_notenough: .scr "THAT ISN'T ENOUGH."
            .byte $ff
txt_forged: .scr "A FORGED NOTE! IT IS REFUSED."
            .byte $ff
txt_toolittle: .scr "TOO LITTLE TO CHANGE."
            .byte $ff

; ---- a shop's basket: several things bought, and paid for, at once -----------------------
; op: 0 add ITEM PRICE (result 1 in, 3 nobody would have room, 4 full), 1 pay for it all (as
; trade buy: 1 bought, 0 not paid, 2 no change; emptied either way), 2 empty it
bs_n    = mg_list               ; (the magic screens' list: free while shopping)
bs_it   = mg_list+1             ; 8 things
bs_tot  = mg_list+9             ; 2: their price (pence)

basket: jsr fetch
        cmp #1
        beq bs_buy
        bcs bs_empty
        jsr fetch               ; add: the thing ...
        sta t1
        jsr fetch16             ; ... and its price
        lda #4
        ldx bs_n
        cpx #8
        bcs @res
        ldy #0                  ; room in the packs for one more?
        ldx #0
@l:     tya
        lsr a
        lsr a
        lsr a
        cmp S_NPC
        bcs @c
        lda S_PACK,y
        bne @f
        inx
@f:     iny
        bne @l
@c:     lda #3
        cpx bs_n
        beq @res
        bcc @res
        ldx bs_n
        lda t1
        sta bs_it,x
        inc bs_n
        lda bs_tot
        clc
        adc num
        sta bs_tot
        lda bs_tot+1
        adc num+1
        sta bs_tot+1
        lda #1
@res:   jmp shopres

bs_buy: lda bs_tot
        sta mr
        lda bs_tot+1
        sta mr+1
        jsr pay_ui              ; (1 paid, 0 not, 2 no change)
        cmp #1
        bne @e
@g:     dec bs_n                ; paid: everything in the basket to the party
        bmi @e1
        ldx bs_n
        lda bs_it,x
        jsr giveitem
        jmp @g
@e1:    lda #1
@e:     pha
        jsr bs_empty
        pla
        jmp shopres

bs_empty:
        lda #0
        sta bs_n
        sta bs_tot
        sta bs_tot+1
        clc
        rts
