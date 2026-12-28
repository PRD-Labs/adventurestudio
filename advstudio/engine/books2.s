; ---- spellbooks and scrolls: the rest (GAME5, at $4E80) ------------------------

; script: give item N to character C (1 if C isn't in the party: as give item)
op_itemto:
        jsr fetch
        sta t1
        jsr fetch
        cmp S_NPC
        bcs @any
        sta t2
        jsr ishidden
        beq @any
        ldx t2
        lda t1
        jsr pack_add
        bcc @r
@any:   lda t1
        jsr giveitem
@r:     clc
        rts

txt_scribe: .scr "SCRIBE "
            .byte $ff
txt_yn:     .scr "? Y/N X"
            .byte $ff
txt_noscroll: .scr "NO MORE SCROLLS IN THE PACK."
            .byte $ff
txt_wrongkind: .scr "THE WRONG KIND OF MAGIC."
            .byte $ff
txt_known:  .scr "THAT IS IN THE BOOK ALREADY."
            .byte $ff
txt_scribed:.scr "IT IS SCRIBED INTO THE BOOK!"
            .byte $ff
txt_failed: .scr "THE SCRIBING FAILS. THE SCROLL IS GONE."
            .byte $ff
txt_nobook: .scr "NO SPELLBOOK."
            .byte $ff


; the spells' words and scripts to the RAM under the I/O chips (see spx.s)
spx_init:
        jsr ldfix
        .word n_spx, MAPB
        jsr setp1i
        .word MAPB
        jsr setp2i
        .word SPXT
        lda #0
        sta num
        lda #$10
        sta num+1
        jmp iocopy


; the clock on the status panel:  DAY 3 14:05
puttime:
        jsr putsi
        .word txt_day
        lda S_DAY
        sta num
        lda S_DAY+1
        sta num+1
        jsr putnum
        jsr putsp
        lda S_HOUR
        jsr @two
        lda #58
        jsr putc
        lda S_MIN
@two:   cmp #10
        bcs @n
        pha
        lda #48
        jsr putc
        pla
@n:     jsr setnum8
        jmp putnum

; X = character: HUNGRY 1-3 after their level on the character sheet
puthunger:
        jsr putaffl
        lda S_HUNGER,x
        beq @r
        pha
        lda #C_RED
        sta tcol
        jsr putsi
        .word txt_hungry
        pla
        ora #$30
        jmp putc
@r:     rts



; ---- a new game begins: the events on the start square happen, as if the party had just
; stepped onto it (S_STEPS 0: no step taken yet; a saved game has taken one)
startev:
        lda S_STEPS
        bne @x
        inc S_STEPS
        lda #>(explore-1)       ; (events ends at the explore loop either way)
        pha
        lda #<(explore-1)
        pha
        lda #0
        jmp events
@x:     jmp explore

; ---- rumour: one of a map's tavern rumours, at random (the rest is rumtext, in GAME7) -------
; operands: k; k x 3 digits (screen codes, $80 and up: none); the text, $fc where the number goes
op_rumour:
        jsr fetch
        sta t10
        jsr rnd_n
        sta t9
        asl a
        adc t9                  ; (C clear) which * 3
        adc spc
        sta p3
        lda spc+1
        adc #0
        sta p3+1                ; p3: its number's digits
        lda t10
        asl a
        adc t10
        adc spc
        sta spc
        bcc @t
        inc spc+1
@t:     jmp rumtext

