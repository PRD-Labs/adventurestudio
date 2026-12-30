; ============================================================================
;  XFER: characters from one adventure to another on a CMD drive (CMD HD, RAMLink, FD), as one
;  save disk shared by them would let them go.  Each adventure is in a directory of its own,
;  all beside one another in one directory; each has a TAVXFER file (from the studio: its id,
;  title and taverns, with their kinds - one adventure's transfer-out tavern can be another's
;  transfer in and out).  XFER, run from any adventure's directory (or from the one above them),
;  finds the characters each adventure left in its transfer taverns (out, or in and out) and
;  puts them in the transfer in-and-out taverns of the same name in the others:
;    C  copies them to every such adventure (the originals stay: as on one shared disk)
;    M  moves each one: the player picks the adventure, and the original is scratched.
;  A character already in a tavern (the same file) isn't put there again.  Only characters an
;  adventure left itself go out of it - not ones other adventures put there, so that nobody goes
;  round in circles.  The drive is left in the directory XFER was started in.
; ============================================================================
ap      = $57                   ; 2: an adventure's place in ADVT
tp      = $59                   ; 2: a tavern of the source adventure
up      = $5b                   ; 2: a tavern of another
cp      = $5d                   ; 2: anything
XB      = $1800                 ; the character on its way (1K)
XB2     = $1c00                 ; a character already there, to compare
DIRBUF  = $2000                 ; a directory listing (8K)
ADVT    = $4000                 ; the adventures: 20 x 640 - dir name[16] its length, -, TAVXFER at +32
AMAX    = 20
A_ID    = 32                    ; (in an adventure's entry: TAVXFER's id[4] title[16] n, then
A_TITLE = 36                    ;  n x (kind, name[15]))
A_N     = 52
A_TAV   = 53

        .org $0801
        .word nl0, 10
        .byte $9e
        .text "2061"
        .byte 0
nl0:    .word 0
start:  lda #<t_head
        ldy #>t_head
        jsr prt
        lda #<ADVT              ; the table's places
        sta cp
        lda #>ADVT
        sta cp+1
        ldx #0
@at:    lda cp
        sta adlo,x
        clc
        adc #<640
        sta cp
        lda cp+1
        sta adhi,x
        adc #>640
        sta cp+1
        inx
        cpx #AMAX
        bne @at
        lda #0
        sta na
        sta home
        jsr nclr                ; started in an adventure's directory? then up to the one above
        lda #<n_tx
        ldy #>n_tx
        jsr nadd
        lda #<XB
        sta ldad
        lda #>XB
        sta ldad+1
        jsr ld
        bcs @top
        ldx #3
@hid:   lda XB,x
        sta homeid,x
        dex
        bpl @hid
        inc home
        jsr cdup
        bcc @top
        lda #<t_nocmd
        ldy #>t_nocmd
        jmp prt
@top:   jsr nclr                ; the directory, and in it the adventures' directories
        lda #'$'
        jsr nch
        lda #<DIRBUF
        sta ldad
        lda #>DIRBUF
        sta ldad+1
        jsr ld
        bcc @dl
        jmp nodir
@dl:    lda #<DIRBUF
        sta cp
        lda #>DIRBUF
        sta cp+1
        jsr nextln              ; (the header)
@ent:   jsr nextln
        bcs @gotall
        lda dtype               ; a directory?
        cmp #'D'
        bne @ent
        lda dtype+1
        cmp #'I'
        bne @ent
        lda dtype+2
        cmp #'R'
        bne @ent
        ldx na
        cpx #AMAX
        beq @gotall
        jsr adr                 ; its name in the table, then its TAVXFER
        ldy #15
@cn:    lda dname,y
        sta (ap),y
        dey
        bpl @cn
        ldy #16
        lda dlen
        sta (ap),y
        ldx na
        jsr cdin
        bcs @ent
        jsr nclr
        lda #<n_tx
        ldy #>n_tx
        jsr nadd
        lda ap
        clc
        adc #A_ID
        sta ldad
        lda ap+1
        adc #0
        sta ldad+1
        jsr ld
        php
        jsr cdup
        plp
        bcs @ent
        inc na                  ; an adventure
        jmp @ent
@gotall:lda #<t_found
        ldy #>t_found
        jsr prt
        lda na
        jsr prnum
        lda #<t_found2
        ldy #>t_found2
        jsr prt
        ldx #0
@ls:    cpx na
        beq @mode
        stx sv_x
        lda #' '
        jsr CHROUT
        ldx sv_x
        jsr prtitle
        lda #13
        jsr CHROUT
        ldx sv_x
        inx
        bne @ls
@mode:  lda na
        cmp #2
        bcs @m
        lda #<t_few
        ldy #>t_few
        jsr prt
        jmp back
