; ============================================================================
;  the view window: 3D dungeon view, overworld tiles, pictures
;  every view cell has its own colour (vcol, copied to colour RAM)
; ============================================================================

; copy num bytes from p1 to p2 with the KERNAL ROM switched out (data under $e000)
iocopy:                         ; (the same, from / to the RAM under the I/O chips)
        lda #$34
        .byte $2c               ; (skips the next instruction)
kcopy:
        lda #$35
        sei
        sta $01
        ldy #0
        ldx num+1
        beq @last
@pg:    lda (p1),y
        sta (p2),y
        iny
        bne @pg
        inc p1+1
        inc p2+1
        dex
        bne @pg
@last:  ldx num
        beq @e
@lb:    lda (p1),y
        sta (p2),y
        iny
        dex
        bne @lb
@e:     lda #$36
        sta $01
        cli
        rts

; put screen codes 128..248 and the cell colours in the view window
viewcodes:
        lda #128
        sta t1
        lda #0
        sta t3                  ; cell number
        ldy #1
@r:     sty t2
        ldx #1
        jsr at
        ldx #11
@c:     lda t1
        ldy #0
        sta (scrp),y
        ldy t3
        lda vcol,y
        eor #8                  ; stored with bit 3 set = a hi-res cell
        ldy #0
        sta (colp),y
        inc t1
        inc t3
        inc scrp
        bne @a
        inc scrp+1
@a:     inc colp
        bne @b
        inc colp+1
@b:     dex
        bne @c
        ldy t2
        iny
        cpy #12
        bne @r
        rts

; draw whatever the view should show now
drawview:
        lda #0
        sta $d015
        lda MP_TYPE
        beq draw3d
        jmp drawover

; ---- 3D view -------------------------------------------------------------
draw3d:
        lda #0
        sta vmode
        lda WALLB+2
        sta $d022
        lda WALLB+3
        sta $d023
        jsr isdark              ; pitch black and no light: the view is all black
        beq @lit
        lda #0
        sta t5
        sta t6
        sta t9
        sta t10
        beq @fill
@lit:   lda MP_BACK
        cmp #255
        beq @flat
        ; the backdrop picture (sky / ceiling and ground / floor)
        jsr setp1i
        .word BACKB
        jsr setp2i
        .word VIEWCH
        lda #<968
        sta num
        lda #>968
        sta num+1
        jsr kcopy
        jsr setp1i
        .word (BACKB+968)
        jsr setp2i
        .word vcol
        lda #121
        jsr setnum8
        jsr kcopy
        jmp @walls
@flat:  ; flat ceiling and floor
        jsr wallptrs
        ldy #0
        lda (p3),y              ; ceiling byte
        sta t5
        iny
        lda (p3),y              ; floor byte
        sta t6
        iny
        lda (p3),y
        sta t9                  ; ceiling colour
        iny
        lda (p3),y
        sta t10                 ; floor colour
@fill:  jsr setp1i
        .word VIEWCH
        lda #0
        sta t11                 ; cell number
        ldx #0                  ; cell row
@row:   stx t7
        ldy #0
@line:  txa
        asl a
        asl a
        asl a
        sta t8
        tya
        clc
        adc t8
        cmp #44
        lda t5
        bcc @c
        lda t6
@c:     sta bgline,y
        iny
        cpy #8
        bne @line
        lda t9
        cpx #5
        bcc @cc
        lda t10
@cc:    sta t12
        ldx #11
@cell:  ldy #7
@cb:    lda bgline,y
        sta (p1),y
        dey
        bpl @cb
        ldy t11
        lda t12
        sta vcol,y
        inc t11
        lda p1
        clc
        adc #8
        sta p1
        bcc @n
        inc p1+1
@n:     dex
        bne @cell
        ldx t7
        inx
        cpx #11
        bne @row
@walls: ; walls, far to near (none in the dark)
        lda dark
        beq @wl
        jmp viewcodes
@wl:
        lda #0
        sta slot
@slot:  lda slot
        cmp WALLB
        bne @go
        jmp viewcodes
@go:    ; facing table entry: WALLB+5 + (facing*N + slot)*3
        lda S_FACE
        ldx WALLB
        jsr mul8
        lda num
        clc
        adc slot
        sta num
        bcc @m1
        inc num+1
