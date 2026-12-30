; ============================================================================
;  Shops buying from the party, and the pawnbroker (in the tavern overlay, TAV: op_sellmode)
;  op: n, then n x (item, price in pence) - what the shop buys.  The screen lists what the
;  party carries of those (up to 8), lettered, at the shop's price; a letter sells it (the
;  till pays, as trade sell), X or RETURN goes back to the shop.
;  op: 0, which, buy %, sell % - pawnbroker 0-5: buys anything from the packs at buy % of its
;  worth, and sells what is on his shelf (16 places) at sell %.  A full shelf passes its
;  oldest thing on.  The shelves (6 x 16) are the file PW+the adventure's id on the drive (the
;  studio's PAWNS until the first sale), loaded and written back round each visit; a saved
;  game keeps its own copy (part P), put back when it is loaded - nothing is sold twice.
; ============================================================================
se_n    = $b160                 ; how many on the list
se_it   = $b161                 ; 8 items
se_lo   = $b169                 ; 8 prices
se_hi   = $b171
se_k    = $b179
se_sl   = $b17a                 ; 8: where each is on the shelf
pw_b    = $b182                 ; the pawnbroker: buys at this %,
pw_s    = $b183                 ;   sells at this %
pw_m    = $b184                 ;   0 his shelf, 1 the party's packs
pw_pg   = $b185                 ;   his shelf's page: 16 x which + 0 or 8
pw_k    = $b186                 ;   16 x which
PWBUF   = $b190                 ; the shelves: 6 x 16 (to $b1ef)
PWEND   = PWBUF+96
SHELF   = PWBUF

sellmode:
        jsr fetch               ; the shop's list: what the party has of it
        cmp #0
        bne @list
        jmp pawn                ; (0: the pawnbroker)
@list:  sta se_k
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
@shown: jsr clsayi
        .word txt_slh
        jsr selist
        bcs @r
        jsr menuat
        jsr putsi
        .word txt_slm
@key:   jsr getkey
        jsr pick
        bcs @r
        bmi @key
        jsr sellone             ; sell it
        bcs @shown
        ldx se_k                ; still got another? if not, off the list
        lda se_it,x
        jsr hasitem
        bcs @shown
        jsr drop1
        jmp @shown
@r:     rts

; the key in A: C set for X/RETURN; else N set if it isn't one of the letters; else X = which
pick:   cmp #13
        beq @x
        cmp #'X'
        beq @x
        sec
        sbc #'A'
        cmp se_n
        bcs @no
        tax
        stx se_k
        clc
        rts
@no:    lda #$ff
        clc
        rts
@x:     sec
        rts

; the party sells list item se_k (the till pays) -> C clear if sold
sellone:
        ldx se_k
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
        clc
        rts
@not:   cmp #2
        bne @kept
        jsr clsayi
        .word txt_slnm
        jsr getkey
@kept:  sec
        rts

; list item se_k off the list
drop1:  ldx se_k
@sh:    lda se_it+1,x
        sta se_it,x
        lda se_lo+1,x
        sta se_lo,x
        lda se_hi+1,x
        sta se_hi,x
        lda se_sl+1,x
        sta se_sl,x
        inx
        cpx #7
        bcc @sh
        dec se_n
        rts

