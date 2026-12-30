; ---- the pawnbrokers' shelves on the drive (in both overlays: TAV saves and loads them with
; a saved game, TAV2 round a visit) ----
PWBUF   = $b190                 ; the shelves: 6 x 16 (to $b1ef)
PWEND   = PWBUF+96
; the shelves: the drive's (or the studio's, before the first sale) -> PWBUF; and back
pwload: jsr pwname
        jsr ldat
        .word PWBUF
        bcc pwr
pwdef:  jsr ldfix
        .word n_pawns, PWBUF
pwr:    rts
pwsave: jsr pwname
        jsr setp1i
        .word PWBUF
        ldx #<PWEND
        ldy #>PWEND
        jmp savefile
pwname: lda #<n_pw
        ldx #>n_pw
        jsr gadv
        sty fnlen
        rts
n_pw:   .text "PW"
        .byte 0
n_pawns:.text "PAWNS"
        .byte 0

