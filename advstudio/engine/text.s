; ============================================================================
;  text window, menus, frame
; ============================================================================

; clear the text window and put the cursor at its top
cleartext:
        lda #C_WHITE
        sta tcol
        lda #TXT_R-TXT_L+1
        sta t1
        lda txbot
        sec
        sbc txtop
        clc
        adc #1
        sta t2
        ldx #TXT_L
        ldy txtop
        lda #32
        jsr fillrect
        lda #TXT_L
        sta tx
        lda txtop
        sta ty
        rts

clearmenu:
        lda #40
        sta t1
        lda #1
        sta t2
        ldx #0
        ldy #MENUROW
        lda #32
        jmp fillrect

; new line in the text window (with a "more" pause when full)
newline:
        lda #TXT_L
        sta tx
        inc ty
        lda txbot
        cmp ty
        bcs @ok
        jsr more
@ok:    rts

more:
        jsr clearmenu
        ldx #15
        ldy #MENUROW
        jsr at
        lda #C_YELLOW
        sta tcol
        jsr putsi
        .word txt_more
        jsr getkey
        jsr clearmenu
        jmp cleartext

; say the $ff-terminated text at p2 with word wrap; p2 ends after the terminator
say:
        lda #C_WHITE
        sta tcol
        lda tx                  ; every text starts on a new line
        cmp #TXT_L
        beq @word
        jsr newline
@word:  ldy #0
        lda (p2),y
        cmp #$ff
        beq @end
        cmp #$fd                ; new line code
        bne @nolf
        jsr newline
        jsr @adv1
        jmp @word
@nolf:  cmp #32
        bne @len
        ; a space: print it unless at the start of a line
        lda tx
        cmp #TXT_L
        beq @sk
        cmp #TXT_R+1
        bcc @sp
        jsr newline             ; a space at the end of a line starts the next
        jmp @sk
@sp:    lda #32
        jsr @emit
@sk:    jsr @adv1
        jmp @word
@len:   ldy #0                  ; length of the word
@ll:    lda (p2),y
        cmp #32
        beq @have
        cmp #$ff
        beq @have
        cmp #$fd
        beq @have
        iny
        bne @ll
@have:  sty t1
        lda tx
        clc
        adc t1
        cmp #TXT_R+2
        bcc @fits
        jsr newline
@fits:  ldy #0
@wl:    lda (p2),y
        cmp #32
        beq @word
        cmp #$ff
        beq @end
        cmp #$fd
        beq @word
        jsr @emit
        jsr @adv1
        jmp @wl
@end:   jsr @adv1               ; skip the terminator
        rts
@adv1:  inc p2
        bne @a
        inc p2+1
@a:     rts
@emit:  pha
        lda tx
        cmp #TXT_R+1
        bcc @e2
        jsr newline
@e2:    ldx tx
        ldy ty
        jsr at
        pla
        jsr putc
        inc tx
        ldy #0
        rts

; say a string held in the engine (address in A/X = lo/hi)
sayconst:
        sta p2
        stx p2+1
        jmp say

; "press a key" prompt
pause:
        jsr clearmenu
        ldx #12
        ldy #MENUROW
        jsr at
        lda #C_YELLOW
        sta tcol
        jsr putsi
        .word txt_press
        jsr getkey
        jmp clearmenu

; ---- menus ---------------------------------------------------------------
; a menu of t1 options whose $ff-terminated labels follow each other at p2.
; Returns A = 1..n; p2 ends after the last label.
menu:
        lda t1
        sta menun
        jsr menuat
        ldx #0
@opt:   stx menui
        ldy #0
        lda (p2),y
        sta menukey,x           ; first letter = the key
        lda #C_YELLOW
        sta tcol
        lda (p2),y
        jsr putc
        lda #C_WHITE
        sta tcol
@ch:    inc p2
        bne @c2
        inc p2+1
@c2:    ldy #0
        lda (p2),y
        cmp #$ff
        beq @nx
        jsr putc
        jmp @ch
@nx:    inc p2
        bne @c3
        inc p2+1
@c3:    jsr putsp
        ldx menun               ; (two spaces between options; one when there are 7 or more)
        cpx #7
        bcs @c4
        jsr putc
@c4:    ldx menui
        inx
        cpx menun
        bne @opt
@wait:  jsr getkey
        cmp #$31                ; digits 1..n
        bcc @let
        cmp #$3a
        bcs @let
        sec
        sbc #$30
        cmp menun
        beq @ok
        bcs @wait
@ok:    pha
        jsr clearmenu
        pla
        rts
@let:   and #$7f
        sec
        sbc #$40                ; PETSCII letter -> screen code
        ldx #0
@f:     cmp menukey,x
        beq @got
        inx
        cpx menun
        bne @f
        cmp #-$40+13 & $ff      ; RETURN picks the first option
        beq @ret
        jmp @wait
@ret:   ldx #0
@got:   inx
        txa
        jmp @ok

; a menu whose labels are in the engine: A/X = address, Y = count
menuconst:
        sta p2
        stx p2+1
        sty t1
        jmp menu

; ---- frame ---------------------------------------------------------------
FR_H = 249
FR_V = 250
FR_TL = 251
FR_TR = 252
FR_BL = 253
FR_BR = 254

drawframe:
        lda zfram  
        sta tcol
        ; view box: columns 0-12, rows 0-12
        ldx #0
        ldy #0
        jsr at
        lda #FR_TL
        jsr putc
        ldx #11
@t:     lda #FR_H
        stx t1
        jsr putc
        ldx t1
        dex
        bne @t
        lda #FR_TR
        jsr putc
        ldx #0
        ldy #12
        jsr at
        lda #FR_BL
        jsr putc
        ldx #11
@b:     lda #FR_H
        stx t1
        jsr putc
        ldx t1
        dex
        bne @b
        lda #FR_BR
        jsr putc
        ldy #1
@s:     sty t2
        ldx #0
        jsr at
        lda #FR_V
        jsr putc
        ldx #12
        ldy t2
        jsr at
        lda #FR_V
        jsr putc
        ldy t2
        iny
        cpy #12
        bne @s
        ; line above the text window
        ldx #0
        ldy #13
        jsr at
        ldx #40
@h:     lda #FR_H
        stx t1
        jsr putc
        ldx t1
        dex
        bne @h
        rts

; frame characters (249-255)
framechars:
        .byte $00,$00,$ff,$00,$00,$ff,$00,$00   ; horizontal (double line)
        .byte $24,$24,$24,$24,$24,$24,$24,$24   ; vertical (double line)
        .byte $00,$00,$3f,$20,$20,$27,$24,$24   ; top left
        .byte $00,$00,$fc,$04,$04,$e4,$24,$24   ; top right
        .byte $24,$24,$27,$20,$20,$3f,$00,$00   ; bottom left
        .byte $24,$24,$e4,$04,$04,$fc,$00,$00   ; bottom right
        .byte $ff,$ff,$ff,$ff,$ff,$ff,$ff,$ff   ; block

txt_more:  .scr "- MORE -"
           .byte $ff
txt_press: .scr "PRESS ANY KEY"
           .byte $ff
