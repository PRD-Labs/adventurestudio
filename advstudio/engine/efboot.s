; ============================================================================
;  EasyFlash cartridge: start-up and the file loader
; ============================================================================
; Flash: bank 0 holds this code and the directory; the game's files follow from bank 1 on,
; one after another (a bank = 16K, seen at $8000-$BFFF in 16K mode).
;   bank 0 ROMH ($E000 at power-on, Ultimax): reset -> 8K mode -> KERNAL reset
;   bank 0 ROML ($8000): "CBM80" start: KERNAL set up, the loader copied to the
;       cartridge's RAM at $DF00, GAME copied to $0801 and started; the directory at DIR
;   The loader stays in $DF00: the engine's loadfile JMP is pointed at it.  A file that isn't
;   on the cartridge (the saved game) is loaded from the drive (device 8) as before.
; Set by the studio: FNAME FNLEN (the engine's file name), LDF (loadfile's JMP), LDFDISK
; (the drive loader), START (the engine's entry).

EFBANK  = $de00
EFCTRL  = $de02                 ; $04 off, $06 8K, $07 16K, $05 Ultimax (+$80 LED)
DIR     = $8100                 ; directory: 24-byte entries, name[16] bank addr[2] len[2] -
DIRLEN  = 24
LDRIMG  = $9f00                 ; the loader as stored (copied to $DF00)

src     = $ac
dst     = $ae
cnt     = $a6

; ---- bank 0 ROML: the cartridge start -------------------------------------------
        * = $8000
        .word coldstart, coldstart
        .byte $c3, $c2, $cd, $38, $30   ; CBM80
coldstart:
        sei
        ldx #$ff
        txs
        cld
        stx $d016
        jsr $fda3               ; IOINIT
        jsr $fd50               ; RAMTAS
        jsr $fd15               ; RESTOR
        jsr $ff5b               ; CINT
        lda $e394               ; ... and the rest of a normal start-up: BASIC's cold start
        cmp #$20                ; begins with two JSRs (the vectors at $0300, BASIC's zero page;
        bne @nb                 ; JiffyDOS sets itself up in the first), as the game would have
        lda $e397               ; after LOAD"GAME",8 - only the banner and READY. are left out
        cmp #$20
        bne @nb
        jsr @b1
        jsr @b2
@nb:    cli
        ldx #0
@c:     lda LDRIMG,x
        sta $df00,x
        inx
        bne @c
        lda #$07                ; 16K mode: bank 0's ROMH at $A000 holds the drive question
        sta EFCTRL
        jsr askdev              ; -> $BA: the drive for saved games
        lda #$06
        sta EFCTRL
        jmp efboot
@b1:    jmp ($e395)
@b2:    jmp ($e398)
        .assert * <= DIR, "the cartridge start-up runs into the directory"

; ---- the loader: assembled for $DF00, stored at LDRIMG -----------------------------
        * = $df00