@m1:    lda num                 ; *3
        sta num2
        lda num+1
        sta num2+1
        asl num
        rol num+1
        lda num
        clc
        adc num2
        sta num
        lda num+1
        adc num2+1
        sta num+1
        lda num
        clc
        adc #<(WALLB+5)
        sta p2
        lda num+1
        adc #>(WALLB+5)
        sta p2+1
        ldy #0
        lda (p2),y              ; dx
        clc
        adc S_X
        sta t1
        iny
        lda (p2),y              ; dy
        clc
        adc S_Y
        sta t2
        iny
        lda (p2),y              ; bit shift of the wall
        sta t3
        lda t1
        cmp MP_W
        bcs @next               ; outside the map (also negative)
        lda t2
        cmp MP_H
        bcs @next
        jsr square              ; A = square byte at t1,t2
        ldx t3
        beq @sh
@shl:   lsr a
        dex
        bne @shl
@sh:    and #3
        beq @next
        sta t4
        ; piece pointer: table at WALLB+5+12N, 4 bytes per slot
        jsr wallptrs0
        lda slot
        asl a
        asl a
        tay
        lda t4
        cmp #2
        bne @wall
        iny
        iny
@wall:  lda (p3),y
        sta p1
        iny
        lda (p3),y
        sta p1+1
        jsr blit
@next:  inc slot
        jmp @slot

; p3 = the piece pointer table (wallptrs0) or the flat backdrop bytes after it (wallptrs)
wallptrs0:
        lda WALLB
        ldx #12
        jsr mul8
        lda num
        clc
        adc #<(WALLB+5)
        sta p3
        lda num+1
        adc #>(WALLB+5)
        sta p3+1
        rts
wallptrs:
        jsr wallptrs0
        lda WALLB
        asl a
        asl a
        clc
        adc p3
        sta p3
        bcc @r
        inc p3+1
@r:     rts

; A = square byte of map square t1 (x), t2 (y)
square:
        lda MP_SQ
        sta p4
        lda MP_SQ+1
        sta p4+1
        lda t2
        ldx MP_W
        jsr mul8
        lda num
        clc
        adc t1
        tay
        lda num+1
        adc p4+1
        sta p4+1
        lda (p4),y
        rts

; draw a wall piece at p1 into the view characters and colours
blit:
        ldy #0
        lda (p1),y
        cmp #$ff
        bne @nf
        rts
@nf:    cmp #$fe
        bne @rec
        ; the whole view: 968 bytes + 121 colours
        inc p1
        bne @w1
        inc p1+1
@w1:    jsr setp2i
        .word VIEWCH
        ldx #3
@pg:    ldy #0
@pb:    lda (p1),y
        sta (p2),y
        iny
        bne @pb
        inc p1+1
        inc p2+1
        dex
        bne @pg
        ldy #0
@last:  lda (p1),y
        sta (p2),y
        iny
        cpy #968-768
        bne @last
        ldx #0
@col:   lda (p1),y
        sta vcol,x
        iny
        inx
        cpx #121
        bne @col
        rts
@rec:   tax                     ; cell number
        stx t6
        lda cello,x
        sta p2
        lda cellhi,x
        sta p2+1
        iny
        lda (p1),y              ; kind
        sta t5
        iny
        lda (p1),y              ; colour (255 = keep)
        cmp #255
        beq @keep
        sta vcol,x
@keep:  lda t5
        bne @mask
        ; full cell: 8 bytes
        ldx #0
@f:     iny
        lda (p1),y
        sty t1
        stx t2
        ldy t2
        sta (p2),y
        ldy t1
        inx
        cpx #8
        bne @f
        iny
        jmp @adv
@mask:  ldx #0
@m:     iny
        lda (p1),y              ; data
        sta t3
        tya
        clc
        adc #8
        tay
        lda (p1),y              ; keep-mask
        sta t4
        tya
        sec
        sbc #8
        sta t1
        stx t2
        ldy t2
        lda (p2),y
        and t4
        ora t3
        sta (p2),y
        ldy t1
        inx
        cpx #8
        bne @m
        tya
        clc
        adc #9
        tay
@adv:   tya
        clc
        adc p1
        sta p1
        bcc @ok
        inc p1+1
@ok:    jmp blit

