; ---- the graveyard plane (part of the tavern overlay) ------------------------------
; A party that falls is buried: each character's file (as a tavern keeps it: everything they
; had, and what their items and spells are) goes to the drive as  G<id><nn>, and the index
; GY<id> names who lies where (<id>: the adventure's, in hex).  Every graveyard of the
; adventure opens on the same graves; other adventures have graves of their own.
; With a shovel a grave can be dug up: the body joins the party (dead),
; with all its money and things, and the grave is left open.  Dying again (the whole party
; falling) makes a new grave, with ruder words on the stone.  A grave goes in an empty plot,
; else a dug-up one, else over a 255th grave (it holds no body); when there is none of these
; the fallen aren't buried at all.  The graves are files on the
; drive, so a new game doesn't touch them.  The 255th grave of a character has a stone but
; no body: nothing is willing to come back, and whoever digs finds the grave empty.
;
; GY<id>: "GV", then GN graves x 14:  name 10 (screen codes), id 2, grave number (1 the
; first time they were buried, 2 the second ...), state (0 no grave, 1 closed, 2 dug up)
GIDX    = $ac00
GN      = 20
GSZ     = 2+GN*14
G_UID   = 10                    ; 2: the character's random bytes
G_CNT   = 12
G_ST    = 13
gv_c    = $b140                 ; character being buried
gv_e    = $b141                 ; grave
gv_n    = $b142                 ; grave number
gv_pg   = $b143                 ; first grave on show
gv_l    = $b144                 ; 10: the graves on show
gv_k    = $b14e
gv_lim  = $b14f                 ; bury up to (not including) this place
gv_ok   = $b158                 ; 1: someone was buried
C_GREY  = 12
STONES  = PICBUF                ; 22 x 39 = 858: the words (file STONES, from the studio), in the
                                ; picture buffer ($5000: only a picture's way in to the view window)

; p3 = grave A
gptr:   sta gv_e
        ldx #14
        jsr mul8
        lda num
        clc
        adc #<(GIDX+2)
        sta p3
        lda num+1
        adc #>(GIDX+2)
        sta p3+1
        rts

; the index from the drive (a new one if there's none)
gload:  jsr gfname
        jsr ldat
        .word GIDX
        bcs @new
        lda GIDX
        cmp #'G'
        bne @new
        lda GIDX+1
        cmp #'V'
        beq @r
@new:   lda #0
        tay
@c:     sta GIDX,y
        sta GIDX+256,y
        sta GIDX+512,y
        iny
        bne @c
        lda #'G'
        sta GIDX
        lda #'V'
        sta GIDX+1
@r:     rts

gsave:  jsr gfname
        lda #<GIDX
        sta p1
        lda #>GIDX
        sta p1+1
        ldx #<(GIDX+GSZ)
        ldy #>(GIDX+GSZ)
        jmp savefile

; the files are this adventure's own: GY<id> the stones, G<id><nn> the bodies (id: 8 hex digits)
gfname: lda #<n_gidx
        ldx #>n_gidx
        jsr gadv
        sty fnlen
        rts
gbname: lda #<n_grave
        ldx #>n_grave
        jsr gadv
        lda gv_e                ; + the grave's number, 2 digits
        ldx #$2f
@t:     inx
        sec
        sbc #10
        bcs @t
        adc #$3a
        pha
        txa
        sta fname,y
        iny
        pla
        sta fname,y
        iny
        sty fnlen
        rts
; fname = the name at A/X + the adventure's id in hex -> Y its length
gadv:   jsr fixname
        ldy fnlen
        ldx #0
@h:     lda S_ADVID,x
        lsr a
        lsr a
        lsr a
        lsr a
        jsr @dig
        lda S_ADVID,x
        and #15
        jsr @dig
        inx
        cpx #4
        bne @h
        rts
@dig:   cmp #10
        bcc @n
        adc #6
@n:     adc #$30
        sta fname,y
        iny
        rts

; ---- the fallen are buried ---------------------------------------------------------
bury:   lda #0
        sta S_FLAGS+30          ; (the NPCs are gone with them: their flags, 240-255)
        sta S_FLAGS+31
        sta gv_c
        lda S_NPC
        sta gv_lim
bury2:  lda #0                  ; (gv_c .. gv_lim-1; gbury: one)
        sta TVTYPE              ; (no transfer mark)
        sta gv_ok
        jsr gload
@c:     ldx gv_c
        cpx gv_lim
        bcc @one
        jsr gsave
        lda #2                  ; the saved games have something to check
        jmp dirtyset
@one:   jsr charptr
        lda #0                  ; their grave number: one more than their last
        sta gv_n
        sta gv_k
@g:     lda gv_k
        jsr gptr
        ldy #G_ST
        lda (p3),y
        beq @gn
        jsr gsame
        bne @gn
        ldy #G_CNT
        lda (p3),y
        cmp gv_n
        bcc @gn
        sta gv_n
@gn:    inc gv_k
        lda gv_k
        cmp #GN
        bne @g
        inc gv_n
        bne @nf
        dec gv_n                ; (255 at most)
@nf:    lda #0                  ; where: an empty plot, else a dug-up one, else the grave
        sta gv_k                ; of someone buried a 255th time (no body in it)
@w:     lda #0
        sta gv_e
@wl:    lda gv_e
        jsr gptr
        ldy #G_ST
        lda (p3),y
        ldx gv_k
        cpx #3
        bne @st
        cmp #1                  ; (pass 3: closed, and grave 255)
        bne @wn
        ldy #G_CNT
        lda (p3),y
        cmp #255
        beq @here
        bne @wn
@st:    cmp gv_k
        beq @here
@wn:    inc gv_e
        lda gv_e
        cmp #GN
        bne @wl
        lda gv_k                ; next pass: 0 -> 2 -> 3
        beq @p2
        cmp #3
        beq @full
        lda #3
        bne @p
@p2:    lda #2
@p:     sta gv_k
        bne @w
@full:  inc gv_c                ; no room: they are not buried (and nothing said)
        jmp @c
@here:  lda #1
        sta gv_ok
        ldy #0                  ; the stone
@nm:    lda (p5),y
        sta (p3),y
        iny
        cpy #10
        bne @nm
        ldx gv_c
        lda S_UIDLO,x
        sta (p3),y
        iny
        lda S_UIDHI,x
        sta (p3),y
        iny
        lda gv_n
        sta (p3),y
        iny
        lda #1
        sta (p3),y
        lda gv_n                ; the 255th time: nothing is willing to come back - no body
        cmp #255
        bne @body
        jsr gbname
        jsr scratch
        inc gv_c
        jmp @c
@body:  ldx gv_c                ; the body
        jsr export
        lda #2
        sta XBUF+XF_CHAR+C_STAT
        lda #0
        sta XBUF+XF_CHAR+C_HP
        jsr gbname
        lda #<XBUF
        sta p1
        lda #>XBUF
        sta p1+1
        ldx tvzp
        ldy tvzp+1
        jsr savefile
        inc gv_c
        jmp @c

; Z set if grave p3 holds character gv_c (at p5): the same name and id
gsame:  ldy #9
@c:     lda (p3),y
        cmp (p5),y
        bne @r
        dey
        bpl @c
        ldx gv_c
        ldy #G_UID
        lda (p3),y
        cmp S_UIDLO,x
        bne @r
        iny
        lda (p3),y
        cmp S_UIDHI,x
@r:     rts

; print grave p3's name (putc changes Y)
gname:  lda #0
        sta gv_k+1
@nm:    ldy gv_k+1
        lda (p3),y
        jsr putc
        inc gv_k+1
        lda gv_k+1
        cmp #10
        bne @nm
        rts

; ---- a graveyard: the stones, and digging ---------------------------------------
graveyard:
        jsr ldfix
        .word n_stones, STONES
        bcc @st
        lda #$ff
        ldx #0
@e:     sta STONES,x            ; (none: blank stones)
        sta STONES+256,x
        sta STONES+512,x
        sta STONES+602,x        ; (858 bytes in all)
        inx
        bne @e
@st:    jsr gload
        lda #0
        sta gv_pg
@draw:  jsr gvdraw
@key:   jsr getkey
        cmp #'X'
        bne @n
        jmp cleartext
@n:     cmp #'L'                ; L: lay one of the party's dead to rest
        bne @n2
        jsr gbury
        jmp @draw
@n2:    cmp #32
        beq @more
        sec
        sbc #'A'
        cmp #10
        bcs @key
        tax
        lda gv_l,x
        bmi @key
        jsr stone
        jmp @draw
@more:  lda gv_k                ; the next page (from the start after the last)
        cmp #GN
        bcc @m
        lda #0
@m:     sta gv_pg
        jmp @draw

; the graves on show: up to 10 from gv_pg (gv_l: their numbers, $ff none); gv_k the next
gvdraw: jsr cleartext
        jsr gvhead
        ldx #9
        lda #$ff
@cl:    sta gv_l,x
        dex
        bpl @cl
        lda #0
        sta gv_n                ; on show
        lda gv_pg
        sta gv_k
@l:     lda gv_k
        cmp #GN
        bcs @e
        lda gv_n
        cmp #10
        bcs @e
        lda gv_k
        jsr gptr
        ldy #G_ST
        lda (p3),y
        beq @nx
        ldx gv_n
        lda gv_k
        sta gv_l,x
        txa                     ; A-E on the left, F-J on the right
        ldx #TXT_L
        cmp #5
        bcc @c
        sbc #5
        ldx #TXT_L+19
@c:     clc
        adc #TXT_TOP+2
        tay
        jsr at
        lda #C_YELLOW
        sta tcol
        lda gv_n
        clc
        adc #1
        jsr putc
        jsr putsp
        ldy #G_ST                 ; a dug-up grave in grey
        lda (p3),y
        cmp #2
        lda #C_WHITE
        bcc @col
        lda #C_GREY
@col:   sta tcol
        jsr gname
        jsr putsp
        ldy #G_CNT
        lda (p3),y
        jsr tvnum
        inc gv_n
@nx:    inc gv_k
        jmp @l
@e:     lda gv_n
        bne @k
        ldx #TXT_L
        ldy #TXT_TOP+2
        jsr at
        lda #<txt_nograves
        ldx #>txt_nograves
        jsr tvputs
@k:     lda #<txt_gvkeys
        ldx #>txt_gvkeys
        jmp tv_menuline

gvhead: ldx #TXT_L
        ldy #TXT_TOP
        jsr at
        lda #C_YELLOW
        sta tcol
        lda #<txt_gyard
        ldx #>txt_gyard
        jmp tvputs

; grave A: its stone; D digs it up
stone:  jsr gptr
        jsr cleartext
        jsr gvhead
        ldx #TXT_L
        ldy #TXT_TOP+2
        jsr at
        lda #C_WHITE
        sta tcol
        lda #<txt_lies
        ldx #>txt_lies
        jsr tvputs
        lda #C_YELLOW
        sta tcol
        jsr gname
        ldx #TXT_L
        ldy #TXT_TOP+3
        jsr at
        lda #C_WHITE
        sta tcol
        lda #<txt_gnum
        ldx #>txt_gnum
        jsr tvputs
        ldy #G_CNT
        lda (p3),y
        sta gv_n
        jsr tvnum
        ldx #TXT_L                ; the words on the stone: ruder each time
        ldy #TXT_TOP+5
        jsr at
        lda zhead
        sta tcol
        lda gv_n                ; graves 1-20 their own, 21-254 one more, 255 the last
        cmp #255
        bne @cp
        lda #22
        bne @w
@cp:    cmp #22
        bcc @w
        lda #21
@w:     sec
        sbc #1
        ldx #39
        jsr mul8
        lda num
        clc
        adc #<STONES
        sta p1
        lda num+1
        adc #>STONES
        sta p1+1
        jsr puts
        ldy #G_ST
        lda (p3),y
        cmp #2
        bne @shut
        ldx #TXT_L
        ldy #TXT_TOP+7
        jsr at
        lda #C_GREY
        sta tcol
        lda #<txt_open
        ldx #>txt_open
        jsr tvputs
        lda #<txt_stkeys
        ldx #>txt_stkeys
        jsr tvask
        rts
@shut:  lda TVTYPE              ; a shovel in the party?  (else nothing to dig with)
        beq @nosh
        jsr hasitem
        bcs @sh
@nosh:  lda #<txt_stkeys
        ldx #>txt_stkeys
        jmp tvask
@sh:    ldx #TXT_L
        ldy #TXT_TOP+7
        jsr at
        lda #C_WHITE
        sta tcol
        lda #<txt_soft
        ldx #>txt_soft
        jsr tvputs
        lda #<txt_digkeys
        ldx #>txt_digkeys
        jsr tvask
        cmp #'D'
        beq @dig
        rts
@dig:   lda S_NPC
        cmp #6
        bcc @room
        lda #<txt_pfull
        ldx #>txt_pfull
        jmp menumsg
@room:  jsr gbname
        jsr ldat
        .word XBUF
        bcs @gone
        jsr import
        bcs @gone
        lda gv_e
        jsr gptr
        ldy #G_ST                 ; the grave is open
        lda #2
        sta (p3),y
        jsr gsave
        jsr gbname
        jsr scratch
        jsr partynew
        lda #<txt_dug
        ldx #>txt_dug
        jmp menumsg
@gone:  lda gv_e                ; no body there after all: the grave is open
        jsr gptr
        ldy #G_ST
        lda #2
        sta (p3),y
        jsr gsave
        lda #<txt_empty
        ldx #>txt_empty
        jmp menumsg

; ---- one of the party's dead laid to rest: a shovel, and room in the graveyard ----
gbury:  lda TVTYPE              ; (the shovel's item number)
        beq @nosh
        jsr hasitem
        bcs @sh
@nosh:  lda #<txt_needsh
        ldx #>txt_needsh
        jmp menumsg
@sh:    ldx S_NPC               ; anyone dead?
@d:     dex
        bmi @none
        jsr charstat
        cmp #2
        bcc @d
        lda #<txt_whob
        ldx #>txt_whob
        jsr tvask
        sec
        sbc #'1'
        cmp S_NPC
        bcs @r
        tax
        stx gv_c
        jsr charstat
        cmp #2
        bcc @r                  ; (only the dead)
        ldx gv_c
        inx
        stx gv_lim
        lda TVTYPE
        pha
        jsr bury2
        pla
        sta TVTYPE
        lda gv_ok
        beq @full
        ldx gv_lim              ; they leave the party, into the ground (gv_c went on past them)
        dex
        jsr partyrm
        jsr allstats
        jsr allloads
        jsr gload
        lda #<txt_rest
        ldx #>txt_rest
        jmp menumsg
@full:  lda #<txt_gfull
        ldx #>txt_gfull
        jmp menumsg
@none:  lda #<txt_nodead
        ldx #>txt_nodead
        jmp menumsg
@r:     rts

n_gidx: .text "GY"
        .byte 0
n_grave:.text "G"
        .byte 0
n_stones:.text "STONES"
        .byte 0
txt_gyard:  .scr "THE GRAVEYARD"
        .byte $ff
txt_nograves: .scr "NO GRAVES YET."
        .byte $ff
txt_gvkeys: .scr "A-J:READ SPACE:MORE L:BURY X:EXIT"
        .byte $ff
txt_lies:   .scr "HERE LIES "
        .byte $ff
txt_gnum:   .scr "GRAVE "
        .byte $ff
txt_open:   .scr "THE GRAVE HAS BEEN DUG UP. IT IS EMPTY."
        .byte $ff
txt_stkeys: .scr "X:BACK"
        .byte $ff
txt_digkeys:.scr "D:... X:BACK"
        .byte $ff
txt_soft:   .scr "THE SOIL LOOKS SOFT."
        .byte $ff
txt_needsh: .scr "YOU NEED A SHOVEL TO DIG A GRAVE."
        .byte $ff
txt_whob:   .scr "WHO IS TO BE BURIED (1-6)?"
        .byte $ff
txt_rest:   .scr "THEY ARE LAID TO REST."
        .byte $ff
txt_gfull:  .scr "THERE IS NO ROOM LEFT IN THE GRAVEYARD."
        .byte $ff
txt_nodead: .scr "NOBODY NEEDS BURYING."
        .byte $ff
txt_dug:    .scr "YOU DIG UP THE BODY. IT JOINS YOU."
        .byte $ff
txt_empty:  .scr "THE GRAVE IS EMPTY."
        .byte $ff
