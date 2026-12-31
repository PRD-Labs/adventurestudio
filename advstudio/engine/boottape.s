; ============================================================================
;  The datasette start (BOOT, the first file of the game tape - recorded the KERNAL's way, so
;  LOAD finds it; every other file is in the studio's turbo recording, tape.py).
;
;  BOOT asks whether a new save tape is to be made: if so, every file the game will ever write
;  (the saved games, the graveyard, the taverns' places, the pawnbrokers' shelves ...) is
;  recorded on a blank tape at its largest size, so that later each can be recorded over in its
;  own place.  Then it puts a resident part at $0400-$07ff (the KERNAL's own screen: the game's
;  is at $4800) and points the KERNAL's LOAD, SAVE and OPEN vectors at it, and loads the REU
;  start (with an REU it reads the whole game tape into it in one go; without, the game starts).
;
;  The resident part, for the tape (device 1):
;    LOAD of one of the game's files - the turbo loader: it finds the file by its name from
;         wherever the tape is (each name is the only one of its kind, so from the start of the
;         tape it is always found).  Not there (the end of the tape) or a tape error: it asks
;         for the tape to be wound back, and tries again.  With more than one game tape, it
;         asks for the right one (a map's tape from a table; its wall set and pictures are on
;         it; anything else on tape 1).
;    LOAD of one of the save tape's files - the KERNAL's own routines (asking for the save tape).
;    SAVE (the save tape) - the file at its full size, the size it was recorded at, so it fits
;         its place exactly; the player is asked to wind to it and press RECORD and PLAY.
;    OPEN of the command channel (a disk's scratch) - nothing: a tape place is recorded over.
;  The KERNAL's tape routines use the cassette buffer ($033C-$03FB), where the engine's GAME6
;  is, and on a read error the bottom of the stack page: both are put aside and back.  Save-tape
;  files are only read and written inside the TAV and TAV2 overlays (and the wall set behind
;  them is loaded again after), so the cassette buffer waits at CSAVE, in the wall set's room.
;  The studio appends the tables after "tables:".
; ============================================================================
CHROUT  = $ffd2
GETIN   = $ffe4
SETLFS  = $ffba
SETNAM  = $ffbd
GSCR    = $4800+24*40           ; the game's bottom line, and its colours
GCOL    = $d800+24*40
CBUF    = $033c                 ; the KERNAL's cassette buffer (192)
SPLIT   = 352                   ; the turbo's dividing line: a 0 is shorter, a 1 longer (cycles)
TSAVE   = $80                   ; lastt: the save tape is in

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
        lda #<t_boot
        ldy #>t_boot
        jsr prt
        lda #<boot_end          ; the resident part to $0400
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
        ldx #1                  ; (the vectors as they were: the KERNAL's tape routines behind)
@v:     lda $0330,x
        sta oldl,x
        lda $0332,x
        sta olds,x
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
        lda #1                  ; (the game tape is in)
        sta lastt
        lda #0                  ; (no KERNAL messages, ever)
        sta $9d
        lda #<CBUFAT            ; the KERNAL's cassette buffer: away from GAME6 ($033C-),
        sta $b2                 ; into the wall set's room above the TAV overlay (the save
        lda #>CBUFAT            ; tape is only ever used inside the overlays: the wall set is
        sta $b3                 ; loaded again after them)
        cli
        lda #<t_ask             ; a new save tape?
        ldy #>t_ask
        jsr prt
@k:     jsr GETIN
        cmp #'N'
        beq @go
        cmp #'Y'
        bne @k
        jsr initsave
@go:    ldx #CHAINN-1           ; the last step from $0340: REU loads over this program
@ch:    lda chain0,x
        sta $0340,x
        dex
        bpl @ch
        jmp $0340

; ---- a new save tape: every file the game writes, at its full size, in the table's order ----
initsave:
        lda #<t_blank
        ldy #>t_blank
        jsr prt
        jsr waitk
        jsr waitplay
        lda #0                  ; 2K of 0s at $c000, the shelves' first contents at $c800
        tay
@z:     sta $c000,y
        sta $c100,y
        sta $c200,y
        sta $c300,y
        sta $c400,y
        sta $c500,y
        sta $c600,y
        sta $c700,y
        iny
        bne @z
        ldy #PWDEFN-1
@pw:    lda pwdef,y
        sta $c800,y
        dey
        bpl @pw
        lda #<stab
        sta $fb
        lda #>stab
        sta $fc
@f:     ldy #0
        lda ($fb),y             ; the name's length (0: the end)
        bne @one
        lda #3                  ; the end: END, with the KERNAL's end-of-tape block after it
        ldx #<t_end             ; (SA 2) - a search past every file stops there, "not found",
        ldy #>t_end             ; instead of playing on into blank tape
        jsr SETNAM
        lda #1
        tax
        ldy #2
        jsr SETLFS
        lda #$00
        sta $c1
        sta $ae
        lda #$c0
        sta $c2
        sta $af
        inc $ae
        jsr saver
        lda #TSAVE              ; (the save tape is in now: the game tape is asked for)
        sta lastt
        lda #<t_ready
        ldy #>t_ready
        jmp prt
@one:   sta $fd
        lda #13
        jsr CHROUT
        ldy #1
@pn:    lda ($fb),y
        jsr CHROUT
        cpy $fd
        iny
        bcc @pn
        lda $fd                 ; SETNAM: the name after its length
        ldx $fb
        ldy $fc
        inx
        bne @nn
        iny
@nn:    stx $fe                 ; (the name's address, kept: the marker first)
        sty $ff
        ldy #0                  ; the marker: the name with a left arrow for its first letter
@mk:    lda ($fe),y
        sta MNAME,y
        iny
        cpy $fd
        bne @mk
        lda #$5f
        sta MNAME
        lda $fd
        ldx #<MNAME
        ldy #>MNAME
        jsr SETNAM
        lda #1
        tax
        ldy #0
        jsr SETLFS
        lda #$00                ; (a byte of it: from $c000)
        sta $c1
        sta $ae
        lda #$c0
        sta $c2
        sta $af
        inc $ae
        jsr saver
        bcs @stop
        lda $fd
        ldx $fe
        ldy $ff
        jsr SETNAM
        lda #1
        tax
        ldy #0
        jsr SETLFS
        ldy $fd                 ; then its size and what it holds
        iny
        lda ($fb),y
        sta $ff                 ; (size, low)
        iny
        lda ($fb),y
        tax                     ; (size, high)
        iny
        lda ($fb),y             ; 0: 0s, 1: the shelves
        beq @zero
        lda #$c8
        .byte $2c
@zero:  lda #$c0
        sta $c2
        sta $af
        lda #0
        sta $c1
        lda $ff
        sta $ae
        txa
        clc
        adc $af
        sta $af
        lda #0
        sta $9d                 ; (no KERNAL messages)
        jsr saver
        bcs @stop
        lda $fd                 ; the next entry: length, name, size 2, kind 1
        clc
        adc #4
        adc $fb
        sta $fb
        bcc @f
        inc $fc
        bne @f
@stop:  lda #<t_stopped
        ldy #>t_stopped
        jmp prt

saver:  jmp (olds)              ; the KERNAL's SAVE itself

waitplay:                       ; until a datasette key is down
        lda $01
        and #$10
        bne waitplay
        rts

prt:    sta $fb                 ; (zero-terminated, through the KERNAL)
        sty $fc
        ldy #0
@c:     lda ($fb),y
        beq @e
        jsr CHROUT
        iny
        bne @c
@e:     rts

; the start: REU, the next file on the game tape (it starts the game, with or without an REU)
chain0:
        .org $0340
chain:  lda #1
        ldx #1
        ldy #1
        jsr SETLFS
        lda #3
        ldx #<n_reu
        ldy #>n_reu
        jsr SETNAM
        lda #0
        jsr $ffd5
        bcs chain
        jmp $080d
n_reu:  .text "REU"
chain_end:
CHAINN  = chain_end-chain
        .org chain0+CHAINN

t_boot: .byte 147
        .text "THE GAME TAPE: STARTING..."
        .byte 13, 0
t_ask:  .byte 13
        .text "MAKE A NEW SAVE TAPE (Y/N)?"
        .byte 13, 0
t_blank:.byte 13
        .text "TAKE OUT THE GAME TAPE AND PUT IN A"
        .byte 13
        .text "BLANK ONE. PRESS RECORD AND PLAY ON"
        .byte 13
        .text "THE DATASETTE, THEN A KEY."
        .byte 13, 0
t_ready:.byte 13, 13
        .text "THE SAVE TAPE IS READY. NOTE THE"
        .byte 13
        .text "COUNTER AT EACH FILE ABOVE, AND REWIND"
        .byte 13
        .text "IT BEFORE IT'S NEXT USED: THE C64 CAN"
        .byte 13
        .text "ONLY PLAY A TAPE FORWARDS."
        .byte 13, 0
t_end:  .text "END"
t_stopped:
        .byte 13
        .text "STOPPED: THE SAVE TAPE ISN'T COMPLETE."
        .byte 13, 0
boot_end:

; ---- the resident part ------------------------------------------------------------------
KB      = $ff40                 ; under the KERNAL ROM (free: the combat bitmap ends at $ff3f)
hbuf    = KB                 ; 21: a turbo header
VARS    = $0259                 ; the KERNAL's open-file tables (30): no file is ever OPENed here
hv      = VARS
hx      = VARS+1
hy      = VARS+2
c0      = VARS+3
t       = VARS+4
gx      = VARS+5
pm      = VARS+6
pscr    = VARS+7
store   = VARS+8
rem     = VARS+9                ; 2
xsum    = VARS+11
bval    = VARS+12
acc     = VARS+13
port    = VARS+14
kp      = VARS+15
lastt   = VARS+16               ; 1 the game tape is in, TSAVE the save tape
vic     = VARS+17               ; 5
zs      = VARS+22               ; 8: the SAVE's workings, while its marker is found
MNAME   = CBUFAT+192            ; 16: a marker's name (in the overlays' room, as the buffer)
MDATA   = CBUFAT-12             ; a marker's byte; an empty file's first
        .org $0400
hload:  sta hv                  ; LOAD: A load/verify, the address at $c3/$c4
        lda $ba
        cmp #1
        bne @k
        jsr classify
        bne @sv
        jmp tload
@k:     lda hv
        jmp (oldl)
@sv:    lda lastt               ; the save tape: the KERNAL's routines
        cmp #TSAVE
        beq @in
        ldx #M_SLOAD
        jsr prompt
        lda #TSAVE
        sta lastt
@in:    lda #0
        sta $9d
        lda hv
        jsr loadr
        bcc @r
        ldx #M_NF               ; not there: wound past it - back, and again (X: it isn't on
        jsr prompt              ; the tape at all)
        lda c0
        cmp #'X'
        bne @in
        lda #4
        sec