; ---- overworld: 2x2-character tiles, the party as a sprite ------------------
drawover:
        lda #1
        sta vmode
        lda TILEINF+$100
        sta $d022
        lda TILEINF+$101
        sta $d023
        lda S_Y
        sec
        sbc #2
        sta t9                  ; map row of the top tile
        lda #0
        sta t12                 ; character row 0-10
@r:     lda t12
        clc
        adc #1
        tay
        ldx #1
        jsr at
        lda #0
        sta t11                 ; character column 0-10
@c:     ; tile under this character
        lda S_X
        sec
        sbc #2
        sta t1
        lda t11
        lsr a
        clc
        adc t1
        sta t1
        lda t12
        lsr a
        clc
        adc t9
        sta t2
        lda #0                  ; tile 0 = outside the map
        ldy t1
        cpy MP_W
        bcs @put
        ldy t2
        cpy MP_H
        bcs @put
        jsr square
@put:   cmp #46
        bcc @tok
        lda #0
@tok:   asl a
        asl a
        sta t3                  ; tile * 4
        lda t12
        and #1
        asl a
        sta t4
        lda t11
        and #1
        ora t4                  ; quarter 0-3
        ora t3
        tax
        lda TILEINF+$40,x
        ora #8
        ldy #0
        sta (colp),y
        txa
        clc
        adc #64
        sta (scrp),y
        inc scrp
        bne @a
        inc scrp+1
@a:     inc colp
        bne @b
        inc colp+1
@b:     inc t11
        lda t11
        cmp #11
        bne @c
        inc t12
        lda t12
        cmp #11
        bne @r
        ; the party: sprite 1 over the middle tile (characters 4-5 of the view)
        lda #64
        sta $d002
        lda #90
        sta $d003
        lda #SPRDATA/64+1 & $ff
        sta SPRPTR+1
        lda #2
        sta $d01c               ; multicolour
        sta $d015
        rts

; copy the tiles from under the KERNAL: characters 64-247, flags, colours, party sprite
tilechars:
        jsr setp1i
        .word (TILEB+52)
        jsr setp2i
        .word (SPRDATA+64)
        lda #64
        jsr setnum8
        jsr kcopy
        jsr setp1i
        .word TILEB
        jsr setp2i
        .word TILEINF
        lda #52
        sta num
        jsr kcopy
        lda TILEINF+46
        sta TILEINF+$100
        lda TILEINF+47
        sta TILEINF+$101
        lda TILEINF+48
        sta $d028
        lda TILEINF+49
        sta $d025
        lda TILEINF+50
        sta $d026
        ; 46 tiles x (32 bytes of characters + 4 colours)
        jsr setp1i
        .word (TILEB+116)
        jsr setp2i
        .word TILECH
        lda #0
        sta t7
@t:     lda #32
        jsr setnum8
        jsr kcopy               ; leaves p1 at the colours, p2 at the next tile
        lda p2
        clc
        adc #32
        sta p2
        bcc @p2
        inc p2+1
@p2:    lda p1
        clc
        adc #32
        sta p1
        bcc @p1
        inc p1+1
@p1:    ; the 4 colours
        lda p2
        pha
        lda p2+1
        pha
        lda t7
        asl a
        asl a
        clc
        adc #<(TILEINF+$40)
        sta p2
        lda #>(TILEINF+$40)
        adc #0
        sta p2+1
        lda #4
        sta num
        jsr kcopy
        pla
        sta p2+1
        pla
        sta p2
        lda p1
        clc
        adc #4
        sta p1
        bcc @n
        inc p1+1
@n:     inc t7
        lda t7
        cmp #46
        bne @t
        rts

; ---- pictures ------------------------------------------------------------
; show picture A (file PICnn) in the view window
showpic:
        jsr picname
        jsr ldat
        .word PICBUF
        bcs @e
        lda #0
        sta $d015
        lda #2
        sta vmode
        lda PICBUF+1089
        sta $d022
        lda PICBUF+1090
        sta $d023
        jsr setp1i
        .word PICBUF
        jsr setp2i
        .word VIEWCH
        ldx #3
@pg:    ldy #0
@pb:    lda (p1),y
        sta (p2),y
        iny
        bne @pb
        inc p1+1
        inc p2+1
        dex
        bne @pg
        ldy #0
@last:  lda (p1),y
        sta (p2),y
        iny
        cpy #968-768
        bne @last
        ldx #0