; the list se_it/se_lo/se_hi (se_n of them) in the text window, lettered, with the prices;
; none: "nothing I buy", a key, and C set
selist: ldx #0
@ln:    cpx se_n
        beq @end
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
@end:   lda se_n
        bne @ok
        lda pw_m                ; (the pawnbroker's empty shelf: he still buys)
        cmp #2
        beq @ok
        jsr clsayi
        .word txt_slno
        jsr menuat
        jsr getkey
        sec
        rts
@ok:    clc
        rts

; ---- the pawnbroker ----
pawn:   jsr fetch
        asl a
        asl a
        asl a
        asl a
        sta pw_k
        sta pw_pg
        jsr fetch
        sta pw_b
        jsr fetch
        sta pw_s
        lda #0
        sta pw_m
        jsr pwload
@top:   lda #0
        sta se_n
        lda pw_m
        bne @packs
        ldx pw_pg               ; his shelf, a page of it
@sh:    lda SHELF,x
        beq @sn
        ldy se_n
        sta se_it,y
        txa
        sta se_sl,y
        lda pw_s
        jsr worth
        inc se_n
@sn:    inx
        txa
        and #7
        bne @sh
        lda #2                  ; (an empty page: listed as empty, not "nothing I buy")
        sta pw_m
        jsr clsayi
        .word txt_pws
        jsr selist
        lda #0
        sta pw_m
        jsr menuat
        jsr putsi
        .word txt_pwm
@k1:    jsr getkey
        cmp #'S'
        beq @tosell
        cmp #32
        beq @page
        jsr pick
        bcs @r
        bmi @k1
        jsr pack_room           ; buy it: room, then he's paid (the party counts it out)
        bcc @room
        jsr clsayi
        .word txt_pwrm
        jsr getkey
        jmp @top
@room:  ldx se_k
        lda se_lo,x
        sta mr
        lda se_hi,x
        sta mr+1
        jsr pay                 ; -> 1 paid
        cmp #1
        bne @t
        ldx se_k
        ldy se_sl,x
        lda #0
        sta SHELF,y
        lda se_it,x
        jsr giveitem
        jsr showgold
@t:     jmp @top
@page:  lda pw_pg
        eor #8
        sta pw_pg
        jmp @top
@tosell:inc pw_m
        jmp @top
@r:     jmp pwsave              ; (his shelf as it is now, back to the drive)
@packs: ldy #0                  ; what the party carries (each kind once), at his price
@p:     tya
        lsr a
        lsr a
        lsr a
        cmp S_NPC
        bcs @pl
        lda S_PACK,y
        beq @pn
        ldx se_n
@d:     dex
        bmi @new
        cmp se_it,x
        beq @pn
        bne @d
@new:   ldx se_n
        cpx #8
        bcs @pl
        sta se_it,x
        sty se_k
        lda pw_b
        jsr worth
        inc se_n
        ldy se_k
@pn:    iny
        cpy #6*PACKN
        bcc @p
@pl:    jsr clsayi
        .word txt_pwb
        jsr selist
        bcc @m2
        lda #0                  ; (nothing to sell: back to his shelf)
        sta pw_m
        jmp @top
@m2:    jsr menuat
        jsr putsi
        .word txt_pwm2
@k2:    jsr getkey
        cmp #'B'
        beq @tobuy
        jsr pick
        bcs @r
        bmi @k2
        jsr sellone
        bcs @t
        ldx se_k                ; onto his shelf: the first free place, or the oldest goes
        lda pw_k
        clc
        adc #16
        sta t3
        lda se_it,x
        ldy pw_k
@f:     ldx SHELF,y
        beq @put
        iny
        cpy t3
        bcc @f
        pha
        ldy pw_k
@mv:    lda SHELF+1,y
        sta SHELF,y
        iny
        tya
        and #15
        cmp #15
        bcc @mv
        pla
@put:   sta SHELF,y
        jmp @top
@tobuy: lda #0
        sta pw_m
        jmp @top

; list entry se_n's price: its item's worth (pence) x A % -> se_lo/se_hi  (X, Y kept)
worth:  sta t3
        txa
        pha
        tya
        pha
        ldx se_n
        lda se_it,x
        jsr itemptr
        ldy #18                 ; (the item's worth)
        lda (p1),y
        sta num
        iny
        lda (p1),y
        sta num+1
        lda #100                ; worth = 100 q + r:  q x % + r x % / 100
        jsr div8
        pha
        lda t3
        jsr m16
        lda num
        sta t4
        lda num+1
        sta t5
        pla
        sta num
        lda #0
        sta num+1
        lda t3
        jsr m16
        lda #100
        jsr div8
        ldx se_n
        lda num
        clc
        adc t4
        sta se_lo,x
        lda num+1
        adc t5
        sta se_hi,x
        bcc @k
        lda #$ff
        sta se_lo,x
        sta se_hi,x
@k:     pla
        tay
        pla
        tax
        rts

; the shelves: the drive's (or the studio's, before the first sale) -> PWBUF; and back
pwload: jsr pwname
        jsr ldat
        .word PWBUF
        bcc pwr
pwdef:  jsr ldfix
        .word n_pawns, PWBUF
pwr:    rts
pwsave: jsr pwname
        jsr setp1i
        .word PWBUF
        ldx #<PWEND
        ldy #>PWEND
        jmp savefile
pwname: lda #<n_pw
        ldx #>n_pw
        jsr gadv
        sty fnlen
        rts
n_pw:   .text "PW"
        .byte 0
n_pawns:.text "PAWNS"
        .byte 0

txt_slh:  .scr "WE BUY:"
        .byte $ff
txt_slm:  .scr "A-H:SELL X:DONE"
        .byte $ff
txt_slno: .scr "YOU HAVE NOTHING I BUY."
        .byte $ff
txt_slnm: .scr "THE TILL CAN'T PAY THAT."
        .byte $ff
txt_pws:  .scr "FOR SALE:"
        .byte $ff
txt_pwb:  .scr "I'LL GIVE YOU:"
        .byte $ff
txt_pwm:  .scr "A-H:BUY S:SELL SPACE:MORE X:DONE"
        .byte $ff
txt_pwm2: .scr "A-H:SELL B:BUY X:DONE"
        .byte $ff
txt_pwrm: .scr "NOBODY HAS ROOM TO CARRY IT."
        .byte $ff