@r:     rts

hsave:  lda $ba                 ; SAVE
        cmp #1
        bne @go
        jsr classify
        beq @go                 ; (not one of the save tape's: as it is)
        asl a                   ; the file's full size: the size of its place on the tape
        tax
        clc
        lda $c1
        adc sizes-2,x
        sta $ae
        lda $c2
        adc sizes-1,x
        sta $af
        jsr mark                ; the tape stopped right at the file's place (C set: X)
        bcs @r
        ldx #M_REC
        jsr prompt
        lda #TSAVE
        sta lastt
@go:    jmp (olds)
@r:     rts

; the file's marker found on the save tape (it's the name with a left arrow first: recorded
; before each file when the tape was made), so the tape is stopped at the file's very place
mark:   ldx #ZN-1               ; (the SAVE's workings kept)
@s:     ldy zl,x
        lda $0000,y
        sta zs,x
        dex
        bpl @s
        ldx #M_SLOAD
        jsr prompt
@try:   ldy #15                 ; the marker's name, 16 letters (so only it matches)
@n:     lda #32
        cpy $b7
        bcs @sp
        lda ($bb),y
@sp:    sta MNAME,y
        dey
        bne @n
        lda #$5f
        sta MNAME
        lda #16
        sta $b7
        lda #<MNAME
        sta $bb
        lda #>MNAME
        sta $bc
        lda #<MDATA
        sta $c3
        lda #>MDATA
        sta $c4
        lda #0                  ; (SA 0; and A 0: LOAD, not VERIFY)
        sta $b9
        jsr loadr
        php
        ldx #ZN-1               ; (and back)