@m:     lda #<t_mode
        ldy #>t_mode
        jsr prt
@mk:    jsr GETIN
        cmp #'Q'
        bne @mk1
        jmp back
@mk1:   cmp #'C'
        beq @mok
        cmp #'M'
        bne @mk
@mok:   sta mode
        jsr CHROUT
        lda #13
        jsr CHROUT
        lda #0
        sta moved
        sta src
; ---- every adventure, every one of its transfer taverns, every place in it ----------------------
@src:   lda src
        cmp na
        bne @s1
        jmp done
@s1:    lda #0
        sta tvi
@tv:    ldx src
        jsr adr
        ldy #A_N
        lda tvi
        cmp (ap),y
        bcc @t1
        inc src
        jmp @src
@t1:    jsr tavp                ; tp: the tavern
        ldy #0
        lda (tp),y
        beq @tnext              ; (an ordinary tavern: nobody goes out of it)
        jsr dests               ; where they could go
        lda ndl
        beq @tnext
        lda #'0'
        sta slot
@sl:    jsr chin                ; this place: one of ours, to go?
        bcs @snext
        lda mode
        cmp #'M'
        beq @move
        ldx #0                  ; copy: to every one
@cp:    cpx ndl
        beq @snext
        stx dli
        lda dl,x
        jsr put
        ldx dli
        inx
        bne @cp
@move:  jsr ask                 ; move: where to? (A: the one, or $ff to stay)
        cmp #$ff
        beq @snext
        jsr put
        bcs @snext
        ldx src                 ; then the original goes
        jsr cdin
        jsr nclr
        lda #'S'
        jsr nch
        lda #'0'
        jsr nch
        lda #':'
        jsr nch
        jsr tname
        jsr dos
        jsr cdup
@snext: inc slot
        lda slot
        cmp #'9'+1
        bne @sl
@tnext: inc tvi
        jmp @tv

done:   lda #<t_done
        ldy #>t_done
        jsr prt
        lda moved
        jsr prnum
        lda #<t_done2
        ldy #>t_done2
        jsr prt
back:   lda home                ; back to where it started
        beq @r
        ldx #0
@a:     cpx na
        beq @up
        stx sv_x
        jsr adr
        ldy #A_ID+3
@i:     lda (ap),y
        cmp homeid-A_ID,y
        bne @no
        dey
        cpy #A_ID
        bcs @i
        ldx sv_x
        jmp cdin
@no:    ldx sv_x
        inx
        bne @a
@up:    rts
@r:     rts
nodir:  lda #<t_nodir
        ldy #>t_nodir
        jmp prt

; ---- the character in place slot of the tavern tp of the source: XB, if it is one of the
; source's own, left to go (carry clear) ------------------------------------------------
chin:   ldx src
        jsr cdin
        jsr nclr
        jsr tname
        lda #<XB
        sta ldad
        lda #>XB
        sta ldad+1
        jsr ld
        php
        jsr cdup
        plp
        bcs @no
        lda XB
        cmp #'A'
        bne @no
        lda XB+1
        cmp #'C'
        bne @no
        lda XB+3                ; left in a transfer tavern
        and #1
        beq @no
        ldx src
        jsr adr
        ldy #A_ID+3             ; by this adventure
@i:     lda (ap),y
        cmp XB+4-A_ID,y
        bne @no
        dey
        cpy #A_ID
        bcs @i
        lda ldend               ; its length
        sec
        sbc #<XB
        sta xlen
        lda ldend+1
        sbc #>XB
        sta xlen+1
        clc
        rts
@no:    sec
        rts

; ---- XB into the same tavern of adventure A (carry clear: it is there now) ----------------------
put:    sta dst
        tax
        jsr cdin
        bcs @fail
        lda #$ff
        sta free
        lda #'0'
        sta pslot
@l:     jsr nclr                ; T<name><pslot>
        lda #'T'
        jsr nch
        jsr tnm
        lda pslot
        jsr nch
        lda #<XB2
        sta ldad
        lda #>XB2
        sta ldad+1
        jsr ld
        bcc @there
        lda free                ; a free place
        bpl @n
        lda pslot
        sta free
        jmp @n
@there: lda ldend               ; the same character, already here?
        sec
        sbc #<XB2
        sta cp
        lda ldend+1
        sbc #>XB2
        cmp xlen+1
        bne @n
        lda cp
        cmp xlen
        bne @n
        lda #<XB
        sta cp
        lda #>XB
        sta cp+1
        lda #<XB2
        sta zs
        lda #>XB2
        sta zs+1
        ldx xlen+1
        ldy #0
@c:     cpy xlen
        bne @c1
        cpx #0
        beq @same
