; ============================================================================
;  The REU start (file REU): the same game, with a RAM Expansion Unit (1700, 1764, 1750 or
;  bigger) as a cache for its files.  The first time a file is needed it comes from the drive
;  and a copy goes into the REU; every time after, it comes from the REU at once.
;  Only the game's own files are kept - their names are in the directory this program puts at
;  the start of the REU; the files the game writes (saved games, the tavern, the graveyard)
;  always go to and from the drive.  The REU's size is measured first (a 1700's 128K up to
;  16 MB): the files are kept until it's full, and any that don't fit come from the drive.
;  Without an REU this program just starts the game from the drive, as GAME does.
;  The resident loader lives where the game never goes: $0118-$017f (the stack page's unused
;  bottom), $0200-$0258 (the BASIC input buffer) and $02a7-$02ff; a directory entry is fetched
;  to $0100.  The engine's loadfile JMP is pointed at it, as the EasyFlash cartridge does.
;  Set by the studio: FNAME FNLEN LDF LDFDISK START (the engine), DIRN (the files) and the
;  directory, after rdir.
; ============================================================================
REUC    = $df00                 ; +1 command, +2/3 C64 address, +4/5/6 REU address, +7/8 length
STASH   = $90                   ; C64 -> REU, at once
FETCH   = $91                   ; REU -> C64, at once
EBUF    = $0100                 ; a directory entry, fetched
ldst    = $02f9                 ; 2  where the file goes        (the end of $02a7-$02ff: the
ent     = $02fb                 ; 2  the entry's place in the REU   game's GAME6 fills $0334-$03ff,
rfree   = $02fd                 ; 3  the REU's first free byte      so nothing of ours goes there)
DIRLEN  = 24                    ; name[16] cached[1] REU address[3] length[2] -[2]
CHROUT  = $ffd2

; ---- the BASIC line and the start ----------------------------------------------------
        .org $0801
        .word nl, 10
        .byte $9e
        .text "2061"
        .byte 0
nl:     .word 0
boot:   lda #<t_hello           ; ($080d)
        ldy #>t_hello
        jsr prt
        lda #$a5                ; an REU? a byte there and back
        sta probe
        lda #STASH
        jsr probeio
        lda #$5a
        sta probe
        lda #FETCH
        jsr probeio
        lda probe
        cmp #$a5
        beq @reu
        lda #<t_noreu
        ldy #>t_noreu
        jsr prt
        lda #0
        beq last
@reu:   jsr sizereu             ; how big: rbanks (64K banks)
        lda #<t_reu
        ldy #>t_reu
        jsr prt
        lda rbanks              ; its size in K (255 banks: 16 MB, all of it shown)
        ldx #0
        cmp #255
        bne @sz
        lda #0
        inx
@sz:    sta $fb
        stx $fc
        ldx #6
@k:     asl $fb
        rol $fc
        dex
        bne @k
        jsr prdec
        lda #<t_reu2
        ldy #>t_reu2
        jsr prt
        ldx #0                  ; the resident loader into place
@p1:    lda IMG1,x
        sta $0200,x
        inx
        cpx #IMG1N
        bne @p1
        ldx #0
@p2:    lda IMG2,x
        sta $02a7,x
        inx
        cpx #IMG2N
        bne @p2
        ldx #0
@p3:    lda IMG3,x
        sta $0118,x
        inx
        cpx #IMG3N
        bne @p3
        lda rbanks              ; (the resident loader keeps files up to the REU's end)
        sta capimm
        lda #0                  ; the REU's first free byte: after the directory
        sta rfree+2
        lda #<((DIRN+1)*DIRLEN)
        sta rfree
        lda #>((DIRN+1)*DIRLEN)
        sta rfree+1
        jsr askall              ; everything now, or each file when it's first needed?
        lda #<RDIR              ; the directory -> the start of the REU
        sta REUC+2
        lda #>RDIR
        sta REUC+3
        lda #0
        sta REUC+4
        sta REUC+5
        sta REUC+6
        lda #<((DIRN+1)*DIRLEN)
        sta REUC+7
        lda #>((DIRN+1)*DIRLEN)
        sta REUC+8
        lda #STASH
        sta REUC+1
        lda #1
last:   pha                     ; the last steps from $c000: GAME goes over this program
        ldx #LASTN-1
@l:     lda LASTIMG,x
        sta $c000,x
        dex
        bpl @l
        pla
        sta useit
        jmp lastgo

; the player's choice: A - every one of the game's files into the REU now (each from the
; drive to BUF, then stashed, its entry in RDIR marked - RDIR goes to the REU after this);
; RETURN - each file the first time the game needs it.  (The engine isn't in memory yet,
; so this loads through the KERNAL itself.)
BUF     = $8000                 ; (free until GAME starts; files are at most 20K - the studio checks)
GETIN   = $ffe4
askall: lda #TAPE               ; (from a tape: everything now, in one pass - its order)
        bne @all
        lda #<t_ask
        ldy #>t_ask
        jsr prt
@k:     jsr GETIN
        beq @k
        cmp #13
        beq @r
        cmp #'A'
        bne @k
@all:   lda #<t_all
        ldy #>t_all
        jsr prt
        lda #<RDIR
        sta $fd
        lda #>RDIR
        sta $fe
@f:     ldy #0
        lda ($fd),y
        beq @done
@n:     lda ($fd),y             ; the name's length
        beq @l
        iny
        cpy #16
        bne @n
@l:     tya
        ldx $fd
        ldy $fe
        jsr $ffbd               ; SETNAM
        lda #1
        ldx $ba
        ldy #0
        jsr $ffba               ; SETLFS (to the address given)
        lda #0
        ldx #<BUF
        ldy #>BUF
        jsr $ffd5               ; LOAD -> X/Y its end
        bcs @nx
        stx $fb                 ; its length (end - BUF) -> the entry (+20)
        sty $fc
        sec
        lda $fb
        sbc #<BUF
        ldy #20
        sta ($fd),y
        sta REUC+7
        lda $fc
        sbc #>BUF
        iny
        sta ($fd),y
        sta REUC+8
        ldy #17                 ; its place in the REU -> the entry (+17)
        ldx #0
@a:     lda rfree,x
        sta ($fd),y
        sta REUC+4,x
        iny
        inx
        cpx #3
        bne @a
        clc                     ; rfree += its length
        ldy #20
        lda rfree
        adc ($fd),y
        sta rfree
        iny
        lda rfree+1
        adc ($fd),y
        sta rfree+1
        bcc @c
        inc rfree+2
@c:     lda rfree+2
        cmp rbanks              ; (past the REU's end: it stays on the drive - and the room
        bcc @kp                 ;  it would have taken stays free for the files after it)
        ldy #17
        ldx #0
@u:     lda ($fd),y
        sta rfree,x
        iny
        inx
        cpx #3
        bne @u
        jmp @nx
@kp:    ldy #0                  ; GAME (from a tape, the first file): where it went, for
@gm:    lda ($fd),y             ; lastgo - the tape has gone past it
        cmp gname-$c000+LASTIMG,y
        bne @kq
        iny
        cpy #4
        bne @gm
        lda ($fd),y
        bne @kq
        ldy #17
        ldx #0
@ga:    lda ($fd),y
        sta gram-$c000+LASTIMG,x
        iny
        inx
        cpx #5
        bne @ga
@kq:    ldy #16                 ; kept
        lda #1
        sta ($fd),y
        lda #<BUF
        sta REUC+2
        lda #>BUF
        sta REUC+3
        lda #STASH
        jsr cmd
        lda #'.'
        jsr CHROUT
@nx:    lda $fd
        clc
        adc #DIRLEN
        sta $fd
        bcc @f
        inc $fe
        bne @f
@done:  lda #13
        jsr CHROUT
@r:     rts

probeio:
        ldx #<probe
        stx REUC+2
        ldx #>probe
        stx REUC+3
        ldx #0
        stx REUC+4
        stx REUC+5
        stx REUC+6
        stx REUC+8
        inx
        stx REUC+7
        sta REUC+1
        rts

; the REU's size: a byte to each 64K bank from the top down (a smaller REU wraps round, so
; bank k ends up holding k), then read back from the bottom up - the first bank that doesn't
; hold its own number is the size -> rbanks (255 for 16 MB)
sizereu:
        ldx #255
@w:     stx probe
        lda #STASH
        jsr probeb
        dex
        cpx #255
        bne @w
        ldx #0
@r:     lda #FETCH
        jsr probeb
        cpx probe
        bne @e
        inx
        bne @r
        dex
@e:     stx rbanks
        rts
probeb: pha                     ; A the command, for probe and bank X of the REU
        lda #<probe
        sta REUC+2
        lda #>probe
        sta REUC+3
        lda #0
        sta REUC+4
        sta REUC+5
        sta REUC+8
        stx REUC+6
        lda #1
        sta REUC+7
        pla
        sta REUC+1
        rts
rbanks: .byte 2

; $fb/$fc in decimal
prdec:  ldy #0                  ; (no leading zeros)
        sty $fd
@d:     ldx #0
@s:     lda $fb
        sec
        sbc dlo,y
        pha
        lda $fc
        sbc dhi,y
        bcc @p
        sta $fc
        pla
        sta $fb
        inx
        bne @s
@p:     pla
        txa
        bne @o
        lda $fd
        bne @o
        cpy #4
        bne @n
@o:     txa
        ora #$30
        jsr CHROUT
        inc $fd
@n:     iny
        cpy #5
        bne @d
        rts
dlo:    .byte <10000, <1000, <100, <10, <1
dhi:    .byte >10000, >1000, >100, >10, >1

prt:    sta $fb
        sty $fc
        ldy #0
@c:     lda ($fb),y
        beq @e
        jsr CHROUT
        iny
        bne @c
@e:     rts

probe:  .byte 0
t_hello: .byte 147
        .text "STARTING WITH AN REU..."
        .byte 13, 0
t_reu:  .text "REU FOUND: "
        .byte 0
t_reu2: .text "K. FILES ARE KEPT IN IT."
        .byte 13, 0
t_noreu: .text "NO REU FOUND: THE GAME RUNS FROM THE DRIVE."
        .byte 13, 0
t_ask:  .byte 13
        .text "A      - LOAD EVERYTHING INTO IT NOW"
        .byte 13
        .text "RETURN - EACH FILE WHEN IT'S NEEDED"
        .byte 13, 0
t_all:  .byte 13
        .text "LOADING"
        .byte 0

boot_end:

; ---- the last steps, run at $c000: GAME from the drive, the loader set, and go --------
        .org $c000
lastgo: lda useit               ; GAME in the REU already (a tape's): from there
        beq @ld
        lda gram+3
        ora gram+4
        beq @ld
        lda #<$0801
        sta REUC+2
        lda #>$0801
        sta REUC+3
        ldx #4
@g:     lda gram,x
        sta REUC+4,x
        dex
        bpl @g
        lda #FETCH
        sta REUC+1
        jmp @set
@ld:    lda #1
        ldx $ba
        ldy #1                  ; (GAME's own address: $0801)
        jsr $ffba
        lda #4
        ldx #<gname
        ldy #>gname
        jsr $ffbd
        lda #0
        jsr $ffd5
@set:   lda useit
        beq @go
        lda #<reuload
        sta LDF+1
        lda #>reuload
        sta LDF+2
@go:    jmp START
gname:  .text "GAME"
useit:  .byte 0
gram:   .byte 0, 0, 0, 0, 0     ; GAME's place in the REU and its length (0: not there)
last_end:

; ---- the resident loader (assembled where it runs; the boot copies it there) ------------
        .org $0200
; load the file fname/fnlen to A/X, as the engine's loadfile -> C clear (set: an error)
reuload:
        sta ldst
        stx ldst+1
        lda #0
        sta ent
        sta ent+1
@nx:    jsr getent
        lda EBUF
        beq fill                ; the end: not one of the game's files - the drive
        ldy #0
@c:     cpy FNLEN
        beq @e
        lda EBUF,y
        cmp FNAME,y
        bne @no
        iny
        cpy #16
        bne @c
@e:     cpy #16
        beq @hit
        lda EBUF,y
        beq @hit
@no:    lda ent
        clc
        adc #DIRLEN
        sta ent
        bcc @nx
        inc ent+1
        bne @nx
@hit:   lda EBUF+16
        beq fill                ; not in the REU yet: from the drive, and keep it
        ldx #FETCH
        jsr xfer
        clc
        rts
part1_end:
        .assert part1_end <= $0259, "the REU loader's first part is too big"

        .org $02a7
; from the drive; then, if it's one of the game's files and there's room, into the REU
fill:   lda ldst
        ldx ldst+1
        jsr LDFDISK             ; -> X/Y its end
        bcs @r
        lda EBUF
        beq @ok                 ; (not one of the game's files)
        txa
        sec
        sbc ldst
        sta EBUF+20
        tya
        sbc ldst+1
        sta EBUF+21
        ldx #2
@a:     lda rfree,x
        sta EBUF+17,x
        dex
        bpl @a
        clc
        lda rfree
        adc EBUF+20
        sta rfree
        lda rfree+1
        adc EBUF+21
        sta rfree+1
        bcc @b
        inc rfree+2
@b:     lda rfree+2
capimm  = *+1
        cmp #2                  ; past the REU's end (set by the boot): it stays on the drive
        bcc keep
@ok:    clc
@r:     rts
part2_end:
        .assert part2_end <= ldst, "the REU loader's second part is too big"

        .org $0118
; X = the command, for the file at ldst and the REU address / length in the entry
xfer:   lda ldst
        sta REUC+2
        lda ldst+1
        sta REUC+3
        ldy #4
@r:     lda EBUF+17,y
        sta REUC+4,y
        dey
        bpl @r
        txa
cmd:    php                     ; A = the command, done with the KERNAL out of the way
        sei                     ; (a file under it, at $e000-, is read from the RAM)
        ldy $01
        pha
        lda #$35
        sta $01
        pla
        sta REUC+1
        sty $01
        plp
        rts
keep:   inc EBUF+16             ; the file, and its entry, into the REU
        ldx #STASH
        jsr xfer
        jsr setent
        lda #STASH
        jsr cmd
        clc
        rts
getent: jsr setent              ; the directory entry at ent -> EBUF
        lda #FETCH
        bne cmd
setent: lda #<EBUF
        sta REUC+2
        lda #>EBUF
        sta REUC+3
        lda ent
        sta REUC+4
        lda ent+1
        sta REUC+5
        lda #0
        sta REUC+6
        sta REUC+8
        lda #DIRLEN
        sta REUC+7
        rts
part3_end:
        .assert part3_end <= $0180, "the REU loader's third part is too big"
