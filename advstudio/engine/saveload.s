; ---- saved games (part of the tavern overlay) ------------------------------------
; Two saved games for each adventure: S<id>1 / S<id>2 (the state; <id> the adventure's own, in
; hex, so another adventure's saves on the same disk are never taken for these), with I (the
; items), S (the spells and kinds of magic) and P (the pawnbrokers' shelves).  A character is told apart by their name and 2 random bytes (S_UIDLO/HI), so when
; a game is loaded, any tavern or grave file that holds one of its party - left or buried
; after the game was saved - is thrown away: nobody can be in two places.
; The file DIRTY (1 byte) says which saved games have something to check: bit 0 taverns and
; bit 1 graves for game 1, bits 2 and 3 for game 2.  Leaving someone in a tavern or burying
; the party sets the bits of both games; saving a game, or loading it (once checked), clears
; its own.  TAVERNS (made by the studio) names this adventure's taverns.
DBUF    = $b150                 ; the DIRTY byte
TLIST   = $ae40                 ; TAVERNS: count, then length + name of each
sl_t    = $b151                 ; this game's bits
sl_p    = $b152                 ; party member being compared
sl_n    = $b153                 ; taverns left

; which saved game: '1' or '2' -> sg_slot; C set if neither
slotask:lda #<txt_which
        ldx #>txt_which
        jsr tvask
        cmp #'1'
        beq @ok
        cmp #'2'
        beq @ok
        sec
        rts
@ok:    sta sg_slot
        clc
        rts

; fname = SAVE + the game's number + "", "I" or "S" for part sg_i (0, 2, 4)
slname: lda #<n_save             ; S + the adventure's id: each adventure's own saved games
        ldx #>n_save
        jsr gadv
        lda sg_slot
        sta fname,y
        iny
        ldx sg_i
        lda sg_suf,x
        beq @n
        sta fname,y
        iny
@n:     sty fnlen
        rts

ovsave: lda #1
        sta ovres
        jsr slotask
        bcs @r
        jsr pwload              ; (the pawnbrokers' shelves: part P)
        ldx #0                  ; the parts in sg_ord's order: the state first (a tape's order)
@f:     stx sg_k
        lda sg_ord,x
        sta sg_i
        jsr slname              ; (fixname uses p1: first)
        ldx sg_i
        lda sg_tab,x
        ldy sg_tab+1,x
        sta p1
        sty p1+1
        lda sg_end,x
        ldy sg_end+1,x
        tax
        jsr savefile
        bcs @err
        ldx sg_k
        inx
        cpx #4
        bne @f
        lda #0
        sta ovres
        jsr dirtyclr            ; (this party has nothing out there)
        jsr cleartext
        lda #<txt_saved
        ldx #>txt_saved
        jmp sayconst
@err:   jsr cleartext
        lda #<txt_diskerr
        ldx #>txt_diskerr
        jmp sayconst
@r:     rts

ovload: lda #1
        sta ovres
        jsr slotask
        bcs @r
        ldx #0                  ; the state first, to XBUF: nothing of the game in memory is
@f:     stx sg_k                ; touched until it's known to be a saved game (an empty place
        lda sg_ord,x            ; on a save tape holds nothing but 0s)
        sta sg_i
        jsr slname
        ldx sg_i
        lda sg_tab+1,x
        tay
        lda sg_tab,x
        cpx #0
        bne @ad
        lda #<XBUF
        ldy #>XBUF
@ad:    pha
        tya
        tax
        pla
        jsr loadfile
        bcc @ok
        ldx sg_i                ; (every file of the saved game must be there - but the
        cpx #6                  ; shelves: the studio's then)
        bne @err
        jsr pwdef
        jmp @nx
@ok:    ldx sg_i
        bne @nx
        lda XBUF                ; the state's mark: a saved game's (START's 'G')
        cmp #'G'
        bne @err
@nx:    ldx sg_k
        inx
        cpx #4
        bne @f
        jsr setp1i              ; the state, at last
        .word XBUF
        jsr setp2i
        .word STATE
        lda #<STATESZ
        sta num
        lda #>STATESZ
        sta num+1
        jsr kcopy
        jsr pwsave              ; (the saved game's shelves are the shelves now)
        lda #0
        sta ovres
        jmp purge
@err:   lda #<txt_nosave
        ldx #>txt_nosave
        jmp menumsg
@r:     rts
sg_k:   .byte 0
sg_ord: .byte 0, 6, 4, 2        ; the state, the shelves, the spells, the items

; ---- the dirty bits ----
dload:  jsr dname
        jsr ldat
        .word DBUF
        bcc @r
        lda #0
        sta DBUF
@r:     rts
dsave:  jsr dname
        lda #<DBUF
        sta p1
        lda #>DBUF
        sta p1+1
        ldx #<(DBUF+1)
        ldy #>(DBUF+1)
        jmp savefile

; A = 1 (taverns) or 2 (graves): both games have something to check
dirtyset:
        sta sl_t
        jsr dload
        lda sl_t
        asl a
        asl a
        ora sl_t
        ora DBUF
        sta DBUF
        jmp dsave

; this game's bits cleared
dirtyclr:
        jsr dload
        lda #$fc
        ldx sg_slot
        cpx #'1'
        beq @c
        lda #$f3
@c:     and DBUF
        sta DBUF
        jmp dsave

; ---- after loading: tavern and grave files of the party are thrown away ----
purge:  jsr dload
        lda DBUF
        ldx sg_slot
        cpx #'1'
        beq @g1
        lsr a
        lsr a
@g1:    and #3
        sta sl_t
        beq @r
        lsr a
        bcc @ng
        jsr ptav
@ng:    lda sl_t
        and #2
        beq @nt
        jsr pgrave
@nt:    jmp dirtyclr
@r:     rts

; graves of anyone in the party: gone
pgrave: jsr gload
        lda #0
        sta gv_k
@e:     lda gv_k
        jsr gptr
        ldy #G_ST
        lda (p3),y
        cmp #1
        bne @n
        lda #0
        sta gv_c
@p:     ldx gv_c
        cpx S_NPC
        bcs @n
        jsr charptr
        jsr gsame
        beq @y
        inc gv_c
        bne @p
@y:     ldy #G_ST               ; no grave: they are alive in this game
        lda #0
        sta (p3),y
        jsr gbname
        jsr scratch
@n:     inc gv_k
        lda gv_k
        cmp #GN
        bne @e
        jmp gsave

; tavern files of anyone in the party: gone
ptav:   jsr ldfix
        .word n_tavs, TLIST
        bcs @r
        lda TLIST
        sta sl_n
        lda #<(TLIST+1)
        sta p4
        lda #>(TLIST+1)
        sta p4+1
@t:     dec sl_n
        bmi @r
        ldy #0                  ; the tavern's name
        lda (p4),y
        sta TVNAME
@c:     iny
        lda (p4),y
        sta TVNAME,y
        cpy TVNAME
        bne @c
        iny
        tya
        clc
        adc p4
        sta p4
        bcc @pl
        inc p4+1
@pl:    lda #0
        sta tv_k
@k:     ldx tv_k
        jsr tvfname
        jsr ldat
        .word XBUF
        bcs @nx
        lda XBUF
        cmp #'A'
        bne @nx
        lda XBUF+2
        cmp #4
        bne @nx
        jsr xinparty
        bcc @nx
        ldx tv_k
        jsr tvfname
        jsr scratch
@nx:    inc tv_k
        lda tv_k
        cmp #10
        bne @k
        beq @t
@r:     rts

; C set if the character in XBUF is in the party (name and id)
xinparty:
        lda #0
        sta sl_p
@p:     ldx sl_p
        cpx S_NPC
        bcs @no
        jsr charptr
        ldy #9
@c:     lda XBUF+XF_CHAR,y
        cmp (p5),y
        bne @n
        dey
        bpl @c
        ldx sl_p
        lda XBUF+XF_UID
        cmp S_UIDLO,x
        bne @n
        lda XBUF+XF_UID+1
        cmp S_UIDHI,x
        bne @n
        sec
        rts
@n:     inc sl_p
        bne @p
@no:    clc
        rts

sg_tab: .word STATE, ITEMTAB, SPHEAD, PWBUF
sg_end: .word STATE+STATESZ, ITEMTAB+64*24, SPHEAD+$4f0, PWEND
sg_suf: .byte 0, 0, $49, 0, $53, 0, $50, 0
dname:  lda #<n_dirty             ; D + the adventure's id
        ldx #>n_dirty
        jsr gadv
        sty fnlen
        rts
n_dirty:.text "D"
        .byte 0
txt_saved:  .scr "GAME SAVED."
            .byte $ff
txt_diskerr:.scr "DISK ERROR - NOTHING WAS DONE."
            .byte $ff
n_save: .text "S"                ; (+ the adventure's id, the game's number, its part)
        .byte 0
n_start:.text "START"
        .byte 0
n_tvstart: .text "TAVSTART"
        .byte 0
n_tavs: .text "TAVERNS"
        .byte 0
txt_which: .scr "WHICH SAVED GAME (1 OR 2)?"
        .byte $ff
txt_nosave: .scr "NO SAVED GAME THERE."
        .byte $ff

; ---- the title screen: N a new game (the party get new ids), L a saved game -> ovres 0 ----
ovtitle:
        jsr clearscreen
        jsr ldfix
        .word n_start, STATE
        lda S_TPIC
        cmp #255
        beq @nopic
        jsr drawframe
        lda S_TPIC
        jsr showpic
@nopic: lda #C_YELLOW
        sta tcol
        ldx #0
        ldy #15
        jsr at
        lda #<S_TITLE
        sta p1
        lda #>S_TITLE
        sta p1+1
        ldx #40
        jsr putn
        lda #C_WHITE
        sta tcol
        ldx #11
        ldy #19
        jsr at
        lda #<txt_tnew
        ldx #>txt_tnew
        jsr tvputs
        ldx #11
        ldy #21
        jsr at
        lda #<txt_tload
        ldx #>txt_tload
        jsr tvputs
@k:     jsr getkey
        cmp #'N'
        beq ovnew
        cmp #'L'
        bne @k
        jsr ovload
        lda ovres
        bne ovtitle
        rts
ovnew:  jsr pwdef                ; a new game: the pawnbrokers' shelves as the studio made them
        jsr pwsave
ovnew2: ldx #5                  ; the party: new characters (2 random bytes each,
@u:     jsr rnd                 ; and the time it took to press a key)
        eor $dc04
        sta S_UIDLO,x
        jsr rnd
        eor $a2
        cmp #$ff                ; ($FF: the studio's NPCs)
        bne @h
        lsr a
@h:     sta S_UIDHI,x
        dex
        bpl @u
        jsr ldfix
        .word n_tvstart, TVNAME
        bcs @go
        lda #32                 ; (no map yet: no name for it)
        ldx #15
@nm:    sta MP_NAME,x
        dex
        bpl @nm
        jsr clearscreen
        jsr drawframe
        jsr allstats
        jsr roster              ; (the party so far, beside the tavern)
        lda S_SPIC              ; (its picture in the view)
        cmp #255
        beq @tv
        jsr showpic
@tv:    jsr tavern
@go:    lda #0
        sta ovres
        rts

; ---- the whole party fell and is buried: another party takes up the adventure ------------
; The world stays as it is - flags (and so the "only once" events), counters and quests, the
; shops' tills, the clock - and the rest comes from START, as for a new game: the party,
; where it begins, its reputation.  Then on as a new game goes (new ids, the start tavern).
ovcont: lda #0
        jsr cmove               ; the world -> XBUF
        jsr ldfix
        .word n_start, STATE
        lda S_REP               ; (the reputation is the new party's own)
        pha
        lda #1
        jsr cmove               ; XBUF -> the world
        pla
        sta S_REP
        jsr clsayi
        .word txt_another
        jsr pause
        jmp ovnew2              ; (the shelves stay as they are: the world goes on)

; A = 0: the world's parts of STATE to the same places in XBUF; 1: back again
cmove:  sta tv_t
        ldx #0
@m:     stx tv_t+1
        lda ctab,x
        sta p1
        sta p2
        lda ctab+1,x
        clc
        adc #>STATE
        sta p1+1
        adc #>XBUF->STATE
        sta p2+1
        lda ctab+2,x
        sta num
        lda #0
        sta num+1
        lda tv_t
        beq @c
        lda p1+1                ; (back again)
        ldy p2+1
        sta p2+1
        sty p1+1
@c:     jsr kcopy
        ldx tv_t+1
        inx
        inx
        inx
        cpx #12
        bne @m
        rts
ctab:   .byte 16, 0, 96         ; flags and counters
        .byte <620, >620, 90    ; the tills (S_TILL)
        .byte <752, >752, 32    ; the tills' notes (S_TNOTE)
        .byte <870, >870, 4     ; the clock
txt_another: .scr "ANOTHER PARTY TAKES UP THE TALE."
        .byte $ff

txt_tnew:  .scr "N - NEW GAME"
        .byte $ff
txt_tload: .scr "L - LOAD SAVED GAME"
        .byte $ff
