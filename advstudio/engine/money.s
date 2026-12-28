; ---- money: pounds, shillings and pence ---------------------------------------
; Every character carries coins of three kinds: pounds (sovereigns), shillings and pence,
; 12 pence to the shilling and 20 shillings to the pound, and bank notes (£1, £5; some may be
; forgeries).  Coins weigh by their value: £1 of coin weighs S_CW quarter-lb (1 lb to start
; with), a shilling a twentieth of that, a penny 1/240.  Notes weigh nothing.
; Each character also carries a pack of 8 things.  What a character carries (worn things, the
; pack and the coins) against what their strength allows (10 lb a point) sets their movement
; in combat.  Shops keep a till of coins; they give change and buy things only from it.

mt      = VARS+390
mP      = VARS+392              ; 2   amounts in coins
mS      = VARS+394              ; 2
mD      = VARS+396              ; 2
pP      = VARS+398              ; 2   coins to pay
pS      = VARS+400
pD      = VARS+402
mr      = VARS+404              ; 2   still to pay (pence)
chg     = VARS+406              ; change owed (pence, below 240)
cS      = VARS+407              ; 2   change in shillings
cD      = VARS+409              ; 2   change in pence
mx2     = VARS+411
mbest   = VARS+412
mfree   = VARS+413              ; 2
mres    = VARS+415
tP      = VARS+416              ; 2   party totals / normalised
tS      = VARS+418              ; 2
tD      = VARS+420              ; 2
wt      = VARS+422              ; 2   weight being added up
mcap    = VARS+424              ; 2
mitem   = VARS+426
mk      = VARS+427
wq      = VARS+96               ; 2   coins' weight in quarter-lb
mmul    = VARS+98
mmb     = VARS+99               ; 2
movf    = VARS+101

