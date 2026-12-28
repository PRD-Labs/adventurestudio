; ============================================================================
;  utilities: random numbers, dice, arithmetic, keys, delays
; ============================================================================

init_random:
        lda #$ff
        sta $d40e
        sta $d40f
        lda #$80
        sta $d412               ; voice 3 noise
        lda $d41b
        ora #1
        sta rnds
        lda $d012
        sta rnds+1
        rts

; random byte in A (LFSR mixed with the SID noise)
rnd:
        lda rnds
        asl a
        rol rnds+1
        bcc @n
        eor #$2d
@n:     sta rnds
        eor $d41b
        rts

; A = n (1-255) -> A = 0..n-1
rnd_n:
        stx rx
        sta ra
        jsr rnd
        sta rb
        lda #0
        ldx #8
        sta rc                  ; high byte of rb * ra
@m:     lsr rb
        bcc @s
        clc
        adc ra
@s:     ror a
        ror rc
        dex
        bne @m
        ldx rx
        cmp #0
        rts                     ; A = (r * n) >> 8

; roll dn dice of ds sides, add dp -> res (16 bit)
dice:
        lda dp
        sta res
        lda #0
        sta res+1
        lda dn
        beq @done
        sta t12
@l:     lda ds
        beq @next
        jsr rnd_n
        sec                     ; +1
        adc res
        sta res
        bcc @next
        inc res+1
@next:  dec t12
        bne @l
@done:  rts

; num = A * X (8 x 8 -> 16)
mul8:
        sta ma
        stx mb
        stx mx
        lda #0
        sta num
        sta num+1
        ldx #8
@l:     lsr mb
        bcc @s
        lda num+1
        clc
        adc ma
        sta num+1
@s:     ror num+1
        ror num
        dex
        bne @l
        ldx mx
        rts

; num = num / A (16 / 8), remainder in A
div8:
        stx mx
        sta ma
        lda #0
        ldx #16
@l:     asl num
        rol num+1
        rol a
        bcs @b                  ; (past 255: certainly more than the divisor)
        cmp ma
        bcc @s
@b:     sbc ma                  ; (carry is set either way)
        inc num
@s:     dex
        bne @l
        ldx mx
        rts

; wait for a key -> A (PETSCII)
getkey:
        jsr GETIN
        beq getkey
        sta key
        rts

; short pause: A = frames (approx)
delay:
        sta dly
@f:     lda $d012
        cmp #250
        bne @f
@g:     lda $d012
        cmp #250
        beq @g
        dec dly
        bne @f
        rts

; ---- printing ------------------------------------------------------------
; set print position: X = column, Y = row
at:
        stx ccol
        sty crow
        lda rowlo,y
        clc
        adc ccol
        sta scrp
        sta colp
        lda rowhi,y
        adc #0
        sta scrp+1
        clc
        adc #>(COLRAM-SCREEN)
        sta colp+1
        lda bmmode
        beq @r
        lda scrp+1              ; bitmap screen: colours at BMSCR, pixels at BMAP + row*320 + col*8
        clc
        adc #>(BMSCR-SCREEN)
        sta scrp+1
        lda ccol
        sta bmt
        lda #0
        sta bmt+1
        asl bmt
        rol bmt+1
        asl bmt
        rol bmt+1
        asl bmt
        rol bmt+1
        lda bmrowlo,y
        clc
        adc bmt
        sta bmp
        lda bmrowhi,y
        adc bmt+1
        sta bmp+1
@r:     rts

; put character A at the print position, advance
putc:
        sta pchar
        ldy tobuf
        bne @buf
        ldy bmmode
        bne @bm
        sta (scrp),y
        lda tcol
        sta (colp),y
@adv:   inc scrp
        bne @a
        inc scrp+1
@a:     inc colp
        bne @b
        inc colp+1
@b:     inc ccol
        lda pchar
        rts
@buf:   ldy mbpos
        sta msgbuf,y
        inc mbpos
        rts
@bm:    ; the bitmap screen: 8 bytes of the glyph, its colour in all three places
        ldy #0
        sty bmt+1
        cmp #64
        bcs @hi
        asl a
        rol bmt+1
        asl a
        rol bmt+1
        asl a
        rol bmt+1
        clc
        adc #<MCFONT
        sta ip
        lda bmt+1
        adc #>MCFONT
        sta ip+1
        jmp @cp
@hi:    asl a
        rol bmt+1
        asl a
        rol bmt+1
        asl a
        rol bmt+1
        clc
        adc #<CHARSET
        sta ip
        lda bmt+1
        adc #>CHARSET
        sta ip+1
@cp:    ldy #7
@g:     lda (ip),y
        sta (bmp),y
        dey
        bpl @g
        iny
        lda tcol
        and #15
        sta (colp),y
        sta bmt
        asl a
        asl a
        asl a
        asl a
        ora bmt
        sta (scrp),y
        jsr bmnext
        jmp @adv

; bitmap pointer to the next cell
bmnext:
        lda bmp
        clc
        adc #8
        sta bmp
        bcc @r
        inc bmp+1
@r:     rts

; print the $ff-terminated string at p1
puts:
        ldy #0
        sty t8
@l:     ldy t8
        lda (p1),y
        cmp #$ff
        beq @e
        jsr putc
        inc t8
        bne @l
@e:     rts

; print X characters from p1 (fixed-length field)
putn:
        stx t8
        ldy #0
        sty t7
@l:     ldy t7
        cpy t8
        beq @e
        lda (p1),y
        jsr putc
        inc t7
        bne @l
@e:     rts

; print num (16 bit) in decimal
putnum:
        lda #0
        sta t6                  ; leading zero suppression
        ldx #4
