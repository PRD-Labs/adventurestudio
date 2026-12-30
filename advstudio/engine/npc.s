; ---- NPCs and pay day (the second overlay, TAV2) ----
; ---- NPCs: characters the studio made, who join and leave by script.  Each is a file NPCA..NPCP
; (the character's arrays, in arr order: already this adventure's numbers), told apart in the party
; by their id bytes: S_UIDHI $FF, S_UIDLO their number (rolled characters never get $FF).  While one
; is in the party their flag, 240 + number, is set: so  if npc NAME is with us  is a flag test.
; TVNAME = the file's name, TVTYPE 3 join, 4 leave -> result 1 done, 0 not (no room; not with us)
npcop:  ldx TVNAME
        lda TVNAME,x            ; (NPCA: number 0)
        sec
        sbc #'A'
        sta tv_k
        lda #0
        sta S_VARS+61
        lda TVTYPE
        cmp #5                  ; (5: pay wages - NPC@ all of them, or the one)
        bne @nw
        jmp payk
@nw:    cmp #4
        beq @out
        jsr npcfind             ; (already with us: done)
        bcc @yes
        lda S_NPC
        cmp #6
        bcs @r
        ldx TVNAME
@fn:    lda TVNAME,x
        sta fname-1,x
        dex
        bne @fn
        lda TVNAME
        sta fnlen
        jsr ldat
        .word XBUF
        bcs @r
        lda #<XBUF
        sta p1
        lda #>XBUF
        sta p1+1
        lda #0
        sta tv_j
@a:     ldx S_NPC
        jsr arrp                ; p2 = theirs, X = the size
        stx tv_n
        ldy #0
@b:     lda (p1),y
        sta (p2),y
        iny
        cpy tv_n
        bne @b
        tya
        clc
        adc p1
        sta p1
        bcc @c
        inc p1+1
@c:     inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        lda tv_k                ; (nothing owed to a new one)
        sta tv_j
        lda #0
        jsr owdset
        ldx S_NPC
        jsr npcflag
        jsr setflag
        inc S_NPC
        jsr allstats
        jsr allloads
@yes:   lda #1
        sta S_VARS+61
@r:     rts
@out:   jsr npcfind
        bcs @r
        stx tv_i                ; (brought back alive - down will do, not dead - they pay what
        jsr charstat            ;  the studio set: WAGES' second part, 16 x pounds, shillings,
        cmp #2                  ;  pence, as coins)
        bcs @gone
        jsr ldfix
        .word n_wages, XBUF
        bcs @gone
        lda tv_k
        sta tv_j
        lda #32                 ; (WAGES+32: on leaving)
        jsr npcamt
        beq @gone
        lda #<txt_paysus
        ldy #>txt_paysus
        jsr wsay
        jsr npcgive
        jsr pause
@gone:  ldx tv_i
        jsr partyrm
        jsr allstats
        jsr allloads
        jmp @yes
; the NPC number tv_k in the party? carry clear: yes, X their place
npcfind:ldx S_NPC
@l:     dex
        bmi @no
        lda S_UIDHI,x
        cmp #$ff
        bne @l
        lda S_UIDLO,x
        cmp tv_k
        bne @l
        clc
        rts
@no:    sec
        rts
; ---- pay day (paychk, each step, when the counter days has reached the adventure's pay day; or
; pay wages in a script): each hireling in the party asks for their wages (file WAGES: 16 x pence)
; - the paying screen - and whoever isn't paid leaves.  A dead hireling isn't asked; one whose
; contract runs on while dead (WAGES+128: 1) has the wages put down as owed (S_OWED: a nibble each,
; to 15 pay days) and asks for all of it once raised.  tv_k: just that NPC, 255 all of them (and
; then the counter days starts again from 0).
payday: lda #255
        sta tv_k
payk:   lda tv_k
        bpl @ld
        lda #0
        sta S_VARS+59
@ld:    jsr ldfix
        .word n_wages, XBUF
        bcs @r
        lda S_NPC
        sta tv_i                ; (from the last: a hireling leaving moves only those after)
@l:     dec tv_i
        bmi @r
        ldx tv_i
        jsr npcflag             ; (an NPC? A = 240 + their number)
        bcs @l
        and #15
        sta tv_j
        ldy tv_k
        bmi @all
        cmp tv_k
        bne @l
@all:   ldy tv_j                ; an employer (WAGES+128 bit 1): they pay the party
        lda XBUF+128,y
        and #2
        beq @hl
        ldx tv_i
        jsr charstat
        cmp #2
        bcs @l                  ; (the dead pay nobody)
        lda #160                ; (WAGES+160: their pay day)
        jsr npcamt
        beq @l
        lda #<txt_paysw
        ldy #>txt_paysw
        jsr wsay
        jsr npcgive
        jsr pause
        jmp @l
@hl:    lda tv_j
        asl a
        tay
        lda XBUF,y
        sta mr
        lda XBUF+1,y
        sta mr+1
        ora mr
        beq @l
        ldx tv_i
        jsr charstat
        cmp #2
        bcc @alive
        ldy tv_j                ; dead: owed, if their contract says so
        lda XBUF+128,y
        beq @l
        jsr owd
        cmp #15
        bcs @l
        adc #1
        jsr owdset
        jmp @l
@alive: jsr owd                ; wages x (1 + pay days owed)
        sta tv_n
        beq @ask
        lda mr
        sta num
        lda mr+1
        sta num+1
@mul:   lda mr
        clc
        adc num
        sta mr
        lda mr+1
        adc num+1
        sta mr+1
        bcc @mn
        lda #$ff                ; (at most £273 1s 3d)
        sta mr
        sta mr+1
        bne @ask
@mn:    dec tv_n
        bne @mul
@ask:   jsr owd
        beq @w
        lda #<txt_wowed
        ldy #>txt_wowed
        bne @w2
@w:     lda #<txt_wants
        ldy #>txt_wants
@w2:    jsr wsay
        jsr pause
        ldy tv_j                ; their eye for a forged note (WAGES+144: %)
        lda XBUF+144,y
        ora #$80
        sta TVTYPE
        lda S_SHOP              ; (as take money: change is no trouble)
        pha
        lda #255
        sta S_SHOP
        jsr pay
        tax
        pla
        sta S_SHOP
        lda #0
        sta TVTYPE
        lda #0                  ; (paid, or gone: nothing owed now)
        jsr owdset
        cpx #1
        beq @paid
        lda #<txt_quits
        ldy #>txt_quits
        jsr wsay
        ldx tv_i
        jsr partyrm
        jsr allstats
        jsr allloads
        jsr pause
        jmp @l
@paid:  jsr showgold
        jmp @l
@r:     jmp cleartext
; NPC tv_j's coins from WAGES+A (6 bytes each: pounds, shillings, pence) -> mP mS mD; Z set: none
npcamt: sta tv_n+1
        lda tv_j                ; x 6
        asl a
        sta tv_n
        asl a
        adc tv_n
        adc tv_n+1
        tay
        ldx #0
        stx tv_n
@cp:    lda XBUF,y
        sta mP,x
        ora tv_n
        sta tv_n
        iny
        inx
        cpx #6
        bne @cp
        lda tv_n
        rts
; NPC tv_j pays the party mP mS mD.  Their honesty (WAGES+144, %, for an employer or a plain NPC;
; a hireling pays honestly): each pound fails it, and goes as a forged £1 note instead of a sovereign
npcgive:ldy tv_j
        lda XBUF+128,y
        and #2
        bne @hon                ; (an employer: their honesty)
        tya
        asl a
        tay
        lda XBUF,y              ; (wages: a hireling - honest; none: a plain NPC - their honesty)
        ora XBUF+1,y
        bne @hst
@hon:   ldy tv_j
        lda XBUF+144,y
        .byte $2c
@hst:   lda #100
        sta tv_ptr
        lda #0
        sta tv_ptr+1            ; forged notes to give
        lda mP+1                ; (a pound a roll, up to 255 of them)
        beq @lo
        lda #255
        bne @st
@lo:    lda mP
@st:    sta tv_t
        beq @give
@c:     lda #100
        jsr rnd_n
        cmp tv_ptr
        bcc @ok
        lda mP                  ; a forged note for this pound
        bne @dl
        dec mP+1
@dl:    dec mP
        inc tv_ptr+1
        beq @full
@ok:    dec tv_t                ; (tv_t: the pounds still to look at)
        bne @c
@give:  jsr give_coins
        lda tv_ptr+1
        beq @sg
        jsr best_carrier
        jsr pursey
        lda S_NOTES+2,y         ; (forged £1, not known)
        clc
        adc tv_ptr+1
        bcc @n
        lda #255
@n:     sta S_NOTES+2,y
@sg:    jmp showgold
@full:  dec tv_ptr+1
        jmp @give

; NPC tv_j's pay days owed -> A (Z set: none); owdset: A -> theirs (X kept)
owd:   lda tv_j
        lsr a
        tay
        lda S_OWED,y
        bcc @lo
        lsr a
        lsr a
        lsr a
        lsr a
@lo:    and #15
        rts
owdset:sta tv_n+1
        lda tv_j
        lsr a
        tay
        lda S_OWED,y
        bcs @hi
        and #$f0
        ora tv_n+1
        sta S_OWED,y
        rts
@hi:    and #$0f
        sta S_OWED,y
        lda tv_n+1
        asl a
        asl a
        asl a
        asl a
        ora S_OWED,y
        sta S_OWED,y
        rts
; say: character tv_i's name, then the text at A/Y
wsay:   sta p1
        sty p1+1
        ldx tv_i
        jsr charptr
        ldy #10
@t:     dey
        lda (p5),y
        cmp #32
        beq @t
        iny
        sty tv_n
        ldy #0
@n:     lda (p5),y
        sta msgbuf,y
        iny
        cpy tv_n
        bne @n
        ldx tv_n
        ldy #0
@c:     lda (p1),y
        sta msgbuf,x
        inx
        iny
        cmp #$ff
        bne @c
        jsr cleartext
        jsr setp2i
        .word msgbuf
        jmp say
n_wages:.text "WAGES"
        .byte 0
txt_wants: .scr " WANTS THE WAGES."
        .byte $ff
txt_wowed: .scr " WANTS THE WAGES, AND THE WAGES OWED."
        .byte $ff
txt_quits: .scr " LEAVES THE PARTY, UNPAID."
        .byte $ff
txt_paysw: .scr " PAYS THE PARTY'S WAGES."
        .byte $ff
txt_paysus: .scr " PAYS THE PARTY AND LEAVES."
        .byte $ff

