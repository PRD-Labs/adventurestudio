; ============================================================================
;  paying (an overlay: kept under the I/O chips, copied to OVL when needed)
; ============================================================================
; The player counts out what to hand over: L a sovereign, S a shilling, D a penny, N a £1
; note, F a £5 note; shifted, the same takes one back; 1-6 someone else pays (what has been
; counted out is passed to them, so the party can pool its money); RETURN pays.
; Notes are looked at closely: a forged one is refused (and the party now knows it for one).
; The change comes from the shop's till - notes too if the shop takes them, and a dishonest
; shop may slip a forged note in - or, with no shop, from nowhere.  The bank changes money
; into notes or coins for a fee; it takes no forgeries and gives none.

        jmp pay_ui              ; OVL+0
        jmp shop_pay            ; OVL+3
        jmp bank_ui             ; OVL+6
        jmp basket              ; OVL+9

o_hand  = VARS+200              ; 5 x 16: handed over: £5 notes, £1 notes, sovereigns, s, d
o_have  = VARS+210              ; 5 x 16: what the payer has (forgeries they don't know of too)
o_g     = VARS+220              ; 5 x 16: change / money paid out, the same way
o_gf    = VARS+230              ; 2: forged £5, £1 notes in it
o_who   = VARS+232
o_mode  = VARS+233              ; 0 paying, 1 the bank
o_v     = VARS+234              ; 2: the value handed over (pence)
o_k     = VARS+236
o_acc   = VARS+237              ; takes notes
o_dis   = VARS+238              ; dishonest %
o_inf   = VARS+239              ; 1: no till (the money is always there)
o_notes = VARS+240              ; 1: notes may be paid out
o_amt   = VARS+241              ; 2: to pay out (pence)
o_t     = VARS+243              ; 8
o_spot  = VARS+251              ; % chance of spotting each forged note
o_pf    = VARS+252              ; 2: forged £1, £5 notes that passed for genuine

; ---- paying mr pence -> A 1 paid, 0 not --------------------------------------
pay_ui:
        lda #0
        sta o_mode
pu_go:  jsr shopinfo
        lda #0
        sta o_who
pu_who: ldx #9                  ; nothing handed over yet
        lda #0
@z:     sta o_hand,x
        dex
        bpl @z
        jsr gethave
pu_draw:
        jsr drawpay
pu_key: jsr getkey
        cmp #13
        beq pu_ret
        cmp #'X'
        bne @n
        ldx o_mode              ; (the bank's second step: X takes it all as coins)
        cpx #2
        beq pu_ret
        jsr cleartext
        lda #0
        rts
@n:     sec
        sbc #'1'
        cmp S_NPC
        bcs @coin
        cmp o_who
        beq pu_key
        ldx o_mode              ; (the bank's second step: who takes it)
        cpx #2
        beq @to
        jsr passhand            ; what's counted out goes with them: the party pools its money
        lda o_t
@to:    sta o_who
        jsr gethave
        jmp pu_draw
@coin:  adc #'1'-1          ; (C set: +1) back to the key
        sta o_t
        and #$7f
        ldx #4
@f:     cmp keytab,x
        beq @kf
        dex
        bpl @f
        bmi pu_key
@kf:    txa
        asl a
        tax
        stx o_k
        lda o_t
        bmi @take
        cpx #4                  ; a note: does the shop take them?
        bcs @have
        lda o_acc
        bne @have
        lda #<txt_nonotes
        ldx #>txt_nonotes
        jsr menumsg
        jmp pu_draw
@have:  lda o_mode              ; (the bank has as many as it's asked for)
        cmp #2
        beq @inc
        lda o_hand,x            ; has more of them?
        cmp o_have,x
        lda o_hand+1,x
        sbc o_have+1,x
        bcs pu_key
@inc:   inc o_hand,x
        bne @v
        inc o_hand+1,x
@v:     jsr hvalm               ; too much to count (or to take)?
        bcc pu_draw
        ldx o_k
@take:  lda o_hand,x
        ora o_hand+1,x
        beq pu_key
        lda o_hand,x
        bne @t
        dec o_hand+1,x
@t:     dec o_hand,x
        jmp pu_draw

pu_ret: jsr hval
        lda o_mode
        cmp #2
        bne @pay
        jmp bk_give
@pay:   lda o_v                 ; enough?
        cmp mr
        lda o_v+1
        sbc mr+1
        bcs @en
        lda #<txt_notenough
        ldx #>txt_notenough
        jsr menumsg
        jmp pu_draw
@en:    lda o_v
        ora o_v+1
        beq pu_key
        jsr forgecheck
        bcc @gen
        jsr gethave
        jmp pu_draw
@gen:   lda o_mode
        bne bk_ret
        lda o_acc               ; the change (notes too if the shop takes them)
        jsr mkchg
        bcs @short
        lda o_g                 ; notes in the change?  the party may want coins
        ora o_g+2               ; (a till holds at most 255 of each)
        beq @ok
        lda #<txt_cnotes
        ldx #>txt_cnotes
        jsr ask_yn
        bcc @ok
        jsr coin4coin           ; coins only, please - and then the shop wants coin too
        bcs @back
        lda #0
        jsr mkchg
        bcc @ok
        lda #<txt_nocoin        ; there aren't the coins: notes after all, lose it, or back
        ldx #>txt_nocoin
        jsr menuline
@k:     jsr getkey
        cmp #'L'
        beq @keep
        cmp #'X'
        beq @back
        cmp #'N'
        bne @k
        lda o_acc
        jsr mkchg
        jmp @ok
@short: jsr shortask            ; the shop can't make change: pay anyway, and lose it?
        bcc @keep
@back:  jsr unpass              ; (no: count again)
        jmp pu_draw
@ok:    jsr takehand
        jsr givechange
        jsr cleartext
        jmp showchange          ; (says the change, if any; A = 1)
@done:  jsr cleartext
        lda #1
        rts
@keep:  jsr takehand            ; all of it goes in the till: no change
        jmp @done

; ---- the bank ----------------------------------------------------------------
bank_ui:
        lda #1
        sta o_mode
        lda #0
        sta mr
        sta mr+1
        sta S_SHOP
        dec S_SHOP              ; (255: no till)
        jmp pu_go
bk_ret: lda o_v                 ; handed in: its value less the fee (S_FEE pence a pound)
        sta num
        lda o_v+1
        sta num+1
        lda #240
        jsr div8
        lda S_FEE
        jsr m16
        lda o_v
        sec
        sbc num
        sta mr
        lda o_v+1
        sbc num+1
        sta mr+1
        bcc @few
        ora mr
        bne @go
@few:   lda #<txt_toolittle
        ldx #>txt_toolittle
        jsr menumsg
        jmp pu_draw
@go:    jsr takehand            ; the bank has it now (no till: the bank's money has no end)
        lda #2                  ; the second step: take mr pence back in whatever the player picks
        sta o_mode
        jmp pu_who

; the bank's second step done: what was picked, and the rest (if any) in coins
bk_give:
        lda mr
        sec
        sbc o_v
        sta o_amt
        lda mr+1
        sbc o_v+1
        sta o_amt+1
        lda #0
        sta o_notes
        jsr mkchange            ; (the rest, as coins, in o_g)
        ldx #0
@a:     lda o_g,x               ; + what was picked
        clc
        adc o_hand,x
        sta o_g,x
        lda o_g+1,x
        adc o_hand+1,x
        sta o_g+1,x
        inx
        inx
        cpx #10
        bne @a
        jsr givechange
        jsr cleartext
        jmp bank_ui             ; (round again: X leaves)

; ---- a shop pays the party mr pence (they sold it something) -> A 1, 2 it can't ----
shop_pay:
        jsr shopinfo
        jsr best_carrier
        stx o_who
        jsr sellpay             ; (GAME7: the party may refuse notes) -> C set: A 2 or 3
        bcc @ok
        rts
@ok:    jsr givechange
        lda #1
        rts

; ---- the shop: does it take notes, is it honest? ------------------------------
shopinfo:
        lda #1
        sta o_acc
        sta o_inf
        lda #100
        sta o_spot
        bit TVTYPE              ; (pay day: $80 + the hireling's eye for a forged note, %)
        bpl @ey
        lda TVTYPE
        and #$7f
        sta o_spot
@ey:    lda #0
        sta o_dis
        lda S_SHOP
        cmp #255
        beq @r
        asl a
        asl a
        asl a
        clc
        adc #<SHOPT
        sta p1
        lda #>SHOPT
        sta p1+1
        lda #<o_t
        sta p2
        lda #>o_t
        sta p2+1
        lda #8
        sta num
        lda #0
        sta num+1
        sta o_inf
        jsr iocopy
        lda o_t+6               ; takes notes | spots % << 1
        lsr a
        sta o_spot
        lda #0
        rol a
        sta o_acc
        lda o_t+7
        sta o_dis
@r:     rts

; what o_who has -> o_have
gethave:
        ldx o_who
        jsr pursey
        lda S_NOTES+1,y         ; £5 notes as they look
        clc
        adc S_NOTES+3,y
        sta o_have
        lda #0
        rol a
        sta o_have+1
        lda S_NOTES,y           ; £1 notes
        clc
        adc S_NOTES+2,y
        sta o_have+2
        lda #0
        rol a
        sta o_have+3
        ldx #0
@c:     lda S_PURSE,y
        sta o_have+4,x
        iny
        inx
        cpx #6
        bne @c
        rts

; the value handed over -> o_v (C set if it is more than 65535 pence)
hval:   lda o_hand              ; pounds: £5 notes * 5 + £1 notes + sovereigns
        sta num
        lda o_hand+1
        sta num+1
        lda #5
        jsr m16
        bcs @r
        ldx #2
@p:     lda num
        clc
        adc o_hand,x
        sta num
        lda num+1
        adc o_hand+1,x
        sta num+1
        bcs @r
        inx
        inx
        cpx #6
        bne @p
        lda #240
        jsr m16
        bcs @r
        lda num
        sta o_v
        lda num+1
        sta o_v+1
        lda o_hand+6            ; + shillings * 12
        sta num
        lda o_hand+7
        sta num+1
        lda #12
        jsr m16
        bcs @r
        lda num
        clc
        adc o_hand+8            ; + pence
        sta num
        lda num+1
        adc o_hand+9
        sta num+1
        bcs @r
        lda num
        clc
        adc o_v
        sta o_v
        lda num+1
        adc o_v+1
        sta o_v+1
@r:     rts

; the notes handed over looked at: each a forgery as likely as the payer's notes are forged.
; Forgeries found: refused, now known for what they are -> C set
forgecheck:
        lda #0
        sta o_t+4               ; any found
        sta o_pf
        sta o_pf+1
        ldx #1                  ; kind 1 (£5 notes), then 0 (£1)
@kind:  stx o_t+6
        txa                     ; handed over: o_hand + (1 - kind) * 2
        eor #1
        asl a
        sta o_t+7
        tax
        lda o_hand,x
        sta o_t                 ; to look at
        ldx o_who
        jsr pursey
        tya
        clc
        adc o_t+6
        tay
        sty o_t+5
        lda S_NOTES,y           ; genuine
        sta o_t+2
        lda S_NOTES+2,y         ; forged, not known
        sta o_t+3
        lda #0
        sta o_t+1               ; forged among those handed over
@one:   lda o_t
        beq @next
        dec o_t
        lda o_t+3
        beq @next
        clc
        adc o_t+2
        bcc @a
        lda #255
@a:     jsr rnd_n
        cmp o_t+3
        bcs @good
        dec o_t+3
        lda #100                ; a forgery: spotted?
        jsr rnd_n
        cmp o_spot
        bcs @pass
        inc o_t+1
        jmp @one
@pass:  ldx o_t+6
        inc o_pf,x
        jmp @one
@good:  dec o_t+2
        jmp @one
@next:  ldx o_t+6               ; passed for genuine: they go as genuine notes
        lda o_pf,x
        ldx #1
        jsr pfmove
        lda o_t+1
        beq @nk
        sta o_t+4
        ldy o_t+5               ; known for forgeries now, and given back
        lda S_NOTES+2,y
        sec
        sbc o_t+1
        sta S_NOTES+2,y
        lda S_NOTES+4,y
        clc
        adc o_t+1
        sta S_NOTES+4,y
        ldx o_t+7
        lda o_hand,x
        sec
        sbc o_t+1
        sta o_hand,x
@nk:    ldx o_t+6
        dex
        bpl @kind
        lda o_t+4
        beq @ok
        lda S_REP               ; passing false coin: the party's name suffers
        cmp #2
        bcc @rp
        dec S_REP
@rp:    jsr unpass
        lda #<txt_forged
        ldx #>txt_forged
        jsr menumsg
        sec
        rts
@ok:    clc
        rts

txt_short:  .scr "NO CHANGE. LOSE "
        .byte $ff
txt_shortq: .scr "? Y/N"
        .byte $ff
txt_cnotes: .scr "CHANGE IN NOTES? Y/N"
        .byte $ff
txt_nocoin: .scr "NO COINS. N:NOTES L:LOSE X:BACK"
        .byte $ff

; o_amt in notes (if o_notes) and coins, from the till (or from nowhere) -> o_g, o_gf;
; C set if it can't be done
mkchange:
        ldx #11
        lda #0
@z:     sta o_g,x
        dex
        bpl @z
        ldx #0
@k:     stx o_k
@l:     ldx o_k
        lda o_amt+1             ; still owed at least one of these?
        cmp vhi,x
        bne @c1
        lda o_amt
        cmp vlo,x
@c1:    bcc @next
        cpx #4
        bcs @coin
        lda o_notes
        beq @next
        lda o_dis               ; a dishonest shop's forged note?
        beq @coin
        lda #100
        jsr rnd_n
        cmp o_dis
        bcs @coin
        lda o_k
        lsr a
        tax
        inc o_gf,x
        bne @sub
@coin:  lda o_inf
        bne @take
        jsr tillcnt             ; num = the till's
        ldx o_k
        lda num
        cmp o_g,x
        bne @take
        lda num+1
        cmp o_g+1,x
        beq @next
@take:  ldx o_k
        inc o_g,x
        bne @sub
        inc o_g+1,x
@sub:   ldx o_k
        lda o_amt
        sec
        sbc vlo,x
        sta o_amt
        lda o_amt+1
        sbc vhi,x
        sta o_amt+1
        jmp @l
@next:  ldx o_k
        inx
        inx
        cpx #10
        bne @k
        lda o_amt
        ora o_amt+1
        cmp #1                  ; C set if any is left
        rts

; the till's count of kind o_k (0 £5 notes, 2 £1 notes, 4.. coins) -> num
tillcnt:
        lda #0
        sta num+1
        ldx o_k
        cpx #4
        bcs @c
        lda S_SHOP              ; notes: S_TNOTE + shop*2 + (1 for £5)
        asl a
        tay
        cpx #0
        bne @one
        iny
@one:   lda S_TNOTE,y
        sta num
        rts
@c:     jsr tilly
        tya
        clc
        adc o_k
        sec
        sbc #4
        tay
        lda S_TILL,y
        sta num
        lda S_TILL+1,y
        sta num+1
        rts

; the payer hands o_hand over (into the till, if there is one)
takehand:                       ; o_hand from the payer (into the till, if there is one):
        ldx #11                 ; givechange with the amounts negated, o_g kept on the stack
@s:     lda o_g,x
        pha
        dex
        bpl @s
        ldx #0
@n:     lda #0
        sec
        sbc o_hand,x
        sta o_g,x
        lda #0
        sbc o_hand+1,x
        sta o_g+1,x
        inx
        inx
        cpx #10
        bne @n
        lda #0
        sta o_gf
        sta o_gf+1
        jsr givechange
        ldx #0
@r:     pla
        sta o_g,x
        inx
        cpx #12
        bne @r
        rts

; o_g and o_gf to the payer (out of the till, if there is one)
givechange:
        ldx o_who
        jsr pursey
        lda S_NOTES+1,y
        clc
        adc o_g
        sta S_NOTES+1,y
        lda S_NOTES,y
        clc
        adc o_g+2
        sta S_NOTES,y
        lda S_NOTES+3,y
        clc
        adc o_gf
        sta S_NOTES+3,y
        lda S_NOTES+2,y
        clc
        adc o_gf+1
        sta S_NOTES+2,y
        ldx #0
@c:     lda S_PURSE,y
        clc
        adc o_g+4,x
        sta S_PURSE,y
        lda S_PURSE+1,y
        adc o_g+5,x
        sta S_PURSE+1,y
        iny
        iny
        inx
        inx
        cpx #6
        bne @c
        lda o_inf
        bne @r
        lda S_SHOP
        asl a
        tay
        lda S_TNOTE,y
        sec
        sbc o_g+2
        sta S_TNOTE,y
        lda S_TNOTE+1,y
        sec
        sbc o_g
        sta S_TNOTE+1,y
        jsr tilly
        ldx #0
@t:     lda S_TILL,y
        sec
        sbc o_g+4,x
        sta S_TILL,y
        lda S_TILL+1,y
        sbc o_g+5,x
        sta S_TILL+1,y
        iny
        iny
        inx
        inx
        cpx #6
        bne @t
@r:     ldx o_who
        jmp charload
txt_taking: .scr "TAKING "
        .byte $ff
