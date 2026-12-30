; ============================================================================
;  the event script machine (bytecode made by the studio's script compiler)
; ============================================================================

; fetch the next script byte -> A
; (the flags afterwards are those of the pointer, not of the byte: compare before branching)
fetch:
        ldy #0
        lda (spc),y
        inc spc
        bne @r
        inc spc+1
@r:     rts

fetch16:
        jsr fetch
        sta num
        jsr fetch
        sta num+1
        rts

script:
@next:  lda gameover
        bne @end
        jsr fetch
        cmp #NOPS
        bcs @end
        asl a
        tax
        lda optab,x
        sta @jmp+1
        lda optab+1,x
        sta @jmp+2
@jmp:   jsr $ffff
        bcc @next               ; carry set = end of the event
@end:   rts

NOPS = 62
optab:
        .word op_end, op_say, op_pause, op_clear, op_pic, op_menu, op_jmp, op_jz
        .word op_jnz, op_setf, op_clrf, op_testf, op_setv, op_addv, op_cmpv, op_goldp
        .word op_goldm, op_itemp, op_itemm, op_hasitem, op_tele, op_gomap, op_combat, op_damage
        .word op_heal, op_random, op_not, op_xp, op_block, op_rest, op_endgame, op_chance
        .word op_cmpgold, op_call, op_ret, op_setreg, op_till, op_shopsells, op_shopbuys
        .word op_feed, op_pass, op_hungry, op_cmphour, op_itemto, op_bank, op_notes, op_detect
        .word op_tavern, op_graveyard, op_raise, op_check, op_sayw, op_isclass, op_searched, op_heavy, op_move, op_light, op_ask, op_answer, op_rumour, op_basket, op_sellmode

op_end:
        sec
        rts

op_say:
        lda spc
        sta p2
        lda spc+1
        sta p2+1
        jsr say
        lda p2
        sta spc
        lda p2+1
        sta spc+1
        clc
        rts

op_pause:
        jsr pause
        clc
        rts

op_clear:
        jsr cleartext
        clc
        rts

op_pic:
        jsr fetch
        cmp #255
        bne @p
        jsr drawview
        clc
        rts
@p:     jsr showpic
        clc
        rts

op_menu:
        jsr fetch
        sta t1
        lda spc
        sta p2
        lda spc+1
        sta p2+1
        jsr menu
        sta reg
        sta S_VARS
        lda p2
        sta spc
        lda p2+1
        sta spc+1
        clc
        rts

op_jmp:
        jsr fetch16
jump:   lda num
        sta spc
        lda num+1
        sta spc+1
        clc
        rts

op_jz:
        jsr fetch16
        lda reg
        beq jump
        clc
        rts

op_jnz:
        jsr fetch16
        lda reg
        bne jump
        clc
        rts

op_setf:
        jsr fetch
        jsr setflag
        clc
        rts

op_clrf:
        jsr fetch
        jsr clrflag
        clc
        rts

op_testf:
        jsr fetch
        jsr testflag
        beq setreg0
setreg1:
        lda #1
        sta reg
        clc
        rts
setreg0:
        lda #0
        sta reg
        clc
        rts

op_setv:
        jsr fetch
        tax
        jsr fetch
        sta S_VARS,x
        clc
        rts

op_addv:
        jsr fetch
        tax
        jsr fetch               ; signed amount
        sta t1
        cmp #$80                ; (fetch leaves the flags of its pointer, so test the amount itself)
        bcs @neg
        lda t1
        clc
        adc S_VARS,x
        bcc @s
        lda #255
@s:     sta S_VARS,x
        clc
        rts
@neg:   lda S_VARS,x
        clc
        adc t1
        bcs @s
        lda #0
        beq @s

; compare: t1 = value, t2 = operand, op in A -> reg
compare:
        tax
        lda t1
        cmp t2
        php
        pla
        sta t3                  ; flags: C = t1 >= t2, Z = equal
        lda cmpjmp,x
        sta @j+1
        lda cmpjmp+8,x
        sta @j+2
        lda t3
        pha
        plp
@j:     jmp $ffff
cmpjmp: .byte <c_eq, <c_ne, <c_lt, <c_gt, <c_le, <c_ge, <c_eq, <c_eq
        .byte >c_eq, >c_ne, >c_lt, >c_gt, >c_le, >c_ge, >c_eq, >c_eq
c_eq:   beq sr1
        bne sr0
c_ne:   bne sr1
        beq sr0
c_lt:   bcc sr1
        bcs sr0
c_ge:   bcs sr1
        bcc sr0
c_gt:   beq sr0
        bcs sr1
        bcc sr0
c_le:   beq sr1
        bcc sr1
        bcs sr0

sr1:    jmp setreg1
sr0:    jmp setreg0

op_cmpv:
        jsr fetch
        tax
        lda S_VARS,x
        sta t1
        jsr fetch
        pha
        jsr fetch
        sta t2
        pla
        jmp compare

op_goldp:                       ; give coins: pounds, shillings, pence (16 bits each)
        ldx #0
@f:     stx mk
        jsr fetch16
        ldx mk
        lda num
        sta mP,x
        lda num+1
        sta mP+1,x
        inx
        inx
        cpx #6
        bne @f
        jsr give_coins
        jsr showgold
        clc
        rts

op_goldm:                       ; pay: pence (16 bits) -> if paid
        jsr fetch16
        lda num
        sta mr
        lda num+1
        sta mr+1
        lda S_SHOP              ; (paying outside a shop: change is no trouble)
        pha
        lda #255
        sta S_SHOP
        jsr pay
        tax
        pla
        sta S_SHOP
        txa
        cmp #1
        beq @ok
        lda #0
        sta S_VARS+61
        jmp setreg0
@ok:    sta S_VARS+61
        jsr showgold
        jmp setreg1

; the gold on the screen again (the print position is kept)
showgold:
        lda bmmode
        bne @r
        lda ccol
        pha
        lda crow
        pha
        lda tcol
        pha
        jsr status
        pla
        sta tcol
        pla
        tay
        pla
        tax
        jmp at
@r:     rts

op_feed:                        ; everyone has a good meal (no food used); 1: and no hunger
        jsr fetch
        tay
        ldx #5
@l:     lda #0
        sta S_FED,x
        tya
        beq @n
        lda #0
        sta S_HUNGER,x
@n:     dex
        bpl @l
        clc
        rts

op_pass:                        ; time passes: minutes (16 bits)
        jsr fetch16
@l:     lda num+1
        bne @h
        lda num
        cmp #60
        bcc @m
@h:     lda num
        sec
        sbc #60
        sta num
        bcs @n
        dec num+1
@n:     jsr pass_hour
        jmp @l
@m:     jsr pass_min
        jsr status
        clc
        rts

op_hungry:                      ; anyone (alive) hungry? -> reg
        ldx #0
@l:     cpx S_NPC
        bcs @no
        jsr charstat
        cmp #2
        beq @n
        lda S_HUNGER,x
        bne @y
@n:     inx
        bne @l
@no:    jmp setreg0
@y:     jmp setreg1

op_cmphour:                     ; op, hour -> reg
        lda S_HOUR
        sta t1
        jsr fetch
        pha
        jsr fetch
        sta t2
        pla
        jmp compare

op_bank:                        ; the bank: changing money into notes or coins
        jsr bank
        jsr cleartext
        jsr showgold
        clc
        rts

op_notes:                       ; bank notes for the party: kind (0 £1, 1 £5; +2 forged), count
        jsr fetch
        sta t2
        jsr fetch
        sta t3
        jsr best_carrier
        jsr pursey
        tya
        clc
        adc t2
        tay
        lda S_NOTES,y
        clc
        adc t3
        bcc @n
        lda #255
@n:     sta S_NOTES,y
        jsr showgold
        clc
        rts

op_detect:                      ; forged notes the party has become known -> result 1 if any;
        jsr fetch               ; 1 (quietly): only whether it carries any it doesn't know of;
        sta t3                  ; 2 (take forged notes): all taken, known or not -> result 1 if any
        ldy #0
        sty t2
@l:     lda t3
        cmp #2
        bne @k
        lda S_NOTES+2,y
        ora S_NOTES+3,y
        ora S_NOTES+4,y
        ora S_NOTES+5,y
        beq @n
        inc t2
        lda #0
        sta S_NOTES+2,y
        sta S_NOTES+3,y
        sta S_NOTES+4,y
        sta S_NOTES+5,y
        beq @n
@k:     lda S_NOTES+2,y         ; (the six characters' £1 and £5 forgeries)
        ora S_NOTES+3,y
        beq @n
        inc t2
        lda t3
        bne @n
        lda S_NOTES+2,y
        clc
        adc S_NOTES+4,y
        sta S_NOTES+4,y
        lda S_NOTES+3,y
        clc
        adc S_NOTES+5,y
        sta S_NOTES+5,y
        lda #0
        sta S_NOTES+2,y
        sta S_NOTES+3,y
@n:     tya
        clc
        adc #6
        tay
        cpy #36
        bne @l
        lda t2
        beq @z
        lda #1
@z:     sta S_VARS+61
        jsr showgold
        clc
        rts

op_till:                        ; trade with shop N
        jsr fetch
        sta S_SHOP
        clc
        rts

op_shopsells:                   ; the party buys: item, price (pence) -> result 1 bought,
        jsr fetch               ; 0 not enough money, 2 no change, 3 nobody has room
        sta t1
        jsr fetch16
        lda num
        sta mr
        lda num+1
        sta mr+1
        jsr ishidden
        beq @room
        jsr pack_room
        bcc @room
        lda #3
        bne shopres
@room:  lda t1
        pha
        jsr pay
        tax
        pla
        sta t1
        txa
        cmp #1
        bne shopres
        lda t1
        jsr giveitem
        lda #1
shopres:                        ; A: the result (counter 61); C... -> reg
        sta S_VARS+61
        jsr showgold
        lda S_VARS+61
        cmp #1
        beq @y
        jmp setreg0
@y:     jmp setreg1

op_shopbuys:                    ; the party sells: item, price (pence) -> result 1 sold,
        jsr fetch               ; 0 the party hasn't got it, 2 the shop can't pay, 3 kept (no notes)
        sta t1
        jsr fetch16
        lda num
        sta mr
        lda num+1
        sta mr+1
        lda t1
        jsr hasitem
        bcs @has
        lda #0
        beq @res
@has:   lda t1
        pha
        jsr shop_pays
        tax
        pla
        sta t1
        txa
        cmp #1
        bne @res
        jsr take_item
        lda #1
@res:   sta S_VARS+61
        jsr showgold
        lda S_VARS+61
        cmp #1
        beq @y
        jmp setreg0
@y:     jmp setreg1

op_cmpgold:                     ; op, money (pounds 16, shillings, pence; normalised) -> reg
        jsr fetch
        pha
        jsr fetch16
        lda num
        sta mP
        lda num+1
        sta mP+1
        jsr fetch
        sta mS
        jsr fetch
        sta mD
        jsr cmp_money           ; 0 less, 1 same, 2 more: compared with 1
        sta t1
        lda #1
        sta t2
        pla
        jmp compare

op_itemp:
        jsr fetch
        jsr giveitem
        clc
        rts

op_itemm:
        jsr fetch
lose_item:                      ; (A = the item; also for spells)
        sta t1
        jsr ishidden
        bne @vis
        lda t1                  ; a hidden item: its bit
        jsr hidbit
        sta t2
        and S_HID,x
        bne @had
        jmp setreg0
@had:   lda t2
        eor #$ff
        and S_HID,x
        sta S_HID,x
        jsr allstats
        jmp setreg1
@vis:   jsr take_item
        bcs @got
        jmp setreg0
@got:   jmp setreg1

; take item t1 from whoever has it (packs first, then what is worn) -> C set if taken
take_item:
        ldy #0
@p:     tya
        lsr a
        lsr a
        lsr a
        cmp S_NPC
        bcs @worn
        lda S_PACK,y
        cmp t1
        beq @inpack
        iny
        cpy #6*PACKN
        bne @p
@worn:  ldx #0
@c:     cpx S_NPC
        bcs @no
        jsr charptr
        ldy #C_WEAP
@e:     lda (p5),y
        cmp t1
        beq @off
        iny
        cpy #C_SHLD+1
        bne @e
        inx
        bne @c
@no:    clc
        rts
@inpack:
        lda #0
        sta S_PACK,y
        tya
        lsr a
        lsr a
        lsr a
        tax
        jsr charload
        sec
        rts
@off:   lda #0
        sta (p5),y
        jsr charstats
        sec
        rts

op_hasitem:
        jsr fetch
        jsr hasitem
        bcs @y
        jmp setreg0
@y:     jmp setreg1

; carry set if the party has item A (in the pack or equipped)
hasitem:
        sta t1
        jsr ishidden
        bne @vis
        lda t1
        jsr hidbit
        and S_HID,x
        beq @no
        sec
        rts
@vis:   ldy #0
@p:     tya
        lsr a
        lsr a
        lsr a
        cmp S_NPC
        bcs @w
        lda S_PACK,y
        cmp t1
        beq @yes
        iny
        cpy #6*PACKN
        bne @p
@w:     ldx #0
@c:     cpx S_NPC
        bcs @no
        jsr charptr
        ldy #C_WEAP
@e:     lda (p5),y
        cmp t1
        beq @yes
        iny
        cpy #C_SHLD+1
        bne @e
        inx
        bne @c
@no:    clc
        rts
@yes:   sec
        rts

; Z set if item t1 is a hidden one
ishidden:
        lda t1
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        cmp #5
        rts

; put item A in the pack; weapons and armour are worn at once by someone who
; can use them and has nothing better
giveitem:
        sta t1
        jsr ishidden
        bne @vis
        lda t1                  ; hidden: no room in the pack needed, nobody is told
        jsr hidbit
        ora S_HID,x
        sta S_HID,x
        jmp allstats
@vis:   lda t1
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        sta t2
        beq @pack
        cmp #4
        bcs @pack
        ; slot in the character record
        clc
        adc #C_WEAP-1
        sta t3
        ldy #I_CLASS
        lda (p1),y
        sta t4
        ldx #0
@c:     cpx S_NPC
        bcs @pack
        stx t6
        jsr charptr
        ldy #C_CLASS
        lda (p5),y
        tay
        lda bits,y
        and t4
        beq @nc
        ldy t3
        lda (p5),y
        beq @wear               ; nothing there yet
@nc:    ldx t6
        inx
        bne @c
@pack:  ; in the pack of whoever can best carry it, or else anyone with room
        jsr best_carrier
        lda t1
        jsr pack_add
        bcc @r
        ldx #0
@any:   cpx S_NPC
        bcs @full
        lda t1
        jsr pack_add
        bcc @r
        inx
        bne @any
@full:  sec                     ; nobody has room: C set
@r:     rts
@wear:  lda t1
        sta (p5),y
        ldx t6
        jmp charstats

op_tele:
        jsr fetch
        sta S_X
        jsr fetch
        sta S_Y
        jsr fetch
        cmp #255
        beq teledraw
        sta S_FACE
teledraw:
        jsr drawview
        jsr status
        clc
        rts

op_gomap:
        jsr fetch
        sta S_MAP
        jsr fetch
        sta S_X
        jsr fetch
        sta S_Y
        jsr fetch
        cmp #255
        beq @k
        sta S_FACE
@k:     lda #1
        sta mapchg
        sec                     ; the event ends with the move
        rts

op_combat:
        jsr combat
        lda reg
        sta S_VARS+62
        lda gameover
        beq @a
        sec
        rts
@a:     jsr drawall
        clc
        rts

op_damage:                      ; who (0 all, 1 one at random, 2 who tried, 3 who failed), dice
        jsr fetch
        sta t9
        jsr fetch
        sta dn
        jsr fetch
        sta ds
        jsr fetch
        sta dp
        lda t9
        beq @all
        cmp #2
        bcc @rnd
        bne @all                ; (3: the loop takes only those who failed)
        ldx ck_who
        bmi @done
        jsr charptr
        jmp @hit
@rnd:   lda S_NPC
        jsr rnd_n
        sta t10
        lda S_NPC
        sta t11                 ; tries
@try:   ldx t10
        jsr charstat
        beq @hit
        inc t10
        lda t10
        cmp S_NPC
        bcc @t2
        lda #0
        sta t10
@t2:    dec t11
        bne @try
        jmp @done
@hit:   jsr hurt
        jmp @done
@all:   ldx #0
@l:     cpx S_NPC
        bcs @done
        stx t10
        jsr charstat
        bne @n
        lda t9
        beq @h
        ldx t10
        lda bits,x
        and ck_fail
        beq @n
@h:     jsr hurt
@n:     ldx t10
        inx
        bne @l
@done:  jsr roster
        jsr checkparty
        clc
        rts

; hurt the character at p5 by dice dn/ds/dp
hurt:
        lda dn                  ; no dice: an affliction given or taken instead (afflit, GAME7)
        bne @d
        jmp afflit
@d:     jsr dice
        ldy #C_HP
        lda (p5),y
        sec
        sbc res
        beq @down
        bcc @down
        sta (p5),y
        rts
@down:  lda #0
        sta (p5),y
        ldy #C_STAT
        lda #1
        sta (p5),y
        rts

; game over when nobody can stand
checkparty:
        ldx #0
@l:     cpx S_NPC
        bcs @dead
        jsr charstat
        beq @ok
        inx
        bne @l
@dead:  jsr clsayi
        .word txt_fallen
        jsr pause
        jsr burial
        lda #2                  ; (2: another party takes up the adventure - see explore)
        sta gameover
@ok:    rts

op_heal:                        ; who (0 all), amount (0 full)
        jsr fetch
        jsr fetch
        sta t9
        ldx #0
@l:     cpx S_NPC
        bcs @e
        jsr charstat
        cmp #2
        beq @n
        lda #0
        sta (p5),y
        ldy #C_HPMAX
        lda (p5),y
        sta t10
        lda t9
        beq @full
        ldy #C_HP
        clc
        adc (p5),y
        bcs @full
        cmp t10
        bcc @set
@full:  lda t10
@set:   ldy #C_HP
        sta (p5),y
@n:     inx
        bne @l
@e:     jsr roster
        clc
        rts

op_random:
        jsr fetch
        jsr rnd_n
        clc
        adc #1
        sta reg
        clc
        rts

op_chance:
        jsr fetch
        sta t1
        lda #100
        jsr rnd_n
        cmp t1
        bcc @y
        jmp setreg0
@y:     jmp setreg1

op_not:
        lda reg
        beq @one
        jmp setreg0
@one:   jmp setreg1

op_xp:
        jsr fetch16
        jsr givexp
        clc
        rts

; give num experience points to every character still standing
givexp:
        ldx #0
@l:     cpx S_NPC
        bcs @e
        stx t10
        jsr charstat
        bne @n
        jsr xptop               ; Y = their top byte (S_LOAD+3)
        sty t9
        ldy #C_XPLO             ; experience: 3 bytes, the third kept with their load
        lda (p5),y
        clc
        adc num
        sta (p5),y
        iny
        lda (p5),y
        adc num+1
        sta (p5),y
        ldy t9
        lda S_LOAD+3,y
        adc #0
        bcc @s
        lda #$ff                ; (16 million: enough)
@s:     sta S_LOAD+3,y
        jsr levelup
@n:     ldx t10
        inx
        bne @l
@e:     rts

op_block:
        lda S_LASTX
        sta S_X
        lda S_LASTY
        sta S_Y
        jsr drawview
        jsr status
        clc
        rts

op_rest:
        jsr restparty
        jsr restnote
        jsr roster
        jsr status
        clc
        rts

op_endgame:
        jsr fetch               ; 0 won: the party to the win tavern (winsave, in TAV)
        cmp #0
        bne @p
        lda #$15
        jsr tavrun
@p:     jsr pause
        lda #1
        sta gameover
        sec
        rts

op_call:
        jsr fetch16
        ldx callsp
        cpx #32                 ; (16 calls deep: a script calling itself for ever stops here)
        bcs op_end
        lda spc
        sta callstk,x
        lda spc+1
        sta callstk+1,x
        inx
        inx
        stx callsp
        jmp jump

op_ret:
        ldx callsp
        bne @r
        sec
        rts
@r:     dex
        dex
        stx callsp
        lda callstk,x
        sta spc
        lda callstk+1,x
        sta spc+1
        clc
        rts

op_setreg:
        jsr fetch
        sta reg
        clc
        rts

; ---- skill checks ----------------------------------------------------------------
; check: the attribute (its place in the character), how hard, who (0 the best at it,
; 1 everyone, 2 the player picks).  Each tries d20 + the attribute against how hard (a 20
; always passes, a 1 always fails).  -> counter 63: 1 passed (everyone, for "each");
; counter 61 (result): how many failed; ck_who: who tried (the first to fail, for "each");
; ck_fail: a bit for each who failed (damage failed ...)
op_check:
        jsr fetch
        sta ck_at
        jsr fetch
        sta ck_n
        jsr fetch
        sta ck_how              ; (+$80: with reputation - the number is 5 lower for a Heroic
        lda ck_how              ;  party, up to 4 higher for an Outlaw: harder by 5 - reputation)
        bpl @nr
        and #$7f
        sta ck_how
        lda S_VARS+60           ; (no reputation: as a Stranger, 5)
        bne @rv
        lda #5
@rv:    sta t10
        lda ck_n
        clc
        adc #5
        sec
        sbc t10
        beq @n1
        bcs @ns
@n1:    lda #1
@ns:    sta ck_n
@nr:    lda #0
        sta ck_fail
        sta S_VARS+61
        sta S_VARS+63
        sta t10                 ; the best so far
        lda #255
        sta ck_who
        lda ck_how              ; (2 one the player picks tries; 3 the player just picks: pick someone)
        cmp #2
        bcc @best
        jsr sayi
        .word txt_whotry
@k:     jsr getkey
        sec
        sbc #$31
        cmp S_NPC
        bcs @k
        tax
        jsr charstat
        bne @k
        stx ck_who
        bpl @one
@best:  ldx #0                  ; the best standing (for "each": everyone standing tries)
@b:     cpx S_NPC
        bcs @bd
        jsr charstat
        bne @bn
        lda ck_how
        beq @cmp
        jsr ckroll
        bcs @bn
        lda ck_who
        bpl @bn
        stx ck_who
        bmi @bn
@cmp:   jsr ckstat
        cmp t10
        bcc @bn
        beq @bn
        sta t10
        stx ck_who
@bn:    inx
        bne @b
@bd:    lda ck_how
        bne @tot
@one:   ldx ck_who
        bmi @tot
        lda ck_how
        cmp #3
        beq @tot
        jsr ckroll
@tot:   lda S_VARS+61
        bne @r
        inc S_VARS+63
@r:     clc
        rts

; character X tries -> C set if they pass (else their bit in ck_fail, counter 61 one more)
ckroll: jsr charptr
        lda #20
        jsr rnd_n               ; 0-19
        cmp #19
        beq @y
        cmp #0
        beq @n
        sta t12
        jsr ckstat
        sec
        adc t12
        cmp ck_n
        bcs @y
@n:     lda bits,x
        ora ck_fail
        sta ck_fail
        inc S_VARS+61
        clc
        rts
@y:     sec
        rts

; character X's attribute ck_at (p5 = their record): 0 charisma, 1 intelligence (beside the
; record), else the record's byte
ckstat: ldy ck_at
        beq @cha
        dey
        beq @int
        ldy ck_at
        lda (p5),y
        rts
@cha:   lda S_CHA,x
        rts
@int:   lda S_INT,x
        rts

; say, with the name of who tried the last check where the text has $fc
op_sayw:
        ldx #0
@c:     jsr fetch
        cmp #$fc
        bne @p
        stx t11
        ldx ck_who
        bmi @c
        jsr charptr
        ldy #10                 ; the name without the spaces after it
@t:     dey
        lda (p5),y
        cmp #32
        beq @t
        iny
        sty t12
        ldy #0
        ldx t11
@nm:    lda (p5),y
        sta msgbuf,x
        inx
        iny
        cpy t12
        bne @nm
        beq @c
@p:     sta msgbuf,x
        inx
        cmp #$ff
        bne @c
sayw_out:
        jsr setp2i
        .word msgbuf
        jsr say
        clc
        rts