@r:     ldy zl,x
        lda zs,x
        sta $0000,y
        dex
        bpl @r
        plp
        bcc @ok
        ldx #M_NF               ; not there: back, and again (X: not recorded)
        jsr prompt
        lda c0
        cmp #'X'
        bne @try
        sec
@ok:    rts
zl:     .byte $ae, $af, $b7, $b9, $bb, $bc, $c1, $c2
ZN      = 8

; a disk's scratch, on a tape (the overlays' scratch jumps here): the place recorded over with
; an empty file (a tavern's place with nobody in it, a grave's body gone)
tscratch:
        lda FNLEN
        ldx #<FNAME
        ldy #>FNAME
        jsr SETNAM
        lda #1
        tax
        ldy #0
        jsr SETLFS
        sty MDATA               ; (Y: 0 still)
        lda #<MDATA
        sta $c1
        lda #>MDATA
        sta $c2
        ldx #<(MDATA+1)
        ldy #>(MDATA+1)
        lda #$c1
        jmp $ffd8

loadr:  jmp (oldl)

; the file named at ($bb), $b7 long: 0 one of the game's (Z set), or the save tape's kind:
; 1 S<id><n>  2 ..I  3 ..S  4 ..P  5 D<id>  6 PW<id>  7 GY<id>  8 G<id><nn>  9 T<tavern><place>
classify:
        ldy #0
        lda ($bb),y
        sta c0
        ldx #1
        jsr idat
        bne @p2
        lda c0
        ldx #5
        cmp #'D'
        beq @x
        ldx #8
        cmp #'G'
        beq @x
        ldx #1                  ; S<id><n>, then I, S or P
        ldy #10
        cpy $b7
        bcs @x
        lda ($bb),y
        inx
        cmp #'I'
        beq @x
        inx
        cmp #'S'
        beq @x
        inx
