; ============================================================================
;  The boot splash: a multicolour bitmap, shown while the game loads (VIC bank 3, like combat)
;  File SPLASH at $c000: screen colours (1000), colour RAM (1000), then this code at $c7d0;
;  file SPLASHB: the bitmap at $e000.  Assembled with the engine's symbols; the studio sets
;  spl_on, spl_bg and spl_time.
; ============================================================================
SPL_COL = $c3e8
RDTIM   = $ffde

        * = $c7d0
        jmp spl_show            ; $c7d0
        jmp spl_hold            ; $c7d3
        jmp spl_boot            ; $c7d6
spl_on:   .byte 1               ; 0: no splash
spl_bg:   .byte 0               ; the background colour
spl_time: .word 180             ; how long it stays at least (jiffies)
spl_t0:   .word 0
spl_tmp:  .byte 0
n_splb: .text "SPLASHB"
        .byte 0

spl_show:
        lda #$ff                ; the random numbers' seed (here: run once, at boot)
        sta $d40e
        sta $d40f
        lda #$80
        sta $d412               ; voice 3 noise
        lda $d41b
        ora #1
        sta rnds
        lda $d012
        sta rnds+1
        lda spl_on
        beq @r
        jsr ldfix
        .word n_splb, $e000
        bcc @ok
        lda #0                  ; (no picture: no splash)
        sta spl_on
@r:     rts
@ok:    ldx #0
@c:     lda SPL_COL,x
        sta $d800,x
        lda SPL_COL+250,x
        sta $d800+250,x
        lda SPL_COL+500,x
        sta $d800+500,x
        lda SPL_COL+750,x
        sta $d800+750,x
        inx
        cpx #250
        bne @c
        lda spl_bg
        sta $d021
        sta $d020
        lda $dd00
        and #$fc                ; VIC bank 3: screen $c000, bitmap $e000
        sta $dd00
        lda #$08
        sta $d018
        lda #$18
        sta $d016
        lda #$3b
        sta $d011
        jsr RDTIM
        sta spl_t0
        stx spl_t0+1
        rts

spl_hold:
        lda spl_on
        beq @r
@w:     lda $c6                 ; a key pressed: on at once
        bne @key
        jsr RDTIM
        sec
        sbc spl_t0
        sta spl_tmp
        txa
        sbc spl_t0+1
        cmp spl_time+1
        bcc @w
        bne @go
        lda spl_tmp
        cmp spl_time
        bcc @w
        bcs @go
@key:   lda #0                  ; (the key isn't passed on to the title)
        sta $c6
@go:    jmp init_screen
@r:     rts
; the rest of the start-up (from main.s's start: here, as it runs only once)
spl_boot:
        lda #TXT_TOP
        sta txtop
        lda #TXT_BOT
        sta txbot
        lda #255
        sta lastwall
        sta lastback
        ; the parts of the game that stay in memory
        jsr ldfix
        .word n_game2, engine2
        jsr ldfix
        .word n_game3, engine3
        jsr ldfix
        .word n_game4, engine4
        jsr ldfix
        .word n_game5, engine5
        jsr ldfix
        .word n_spells, SPHEAD
        jsr ldfix
        .word n_game6, engine6
        jsr ldfix
        .word n_game7, engine9
        jsr spx_init
        jsr ldfix
        .word n_font, CHARSET
        jsr defchars
        jsr mcfont
        jsr ldfix
        .word n_items, ITEMTAB
        jsr spl_hold            ; (its time up, or a key: the game's screen; before TILES, at $f800)
        jsr ldfix
        .word n_tiles, TILEB
        jmp title
spl_end:
        .assert spl_end <= $cb00, "the splash code is too big"
