; ---- saving a file (in the overlays TAV and TAV2: only they write to the drive) ----------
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