@x:     txa
        rts
@p2:    ldx #2
        jsr idat
        bne @t
        lda c0
        ldx #6
        cmp #'P'
        beq @x
        inx
        bne @x
@t:     lda c0                  ; T<tavern><place>: a T and a digit last - but TAV2
        cmp #'T'
        bne @no
        ldy $b7
        dey
        lda ($bb),y
        sec
        sbc #$30
        cmp #10
        bcs @no
        cpy #3                  ; (TAV2: the game's - no tavern's name is 2 letters long)
        beq @no
        lda #9
        rts
@no:    lda #0
        rts

; the adventure's id at X in the name? (Z set: yes)
idat:   lda $b7
        sec
        sbc #8
        bcc @n
        stx t
        cmp t
        bcc @n
        txa
        tay
        ldx #0
@l:     lda ($bb),y
        cmp hexid,x
        bne @r
        iny
        inx
        cpx #8
        bne @l
@r:     rts
@n:     lda #1
        rts

; ---- the game tape: the turbo loader -----------------------------------------------------
tload:  lda lastt
        cmp #1
        beq @play
        ldx #M_GTAPE
        jsr prompt
        lda #1
        sta lastt
@play:  lda $01
        and #$10
        beq @go
        ldx #M_PLAY
        jsr prompt
@go:    jsr turbo
        bcc @ok
        ldx #M_NF               ; the end of the tape (or a tape error): wound past it, or it's
        jsr prompt              ; on another tape - back, and again
        jmp @play
@ok:    ldx hx
        ldy hy
        rts

; C clear: loaded, X/Y (hx/hy) its end;  C set: A 1 the end of the tape, 2 a tape error.  It runs with the KERNAL ROM out (hbuf is under it).
turbo:  sei
        lda $01
        sta port
        and #$d8                ; the motor on, the KERNAL out, the I/O in
        ora #$05
        sta $01
        lda $d011               ; the screen off: no bad lines in the timing
        sta vic
        and #$ef
        sta $d011
        lda #<SPLIT
        sta $dc04
        lda #>SPLIT
        sta $dc05
@find:  jsr fsync
        cmp #'E'
        beq @end
        cmp #'H'
        bne @find
        ldy #0
        sty xsum
@h:     jsr rbyte
        sta hbuf,y
        eor xsum
        sta xsum
        iny
        cpy #21
        bne @h
        tax                     ; (the XOR of all 21, its own included: 0)
        bne @find               ; (not a header after all)
        ldy #0
@n:     cpy $b7
        beq @ne
        lda ($bb),y
        cmp hbuf,y
        bne @skip
        iny
        bne @n
@ne:    cpy #16
        beq @mine
        lda hbuf,y
        bne @skip