@c1:    lda (cp),y
        cmp (zs),y
        bne @n
        iny
        bne @c
        inc cp+1
        inc zs+1
        dex
        jmp @c
@same:  lda #<t_there
        ldy #>t_there
        jsr report
        jsr cdup
        clc
        rts
@n:     inc pslot
        lda pslot
        cmp #'9'+1
        bne @l
        lda free
        bmi @full
        jsr nclr
        lda #'T'
        jsr nch
        jsr tnm
        lda free
        jsr nch
        lda #<XB
        sta zsv
        lda #>XB
        sta zsv+1
        lda #<XB
        clc
        adc xlen
        pha
        lda #>XB
        adc xlen+1
        tay
        pla
        jsr sv
        bcs @full
        inc moved
        lda #<t_to
        ldy #>t_to
        jsr report
        jsr cdup
        clc
        rts
@full:  lda #<t_full
        ldy #>t_full
        jsr report
        jsr cdup
@fail:  sec
        rts
report: pha                     ; NAME -> TITLE: what happened (A/Y)
        tya
        pha
        jsr prch
        lda #<t_arrow
        ldy #>t_arrow
        jsr prt
        ldx dst
        jsr prtitle
        pla
        tay
        pla
        jmp prt

; ---- move: which adventure? -> A (its number), $ff to stay -------------------------------
ask:    lda #13
        jsr CHROUT
        jsr prch
        lda #<t_from
        ldy #>t_from
        jsr prt
        ldx src
        jsr prtitle
        lda #<t_goes
        ldy #>t_goes
        jsr prt
        ldx #0
@o:     cpx ndl
        beq @k
        cpx #9
        beq @k
        stx dli
        lda #' '
        jsr CHROUT
        txa
        clc
        adc #'1'
        jsr CHROUT
        lda #' '
        jsr CHROUT
        ldx dli
        lda dl,x
        tax
        jsr prtitle
        lda #13
        jsr CHROUT
        ldx dli
        inx
        bne @o
@k:     lda #<t_stay
        ldy #>t_stay
        jsr prt
@g:     jsr GETIN
        cmp #13
        beq @stay
        sec
        sbc #'1'
        bcc @g
        cmp ndl
        bcs @g
        cmp #9
        bcs @g
        tax
        lda dl,x
        rts
@stay:  lda #$ff
        rts

; ---- the adventures (other than the source, and not the same adventure twice) that have a
; transfer in-and-out tavern of the name at tp -> dl, ndl ------------------------------------------
dests:  lda #0
        sta ndl
        sta dsc
@d:     lda dsc
        cmp na
        beq @r
        cmp src
        beq @nx
        ldx src                 ; (another copy of the same adventure: no)
        jsr adr
        lda ap
        sta cp
        lda ap+1
        sta cp+1
        ldx dsc
        jsr adr
        ldy #A_ID+3
@i:     lda (ap),y
        cmp (cp),y
        bne @diff
        dey
        cpy #A_ID
        bcs @i
        bcc @nx
@diff:  ldy #A_N
        lda (ap),y
        sta tvn
        lda ap
        clc
        adc #A_TAV
        sta up
        lda ap+1
        adc #0
        sta up+1
@u:     lda tvn
        beq @nx
        ldy #0
        lda (up),y
        cmp #2
        bne @un
        ldy #1
@c:     lda (up),y
        cmp (tp),y
        bne @un
        iny
        cpy #15
        bne @c
        ldx ndl
        lda dsc
        sta dl,x
        inc ndl
        bne @nx
@un:    lda up
        clc
        adc #15
        sta up
        bcc @u2
        inc up+1
@u2:    dec tvn
        jmp @u
@nx:    inc dsc
        bne @d
@r:     rts

; ---- little ones -------------------------------------------------------------------------
adr:    lda adlo,x              ; ap = adventure X's entry
        sta ap
        lda adhi,x
        sta ap+1
        rts
tavp:   ldx src                 ; tp = tavern tvi of the source
        jsr adr
        lda #0
        sta cp+1
        lda tvi                 ; x 15
        asl a
        asl a
        asl a
        asl a
        rol cp+1
        sec
        sbc tvi
        bcs @n
        dec cp+1
@n:     clc
        adc #A_TAV
        php
        clc
        adc ap
        sta tp
        lda ap+1
        adc cp+1
        plp
        adc #0
        sta tp+1
        rts
tname:  lda #'T'                ; nbuf += T<the tavern's name><slot>
        jsr nch
        jsr tnm
        lda slot
        jmp nch
tnm:    ldy #1
@l:     lda (tp),y
        beq @r
        sty sv_y
        jsr nch
        ldy sv_y
        iny
        cpy #15
        bne @l
