; ============================================================================
;  spellbooks and scrolls  (the fourth part of the engine: GAME4, at $7E00)
; ============================================================================
; A character casts the magic of the spellbook in their pack.  What their book holds is kept
; in S_BOOK (40 spells, a bit each), so it goes with the book when it is handed over and is
; lost with it.  A second book that comes to a character is copied into the first and
; destroyed.  A scroll's spell can be scribed into the book: the scroll is used up, and the
; spell goes in if a roll beats the scroll's chance.

BK_TYPE = 7                     ; item kinds: spellbook ...
SC_TYPE = 8                     ; ... and scroll
I_KIND  = 22                    ; book: its kind of magic; scroll: its spell
I_SPELLS= 13                    ; book: the spells it holds to start with (5 bytes)
I_CHANCE= 23                    ; scroll: chance of scribing it (percent)

bk_ch   = VARS+482
bk_slot = VARS+483
bkfrom  = VARS+484              ; a book handed over by this character (255: a new book)
bk_new  = VARS+485              ; 5: what it holds
bk_i    = VARS+490

; Y = character X * 5 (their book)
booky:
        txa
        asl a
        asl a
        sta bk_i
        txa
        clc
        adc bk_i
        tay
        rts

; character X's spellbook -> C clear, A = the item, Y = its place in S_PACK; C set if none
findbook:
        stx bk_i
        jsr packy
        lda #PACKN
        sta bk_i+1
@l:     lda S_PACK,y
        beq @n
        sty bk_i+2
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        ldy bk_i+2
        cmp #BK_TYPE
        bne @n
        lda S_PACK,y
        ldx bk_i
        clc
        rts
@n:     iny
        dec bk_i+1
        bne @l
        ldx bk_i
        sec
        rts

; (from pack_add) item mitem has just been put in character X's pack at S_PACK,y
book_in:
        stx bk_ch
        sty bk_slot
        lda mitem
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        cmp #BK_TYPE
        bne @r
        ldx bkfrom              ; what the book holds
        cpx #255
        beq @item
        jsr booky
        ldx #0
@c1:    lda S_BOOK,y
        sta bk_new,x
        iny
        inx
        cpx #5
        bne @c1
        beq @have
@item:  ldy #I_SPELLS
        ldx #0
@c2:    lda (p1),y
        sta bk_new,x
        iny
        inx
        cpx #5
        bne @c2
@have:  lda #255
        sta bkfrom
        ldx bk_ch               ; another book here already?
        ldy bk_slot
        lda #0                  ; (hide the new one while looking)
        sta S_PACK,y
        jsr findbook
        php
        ldy bk_slot
        lda mitem
        sta S_PACK,y
        ldx bk_ch
        jsr booky
        plp
        ldx #0
        bcs @first
@merge: lda S_BOOK,y            ; copy its spells in; the new book is gone
        ora bk_new,x
        sta S_BOOK,y
        iny
        inx
        cpx #5
        bne @merge
        ldy bk_slot
        lda #0
        sta S_PACK,y
        beq @r
@first: lda bk_new,x            ; their book now
        sta S_BOOK,y
        iny
        inx
        cpx #5
        bne @first
@r:     lda #255
        sta bkfrom
        ldx bk_ch
        rts

; is spell A (1-40) in character mg_ch's book?  -> Z clear if so
inbook:
        sec
        sbc #1
        pha
        ldx mg_ch
        jsr booky
        sty bk_i+4
        pla
        pha
        lsr a
        lsr a
        lsr a
        clc
        adc bk_i+4
        tay
        pla
        and #7
        tax
        lda bits,x
        sta bk_i+5              ; (the bit)
        and S_BOOK,y
        rts

; ---- scribing: S on the magic screen ------------------------------------------
scribe:
        lda mg_kind
        cmp #255
        bne @ok
        jmp nobook
@ok:    ldx mg_ch
        jsr packy
        sty bk_slot
        lda #PACKN
        sta bk_ch
@l:     ldy bk_slot
        lda S_PACK,y
        beq @n
        sta mitem
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        cmp #SC_TYPE
        bne @n
        ldy #I_KIND             ; the scroll's spell: scribe it?
        lda (p1),y
        sta mg_sp
        jsr menuat
        lda #C_CYAN
        sta tcol
        jsr putsi
        .word txt_scribe
        lda mg_sp
        jsr spname
        jsr putsi
        .word txt_yn
@k:     jsr getkey
        cmp #'Y'
        beq @do
        cmp #'X'
        beq @back
        cmp #'N'
        bne @k
@n:     inc bk_slot
        dec bk_ch
        bne @l
        jsr menumsgi
        .word txt_noscroll
@back:  jmp mg_show
@do:    lda mg_sp
        jsr spptr
        ldy #SP_KIND
        lda (spp),y
        cmp mg_kind
        beq @kind
        lda #<txt_wrongkind
        ldx #>txt_wrongkind
        bne @say
@kind:  lda mg_sp
        jsr inbook
        beq @new
        lda #<txt_known
        ldx #>txt_known
        bne @say
@new:   ldy bk_slot             ; the scroll is used up
        lda #0
        sta S_PACK,y
        ldx mg_ch
        jsr charload
        lda mitem
        jsr itemptr
        ldy #I_CHANCE
        lda (p1),y
        sta bk_i+3
        lda #100
        jsr rnd_n
        cmp bk_i+3
        bcs @fail
        lda mg_sp               ; into the book
        jsr inbook
        lda bk_i+5
        ora S_BOOK,y
        sta S_BOOK,y
        lda #<txt_scribed
        ldx #>txt_scribed
        bne @say
@fail:  lda #<txt_failed
        ldx #>txt_failed
@say:   jsr menumsg
        jmp mg_show

nobook: jsr menumsgi
        .word txt_nobook
        jmp mg_show


; (the paying code's word for the change: kept here for room)
txt_chg: .scr "CHANGE: "
        .byte $ff

; ---- each hour: poison takes a hit point from each poisoned character standing (never the last) --
affltick:
        ldx S_NPC
@l:     dex
        bmi @r
        lda S_AFFL,x
        lsr a
        bcc @l
        jsr charstat
        bne @l
        ldy #C_HP
        lda (p5),y
        cmp #2
        bcc @l
        sbc #1
        sta (p5),y
        bcs @l
@r:     rts