@mine:  lda $c3
        ldx $c4
        ldy $b9
        beq @dst
        lda hbuf+16             ; (,1: the header's own address)
        ldx hbuf+17
@dst:   sta stv
        stx stv+1
        lda #1
        jsr data
        bne @bad
        lda stv
        sta hx
        lda stv+1
        sta hy
        clc
        bcc fin
@skip:  lda #0                  ; someone else's: read past it
        jsr data
        jmp @find
@bad:   lda #2
        .byte $2c
@end:   lda #1
        sec
fin:    php
        pha
        lda port                ; the motor off, the KERNAL in
        sta $01
        jsr $fddd               ; the KERNAL's interrupt timer again (its own set-up)
        lda vic
        sta $d011
        pla
        plp
        cli
        rts

; the file's data packet (A 1: kept at stv; 0: read past) -> Z clear on a bad one
data:   sta store
        jsr fsync
        cmp #'D'
        bne @r
        lda hbuf+18
        sta rem
        lda hbuf+19
        sta rem+1
        lda #0
        sta xsum
@b:     lda rem
        ora rem+1
        beq @e
        jsr rbyte
        tay
        eor xsum
        sta xsum
        tya
        ldx store
        beq @ns
stv     = *+1                   ; (where the next byte goes)
        sta $ffff
        inc stv
        bne @ns
        inc stv+1
@ns:    lda rem
        bne @d
        dec rem+1
@d:     dec rem
        jmp @b
@e:     jsr rbyte
        eor xsum
@r:     rts

fsync:  lda #0                  ; the sync bytes $A5 $5A, then the kind -> A
        sta bval
@s:     jsr rbit
        rol bval
        lda bval
        cmp #$a5
        bne @s
        jsr rbyte
        cmp #$5a
        bne fsync
rbyte:  ldx #8                  ; 8 bits, the high one first -> A
@b:     jsr rbit
        rol bval
        dex
        bne @b
        lda bval
        rts
rbit:   lda #0                  ; the next pulse -> C: 1 if it was long (timer A ran out)
        sta acc
@w:     lda $dc0d
        ora acc
        sta acc
        and #$10
        beq @w
        lda #$19                ; (timer A again from SPLIT, one shot)
        sta $dc0e
        lda acc
        lsr a
        rts

; ---- asking the player: message X (msgs: screen codes; $FE the file's name; $FF the end) on
; the game's bottom line (cleared again after: the game draws it again with its next menu), or
; through the KERNAL before the game has begun.  Then a key - or, for M_PLAY, a datasette key.
prompt: stx pm
        lda $0288               ; (0: the game's own screen)
        eor #$48
        sta pscr
        jsr clrow
        ldx pm
        ldy #1
@m:     lda msgs,x
        cmp #$ff
        beq @e
        cmp #$fe
        bne @ch
        stx t
        ldx #0
@nm:    cpx $b7
        beq @nd
        sty gx
        txa
        tay
        lda ($bb),y
        ldy gx
        and #$3f                ; (letters to screen codes; digits and spaces as they are)
        jsr emit
        inx
        bne @nm
@nd:    ldx t
        bne @nx
@ch:    jsr emit
@nx:    inx
        bne @m
@e:     ldx pm                  ; the answer: a datasette key (M_PLAY) or any key
        cpx #M_PLAY
        bne @k
@p:     lda $01
        and #$10
        bne @p
        beq clrow
@k:     jsr waitk
clrow:  lda $0288               ; the bottom line empty (the game's), or a new line (the KERNAL's)
        cmp #$48
        bne @cr
        ldx #39
@c:     lda #32
        sta GSCR,x
        lda #1
        sta GCOL,x
        dex
        bpl @c
        rts
@cr:    lda #13
        jmp CHROUT
emit:   cpy #40                 ; a screen code: at column Y of the bottom line, or out
        bcs @r
        pha
        lda pscr
        bne @k
        pla
        sta GSCR,y
        iny
@r:     rts
@k:     pla
        iny
        cmp #27
        bcs @o
        ora #$40
@o:     jmp CHROUT
waitk:  lda #0
        sta $c6
@w:     jsr GETIN
        beq @w
        sta c0                  ; (the key)
        rts

; the messages (screen codes; $FE the file's name)
M_GTAPE = 0
msgs:   .scr "GAME TAPE: "
M_PLAY  = *-msgs                ; (just "PLAY, KEY" - and a datasette key is waited for)
        .scr "PLAY, KEY"
        .byte $ff
M_NF    = *-msgs
        .byte $fe
        .scr ": REWIND, KEY"
        .byte $ff
M_SLOAD = *-msgs
        .scr "SAVE TAPE "
        .byte $fe
        .scr ": PLAY, KEY"
        .byte $ff
M_REC   = *-msgs
        .scr "RECORD, KEY"
        .byte $ff

oldl:   .word 0
olds:   .word 0
; ---- the studio's tables follow: hexid (the adventure's id, 8 letters) and sizes (the save
;      tape's kinds 1-9: their full sizes); in the boot part pwdef (the shelves' first
;      contents, PWDEFN) and stab (the save tape: length, name, size, kind ... 0)
tables:
