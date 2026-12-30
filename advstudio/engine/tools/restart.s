; ============================================================================
;  RESTART: the adventure from scratch.  The game keeps things on its drive between plays -
;  the saved games, the graveyard, the pawnbrokers' shelves, the characters left in taverns -
;  and this program clears away what the player picks, of this adventure only: what other
;  adventures left on the same disk (their saves, the characters they left in taverns) stays.
;  The studio adds the adventure's data after it: title, advid (4 bytes), hexid (its name in
;  the files), ntav and tavs (the taverns' names, 0 after each) and winn (the win tavern, or 0).
; ============================================================================
        .org $0801
        .word nl0, 10
        .byte $9e
        .text "2061"
        .byte 0
nl0:    .word 0
start:  lda #<t_head
        ldy #>t_head
        jsr prt
        lda #<title
        ldy #>title
        jsr prt
        lda #<t_intro
        ldy #>t_intro
        jsr prt
        ldx #0
        stx any
@q:     stx qn                  ; the questions: each answer in want
        cpx #8
        bne @p0
        lda winn
        beq @nq                 ; (no win tavern: no question for it)
@p0:    lda qtab,x
        ldy qtab+1,x
        jsr prt
        ldx qn
        cpx #8
        bne @a
        lda #<winn
        ldy #>winn
        jsr prt
        lda #<t_q5b
        ldy #>t_q5b
        jsr prt
@a:     jsr yesno
        lda #0
        rol a
        ldx qn
        sta want,x
        ora any
        sta any
@nq:    ldx qn
        inx
        inx
        cpx #10
        bne @q
        lda any
        bne @sure
        lda #<t_none
        ldy #>t_none
        jsr prt
        jmp @end
@sure:  lda #<t_sure            ; (nothing can bring them back)
        ldy #>t_sure
        jsr prt
        jsr yesno
        bcs @go
        lda #<t_none
        ldy #>t_none
        jsr prt
        jmp @end
@go:    lda want
        beq @g
        lda #'S'
        jsr scr                 ; S<id>* the saved games (the 1 and 2, and their parts)
        lda #'*'
        jsr scrgo
        lda #'D'                ; D<id> what changed in the world
        jsr scr
        lda #0
        jsr scrgo
@g:     lda want+2
        beq @p
        lda #'G'                ; GY<id> the graveyard, G<id>nn its stones
        jsr scr
        lda #'*'
        jsr scrgo
        lda #'G'
        jsr scr0
        lda #'Y'
        jsr nch
        jsr scrid
        lda #0
        jsr scrgo
@p:     lda want+4
        beq @t
        lda #'P'                ; PW<id> the pawnbrokers' shelves
        jsr scr0
        lda #'W'
        jsr nch
        jsr scrid
        lda #0
        jsr scrgo
@t:     lda want+6
        beq @w
        lda #<tavs
        sta tvp
        lda #>tavs
        sta tvp+1
        lda ntav
        sta tvn
@tl:    lda tvn
        beq @w
        jsr tavern
        dec tvn
        ldy #0                  ; (the next name)
@sk:    lda (tvp),y
        iny
        cmp #0
        bne @sk
        tya
        clc
        adc tvp
        sta tvp
        bcc @tl
        inc tvp+1
        bne @tl
@w:     lda want+8
        beq @done
        lda #<winn
        sta tvp
        lda #>winn
        sta tvp+1
        jsr tavern
@done:  lda #<t_done
        ldy #>t_done
        jsr prt
        lda oncart
        bne @key
        lda #<t_load
        ldy #>t_load
        jmp prt
@end:   lda oncart
        beq @r
@key:   lda #<t_key             ; (the cartridge's: back to its drive question)
        ldy #>t_key
        jsr prt
@k:     jsr GETIN
        beq @k
@r:     rts

; nbuf = "S0:" + A (+ the id: scr), scrgo sends it with A after it (0: nothing)
scr:    jsr scr0
scrid:  lda #<hexid
        ldy #>hexid
        jmp nadd
scr0:   pha
        jsr nclr
        lda #<t_s0
        ldy #>t_s0
        jsr nadd
        pla
        jmp nch
scrgo:  cmp #0
        beq @s
        jsr nch
@s:     jmp dos

; this adventure's characters in the tavern named at tvp: T<name><0-9> with our id
tavern: lda #'0'
        sta slot
@l:     jsr nclr
        lda #'T'
        jsr nch
        lda tvp
        ldy tvp+1
        jsr nadd
        lda slot
        jsr nch
        lda #<XB
        sta ldad
        lda #>XB
        sta ldad+1
        jsr ld
        bcs @n
        lda XB                  ; "AC", the version, flags, the adventure's id
        cmp #'A'
        bne @n
        lda XB+1
        cmp #'C'
        bne @n
        ldx #3
@id:    lda XB+4,x
        cmp advid,x
        bne @n
        dex
        bpl @id
        lda nlen                ; ours: T... -> S0:T...
        tax
@mv:    lda nbuf-1,x
        sta nbuf+2,x
        dex
        bne @mv
        lda nlen
        clc
        adc #3
        sta nlen
        lda #'S'
        sta nbuf
        lda #'0'
        sta nbuf+1
        lda #':'
        sta nbuf+2
        jsr dos
        lda #'.'
        jsr CHROUT
@n:     inc slot
        lda slot
        cmp #'9'+1
        bne @l
        rts

        .include "lib.s"

qtab:   .word t_q1, t_q2, t_q3, t_q4, t_q5
t_head: .byte 147, 142
        .text "START FROM SCRATCH: "
        .byte 0
t_intro:.byte 13, 13
        .text "THIS ADVENTURE KEEPS THINGS ON THE DISK"
        .byte 13
        .text "BETWEEN PLAYS. CLEAR AWAY..."
        .byte 13, 13, 0
t_q1:   .text "THE SAVED GAMES? (Y/N) "
        .byte 0
t_q2:   .text "THE GRAVEYARD? (Y/N) "
        .byte 0
t_q3:   .text "THE PAWNBROKERS SHELVES? (Y/N) "
        .byte 0
t_q4:   .text "THE CHARACTERS WAITING IN TAVERNS? (Y/N) "
        .byte 0
t_q5:   .text "THE HEROES WHO WON, IN "
        .byte 0
t_q5b:  .text "? (Y/N) "
        .byte 0
t_sure: .byte 13
        .text "THEY CANNOT BE BROUGHT BACK. SURE? (Y/N) "
        .byte 0
t_none: .byte 13
        .text "NOTHING CLEARED."
        .byte 13, 0
t_done: .byte 13
        .text "DONE. CHARACTERS OF OTHER ADVENTURES"
        .byte 13
        .text "ARE STILL THERE."
        .byte 13, 0
t_load: .text "LOAD "
        .byte 34
        .text "GAME"
        .byte 34
        .text " TO PLAY."
        .byte 13, 0
t_key:  .text "PRESS A KEY."
        .byte 13, 0
t_s0:   .text "S0:"
        .byte 0
qn:     .byte 0
any:    .byte 0
want:   .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
slot:   .byte 0
tvn:    .byte 0
tvp     = $9e
nlen:   .byte 0
ldad:   .word 0
ldend:  .word 0
nbuf:   .fill 40
XB      = $3000
