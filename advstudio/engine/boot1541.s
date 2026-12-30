; ============================================================================
;  The 1541 start (file BOOT, the first file on disk 1 of a set of 1541 disks).
;
;  An adventure too big for one 1541 disk is spread over several: disk 1 has the engine, every
;  file that isn't a map's own, and everything the game writes (saved games, the taverns, the
;  graveyard); each disk has maps with their wall sets, backdrops and pictures, and as many of
;  the engine's files as there's room for.  The engine itself knows nothing of this: BOOT puts
;  a resident part at $0400-$07ff (the KERNAL's own screen, which the game never uses: its
;  screen is at $4800) and points the KERNAL's LOAD, SAVE and OPEN vectors at it.
;    LOAD  - a file that isn't on the disk in the drive: which disk has it (a table for the
;            maps, wall sets, backdrops and pictures; disk 1 for everything else), "INSERT
;            DISK n" until that disk is in (each disk has a file DISKn-<the adventure's id>),
;            and the file loaded again.  A file that isn't on its own disk either (a saved
;            game never made): the error, as it was.
;    SAVE, and OPEN of the command channel (scratch) - disk 1 first.
;  The disk in the drive is remembered (a map's file loaded, or a disk asked for), so the drive
;  is only asked when a file is missing, and a save on disk 1 costs nothing extra.
;  Then BOOT runs REU (the REU start - without an REU it starts the game from the drive): its
;  words go to a screen at $3c00, as the resident part is where the KERNAL's screen was.
;  The studio appends the tables (below, after "tables:") to this file before assembling it.
; ============================================================================
CHROUT  = $ffd2
GETIN   = $ffe4
SETLFS  = $ffba
SETNAM  = $ffbd
GSCR    = $4800+24*40           ; the game's bottom line (MENUROW), and its colours
GCOL    = $d800+24*40

        .org $0801
        .word nl, 10
        .byte $9e
        .text "2061"
        .byte 0
nl:     .word 0
boot:   lda #$3c                ; ($080d) the KERNAL's screen to $3c00 (bank 0, the ROM font)
        sta $0288
        lda #$f4
        sta $d018
        ldx #0
@t:     lda t_boot,x
        beq @cp
        jsr CHROUT
        inx
        bne @t
@cp:    lda #M1571              ; a set of 1571 disks: the drive into double-sided mode
        beq @rp                 ; (a 1571 starts as a 1541 on a C64, reading one side)
        lda #5
        ldx #<t_m1
        ldy #>t_m1
        jsr SETNAM
        lda #15
        ldx $ba
        ldy #15
        jsr SETLFS
        jsr $ffc0               ; OPEN (the KERNAL's own: the resident part isn't in yet)
        lda #15
        jsr $ffc3               ; CLOSE
@rp:    lda #<boot_end          ; the resident part to $0400
        sta $fb
        lda #>boot_end
        sta $fc
        lda #0
        sta $fd
        lda #4
        sta $fe
        ldx #4
        ldy #0
@c:     lda ($fb),y
        sta ($fd),y
        iny
        bne @c
        inc $fc
        inc $fe
        dex
        bne @c
        sei
        ldx #1                  ; (the vectors as they were: a fast loader's, JiffyDOS's or the
@v:     lda $0330,x             ;  KERNAL's own - called after the disk is right)
        sta oldl,x
        lda $0332,x
        sta olds,x
        lda $031a,x
        sta oldo,x
        dex
        bpl @v
        lda #<hload
        sta $0330
        lda #>hload
        sta $0331
        lda #<hsave
        sta $0332
        lda #>hsave
        sta $0333
        lda #<hopen
        sta $031a
        lda #>hopen
        sta $031b
        cli
        jmp chain
t_m1:   .text "U0>M1"
t_boot: .byte 147
        .text "DISK 1 OF "
        .byte NDISK+$30
        .text ": STARTING..."
        .byte 13, 0
boot_end:

; ---- the resident part ------------------------------------------------------------------
        .org $0400
hload:  sta hv                  ; LOAD: A load/verify, the address at $c3/$c4
        jsr zsave
        lda #0
        sta tries
@again: lda hv
        jsr loadr
        bcc @ok
        cmp #4                  ; (not "file not found": the error as it is)
        bne @ret
        ldx tries
        bne @nf
        inc tries
        jsr getmask
        cmp cur
        beq @nf                 ; its disk is in: it isn't there
        jsr ensure
        jsr zrest
        jmp @again
@nf:    ldx gmk                 ; a wall set or backdrop that isn't there (an earlier
        cpx #1                  ; dungeon's, on another disk): the engine told none is in
        bne @nb                 ; memory, so the next map that needs it loads it again
        lda #255
        sta LASTWALL
@nb:    cpx #2
        bne @nf2
        lda #255
        sta LASTBACK
@nf2:   lda #4
        sec
@ret:   rts
@ok:    stx hx                  ; (X/Y: the end)
        sty hy
        jsr getmask
        ldx gmk
        bne @k
        sta cur                 ; a map: on its own disk, which is in - and its wall set,
        sta mapd                ; backdrop and pictures are on it too
@k:     ldx hx
        ldy hy
        clc
        rts

hsave:  jsr zsave               ; SAVE: on disk 1
        lda #1
        jsr ensure
        jsr zrest
        jmp (olds)

hopen:  lda $b9                 ; OPEN: the command channel (scratch) - on disk 1
        cmp #15
        bne @go
        jsr zsave
        lda #1
        jsr ensure
        jsr zrest
@go:    jmp (oldo)

; the disk to ask for the file named at ($bb), $b7 long -> A; gmk 0: a map (its disk from the
; table), 1-3: a map's wall set, backdrop or picture (on the map's disk - or disk 1, if that's
; in already), 255: anything else (disk 1)
getmask:
        ldx #0
