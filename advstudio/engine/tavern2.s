MAXSP   = 40

; ---- the tavern, second part (TAV2, at OVLB): taking a character in, rolling one up, the screen

; ---- reading a character's file (XBUF) into place S_NPC -> C set if it isn't one ----
xget:   ldy #0
        lda (tvzp),y
        inc tvzp
        bne @r
        inc tvzp+1
@r:     rts
xskip:  clc
        adc tvzp
        sta tvzp
        bcc @r
        inc tvzp+1
@r:     rts
; A bytes from the file (not moving on) to p2
xto:    sta tv_t
        ldy #0
@c:     lda (tvzp),y
        sta (p2),y
        iny
        cpy tv_t
        bne @c
        rts
; Z set if the 12 bytes at the file and at p2 are the same
cmp12:  ldy #11
@c:     lda (tvzp),y
        cmp (p2),y
        bne @r
        dey
        bpl @c
        lda #0
@r:     rts
; p2 = kind tv_j's name; A = 12 * j (+ base given in X/Y)
kname:  lda tv_j
        ldx #12
        jsr mul8
        lda num
        clc
        adc #<SP_KN
        sta p2
        lda num+1
        adc #>SP_KN
        sta p2+1
        rts

import: lda XBUF
        cmp #'A'
        bne @bad
        lda XBUF+1
        cmp #'C'
        bne @bad
        lda XBUF+2
        cmp #7                  ; version 7 only (bug-hunt builds keep no old formats)
        beq @ok
@bad:   sec
        rts
@ok:    lda #<(XBUF+XF_KINDS)
        sta tvzp
        ldy #64+41+4-1          ; theirs -> ours: nothing yet
        lda #0
@cl:    sta imap,y
        dey
        bpl @cl
        lda #>(XBUF+XF_KINDS)
        sta tvzp+1
        ; kinds of magic: ours of the same name, else a free one
        jsr xget
        sta tv_n
@k:     dec tv_n
        bmi @kd
        jsr xget
        sta tv_i
        lda #0
        sta tv_j
@kf:    jsr kname
        jsr cmp12
        beq @kg
        inc tv_j
        lda tv_j
        cmp #4
        bne @kf
        lda #0
        sta tv_j
@kr:    jsr kname
        ldy #0
        lda (p2),y
        beq @kn
        inc tv_j
        lda tv_j
        cmp #4
        bne @kr
        lda #0                  ; no room: kind 0
        sta tv_j
        beq @kg
@kn:    lda #12                 ; a new kind: its name and slots
        jsr xto
        lda #12
        jsr xskip
        lda tv_j
        ldx #12
        jsr mul8
        lda num
        clc
        adc #<SP_SL
        sta p2
        lda num+1
        adc #>SP_SL
        sta p2+1
        lda #12                 ; its 12 slot counts
        jsr xto
        lda #12
        .byte $2c
@kg:    lda #24                 ; (ours already: skip the name and the slots)
@kk:    jsr xskip
        ldx tv_i
        lda tv_j
        sta kmap,x
        jmp @k
@kd:    ; spells: ours of the same name, else a new one
        jsr xget
        sta tv_n
@s:     dec tv_n
        bmi @sd
        jsr xget
        sta tv_i
        lda #1
        sta tv_j
@sf:    lda SP_N
        cmp tv_j
        bcc @sn
        lda tv_j
        jsr spptr
        jsr spp2
        jsr cmp12
        beq @sg
        inc tv_j
        bne @sf
@sn:    lda SP_N
        cmp #MAXSP
        bcs @s0
        inc SP_N
        lda SP_N
        sta tv_j
        jsr spptr
        jsr spp2
        lda #24
        jsr xto
        ldy #SP_KIND
        lda (p2),y
        and #3
        tax
        lda kmap,x
        sta (p2),y
        jmp @sg
@s0:    lda #0
        sta tv_j
@sg:    ldx tv_i
        lda tv_j
        sta smap,x
        lda #24
        jsr xskip
        jmp @s
@sd:    ; items: ours of the same name, else a free place
        jsr xget
        sta tv_n
@i:     dec tv_n
        bmi @id
        jsr xget
        sta tv_i
        lda #1
        sta tv_j
@if:    jsr ip2
        ldy #0
        lda (p2),y
        beq @in
        jsr cmp12
        beq @ig
@in:    inc tv_j
        lda tv_j
        cmp #64
        bne @if
        lda #1
        sta tv_j
@ir:    jsr ip2
        ldy #0
        lda (p2),y
        beq @inew
        inc tv_j
        lda tv_j
        cmp #64
        bne @ir
        lda #0
        sta tv_j
        beq @ig