@d:     lda #0
        sta t5
@s:     lda num
        sec
        sbc pow10lo,x
        tay
        lda num+1
        sbc pow10hi,x
        bcc @o
        sta num+1
        sty num
        inc t5
        bne @s
@o:     lda t5
        bne @p
        lda t6
        bne @p
        cpx #0
        bne @skip
@p:     lda t5
        ora #$30
        stx t4
        jsr putc
        ldx t4
        inc t6
@skip:  dex
        bpl @d
        rts

pow10lo: .byte <1, <10, <100, <1000, <10000
pow10hi: .byte >1, >10, >100, >1000, >10000

; print A as a signed number
putsigned:
        bpl @p
        eor #$ff
        clc
        adc #1
        pha
        lda #45                 ; '-'
        jsr putc
        pla
@p:     jsr setnum8
        jmp putnum

; fill a rectangle: X col, Y row, t1 width, t2 height, A char, tcol colour
fillrect:
        sta t3
@row:   stx t4
        sty t5
        jsr at
        ldx t1
@c:     lda t3
        stx t6
        jsr putc
        ldx t6
        dex
        bne @c
        ldx t4
        ldy t5
        iny
        dec t2
        bne @row
        rts

clearscreen:
        lda bmmode
        bne @bm
        ldx #0
@l:     lda #32
        sta SCREEN,x
        sta SCREEN+256,x
        sta SCREEN+512,x
        sta SCREEN+744,x
        lda #C_WHITE
        sta COLRAM,x
        sta COLRAM+256,x
        sta COLRAM+512,x
        sta COLRAM+744,x
        inx
        bne @l
        rts
@bm:    lda #<BMAP              ; clear the bitmap ($e000-$ff3f) and its colours
        sta bmp
        lda #>BMAP
        sta bmp+1
        ldx #31                 ; 31 pages and 64 bytes (the RAM vectors at $fffa stay)
        lda #0
        tay
@p:     sta (bmp),y
        iny
        bne @p
        inc bmp+1
        dex
        bne @p
@q:     sta (bmp),y
        iny
        cpy #64
        bne @q
        ldx #0
@c:     lda #0
        sta BMSCR,x
        sta BMSCR+256,x
        sta BMSCR+512,x
        sta BMSCR+744,x
        lda #C_WHITE
        sta COLRAM,x
        sta COLRAM+256,x
        sta COLRAM+512,x
        sta COLRAM+744,x
        inx
        bne @c
        rts

; row address tables
rowlo:
        .byte <(SCREEN+0*40),<(SCREEN+1*40),<(SCREEN+2*40),<(SCREEN+3*40),<(SCREEN+4*40)
        .byte <(SCREEN+5*40),<(SCREEN+6*40),<(SCREEN+7*40),<(SCREEN+8*40),<(SCREEN+9*40)
        .byte <(SCREEN+10*40),<(SCREEN+11*40),<(SCREEN+12*40),<(SCREEN+13*40),<(SCREEN+14*40)
        .byte <(SCREEN+15*40),<(SCREEN+16*40),<(SCREEN+17*40),<(SCREEN+18*40),<(SCREEN+19*40)
        .byte <(SCREEN+20*40),<(SCREEN+21*40),<(SCREEN+22*40),<(SCREEN+23*40),<(SCREEN+24*40)
rowhi:
        .byte >(SCREEN+0*40),>(SCREEN+1*40),>(SCREEN+2*40),>(SCREEN+3*40),>(SCREEN+4*40)
        .byte >(SCREEN+5*40),>(SCREEN+6*40),>(SCREEN+7*40),>(SCREEN+8*40),>(SCREEN+9*40)
        .byte >(SCREEN+10*40),>(SCREEN+11*40),>(SCREEN+12*40),>(SCREEN+13*40),>(SCREEN+14*40)
        .byte >(SCREEN+15*40),>(SCREEN+16*40),>(SCREEN+17*40),>(SCREEN+18*40),>(SCREEN+19*40)
        .byte >(SCREEN+20*40),>(SCREEN+21*40),>(SCREEN+22*40),>(SCREEN+23*40),>(SCREEN+24*40)

bmrowlo:
        .byte <(BMAP+0*320),<(BMAP+1*320),<(BMAP+2*320),<(BMAP+3*320),<(BMAP+4*320),<(BMAP+5*320),<(BMAP+6*320),<(BMAP+7*320),<(BMAP+8*320),<(BMAP+9*320),<(BMAP+10*320),<(BMAP+11*320),<(BMAP+12*320),<(BMAP+13*320),<(BMAP+14*320),<(BMAP+15*320),<(BMAP+16*320),<(BMAP+17*320),<(BMAP+18*320),<(BMAP+19*320),<(BMAP+20*320),<(BMAP+21*320),<(BMAP+22*320),<(BMAP+23*320),<(BMAP+24*320)
bmrowhi:
        .byte >(BMAP+0*320),>(BMAP+1*320),>(BMAP+2*320),>(BMAP+3*320),>(BMAP+4*320),>(BMAP+5*320),>(BMAP+6*320),>(BMAP+7*320),>(BMAP+8*320),>(BMAP+9*320),>(BMAP+10*320),>(BMAP+11*320),>(BMAP+12*320),>(BMAP+13*320),>(BMAP+14*320),>(BMAP+15*320),>(BMAP+16*320),>(BMAP+17*320),>(BMAP+18*320),>(BMAP+19*320),>(BMAP+20*320),>(BMAP+21*320),>(BMAP+22*320),>(BMAP+23*320),>(BMAP+24*320)