@col:   lda PICBUF+968,x
        sta vcol,x
        inx
        cpx #121
        bne @col
        jmp viewcodes
@e:     rts

; view character addresses for cells 0-120
cello:
        .byte <(VIEWCH+0*8),<(VIEWCH+1*8),<(VIEWCH+2*8),<(VIEWCH+3*8),<(VIEWCH+4*8),<(VIEWCH+5*8),<(VIEWCH+6*8),<(VIEWCH+7*8)
        .byte <(VIEWCH+8*8),<(VIEWCH+9*8),<(VIEWCH+10*8),<(VIEWCH+11*8),<(VIEWCH+12*8),<(VIEWCH+13*8),<(VIEWCH+14*8),<(VIEWCH+15*8)
        .byte <(VIEWCH+16*8),<(VIEWCH+17*8),<(VIEWCH+18*8),<(VIEWCH+19*8),<(VIEWCH+20*8),<(VIEWCH+21*8),<(VIEWCH+22*8),<(VIEWCH+23*8)
        .byte <(VIEWCH+24*8),<(VIEWCH+25*8),<(VIEWCH+26*8),<(VIEWCH+27*8),<(VIEWCH+28*8),<(VIEWCH+29*8),<(VIEWCH+30*8),<(VIEWCH+31*8)
        .byte <(VIEWCH+32*8),<(VIEWCH+33*8),<(VIEWCH+34*8),<(VIEWCH+35*8),<(VIEWCH+36*8),<(VIEWCH+37*8),<(VIEWCH+38*8),<(VIEWCH+39*8)
        .byte <(VIEWCH+40*8),<(VIEWCH+41*8),<(VIEWCH+42*8),<(VIEWCH+43*8),<(VIEWCH+44*8),<(VIEWCH+45*8),<(VIEWCH+46*8),<(VIEWCH+47*8)
        .byte <(VIEWCH+48*8),<(VIEWCH+49*8),<(VIEWCH+50*8),<(VIEWCH+51*8),<(VIEWCH+52*8),<(VIEWCH+53*8),<(VIEWCH+54*8),<(VIEWCH+55*8)
        .byte <(VIEWCH+56*8),<(VIEWCH+57*8),<(VIEWCH+58*8),<(VIEWCH+59*8),<(VIEWCH+60*8),<(VIEWCH+61*8),<(VIEWCH+62*8),<(VIEWCH+63*8)
        .byte <(VIEWCH+64*8),<(VIEWCH+65*8),<(VIEWCH+66*8),<(VIEWCH+67*8),<(VIEWCH+68*8),<(VIEWCH+69*8),<(VIEWCH+70*8),<(VIEWCH+71*8)
        .byte <(VIEWCH+72*8),<(VIEWCH+73*8),<(VIEWCH+74*8),<(VIEWCH+75*8),<(VIEWCH+76*8),<(VIEWCH+77*8),<(VIEWCH+78*8),<(VIEWCH+79*8)
        .byte <(VIEWCH+80*8),<(VIEWCH+81*8),<(VIEWCH+82*8),<(VIEWCH+83*8),<(VIEWCH+84*8),<(VIEWCH+85*8),<(VIEWCH+86*8),<(VIEWCH+87*8)
        .byte <(VIEWCH+88*8),<(VIEWCH+89*8),<(VIEWCH+90*8),<(VIEWCH+91*8),<(VIEWCH+92*8),<(VIEWCH+93*8),<(VIEWCH+94*8),<(VIEWCH+95*8)
        .byte <(VIEWCH+96*8),<(VIEWCH+97*8),<(VIEWCH+98*8),<(VIEWCH+99*8),<(VIEWCH+100*8),<(VIEWCH+101*8),<(VIEWCH+102*8),<(VIEWCH+103*8)
        .byte <(VIEWCH+104*8),<(VIEWCH+105*8),<(VIEWCH+106*8),<(VIEWCH+107*8),<(VIEWCH+108*8),<(VIEWCH+109*8),<(VIEWCH+110*8),<(VIEWCH+111*8)
        .byte <(VIEWCH+112*8),<(VIEWCH+113*8),<(VIEWCH+114*8),<(VIEWCH+115*8),<(VIEWCH+116*8),<(VIEWCH+117*8),<(VIEWCH+118*8),<(VIEWCH+119*8)
        .byte <(VIEWCH+120*8)