; load the file fname/fnlen to A/X (as the engine's loadfile) -> C clear
efload:
        sta dst
        stx dst+1
        php
        sei
        lda $01
        sta sv01
        lda #$37
        sta $01
        lda #0
        sta EFBANK
        lda #$07
        sta EFCTRL
        lda #<DIR
        sta src
        lda #>DIR
        sta src+1
@ent:   ldy #0
        lda (src),y
        beq @miss
@cmp:   cpy FNLEN
        beq @end
        lda (src),y
        cmp FNAME,y
        bne @next
        iny
        cpy #16
        bne @cmp
@end:   cpy #16
        beq @hit
        lda (src),y
        beq @hit
@next:  lda src
        clc
        adc #DIRLEN
        sta src
        bcc @ent
        inc src+1
        bne @ent
@miss:  jsr off
        plp
        lda dst
        ldx dst+1
        jmp LDFDISK             ; not on the cartridge: the drive
@hit:   ldy #16
        lda (src),y
        sta bank
        iny
        lda (src),y
        pha
        iny
        lda (src),y
        pha
        iny
        lda (src),y
        sta cnt
        iny
        lda (src),y
        sta cnt+1
        pla
        sta src+1
        pla
        sta src
        lda bank
        sta EFBANK
        ldy #0
@cp:    lda cnt
        ora cnt+1
        beq @done
        lda (src),y
        sta (dst),y
        inc dst
        bne @s
        inc dst+1
@s:     inc src
        bne @d
        inc src+1
        lda src+1
        cmp #$c0
        bne @d
        lda #$80                ; on into the next bank
        sta src+1
        inc bank
        lda bank
        sta EFBANK
@d:     lda cnt
        bne @dl
        dec cnt+1
@dl:    dec cnt
        jmp @cp
@done:  jsr off
        plp
        clc
        rts

off:    lda #$04                ; the cartridge out of the way again
        sta EFCTRL
        lda sv01
        sta $01
        rts

; first thing: GAME to $0801, the engine's loader pointed here, and go
efboot:
        ldx #3
@n:     lda gname,x
        sta FNAME,x
        dex
        bpl @n
        lda #4
        sta FNLEN
        lda #<$0801
        ldx #>$0801
        jsr efload
        lda #<efload
        sta LDF+1
        lda #>efload
        sta LDF+2
        jmp START

gname:  .text "GAME"
sv01:   .byte 0
bank:   .byte 0
efend:

; ---- bank 0 ROMH, seen at $A000 in 16K mode: which drive the saved games go to -------
; (the game itself is on the cartridge; saves, the graveyard and the bank of fallen parties
; are written to a drive: 8 unless the player picks another, 8-30)
CHROUT  = $ffd2
GETIN   = $ffe4
LISTEN  = $ffb1
SECOND  = $ff93
UNLSN   = $ffae
        * = $a000
askdev: lda #8
        sta $ba
askmore:lda #0                  ; (back here after RESTART, with the drive it cleared)
        sta $d020
        sta $d021
        sta rsf
@show:  ldx #0
@t:     lda dvtext,x            ; (clear screen, white, the question)
        beq @num
        jsr CHROUT
        inx
        bne @t
@num:   lda $ba                 ; the number, two digits
        ldx #$2f
        sec
@ten:   inx
        sbc #10
        bcs @ten
        adc #$3a
        pha
        txa
        cmp #$30
        bne @two
        lda #32
@two:   jsr CHROUT
        pla
        jsr CHROUT
        ldx #0
@h:     lda dvhelp,x
        beq @key
        jsr CHROUT
        inx
        bne @h
@key:   jsr GETIN
        beq @key
        cmp #13
        beq @try
        cmp #'R'                ; R: start from scratch (RESTART, on the cartridge), on this drive
        bne @k2
        sta rsf
        beq @try
@k2:
        cmp #32
        beq @try
        cmp #43                 ; + / cursor right / cursor down: up one
        beq @up
        cmp #$1d
        beq @up
        cmp #$11
        beq @up
        cmp #45                 ; - / cursor left / cursor up: down one
        beq @dn
        cmp #$9d
        beq @dn
        cmp #$91
        beq @dn
        bne @key
@up:    ldx $ba
        inx
        cpx #31
        bcc @set
        ldx #8
        bcs @set
@dn:    ldx $ba
        dex
        cpx #8
        bcs @set
        ldx #30
@set:   stx $ba
        jmp @show
@try:   lda #0                  ; is there a drive with that number?
        sta $90
        lda $ba
        jsr LISTEN
        lda #$6f
        jsr SECOND
        jsr UNLSN
        lda $90
        bpl @ok
        ldx #0
@no:    lda dvnone,x
        beq @wait
        jsr CHROUT
        inx
        bne @no
@wait:  jsr GETIN
        beq @wait
        jmp @show
@ok:    lda #147
        jsr CHROUT
        lda rsf
        bne @rs
        rts
@rs:    ldx #6                  ; RESTART to $0801 by the loader, from a few bytes in RAM: the
@nm:    lda rsname,x            ; loader switches the cartridge, and with it this code, away
        sta FNAME,x
        dex
        bpl @nm
        lda #7
        sta FNLEN
        ldx #rsend-rsrun-1
@cp:    lda RSIMG,x
        sta rsrun,x
        dex
        bpl @cp
        jmp rsrun
rsname: .text "RESTART"
dvtext: .byte 147, 5, 13, 13
        .text "  SAVED GAMES GO TO DRIVE "
        .byte 0
dvhelp: .byte 13, 13
        .text "  + OR - TO CHANGE IT, RETURN TO PLAY"
        .byte 13, 13
        .text "  R - START FROM SCRATCH"
        .byte 0
dvnone: .byte 13, 13
        .text "  NO DRIVE ANSWERS TO THAT NUMBER."
        .byte 13
        .text "  PRESS A KEY."
        .byte 0
askend:
        .assert askend <= RSIMG, "the drive question is too big"
RSIMG   = $be00                 ; (rsrun as stored: make_crt puts $0334- here)
rsf     = $02                   ; R pressed

; ---- assembled for $0334 (the tape buffer: nothing there yet), stored at RSIMG ---------------
        * = $0334
rsrun:  lda #<$0801
        ldx #>$0801
        jsr efload
        bcs @back
        jsr $080d               ; (RESTART returns when it is done)
@back:  lda #0                  ; the drive question again
        sta EFBANK
        lda #$07
        sta EFCTRL
        jmp askmore
rsend:

; ---- bank 0 ROMH: seen at $E000 at power-on (Ultimax) ------------------------------
        * = $ff00
reset:  sei
        ldx #$ff
        txs
        cld
        ldx #stubend-stub-1
@c:     lda stub,x
        sta $0200,x
        dex
        bpl @c
        jmp $0200
stub:   lda #$06                ; 8K mode: ROML (CBM80) at $8000, the KERNAL back
        sta EFCTRL
        jmp $fce2               ; the KERNAL's reset: it starts the cartridge
stubend:
nmi:    rti
        * = $fffa
        .word nmi, reset, nmi