; Y = X * 6 (a character's purse)
pursey:
        txa
        asl a
        sta mt
        asl a
        clc
        adc mt
        tay
        rts

; Y = shop S_SHOP * 6 (its till)
tilly:
        lda S_SHOP
        asl a
        sta mt
        asl a
        clc
        adc mt
        tay
        rts

; party totals of each coin -> tP tS tD (16-bit, kept from overflowing)
party_sum:
        lda #0
        sta tP
        sta tP+1
        sta tS
        sta tS+1
        sta tD
        sta tD+1
        ldx #0
@c:     cpx S_NPC
        bcs @e
        jsr pursey
        lda S_PURSE,y
        clc
        adc tP
        sta tP
        lda S_PURSE+1,y
        adc tP+1
        sta tP+1
        jsr @cap1
        lda S_PURSE+2,y
        clc
        adc tS
        sta tS
        lda S_PURSE+3,y
        adc tS+1
        sta tS+1
        jsr @cap2
        lda S_PURSE+4,y
        clc
        adc tD
        sta tD
        lda S_PURSE+5,y
        adc tD+1
        sta tD+1
        jsr @cap3
        inx
        bne @c
@e:     rts

@cap1:  bcc @r
        lda #$ff
        sta tP
        sta tP+1
@r:     rts
@cap2:  bcc @r
        lda #$ff
        sta tS
        sta tS+1
        rts
@cap3:  bcc @r
        lda #$ff
        sta tD
        sta tD+1
        rts

; tP tS tD -> the same money in the fewest coins (tS < 20, tD < 12)
normalise:
        lda tD
        sta num
        lda tD+1
        sta num+1
        lda #12
        jsr div8
        sta tD
        lda #0
        sta tD+1
        lda num
        clc
        adc tS
        sta tS
        lda num+1
        adc tS+1
        sta tS+1
        lda tS
        sta num
        lda tS+1
        sta num+1
        lda #20
        jsr div8
        sta tS
        lda #0
        sta tS+1
        lda num
        clc
        adc tP
        sta tP
        lda num+1
        adc tP+1
        sta tP+1
        bcc @r
        lda #$ff
        sta tP
        sta tP+1
@r:     rts

; print the money tP tS tD (normalised) as  £12 7S 6D
putmoney:
        lda tP
        ora tP+1
        beq @s
        lda #28                 ; £
        jsr putc
        lda tP
        sta num
        lda tP+1
        sta num+1
        jsr putnum
        jsr putsp
@s:     lda tS
        beq @d
        jsr setnum8
        jsr putnum
        lda #19                 ; S
        jsr putc
        jsr putsp
@d:     lda tD
        bne @dd
        lda tP
        ora tP+1
        ora tS
        bne @r
@dd:    jsr setnum8
        jsr putnum
        lda #4                  ; D
        jsr putc
@r:     rts

; the party's money, normalised, compared with mP mS mD (normalised) -> A: 0 less, 1 same, 2 more
cmp_money:
        jsr party_value
        jsr normalise
        lda tP+1
        cmp mP+1
        bne @d
        lda tP
        cmp mP
        bne @d
        lda tS
        cmp mS
        bne @d
        lda tD
        cmp mD
        bne @d
        lda #1
        rts
@d:     bcc @lt
        lda #2
        rts
@lt:    lda #0
        rts

; ---- carrying ---------------------------------------------------------------
; Y = X * 4 (a character's load entry)
loady:
        txa
        asl a
        asl a
        tay
        rts

; X = character: their load (lb) and combat movement -> S_LOAD
charload:
        stx mx2
        lda #0
        sta wt
        sta wt+1
        jsr charptr
        ldy #C_WEAP             ; worn things
@w:     sty mk
        lda (p5),y
        jsr addweight
        ldy mk
        iny
        cpy #C_SHLD+1
        bne @w
        ldx mx2                 ; the pack
        jsr packy
        lda #PACKN
        sta mk
@p:     sty mt
        lda S_PACK,y
        jsr addweight
        ldy mt
        iny
        dec mk
        bne @p
        ldx mx2                 ; the coins, by their value
        jsr pursey
        lda #1
        jsr @coin
        lda #20
        jsr @coin
        lda #240
        jsr @coin
        lsr wq+1                ; quarter-lb -> lb
        ror wq
        lsr wq+1
        ror wq
        lda wq
        clc
        adc wt
        sta wt
        lda wq+1
        adc wt+1
        sta wt+1
        ; carrying capacity: 10 lb for each point of strength
        ldx mx2
        jsr charptr
        ldy #C_STR
        lda (p5),y
        ldx #10
        jsr mul8
        lda num
        sta mcap
        lda num+1
        sta mcap+1
        ldx mx2
        jsr loady
        lda wt
        sta S_LOAD,y
        lda wt+1
        sta S_LOAD+1,y
        ; movement: full up to a third of the capacity, 3/4 up to a half, 1/2 up to two
        ; thirds, 1/4 up to the capacity, 1 beyond
        ldy #C_MOVE
        lda (p5),y
        sta mk
        lda wt                  ; num = load * 3
        asl a
        sta num
        lda wt+1
        rol a
        sta num+1
        lda num
        clc
        adc wt
        sta num
        lda num+1
        adc wt+1
        sta num+1
        lda mcap+1              ; load*3 <= cap ?
        cmp num+1
        bne @c1
        lda mcap
        cmp num
@c1:    bcs @full
        lda wt                  ; load*2 <= cap ?
        asl a
        sta mt
        lda wt+1
        rol a
        cmp mcap+1
        bne @c2
        lda mt
        cmp mcap
        beq @tq
@c2:    bcc @tq
        lda mcap                ; load*3 <= cap*2 ?
        asl a
        sta mt
        lda mcap+1
        rol a
        cmp num+1
        bne @c3
        lda mt
        cmp num
@c3:    bcs @half
        lda wt+1                ; load <= cap ?
        cmp mcap+1
        bne @c4
        lda wt
        cmp mcap
        beq @quart
@c4:    bcc @quart
        lda #1
        bne @set
@full:  lda mk
        bne @set
@tq:    lda mk                  ; 3/4 (rounded down, at least 1)
        asl a
        clc
        adc mk
        lsr a
        lsr a
        bne @set
        lda #1
        bne @set
@half:  lda mk
        lsr a
        bne @set
        lda #1
        bne @set
@quart: lda mk
        lsr a
        lsr a
        bne @set
        lda #1
@set:   pha
        ldx mx2
        jsr loady
        pla
        sta S_LOAD+2,y
        ldx mx2
        rts
@coin:  ; coins at S_PURSE,y (16-bit): count * S_CW / A quarter-lb to wq (the first: wq =); y += 2
        sty mt
        sta mk
        lda S_PURSE,y
        sta num
        lda S_PURSE+1,y
        sta num+1
        lda S_CW
        jsr m16
        lda mk
        cmp #2
        bcc @w1
        jsr div8
        lda num
        clc
        adc wq
        sta num
        lda num+1
        adc wq+1
        sta num+1
@w1:    lda num
        sta wq
        lda num+1
        sta wq+1
        ldy mt
        iny
        iny
        rts

; weight of item A added to wt
addweight:
        beq @r
        jsr itemptr
        ldy #I_WT
        lda (p1),y
        clc
        adc wt
        sta wt
        bcc @r
        inc wt+1
@r:     rts

; Y = X * 8 (a character's pack)
packy:
        txa
        asl a
        asl a
        asl a
        tay
        rts

; everyone's load
allloads:
        ldx #0
@l:     cpx S_NPC
        bcs @e
        jsr charload
        inx
        bne @l
@e:     rts

; X = the living character who can best carry more (most capacity left), Z clear if any
best_carrier:
        lda #255
        sta mbest
        lda #0
        sta mfree
        sta mfree+1
        ldx #0
@c:     cpx S_NPC
        bcs @e
        stx mx2
        jsr charstat
        cmp #2                  ; the dead carry nothing
        bcs @n
        ldy #C_STR
        lda (p5),y
        ldx #10
        jsr mul8                ; num = capacity
        ldx mx2
        jsr loady
        lda num                 ; num = capacity - load (0 if over)
        sec
        sbc S_LOAD,y
        sta num
        lda num+1
        sbc S_LOAD+1,y
        sta num+1
        bcs @ok
        lda #0
        sta num
        sta num+1
@ok:    lda mbest
        cmp #255
        beq @take
        lda num+1
        cmp mfree+1
        bne @cmp
        lda num
        cmp mfree
@cmp:   bcc @n
        beq @n
@take:  lda mx2
        sta mbest
        lda num
        sta mfree
        lda num+1
        sta mfree+1
@n:     ldx mx2
        inx
        bne @c
@e:     ldx mbest
        cpx #255
        bne @r
        ldx #0
@r:     rts

; give the party coins mP mS mD (the one who can best carry them takes them)
give_coins:
        jsr best_carrier
        stx mx2
        jsr pursey
        lda mP
        clc
        adc S_PURSE,y
        sta S_PURSE,y
        lda mP+1
        adc S_PURSE+1,y
        sta S_PURSE+1,y
        jsr @cap
        lda mS
        clc
        adc S_PURSE+2,y
        sta S_PURSE+2,y
        lda mS+1
        adc S_PURSE+3,y
        sta S_PURSE+3,y
        iny
        iny
        jsr @cap
        dey
        dey
        lda mD
        clc
        adc S_PURSE+4,y
        sta S_PURSE+4,y
        lda mD+1
        adc S_PURSE+5,y
        sta S_PURSE+5,y
        iny
        iny
        iny
        iny
        jsr @cap
        ldx mx2
        jmp charload
@cap:   bcc @r
        lda #$ff
        sta S_PURSE,y
        sta S_PURSE+1,y
@r:     rts

; take pP pS pD coins from the party, whoever has them (pP.. are used up)
take_coins:
        ldx #0
@c:     cpx S_NPC
        bcs @e
        stx mx2
        jsr pursey
        lda #0
        jsr @one
        lda #2
        jsr @one
        lda #4
        jsr @one
        ldx mx2
        jsr charload
        ldx mx2
        inx
        bne @c
@e:     rts
@one:   ; coin kind A (0, 2, 4): take min(have, want)
        sta mk
        clc
        adc mt                  ; (mt = X*2 from pursey) -> purse offset of this coin
        adc mt
        adc mt
        tay
        ldx mk
        ; have < want ?
        lda S_PURSE+1,y
        cmp pP+1,x
        bne @d
        lda S_PURSE,y
        cmp pP,x
@d:     bcs @enough
        lda pP,x                ; take all they have
        sec
        sbc S_PURSE,y
        sta pP,x
        lda pP+1,x
        sbc S_PURSE+1,y
        sta pP+1,x
        lda #0
        sta S_PURSE,y
        sta S_PURSE+1,y
        jmp @x
@enough:
        lda S_PURSE,y
        sec
        sbc pP,x
        sta S_PURSE,y
        lda S_PURSE+1,y
        sbc pP+1,x
        sta S_PURSE+1,y
        lda #0
        sta pP,x
        sta pP+1,x
@x:     ldx mx2
        rts