cellhi:
        .byte >(VIEWCH+0*8),>(VIEWCH+1*8),>(VIEWCH+2*8),>(VIEWCH+3*8),>(VIEWCH+4*8),>(VIEWCH+5*8),>(VIEWCH+6*8),>(VIEWCH+7*8)
        .byte >(VIEWCH+8*8),>(VIEWCH+9*8),>(VIEWCH+10*8),>(VIEWCH+11*8),>(VIEWCH+12*8),>(VIEWCH+13*8),>(VIEWCH+14*8),>(VIEWCH+15*8)
        .byte >(VIEWCH+16*8),>(VIEWCH+17*8),>(VIEWCH+18*8),>(VIEWCH+19*8),>(VIEWCH+20*8),>(VIEWCH+21*8),>(VIEWCH+22*8),>(VIEWCH+23*8)
        .byte >(VIEWCH+24*8),>(VIEWCH+25*8),>(VIEWCH+26*8),>(VIEWCH+27*8),>(VIEWCH+28*8),>(VIEWCH+29*8),>(VIEWCH+30*8),>(VIEWCH+31*8)
        .byte >(VIEWCH+32*8),>(VIEWCH+33*8),>(VIEWCH+34*8),>(VIEWCH+35*8),>(VIEWCH+36*8),>(VIEWCH+37*8),>(VIEWCH+38*8),>(VIEWCH+39*8)
        .byte >(VIEWCH+40*8),>(VIEWCH+41*8),>(VIEWCH+42*8),>(VIEWCH+43*8),>(VIEWCH+44*8),>(VIEWCH+45*8),>(VIEWCH+46*8),>(VIEWCH+47*8)
        .byte >(VIEWCH+48*8),>(VIEWCH+49*8),>(VIEWCH+50*8),>(VIEWCH+51*8),>(VIEWCH+52*8),>(VIEWCH+53*8),>(VIEWCH+54*8),>(VIEWCH+55*8)
        .byte >(VIEWCH+56*8),>(VIEWCH+57*8),>(VIEWCH+58*8),>(VIEWCH+59*8),>(VIEWCH+60*8),>(VIEWCH+61*8),>(VIEWCH+62*8),>(VIEWCH+63*8)
        .byte >(VIEWCH+64*8),>(VIEWCH+65*8),>(VIEWCH+66*8),>(VIEWCH+67*8),>(VIEWCH+68*8),>(VIEWCH+69*8),>(VIEWCH+70*8),>(VIEWCH+71*8)
        .byte >(VIEWCH+72*8),>(VIEWCH+73*8),>(VIEWCH+74*8),>(VIEWCH+75*8),>(VIEWCH+76*8),>(VIEWCH+77*8),>(VIEWCH+78*8),>(VIEWCH+79*8)
        .byte >(VIEWCH+80*8),>(VIEWCH+81*8),>(VIEWCH+82*8),>(VIEWCH+83*8),>(VIEWCH+84*8),>(VIEWCH+85*8),>(VIEWCH+86*8),>(VIEWCH+87*8)
        .byte >(VIEWCH+88*8),>(VIEWCH+89*8),>(VIEWCH+90*8),>(VIEWCH+91*8),>(VIEWCH+92*8),>(VIEWCH+93*8),>(VIEWCH+94*8),>(VIEWCH+95*8)
        .byte >(VIEWCH+96*8),>(VIEWCH+97*8),>(VIEWCH+98*8),>(VIEWCH+99*8),>(VIEWCH+100*8),>(VIEWCH+101*8),>(VIEWCH+102*8),>(VIEWCH+103*8)
        .byte >(VIEWCH+104*8),>(VIEWCH+105*8),>(VIEWCH+106*8),>(VIEWCH+107*8),>(VIEWCH+108*8),>(VIEWCH+109*8),>(VIEWCH+110*8),>(VIEWCH+111*8)
        .byte >(VIEWCH+112*8),>(VIEWCH+113*8),>(VIEWCH+114*8),>(VIEWCH+115*8),>(VIEWCH+116*8),>(VIEWCH+117*8),>(VIEWCH+118*8),>(VIEWCH+119*8)
        .byte >(VIEWCH+120*8)