@row:   lda pfx,x
        beq @other
        sta plen
        stx gx
        clc
        adc #2
        cmp $b7
        bne @next
        ldy #0
@c:     lda ($bb),y
        cmp pfx+1,x
        bne @next
        inx
        iny
        cpy plen
        bne @c
        jsr digit
        bcs @next
        asl
        sta t
        asl
        asl
        adc t
        sta t
        iny
        jsr digit
        bcs @next
        adc t
        ldx gx
        bne @art
        cmp #NMAP
        bcs @other
        tay
        lda tab_MAP,y
        beq @other
        ldx #0
        stx gmk
        rts
@art:   lda gx                  ; (its row: 1 wall sets, 2 backdrops, 3 pictures)
        ldx #0
@d5:    inx
        sec
        sbc #5
        bne @d5
        stx gmk
        lda mapd
        cmp cur
        bne @r
        lda #1
@r:     rts
@next:  lda gx
        clc
        adc #5
        tax
        bne @row
@other: lda #255
        sta gmk
        lda #1
        rts
digit:  lda ($bb),y             ; the digit at Y -> A 0-9 (C set: not a digit)
        sec
        sbc #$30
        cmp #10
        rts

; disk A in the drive (asked for until it is)
ensure: cmp cur
        beq @r
        sta want
        sta mexp+4
@chk:   jsr marker
        bcc @in
        jsr prompt
        jmp @chk
@in:    lda want
        sta cur
@r:     rts

; is disk 'want' in? its file DISKn-<id> loaded (C clear: yes)
marker: lda want
        ora #$30
        sta mname+4
        lda #MNAMEN
        ldx #<mname
        ldy #>mname
        jsr SETNAM
        lda #1
        ldx zs+5                ; (the drive the game was loading from)
        ldy #0
        jsr SETLFS
        lda #<mbuf
        sta $c3
        lda #>mbuf
        sta $c4
        lda #0
        jsr loadr
        bcs @r
        ldx #4
