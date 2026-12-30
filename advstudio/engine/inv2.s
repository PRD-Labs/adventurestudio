; ---- the inventory's commands (the seventh part, at $cb00: file GAME7) --------------
; T trade, D drop, R ready: wear a thing from the pack (what was worn goes into the pack in its
; place), or take off what is worn (into the pack).  What is worn (W A S) is what counts.

trade:
        jsr pickthing
        bcs @back
        jsr menuat
        jsr putsi
        .word txt_towhom
        jsr getkey
        sec
        sbc #$31
        cmp S_NPC
        bcs @back
        cmp vsel
        beq @back
        sta vto
        lda vslot               ; a food keeps what's left of it
        cmp #8
        bcs @w
        ldx vsel
        jsr packy
        tya
        clc
        adc vslot
        tay
        lda S_USES,y
        sta puses
@w:     lda vsel                ; a spellbook keeps what it holds
        sta bkfrom
        ldx vto
        lda vitem
        jsr pack_add
        ldy #255
        sty bkfrom
        bcs @full
        jsr clearthing
        ldx vsel
        jsr charstats
@back:  jmp viewitems
@full:  jsr clearmenu
        jsr menumsgi
        .word txt_noroom
        jmp viewitems

drop:
        jsr pickthing
        bcs @back
        jsr menuat
        jsr putsi
        .word txt_dropit
        jsr getkey
        cmp #$59                ; Y
        bne @back
        jsr clearthing
        ldx vsel
        jsr charstats
@back:  jmp viewitems

; wear a thing from the pack (what was worn goes into the pack in its place)
ready:
        jsr pickthing
        bcs @back
        lda vslot
        cmp #8
        bcs @off                ; worn: take it off, into the pack
        lda vitem
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        beq @cant
        cmp #4
        bcs @cant               ; things, keys, hidden: not worn
        clc
        adc #C_WEAP-1
        sta vto                 ; the worn slot
        ldy #I_CLASS
        lda (p1),y
        sta mk
        ldx vsel
        jsr charptr
        ldy #C_CLASS
        lda (p5),y
        tay
        lda bits,y
        and mk
        beq @cant
        ldy vto                 ; swap
        lda (p5),y
        pha
        lda vitem
        sta (p5),y
        ldx vsel
        jsr packy
        tya
        clc
        adc vslot
        tay
        pla
        sta S_PACK,y
        ldx vsel
        jsr charstats
@back:  jmp viewitems
@cant:  jsr menumsgi
        .word txt_cantuse
        jmp viewitems
@off:   ldx vsel                ; (a free place in the pack?)
        lda vitem
        jsr pack_add
        bcs @full
        jsr clearthing
        ldx vsel
        jsr charstats
        jmp viewitems
@full:  jsr menumsgi
        .word txt_noroom
        jmp viewitems


; ---- a shop pays the party mr pence for something they sell (called by the paying overlay):
; it pays in notes first, if it takes them; the party may want coin.  -> C clear: o_g made up;
; C set: A 2 the shop hasn't the money, 3 the party kept it (no notes, no coins)
sellpay:
        lda o_acc
        jsr @try
        bcs @no
        lda o_g                 ; notes in it?
        ora o_g+2
        beq @ok
        lda #<txt_pnotes
        ldx #>txt_pnotes
        jsr ask_yn
        bcc @ok
        lda #0                  ; coin, please
        jsr @try
        bcc @ok
        lda #<txt_pnocoin
        ldx #>txt_pnocoin
        jsr menuline
@k:     jsr getkey
        cmp #'X'
        beq @keep
        cmp #'N'
        bne @k
        lda o_acc
        jsr @try
@ok:    clc
        rts
@no:    lda #2
        sec
        rts
@keep:  lda #3
        sec
        rts
@try:   sta o_notes             ; mr pence, notes too if A is 1
        lda mr
        sta o_amt
        lda mr+1
        sta o_amt+1
        jmp mkchange

txt_pnotes: .scr "PAID IN NOTES? Y/N"
        .byte $ff
txt_pnocoin:.scr "NO COINS. N:NOTES X:KEEP IT"
        .byte $ff

; ---- shooting (combat: R) --------------------------------------------------------------
; The current combatant shoots with their worn weapon, if it has a range (a bow, a crossbow, a
; sling): aim at a monster within range; a weapon that needs ammunition takes one shot from
; the first of it in their pack with shots left (the last shot: it's gone).  The shot is an
; attack with the weapon's own dice.  -> C clear: shot (the turn is over); C set: not

shoot:
        ldx cb_cur
        lda cb_ref,x
        sta sh_ch
        tax
        jsr charptr
        ldy #C_WEAP
        lda (p5),y
        beq @nob
        sta sh_wp
        jsr itemptr
        ldy #I_RANGE
        lda (p1),y
        beq @nob
        sta sh_rng
        ldy #I_AMMO
        lda (p1),y
        sta sh_am
        beq @aim                ; (a sling: stones lie everywhere)
        ldx sh_ch
        jsr packy
        lda #PACKN
        sta sh_k
@f:     lda S_PACK,y
        cmp sh_am
        bne @fn
        lda S_USES,y
        bne @got
@fn:    iny
        dec sh_k
        bne @f
        lda #<txt_noammo
        ldx #>txt_noammo
        jmp @say
@nob:   lda #<txt_nobow
        ldx #>txt_nobow
@say:   jsr menumsg
        sec
        rts
@got:   sty sh_slot
@aim:   ldx cb_cur
        lda cb_x,x
        sta mg_tx
        lda cb_y,x
        sta mg_ty
        jsr aim
        bcc @in
        rts
@in:    ldx cb_cur              ; within range? (the farther of across and down)
        lda cb_x,x
        sec
        sbc mg_tx
        bcs @p1
        eor #$ff
        adc #1
@p1:    cmp sh_rng
        beq @dy
        bcs @far
@dy:    lda cb_y,x
        sec
        sbc mg_ty
        bcs @p2
        eor #$ff
        adc #1
@p2:    cmp sh_rng
        beq @ok
        bcc @ok
@far:   lda #<txt_far
        ldx #>txt_far
        jmp @say
@ok:    lda mg_tx               ; a monster there?
        sta t1
        lda mg_ty
        sta t2
        jsr occupant
        bcs @bad
        beq @bad
        tax
        dex
        lda cb_kind,x
        bne @mon
@bad:   lda #<txt_notarget
        ldx #>txt_notarget
        jmp @say
@mon:   stx sh_t
        lda sh_am               ; a shot used
        beq @fire
        ldy sh_slot
        lda S_USES,y
        sec
        sbc #1
        sta S_USES,y
        bne @fire
        lda #0                  ; (the last: gone)
        sta S_PACK,y
        ldx sh_ch
        jsr charload
@fire:  ldx cb_cur              ; the weapon's own dice for the shot
        lda cb_dn,x
        pha
        lda cb_ds,x
        pha
        lda cb_dp,x
        pha
        lda sh_wp
        jsr itemptr
        ldx cb_cur
        ldy #I_DMGN
        lda (p1),y
        sta cb_dn,x
        iny
        lda (p1),y
        sta cb_ds,x
        iny
        lda (p1),y
        sta cb_dp,x
        ldy sh_t
        jsr attack
        ldx cb_cur
        pla
        sta cb_dp,x
        pla
        sta cb_ds,x
        pla
        sta cb_dn,x
        clc
        rts

txt_nobow:  .scr "NO BOW OR SLING IN HAND."
        .byte $ff
txt_noammo: .scr "NOTHING LEFT TO SHOOT."
        .byte $ff
sh_ch:  .byte 0                  ; (the shot's own workspace)
sh_wp:  .byte 0
sh_rng: .byte 0
sh_am:  .byte 0
sh_slot:.byte 0
sh_t:   .byte 0
sh_k:   .byte 0

; ---- a monster shoots (its turn; not next to anyone) ----------------------------------------
; It shoots if its record has a range, it has shots left this fight and the nearest of the
; party (target) is within range: an attack with its shot's dice.  -> C clear shot; C set not
mshots: .fill 16, 0             ; shots left this fight, by combatant (255: no end)

mon_shoot:
        ldx cb_cur
        lda mshots,x
        beq @no
        lda cb_ref,x            ; its record
        ldx #32
        jsr mul8
        lda num
        clc
        adc MP_MON
        sta p6
        lda num+1
        adc MP_MON+1
        sta p6+1
        ldy #M_RANGE
        lda (p6),y
        beq @no
        sta sh_rng
        ldx cb_cur              ; in range? (the farther of across and down)
        ldy target
        lda cb_x,x
        sec
        sbc cb_x,y
        bcs @p1
        eor #$ff
        adc #1
@p1:    cmp sh_rng
        beq @dy
        bcs @no
@dy:    lda cb_y,x
        sec
        sbc cb_y,y
        bcs @p2
        eor #$ff
        adc #1
@p2:    cmp sh_rng
        beq @go
        bcs @no
@go:    lda mshots,x            ; a shot used
        cmp #255
        beq @f
        dec mshots,x
@f:     lda cb_dn,x             ; the shot's dice for this attack
        pha
        lda cb_ds,x
        pha
        lda cb_dp,x
        pha
        ldy #M_SDN
        lda (p6),y
        sta cb_dn,x
        iny
        lda (p6),y
        sta cb_ds,x
        iny
        lda (p6),y
        sta cb_dp,x
        ldy target
        jsr attack
        ldx cb_cur
        pla
        sta cb_dp,x
        pla
        sta cb_ds,x
        pla
        sta cb_dn,x
        clc
        rts
@no:    sec
        rts

; ---- experience and levels (no cap: characters may come from other adventures) ------------
; Experience is 3 bytes: C_XPLO, C_XPHI and the spare byte of their load (S_LOAD+4n+3).
; Y = the offset of character t10's third byte
xptop:  lda t10
        asl a
        asl a
        tay
        rts

; raise the level of character t10 (at p5) while their experience allows (level 255 at most).
; Level n to n+1 needs xpneed(n) x 256 up to 10; after that 57344 + 8192 more for each level.
levelup:
        ldy #C_LEVEL
        lda (p5),y
        cmp #255
        bcs @e
        cmp #10
        bcs @big
        tax
        lda xpneed,x
        sta t11
        lda #0
        sta t12
        beq @cmp
@big:   sec                     ; 224 + (level - 9) x 32  (in 256s)
        sbc #9
        sta t11
        lda #0
        sta t12
        ldx #5
@x:     asl t11
        rol t12
        dex
        bne @x
        lda t11
        clc
        adc #224
        sta t11
        bcc @cmp
        inc t12
@cmp:   jsr xptop               ; experience / 256 = third byte, C_XPHI
        ldx S_LOAD+3,y
        ldy #C_XPHI
        lda (p5),y
        cmp t11
        txa
        sbc t12
        bcc @e
        ldy #C_LEVEL
        lda (p5),y
        clc
        adc #1
        sta (p5),y
        ldy #C_CLASS            ; hit points: a roll of the class die
        lda (p5),y
        tax
        lda hitdie,x
        sta ds
        lda #1
        sta dn
        lda #0
        sta dp
        jsr dice
        ldy #C_HPMAX
        lda (p5),y
        clc
        adc res
        bcc @h
        lda #255
@h:     sta (p5),y
        ldy #C_TOHIT
        lda (p5),y
        cmp #2
        bcc levelup
        sec
        sbc #1
        sta (p5),y
        jmp levelup
@e:     rts

; the experience of character vsel (at p5): up to 65535 as it is, above that in thousands (K)
putxp:  lda vsel
        sta t10
        jsr xptop
        lda S_LOAD+3,y
        bne @k
        ldy #C_XPLO
        lda (p5),y
        sta num
        iny
        lda (p5),y
        sta num+1
        jmp putnum
@k:     sta num+1               ; / 1024: top x 64 + high / 4
        ldy #C_XPHI
        lda (p5),y
        lsr num+1
        ror a
        lsr num+1
        ror a
        sta num
        jsr putnum
        lda #11                 ; K
        jmp putc

; ---- if someone is a thief: someone standing in the party is of class A (0-3) ----
op_isclass:
        jsr fetch
        sta t9
        ldx #0
@l:     cpx S_NPC
        bcs @no
        jsr charstat
        bne @n
        ldy #C_CLASS
        lda (p5),y
        cmp t9
        beq @y
@n:     inx
        bne @l
@no:    jmp setreg0
@y:     jmp setreg1


; ---- paying: tell the player the change they were given (o_g, o_gf), then A = 1 (paid) ----
showchange:
        lda o_g                 ; pounds: £5 notes (genuine or not) x 5 ...
        clc
        adc o_gf
        jsr setnum8
        lda #5
        jsr m16
        lda num                 ; ... + forged £1 notes (one byte) ...
        clc
        adc o_gf+1
        sta num
        bcc @k
        inc num+1
@k:     ldx #2                  ; ... + £1 notes + sovereigns
        jsr @add
        ldx #4
        jsr @add
        lda num
        sta tP
        lda num+1
        sta tP+1
        ldx #3                  ; shillings, pence
@c:     lda o_g+6,x
        sta tS,x
        dex
        bpl @c
        jsr normalise
        lda tP
        ora tP+1
        ora tS
        ora tD
        beq @r
        jsr sayi
        .word txt_chg
        jsr putmoney
@r:     lda #1
        rts
@add:   lda num
        clc
        adc o_g,x
        sta num
        lda num+1
        adc o_g+1,x
        sta num+1
pd_rts: rts

; each step: wages due? (the counter days at the adventure's pay day: the studio puts it in pd_imm,
; and turns the call into a BIT when the adventure has no hirelings) -> the overlay's payday
paychk: lda S_VARS+59
        cmp #7
pd_imm  = *-1
        bcc pd_rts
        lda #9                  ; (the second overlay's payday)
        jmp tav2run

; the rumour's text, with its number put in (op_rumour, in GAME5)
rumtext:
        ldx #0
@c:     jsr fetch
        cmp #$fc
        bne @p
        ldy #0
@d:     lda (p3),y
        bmi @z
        sta msgbuf,x
        inx
@z:     iny
        cpy #3
        bne @d
        beq @c
@p:     sta msgbuf,x
        inx
        cmp #$ff
        bne @c
        jmp sayw_out

