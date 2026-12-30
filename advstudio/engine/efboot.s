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
        lda #8                  ; saved games: the drive
        sta $ba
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