@c:     lda mbuf,x
        cmp mexp,x
        bne @no
        dex
        bpl @c
        clc
        rts
@no:    sec
@r:     rts

; "INSERT DISK n", and a key: on the game's bottom line (its own screen shown for it, and put
; back as it was after), or through the KERNAL before the game has started
prompt: lda want
        ora #$30
        sta pnum
        sta tnum
        lda $0288
        cmp #$48
        beq @game
        ldx #0
@p:     lda tprompt,x
        beq waitk
        jsr CHROUT
        inx
        bne @p
@game:  lda $dd00
        sta vic
        lda $d011
        sta vic+1
        lda $d016
        sta vic+2
        lda $d018
        sta vic+3
        lda $d015
        sta vic+4
        lda vic
        and #$fc
        ora #2
        sta $dd00
        lda #$20
        sta $d018
        lda #$1b
        sta $d011
        lda #$18
        sta $d016
        lda #0
        sta $d015
        ldx #39
@s:     lda GSCR,x
        sta rbuf,x
        lda GCOL,x
        sta rbuf+40,x
        lda pmsg,x
        sta GSCR,x
        lda #1
        sta GCOL,x
        dex
        bpl @s
        jsr waitk
        ldx #39
@b:     lda rbuf,x
        sta GSCR,x
        lda rbuf+40,x
        sta GCOL,x
        dex
        bpl @b
        lda vic
        sta $dd00
        lda vic+1
        sta $d011
        lda vic+2
        sta $d016
        lda vic+3
        sta $d018
        lda vic+4
        sta $d015
        rts
waitk:  lda #0
        sta $c6
@w:     jsr GETIN
        beq @w
        rts

loadr:  jmp (oldl)              ; the LOAD behind the vector
oldl:   .word 0
olds:   .word 0
oldo:   .word 0

; the KERNAL's file workings, kept while a disk is asked for
zsave:  ldx #11
@l:     ldy zl,x
        lda $0000,y
        sta zs,x
        dex
        bpl @l
        rts
zrest:  ldx #11
@l:     ldy zl,x
        lda zs,x
        sta $0000,y
        dex
        bpl @l
        rts
zl:     .byte $ae, $af, $b7, $b8, $b9, $ba, $bb, $bc, $c1, $c2, $c3, $c4

; the start: REU (it starts the game, with or without an REU)
chain:  lda #1
        ldx $ba
        ldy #1
        jsr SETLFS
        lda #3
        ldx #<n_reu
        ldy #>n_reu
        jsr SETNAM
        lda #0
        jsr $ffd5
        bcs @game
        jmp $080d
@game:  lda #4                  ; (no REU program on the disk: the game itself, as GAME)
        ldx #<n_game
        ldy #>n_game
        jsr SETNAM
        lda #0
        jsr $ffd5
        jmp $0810
n_game: .text "GAME"
n_reu:  .text "REU"

pmsg:   .scr " INSERT DISK "
pnum:   .scr "1, THEN PRESS A KEY.          "
tprompt:.byte 13
        .text "INSERT DISK "
tnum:   .text "1, THEN PRESS A KEY."
        .byte 13, 0

cur:    .byte 1                 ; the disk in the drive
mapd:   .byte 1                 ; the disk of the map last loaded
hv:     .byte 0
hx:     .byte 0
hy:     .byte 0
tries:  .byte 0
want:   .byte 0
gmk:    .byte 0
gx:     .byte 0
plen:   .byte 0
t:      .byte 0
zs:     .res 12
vic:    .res 5
mbuf:   .res 8
rbuf:   .res 80
; ---- the studio's tables follow: mexp (the adventure's id + the disk), mname (DISKn-<id>),
;      pfx (rows of 5: the name's length, 4 letters - the map's first; 0 ends), NMAP and
;      tab_MAP (each map's disk)
tables:
