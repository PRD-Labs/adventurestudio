; ============================================================================
;  files: everything is loaded through the KERNAL from the drive the game
;  was started from (works with the CMD HD, 1581, 1541, SD2IEC ...)
; ============================================================================

; load the file named at fname (length fnlen) to address A/X; carry set on error.
; (An EasyFlash cartridge points this JMP at its own loader, which reads the file from
; flash - and comes back here, to the drive, for a file the cartridge hasn't got: SAVE.)
loadfile:
        jmp ldf_disk
ldf_disk:
        sta t1
        stx t2
        lda #1
        ldx device
        ldy #0                  ; secondary address 0: load to X/Y
        jsr SETLFS
        lda fnlen
        ldx #<fname
        ldy #>fname
        jsr SETNAM
        lda #0
        ldx t1
        ldy t2
        jsr LOAD
kerr:   bcc @r                  ; (an error: the drive's error channel read, so its light
        pha                     ; stops flashing - if the adventure asks for that)
        jsr errclr
        pla
        sec
@r:     rts

op_sellmode:                    ; a shop buying from the party, or a pawnbroker: sell.s (TAV2)
        lda #0
        jmp tav2run
op_graveyard:                   ; the shovel's item number (0: none)
        jsr fetch
        sta TVTYPE
        lda #3
        jmp tavrun
burial: lda #6                  ; the fallen party to the graveyard plane
        jmp tavrun

; read the drive's error channel to its end (the message itself isn't needed)
ec_on:  .byte 1                 ; (the studio: 0 leaves the drive's light flashing)
errclr: lda ec_on
        beq @r
        lda device
        jsr $ffb4               ; TALK
        lda #$6f
        jsr $ff96               ; TKSA: channel 15
@l:     jsr $ffa5               ; ACPTR
        ldx $90                 ; (the end, or no answer)
        bne @u
        cmp #13
        bne @l
@u:     jsr $ffab               ; UNTLK
@r:     rts

; ---- calls with their argument written after the JSR (to save room):
;   jsr ldfix / .word name, address     fixname + loadfile
;   jsr ldat / .word address            loadfile (the name already set)
;   jsr fixi / sayi / mbstri / menumsgi / .word x    fixname / sayconst / mb_str / menumsg
inp     = $42                   ; (zero page, 2: the argument's address)
ldfix:  jsr inl                 ; (both inl calls find ldfix's caller at the same depth)
        jsr fixname
ldat:   jsr inl
        jmp loadfile
fixi:   jsr inl
        jmp fixname
sayi:   jsr inl
        jmp sayconst
mbstri: jsr inl
        jmp mb_str
menumsgi:
        jsr inl
        jmp menumsg
clsayi: jsr cleartext           ; jsr clsayi / .word text: a clear text window, then the text
        jmp sayi
charstat:                       ; X's character -> p5, and A = their state (Y = C_STAT)
        jsr charptr
        ldy #C_STAT
        lda (p5),y
        rts
menuat: jsr clearmenu           ; an empty bottom line, the cursor at its start
        ldx #1
        ldy #MENUROW
        jmp at
setnum8:                        ; num = A (8 bits)
        sta num
        lda #0
        sta num+1
        rts
putsp:  lda #32                 ; a space
        jmp putc
putsi:  jsr inl                 ; jsr putsi / .word text: puts the text
        sta p1
        stx p1+1
        jmp puts
setp1i: jsr inl                 ; jsr setp1i / .word x: p1 = x (and A/X = x)
        sta p1
        stx p1+1
        rts
setp2i: jsr inl
        sta p2
        stx p2+1
        rts
; A/X = the word after the JSR that called the routine that called this, and that JSR
; returns after it.
inl:    tsx
        clc
        lda $0103,x
        sta inp
        adc #2
        sta $0103,x
        lda $0104,x
        sta inp+1
        adc #0
        sta $0104,x
        ldy #2
        lda (inp),y
        pha
        dey
        lda (inp),y
        tay
        pla
        tax
        tya
        rts

; file name helpers: name prefix at A/X (4 characters) + 2-digit number in Y
mkname:
        sta p1
        stx p1+1
        sty t1
        ldy #0
@c:     lda (p1),y
        beq @n
        sta fname,y
        iny
        bne @c
@n:     sty t2
        lda t1
        ldx #0
@tens:  cmp #10
        bcc @u
        sbc #10
        inx
        bne @tens
@u:     pha
        txa
        ora #$30
        ldy t2
        sta fname,y
        iny
        pla
        ora #$30
        sta fname,y
        iny
        sty fnlen
        rts

mapname:
        tay
        lda #<n_map
        ldx #>n_map
        jmp mkname
wallname:
        tay
        lda #<n_wall
        ldx #>n_wall
        jmp mkname
backname:
        tay
        lda #<n_back
        ldx #>n_back
        jmp mkname
picname:
        tay
        lda #<n_pic
        ldx #>n_pic
        jmp mkname

; a fixed file name at A/X (zero terminated)
fixname:
        sta p1
        stx p1+1
        ldy #0
@c:     lda (p1),y
        beq @e
        sta fname,y
        iny
        bne @c
@e:     sty fnlen
        rts

; save p1 .. X/Y (end, not included) as the file fname (the old one is scratched first)
savefile:
        stx sf_end
        sty sf_end+1
        jsr scratch
        lda #1
        ldx device
        ldy #0
        jsr SETLFS
        lda fnlen
        ldx #<fname
        ldy #>fname
        jsr SETNAM
        lda #p1
        ldx sf_end
        ldy sf_end+1
        jsr SAVE
        jmp kerr

; scratch the file fname: "S0:name" to the command channel
scratch:
        ldx #2
@c:     lda n_s0,x
        sta msgbuf,x
        dex
        bpl @c
        ldx #3
        ldy #0
@n:     lda fname,y
        sta msgbuf,x
        inx
        iny
        cpy fnlen
        bne @n
        txa
        ldx #<msgbuf
        ldy #>msgbuf
        jsr SETNAM
        lda #15
        ldx device
        ldy #15
        jsr SETLFS
        jsr OPEN
        lda #15
        jsr CLOSE
        jmp CLRCHN

; (saving and loading the game: the overlay, saveload.s)
n_s0:   .text "S0:"

n_game2: .text "GAME2"
        .byte 0
n_game3: .text "GAME3"
        .byte 0
n_game4: .text "GAME4"
        .byte 0
n_game5: .text "GAME5"
        .byte 0
n_game6: .text "GAME6"
        .byte 0
n_game7: .text "GAME7"
        .byte 0
n_spx:  .text "SPX"
        .byte 0
n_spells: .text "SPELLS"
        .byte 0
n_map:  .text "MAP"
        .byte 0
n_wall: .text "WALL"
        .byte 0
n_pic:  .text "PIC"
        .byte 0
n_back: .text "BACK"
        .byte 0
n_save: .text "S"                ; (+ the adventure's id, the game's number, its part)
        .byte 0
n_splash: .text "SPLASH"
        .byte 0
n_start:.text "START"
        .byte 0
n_mons: .text "MONST"
        .byte 0
n_items:.text "ITEMS"
        .byte 0
n_tiles:.text "TILES"
        .byte 0
n_icons:.text "ICONS"
        .byte 0
n_font: .text "FONT"
        .byte 0

