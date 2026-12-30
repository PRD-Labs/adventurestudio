; ============================================================================
;  What the two helper programs (RESTART and XFER) share: printing, keys, and the drive -
;  file names built in nbuf, DOS commands with the drive's answer read back (so its light
;  never stays blinking), LOAD and SAVE.  The drive is the one the program was loaded from ($BA).
; ============================================================================
CHROUT  = $ffd2
GETIN   = $ffe4
SETLFS  = $ffba
SETNAM  = $ffbd
OPEN    = $ffc0
CLOSE   = $ffc3
CHKIN   = $ffc6
CLRCHN  = $ffcc
CHRIN   = $ffcf
READST  = $ffb7
LOAD    = $ffd5
SAVE    = $ffd8
DEV     = $ba
zs      = $fb                   ; 2: a string
zp2     = $fd                   ; 2: anything
zsv     = $22                   ; 2: SAVE's start

; ---- print the string (0 ends it) at A/Y; prnb the name in nbuf -------------------------
prt:    sta zs
        sty zs+1
        ldy #0
@l:     lda (zs),y
        beq @r
        jsr CHROUT
        iny
        bne @l
        inc zs+1
        bne @l
@r:     rts
prnb:   ldx #0
@l:     cpx nlen
        beq @r
        lda nbuf,x
        jsr CHROUT
        inx
        bne @l
@r:     rts
; a number 0-255 (A), in decimal
prnum:  ldx #0
@h:     cmp #100
        bcc @t
        sbc #100
        inx
        bne @h
@t:     stx zp2
        ldx #0
@t2:    cmp #10
        bcc @o
        sbc #10
        inx
        bne @t2
@o:     pha
        lda zp2
        beq @nh
        ora #$30
        jsr CHROUT
        txa
        ora #$30
        jsr CHROUT
        jmp @u
@nh:    txa
        beq @u
        ora #$30
        jsr CHROUT
@u:     pla
        ora #$30
        jmp CHROUT

; ---- keys: Y or N (carry set: Y) -------------------------------------------------------
yesno:  jsr GETIN
        cmp #'Y'
        beq @y
        cmp #'N'
        bne yesno
        jsr CHROUT
        lda #13
        jsr CHROUT
        clc
        rts
@y:     jsr CHROUT
        lda #13
        jsr CHROUT
        sec
        rts

; ---- the name: nclr, nadd (the string at A/Y), nch (one letter A) ----------------------------
nclr:   lda #0
        sta nlen
        rts
nadd:   sta zs
        sty zs+1
        ldy #0
@l:     lda (zs),y
        beq @r
        jsr nch
        iny
        bne @l
@r:     rts
nch:    ldx nlen
        sta nbuf,x
        inc nlen
        rts

; ---- a command to the drive (nbuf; empty: just its answer) -> A the answer's number, carry
; set for an error (20 and up) --------------------------------------------------------------
dos:    lda #15
        ldx DEV
        ldy #15
        jsr SETLFS
        lda nlen
        ldx #<nbuf
        ldy #>nbuf
        jsr SETNAM
        jsr OPEN
answer: ldx #15
        jsr CHKIN
        jsr CHRIN               ; the two digits
        and #15
        sta zp2
        asl a
        asl a
        adc zp2
        asl a
        sta zp2
        jsr CHRIN
        and #15
        adc zp2
        sta zp2
@r:     jsr READST              ; (the rest of the line)
        bne @e
        jsr CHRIN
        cmp #13
        bne @r
@e:     jsr CLRCHN
        lda #15
        jsr CLOSE
        lda zp2
        cmp #20
        rts
drvok:  jsr nclr                ; (after a LOAD or SAVE: the drive's answer, so its light stops)
        jmp dos

; ---- LOAD the file named in nbuf to ldad (carry set: not there) ------------------------------
ld:     lda #1
        ldx DEV
        ldy #0
        jsr SETLFS
        lda nlen
        ldx #<nbuf
        ldy #>nbuf
        jsr SETNAM
        lda #0
        ldx ldad
        ldy ldad+1
        jsr LOAD
        bcc @ok
        jsr drvok
        sec
        rts
@ok:    stx ldend
        sty ldend+1
        clc
        rts
; ---- SAVE zsv .. A/Y (its end) as the file named in nbuf (carry set: failed) ------------------
sv:     sta zp2
        sty zp2+1
        lda #1
        ldx DEV
        ldy #0
        jsr SETLFS
        lda nlen
        ldx #<nbuf
        ldy #>nbuf
        jsr SETNAM
        lda #zsv
        ldx zp2
        ldy zp2+1
        jsr SAVE
        jmp drvok