@inew:  lda #24
        jsr xto
        ldy #I_TYPE
        lda (p2),y
        ldy #22
        cmp #8                  ; a scroll: its spell
        bne @ib
        lda (p2),y
        tax
        lda smap,x
        sta (p2),y
        jmp @ig
@ib:    cmp #7                  ; a book: its kind (what it holds goes with its owner)
        bne @ig
        lda (p2),y
        and #3
        tax
        lda kmap,x
        sta (p2),y
        lda #0
        ldy #17
@iz:    sta (p2),y
        dey
        cpy #12
        bne @iz
@ig:    ldx tv_i
        lda tv_j
        sta imap,x
        lda #24
        jsr xskip
        jmp @i
@id:    ; the character, into place S_NPC
        lda #<(XBUF+XF_CHAR)
        sta tvzp
        lda #>(XBUF+XF_CHAR)
        sta tvzp+1
        lda #0
        sta tv_j
@a:     ldx S_NPC
        jsr arrp
        stx tv_n
        txa
        jsr xto
        lda tv_n
        jsr xskip
        inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        ldx S_NPC               ; worn things, and the icon of their class here
        jsr charptr
        ldy #C_WEAP
@w:     lda (p5),y
        tax
        lda imap,x
        sta (p5),y
        iny
        cpy #C_SHLD+1
        bne @w
        ldy #C_CLASS
        lda (p5),y
        and #3
        tax
        lda S_TVICON,x
        ldy #C_ICON
        sta (p5),y
        ldx S_NPC               ; the pack
        jsr packy
        ldx #8
@p:     lda S_PACK,y
        sty tv_t
        tay
        lda imap,y
        ldy tv_t
        sta S_PACK,y
        iny
        dex
        bne @p
        lda S_NPC               ; memorised spells
        asl a
        asl a
        asl a
        asl a
        tay
        ldx #16
@m:     lda S_MEM,y
        sty tv_t
        tay
        lda smap,y
        ldy tv_t
        sta S_MEM,y
        iny
        dex
        bne @m
        ldx S_NPC               ; the book: each spell to our number
        jsr booky
        sty tv_k
        ldx #0
@bc:    lda S_BOOK,y
        sta nbuf,x
        lda #0
        sta S_BOOK,y
        iny
        inx
        cpx #5
        bne @bc
        lda #0
        sta tv_i
@bb:    lda tv_i                ; their bit i?
        lsr a
        lsr a
        lsr a
        tay
        lda tv_i
        and #7
        tax
        lda bits,x
        and nbuf,y
        beq @bn
        ldx tv_i
        lda smap+1,x            ; our spell
        beq @bn
        sec
        sbc #1
        pha
        lsr a
        lsr a
        lsr a
        clc
        adc tv_k
        tay
        pla
        and #7
        tax
        lda bits,x
        ora S_BOOK,y
        sta S_BOOK,y
@bn:    inc tv_i
        lda tv_i
        cmp #40
        bne @bb
        clc
        rts

; character X: 2 new random bytes
newid:  jsr rnd
        sta S_UIDLO,x
        jsr rnd
        cmp #$ff                ; ($FF: the studio's NPCs)
        bne @n
        lsr a
@n:     sta S_UIDHI,x
        rts

spp2:   lda spp
        sta p2
        lda spp+1
        sta p2+1
        rts
ip2:    lda tv_j
        jsr itemptr
        lda p1
        sta p2
        lda p1+1
        sta p2+1
        rts

; ---- rolling up a new character (into place S_NPC) -----------------------------
rollup: jsr cleartext
        jsr tvhead
        lda #<txt_name
        ldx #>txt_name
        jsr tvputs
        jsr getname
        bcs @r
        lda #<txt_class
        ldx #>txt_class
        jsr tv_menuline
@c:     jsr getkey
        cmp #'X'
        beq @r
        sec
        sbc #'1'
        cmp #4
        bcs @c
        sta tv_k
        lda #8                  ; point-buy starts at 8 each
        sta tv_t
        sta tv_t+1
        sta tv_t+2
        sta tv_t+3
        sta tv_t+4
        lda S_TVPOOL
        sta tvpool
@roll:  lda S_TVM
        cmp #2
        beq @show
        ldx #4                  ; STR DEX CON INT CHA
@st:    stx tv_i
        lda S_TVM
        bne @four
        lda #3                  ; 3d6
        sta dn
        lda #6
        sta ds
        lda #0
        sta dp
        jsr dice
        lda res
        jmp @put
@four:  lda #0                  ; 4d6, the lowest dropped
        sta tv_j
        lda #7
        sta tv_n
        ldx #4
@d4:    stx tv_ch
        lda #6
        jsr rnd_n
        clc
        adc #1
        pha
        clc
        adc tv_j
        sta tv_j
        pla
        cmp tv_n
        bcs @nl
        sta tv_n