@r:     rts
cdin:   jsr adr                 ; into adventure X's directory (carry set: it isn't there)
        jsr nclr
        lda #'C'
        jsr nch
        lda #'D'
        jsr nch
        lda #':'
        jsr nch
        ldy #16
        lda (ap),y
        sta tvn
        ldy #0
@l:     cpy tvn
        beq @go
        lda (ap),y
        sty sv_y
        jsr nch
        ldy sv_y
        iny
        bne @l
@go:    jmp dos
cdup:   jsr nclr                ; up a level: CD and the left arrow
        lda #'C'
        jsr nch
        lda #'D'
        jsr nch
        lda #$5f
        jsr nch
        jmp dos
prtitle:jsr adr                 ; adventure X's title, without the spaces after it
        ldy #A_TITLE+15
@e:     lda (ap),y
        cmp #' '
        bne @p
        dey
        cpy #A_TITLE
        bne @e
@p:     sty tvn
        ldy #A_TITLE
@l:     lda (ap),y
        jsr CHROUT
        cpy tvn
        beq @r
        iny
        bne @l
@r:     rts
prch:   ldy #0                  ; the character's name (screen codes) from XB
@l:     lda XB+8,y
        cmp #32
        bcs @p
        ora #64
@p:     jsr CHROUT
        iny
        cpy #10
        bne @l
        rts
; the next line of the listing at cp: dname/dlen (between the quotes), dtype; carry set at the end
nextln: ldy #0
        lda (cp),y
        iny
        ora (cp),y
        bne @go
        sec
        rts
@go:    lda #0
        sta dlen
        sta dtype
        ldy #3
@q:     iny                     ; to the first quote
        lda (cp),y
        beq @eol
        cmp #34
        bne @q
        ldx #0
@n:     iny
        lda (cp),y
        beq @eol
        cmp #34
        beq @nq
        cpx #16
        bcs @n
        sta dname,x
        inx
        bne @n
@nq:    stx dlen
@sp:    iny
        lda (cp),y
        beq @eol
        cmp #' '
        beq @sp
        sta dtype
        iny
        lda (cp),y
        sta dtype+1
        iny
        lda (cp),y
        sta dtype+2
@e2:    lda (cp),y
        beq @eol
        iny
        bne @e2
@eol:   iny                     ; past the 0: the next line
        tya
        clc
        adc cp
        sta cp
        bcc @c
        inc cp+1
@c:     clc
        rts

        .include "lib.s"

t_head: .byte 147, 142
        .text "TAVERN TRANSFER"
        .byte 13, 13, 0
t_found:.text "ADVENTURES FOUND: "
        .byte 0
t_found2:.byte 13, 0
t_few:  .byte 13
        .text "IT TAKES TWO ADVENTURES, EACH IN A"
        .byte 13
        .text "DIRECTORY OF ITS OWN, SIDE BY SIDE."
        .byte 13, 0
t_mode: .byte 13
        .text "C - COPY THEM TO EVERY ADVENTURE"
        .byte 13
        .text "    (THEY STAY HERE TOO: ONE SAVE DISK)"
        .byte 13
        .text "M - MOVE THEM (PICK WHERE EACH GOES)"
        .byte 13
        .text "Q - QUIT"
        .byte 13, 0
t_from: .text " FROM "
        .byte 0
t_goes: .text " GOES TO:"
        .byte 13, 0
t_stay: .text " RETURN - STAYS"
        .byte 13, 0
t_arrow:.text " -> "
        .byte 0
t_to:   .byte 13, 0
t_there:.text ": THERE ALREADY"
        .byte 13, 0
t_full: .text ": THE TAVERN IS FULL"
        .byte 13, 0
t_done: .byte 13
        .text "DONE: "
        .byte 0
t_done2:.text " CHARACTERS PUT IN TAVERNS."
        .byte 13, 0
t_nodir:.text "NO DIRECTORY?"
        .byte 13, 0
t_nocmd:.text "THIS NEEDS A CMD DRIVE (CD)."
        .byte 13, 0
n_tx:   .text "TAVXFER"
        .byte 0
na:     .byte 0
home:   .byte 0
homeid: .byte 0, 0, 0, 0
mode:   .byte 0
moved:  .byte 0
src:    .byte 0
tvi:    .byte 0
slot:   .byte 0
pslot:  .byte 0
free:   .byte 0
dst:    .byte 0
dsc:    .byte 0
dli:    .byte 0
ndl:    .byte 0
tvn:    .byte 0
sv_x:   .byte 0
sv_y:   .byte 0
xlen:   .word 0
dlen:   .byte 0
dtype:  .byte 0, 0, 0
dname:  .fill 16
dl:     .fill AMAX
adlo:   .fill AMAX
adhi:   .fill AMAX
nlen:   .byte 0
ldad:   .word 0
ldend:  .word 0
nbuf:   .fill 40