@nl:    ldx tv_ch
        dex
        bne @d4
        lda tv_j
        sec
        sbc tv_n
@put:   ldx tv_i
        sta tv_t,x
        dex
        bpl @st
@show:  jsr cleartext
        jsr tvhead
        ldx #TXT_L
        ldy #TXT_TOP+2
        jsr at
        lda #C_WHITE
        sta tcol
        ldx #0
@sh:    stx tv_i
        txa
        asl a
        tax
        lda stlab,x
        sta p1
        lda stlab+1,x
        sta p1+1
        jsr puts
        ldx tv_i
        lda tv_t,x
        jsr tvnum
        ldx tv_i
        inx
        cpx #5
        bne @sh
        lda S_TVM
        cmp #2
        bne @rk
        ldx #TXT_L              ; (the points on the next line: five abilities fill this one)
        ldy #TXT_TOP+3
        jsr at
        lda #<txt_left
        ldx #>txt_left
        jsr tvputs
        lda tvpool
        jsr tvnum
        lda #<txt_pbkeys
        ldx #>txt_pbkeys
        jmp @mk
@rk:    lda #<txt_rkeys
        ldx #>txt_rkeys
@mk:    jsr tv_menuline
@k:     jsr getkey
        cmp #13
        beq @keep
        cmp #'X'
        beq @r
        ldx S_TVM
        cpx #2
        beq @pb
        cmp #'R'
        bne @k
        jmp @roll
@r:     rts
@pb:    ldx #4                  ; point-buy: S D C I H add a point, shifted take one back
@pf:    pha
        and #$7f
        cmp pbkey,x
        beq @pk
        pla
        dex
        bpl @pf
        bmi @k
@pk:    pla
        bmi @minus
        lda tvpool
        beq @k
        lda tv_t,x
        cmp #18
        bcs @k
        inc tv_t,x
        dec tvpool
        jmp @show
@minus: lda tv_t,x
        cmp #4
        bcc @k
        dec tv_t,x
        inc tvpool
        jmp @show
@keep:  ldx S_NPC               ; into the party
        jsr partyclear
        ldx S_NPC
        jsr newid
        ldx S_NPC
        jsr charptr
        ldy #9                  ; the name (nbuf is kept padded with spaces: tv_n has been
@nm:    lda nbuf,y              ; used for the dice since)
        sta (p5),y
        dey
        bpl @nm
        ldy #C_CLASS
        lda tv_k
        sta (p5),y
        iny                     ; level 1
        lda #1
        sta (p5),y
        ldx tv_k                ; hit points: the class's die, and a bonus for constitution
        lda hdie,x
        jsr rnd_n
        clc
        adc #1
        sta tv_j
        lda tv_t+2
        sec
        sbc #14
        bcc @hp
        beq @hp
        clc
        adc tv_j
        sta tv_j
@hp:    lda tv_j
        ldy #C_HP
        sta (p5),y
        iny
        sta (p5),y
        ldx S_NPC               ; intelligence and charisma: kept beside the record
        lda tv_t+3
        sta S_INT,x
        lda tv_t+4
        sta S_CHA,x
        ldy #C_STR
        ldx #0
@ss:    lda tv_t,x
        sta (p5),y
        iny
        inx
        cpx #3
        bne @ss
        lda #20                 ; to-hit number, base AC
        sta (p5),y
        iny
        lda #10
        sta (p5),y
        ldx tv_k
        lda S_TVICON,x
        ldy #C_ICON
        sta (p5),y
        iny
        lda S_TVMOVE
        sta (p5),y
        ldx S_NPC               ; their money
        jsr pursey
        ldx #0
@mo:    lda S_TVMON,x
        sta S_PURSE,y
        iny
        inx
        cpx #6
        bne @mo
        lda S_TRAIN             ; the adventure's starting level: trained up to it?
        cmp #2
        bcc @np
        lda #<txt_train
        ldx #>txt_train
        jsr tv_menuline
        lda S_TRAIN
        jsr tvnum
        lda #<txt_yn
        ldx #>txt_yn
        jsr tvputs
        jsr getkey
        cmp #'Y'
        bne @np
        ldx S_NPC
        stx t10
        jsr charptr
        ldy #C_XPLO
        lda S_TRAIN+1
        sta (p5),y
        iny
        lda S_TRAIN+2
        sta (p5),y
        jsr xptop
        lda S_TRAIN+3
        sta S_LOAD+3,y
        jsr levelup             ; (hit points and to-hit number for each level)
        ldy #C_HPMAX
        lda (p5),y
        dey
        sta (p5),y
@np:    jmp partynew

txt_train: .scr "START AT LEVEL "
        .byte $ff
txt_yn:    .scr "? Y/N"
        .byte $ff

; a name: up to 10 letters -> nbuf (screen codes), tv_n; C set if none
getname:
        ldx #9
        lda #32
@f:     sta nbuf,x
        dex
        bpl @f
        lda #0
        sta tv_n
@k:     jsr getkey
        and #$7f                ; (a shifted letter is the letter)
        cmp #13
        beq @d
        cmp #20                 ; DEL
        beq @del
        cmp #$41
        bcc @o
        cmp #$5b
        bcs @k
        and #$3f
        bne @add
@o:     cmp #$20
        bcc @k
        cmp #$3a
        bcs @k
@add:   ldx tv_n
        cpx #10
        bcs @k
        sta nbuf,x
        inc tv_n
        jsr putc
        jmp @k
@del:   lda tv_n
        beq @k
        dec tv_n
        dec ccol
        ldx tv_n
        lda #32
        sta nbuf,x
        jsr putc
        dec ccol
        jmp @k
@d:     lda tv_n
        beq @none
        clc
        rts
@none:  sec
        rts

; ---- the screen --------------------------------------------------------------
tvdraw: jsr cleartext
        jsr tvhead
        lda #0
        sta tv_k
@l:     lda tv_k                ; place: A-E on the left, F-J on the right
        ldx #TXT_L
        cmp #5
        bcc @c
        sbc #5
        ldx #TXT_L+19
@c:     clc
        adc #TXT_TOP+2
        tay
        jsr at
        lda #C_YELLOW
        sta tcol
        lda tv_k
        clc
        adc #1
        jsr putc
        jsr putsp
        lda #C_WHITE
        sta tcol
        ldx tv_k
        lda here,x
        cmp #1
        beq @who
        lda #45
        jsr putc
        jmp @n
@who:   lda tv_k
        asl a
        asl a
        sta tv_t
        asl a
        adc tv_t
        tax
        lda #10
        sta tv_t+1
@nm:    lda hinfo,x
        jsr putc
        inx
        dec tv_t+1
        bne @nm
        stx tv_t+1
        lda hinfo,x             ; class letter, level
        and #3
        tay
        lda clslet,y            ; (their class; the level is never shown)
        jsr putc
@n:     inc tv_k
        lda tv_k
        cmp #10
        bne @l
        lda #<txt_tvkeys
        ldx #>txt_tvkeys
tv_menuline:
        sta p1
        stx p1+1
        jsr menuat
        lda zhead
        sta tcol
        jmp puts

; the tavern's name at the top
tvhead: ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        ldx #0
@c:     lda TVNAME+1,x
        cmp #$41
        bcc @p
        and #$3f
@p:     jsr putc
        inx
        cpx TVNAME
        bne @c
        ldx #TXT_L
        ldy #TXT_TOP+1
        jsr at
        lda #C_WHITE
        sta tcol
        rts

tvask:  jsr tv_menuline
        jmp getkey
tvputs: sta p1
        stx p1+1
        jmp puts
tvnum:  jsr setnum8
        jmp putnum

hdie:   .byte 10, 8, 4, 6
clslet: .scr "FPMT"
pbkey:  .byte 'S', 'D', 'C', 'I', 'H'
stlab:  .word txt_str, txt_dex, txt_con, txt_int, txt_cha
txt_str:.scr "STR "
        .byte $ff
txt_dex:.scr " DEX "
        .byte $ff
txt_con:.scr " CON "
        .byte $ff
txt_int:.scr " INT "
        .byte $ff
txt_cha:.scr " CHA "
        .byte $ff
txt_left: .scr "POINTS "
        .byte $ff
txt_name: .scr "NAME? "
        .byte $ff
txt_class: .scr "1 FIGHTER 2 PRIEST 3 MAGE 4 THIEF"
        .byte $ff
txt_rkeys: .scr "R:ROLL AGAIN RETURN:KEEP X:NO"
        .byte $ff
txt_pbkeys: .scr "S D C I H:+ SHIFT:- RETURN:KEEP X:NO"
        .byte $ff
txt_tvkeys: .scr "R:ROLL UP J:JOIN L:LEAVE X:EXIT"
        .byte $ff
txt_wjoin: .scr "WHO JOINS (A-J)?"
        .byte $ff
txt_wleave: .scr "WHO LEAVES (1-6)?"
        .byte $ff
txt_pfull: .scr "THE PARTY IS FULL."
        .byte $ff
txt_tfull: .scr "NO ROOM IN THE TAVERN."
        .byte $ff
txt_tdead: .scr "THE DEAD CAN'T STAY HERE."
        .byte $ff
