; ============================================================================
;  the tavern (an overlay: files TAV1 at OVL and TAV2 at OVLB, loaded when a script says
;  "tavern NAME").  New characters are rolled up here, and characters join and leave the party.
;  A character who leaves is saved to the drive as  T<tavern><0-9>  with everything they have,
;  and the descriptions of their items, spells and kinds of magic - so a tavern of the same
;  name in another adventure can take them in: what that adventure hasn't got is added to it.
; ============================================================================
; Work room while the tavern is open: the wall set's ($A000-, loaded again on leaving).
XBUF    = $a000                 ; a character's file
imap    = $b000                 ; 64: item numbers, theirs -> ours (export: wanted)
smap    = $b040                 ; 41: spells
kmap    = $b070                 ; 4: kinds of magic
here    = $b080                 ; 10: who is in each place (0 nobody)
hinfo   = $b090                 ; 10 x 12: their name, class, level
tv_i    = $b120
tv_j    = $b121
tv_k    = $b122
tv_n    = $b123
tv_ch   = $b124
tv_ptr  = $b125                 ; 2
tv_t    = $b129                 ; 4
tv_slot = $b12f
tvpool  = $b12e                 ; (roll-up: point-buy points left)
nbuf    = $b130                 ; 10: a new character's name
tvzp    = $fb                   ; 2 (zero page; free): the file
tv_cnt  = $fd                   ; 2: where a count goes

; the character's file:  "AC" 2, flags, adventure 4, char 32, purse 6, notes 6, pack 8, uses 8, load 4, fed 1,
; mem 16, ready 2, book 5, hunger 1, id 2, afflictions 1, then the kinds of magic (n; n x (number, name 12, slots 12),
; the spells
; (n; n x (number, record 24)) and the items (n; n x (number, record 24))
XF_FLAGS= 3                     ; bit 0: may go to another adventure (left in a transfer tavern)
XF_ADV  = 4                     ; 4: the adventure they were left in
XF_CHAR = 8
XF_PACK = 52
XF_MEMO = 73
XF_BOOKO= 91
XF_UID  = 97                    ; 2: the character's random bytes
XF_CHA  = 100                   ; charisma
XF_INT  = 101                   ; intelligence
XF_KINDS= 102

tavern: lda TVTYPE                ; (3 and up: an NPC joins or leaves - npcop)
        cmp #3
        bcc @tv
        jmp npcop
@tv:    jsr scan
@draw:  jsr tvdraw
@key:   jsr getkey
        cmp #'R'
        beq @roll
        cmp #'J'
        beq @join
        cmp #'L'
        beq @leave
        cmp #'X'
        bne @key
        jmp cleartext
@roll:  lda S_NPC
        cmp #6
        bcs @full
        jsr rollup
        jmp @draw
@full:  jsr menumsgi
        .word txt_pfull
        jmp @draw
@join:  lda S_NPC
        cmp #6
        bcs @full
        lda #<txt_wjoin
        ldx #>txt_wjoin
        jsr tvask
        sec
        sbc #'A'
        cmp #10
        bcs @draw
        tax
        lda here,x
        cmp #1                  ; (2: someone who can't come in here)
        bne @draw
        stx tv_slot
        jsr tvfname
        jsr ldat
        .word XBUF
        bcs @draw
        jsr import
        bcs @draw
        ldx tv_slot             ; they have left the tavern
        jsr tvfname
        jsr scratch
        jsr partynew
        jsr scan
        jmp @draw
@leave: lda S_NPC
        cmp #2
        bcc @draw               ; (somebody has to stay)
        lda #<txt_wleave
        ldx #>txt_wleave
        jsr tvask
        sec
        sbc #'1'
        cmp S_NPC
        bcs @draw
        sta tv_ch
        ldx #0                  ; a free place in the tavern?
@f:     lda here,x
        beq @free
        inx
        cpx #10
        bne @f
        jsr menumsgi
        .word txt_tfull
        jmp @draw
@free:  stx tv_k
        ldx tv_ch
        jsr export              ; -> tvzp: the end
        ldx tv_k
        jsr tvfname
        lda #<XBUF
        sta p1
        lda #>XBUF
        sta p1+1
        ldx tvzp
        ldy tvzp+1
        jsr savefile
        lda #1                  ; the saved games have something to check
        jsr dirtyset
        ldx tv_ch
        jsr partyout
        jsr scan
        jmp @draw

; ---- the adventure won: the whole party to the win tavern (file TAVWIN: its name, as TAVSTART),
; a transfer tavern - so they can go on to another adventure
winsave:
        jsr ldfix
        .word n_tvwin, TVNAME
        bcs @r
        lda #1
        sta TVTYPE
        jsr scan
        lda #0
        sta tv_ch
@c:     ldx tv_ch
        cpx S_NPC
        bcs @r
        ldx #0
@f:     lda here,x
        beq @free
        inx
        cpx #10
        bne @f
        rts                     ; (full)
@free:  inc here,x
        stx tv_k
        ldx tv_ch
        jsr export
        ldx tv_k
        jsr tvfname
        lda #<XBUF
        sta p1
        lda #>XBUF
        sta p1+1
        ldx tvzp
        ldy tvzp+1
        jsr savefile
        lda #1
        jsr dirtyset
        inc tv_ch
        bne @c
@r:     rts
n_tvwin:.text "TAVWIN"
        .byte 0

; fname = T + the tavern's name + place X
tvfname:
        txa
        ora #$30
        pha
        lda #'T'
        sta fname
        ldx #0
@c:     lda TVNAME+1,x
        sta fname+1,x
        inx
        cpx TVNAME
        bne @c
        pla
        sta fname+1,x
        inx
        inx
        stx fnlen
        rts

; who is here: each place's file looked for
scan:   lda #0
        sta tv_k
@l:     ldx tv_k
        lda #0
        sta here,x
        jsr tvfname
        jsr ldat
        .word XBUF
        bcs @n
        lda XBUF
        cmp #'A'
        bne @n
        lda XBUF+1
        cmp #'C'
        bne @n
        ldx tv_k
        inc here,x              ; the place is taken ...
        ldy #3                  ; ... by someone of this adventure?
@id:    lda XBUF+XF_ADV,y
        cmp S_ADVID,y
        bne @far
        dey
        bpl @id
        bmi @ok
@far:   lda TVTYPE              ; from another: only through an inbound transfer tavern,
        cmp #2                  ; and only if they were left in a transfer tavern
        bne @hide
        lda XBUF+XF_FLAGS
        and #1
        bne @ok
@hide:  inc here,x              ; (2: hidden)
        bne @n
@ok:    ldx tv_k
        lda tv_k                ; name, class, level
        asl a
        asl a
        sta tv_t
        asl a
        adc tv_t
        tax
        ldy #0
@c:     lda XBUF+XF_CHAR,y
        sta hinfo,x
        inx
        iny
        cpy #12
        bne @c
@n:     inc tv_k
        lda tv_k
        cmp #10
        bne @l
        rts

; ---- the party's arrays: what a character has, wherever it is kept ----------------
; arr_tab: base, size of each
arr_n   = 16
arr_lo: .byte <S_CHARS, <S_PURSE, <S_NOTES, <S_PACK, <S_USES, <S_LOAD, <S_FED, <S_MEM, <S_RDY, <S_BOOK, <S_HUNGER
        .byte <S_UIDLO, <S_UIDHI, <S_AFFL, <S_CHA, <S_INT
arr_hi: .byte >S_CHARS, >S_PURSE, >S_NOTES, >S_PACK, >S_USES, >S_LOAD, >S_FED, >S_MEM, >S_RDY, >S_BOOK, >S_HUNGER
        .byte >S_UIDLO, >S_UIDHI, >S_AFFL, >S_CHA, >S_INT
arr_sz: .byte 32, 6, 6, 8, 8, 4, 1, 16, 2, 5, 1, 1, 1, 1, 1, 1

; p2 = array tv_j's entry for character X
arrp:   lda tv_j
        tay
        txa
        ldx arr_sz,y
        jsr mul8
        ldy tv_j
        lda num
        clc
        adc arr_lo,y
        sta p2
        lda num+1
        adc arr_hi,y
        sta p2+1
        ldx arr_sz,y
        rts

; character X leaves the party: the ones after move up
partyout:
        jsr partyrm
        jmp tvafter
partyrm:stx tv_ch               ; (an NPC going: their flag cleared)
        jsr npcflag
        bcs @nf
        jsr clrflag
@nf:    lda #0
        sta tv_j
@a:     ldx tv_ch
        jsr arrp                ; p2 = theirs, X = size
        stx tv_n
        lda #5                  ; bytes to move: (5 - ch) * size
        sec
        sbc tv_ch
        ldx tv_n
        jsr mul8
        ldy tv_n
@m:     lda num
        ora num+1
        beq @z
        lda (p2),y
        ldy #0
        sta (p2),y
        inc p2
        bne @d
        inc p2+1
@d:     ldy tv_n
        lda num
        bne @dl
        dec num+1
@dl:    dec num
        jmp @m
@z:     ldy #0                  ; the last place empty
        tya
@zl:    sta (p2),y
        iny
        cpy tv_n
        bne @zl
        inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        dec S_NPC
        rts

; a new character goes in place S_NPC (export/import/rolled have filled it in)
partynew:
        jsr npcmark
        inc S_NPC
tvafter:
        jsr allstats
        jsr allloads
        lda #2                  ; the roster's lines blank first
        sta tv_i
@bl:    ldx #14
        ldy tv_i
        jsr at
        ldx #25
@sp:    jsr putsp
        dex
        bne @sp
        inc tv_i
        lda tv_i
        cmp #8
        bne @bl
        jsr roster
        jmp status

; ---- NPCs: characters the studio made, who join and leave by script.  Each is a file NPCA..NPCP
; (the character's arrays, in arr order: already this adventure's numbers), told apart in the party
; by their id bytes: S_UIDHI $FF, S_UIDLO their number (rolled characters never get $FF).  While one
; is in the party their flag, 240 + number, is set: so  if npc NAME is with us  is a flag test.
; TVNAME = the file's name, TVTYPE 3 join, 4 leave -> result 1 done, 0 not (no room; not with us)
npcop:  ldx TVNAME
        lda TVNAME,x            ; (NPCA: number 0)
        sec
        sbc #'A'
        sta tv_k
        lda #0
        sta S_VARS+61
        lda TVTYPE
        cmp #4
        beq @out
        jsr npcfind             ; (already with us: done)
        bcc @yes
        lda S_NPC
        cmp #6
        bcs @r
        ldx TVNAME
@fn:    lda TVNAME,x
        sta fname-1,x
        dex
        bne @fn
        lda TVNAME
        sta fnlen
        jsr ldat
        .word XBUF
        bcs @r
        lda #<XBUF
        sta p1
        lda #>XBUF
        sta p1+1
        lda #0
        sta tv_j
@a:     ldx S_NPC
        jsr arrp                ; p2 = theirs, X = the size
        stx tv_n
        ldy #0
@b:     lda (p1),y
        sta (p2),y
        iny
        cpy tv_n
        bne @b
        tya
        clc
        adc p1
        sta p1
        bcc @c
        inc p1+1
@c:     inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        ldx S_NPC
        jsr npcflag
        jsr setflag
        inc S_NPC
        jsr allstats
        jsr allloads
@yes:   lda #1
        sta S_VARS+61
@r:     rts
@out:   jsr npcfind
        bcs @r
        stx tv_i                ; (brought back alive - down will do, not dead - they pay what
        jsr charstat            ;  the studio set: WAGES' second part, 16 x pounds, shillings,
        cmp #2                  ;  pence, as coins)
        bcs @gone
        jsr ldfix
        .word n_wages, XBUF
        bcs @gone
        lda tv_k                ; x 6
        asl a
        sta tv_n
        asl a
        adc tv_n
        tay
        ldx #0
        lda #0
        sta tv_n
@cp:    lda XBUF+32,y
        sta mP,x
        ora tv_n
        sta tv_n
        iny
        inx
        cpx #6
        bne @cp
        lda tv_n
        beq @gone
        lda #<txt_paysus
        ldy #>txt_paysus
        jsr wsay
        jsr give_coins
        jsr showgold
        jsr pause
@gone:  ldx tv_i
        jsr partyrm
        jsr allstats
        jsr allloads
        jmp @yes
; the NPC number tv_k in the party? carry clear: yes, X their place
npcfind:ldx S_NPC
@l:     dex
        bmi @no
        lda S_UIDHI,x
        cmp #$ff
        bne @l
        lda S_UIDLO,x
        cmp tv_k
        bne @l
        clc
        rts
@no:    sec
        rts
; character X: an NPC? carry clear: yes, A = their flag
npcflag:lda S_UIDHI,x
        cmp #$ff
        bne @no
        lda S_UIDLO,x
        and #15
        ora #240
        clc
        rts
@no:    sec
        rts
; place S_NPC has just been filled from XBUF (a tavern, a grave): an NPC of this adventure? flag on
npcmark:ldx S_NPC
        jsr npcflag
        bcs @r
        pha
        ldy #3
@ad:    lda XBUF+XF_ADV,y
        cmp S_ADVID,y
        bne @no
        dey
        bpl @ad
        pla
        jmp setflag
@no:    pla
@r:     rts

; ---- pay day (paychk, each step, when the counter days has reached the adventure's pay day):
; each hireling in the party asks for their wages (file WAGES: 16 x pence) - the paying screen -
; and whoever isn't paid leaves.  The counter days starts again from 0.
payday: lda #0
        sta S_VARS+59
        jsr ldfix
        .word n_wages, XBUF
        bcs @r
        lda S_NPC
        sta tv_i                ; (from the last: a hireling leaving moves only those after)
@l:     dec tv_i
        bmi @r
        ldx tv_i
        lda S_UIDHI,x
        cmp #$ff
        bne @l
        lda S_UIDLO,x
        and #15
        asl a
        tay
        lda XBUF,y
        sta mr
        lda XBUF+1,y
        sta mr+1
        ora mr
        beq @l
        lda #<txt_wants
        ldy #>txt_wants
        jsr wsay
        jsr pause
        lda S_SHOP              ; (as take money: change is no trouble)
        pha
        lda #255
        sta S_SHOP
        jsr pay
        tax
        pla
        sta S_SHOP
        cpx #1
        beq @paid
        lda #<txt_quits
        ldy #>txt_quits
        jsr wsay
        ldx tv_i
        jsr partyrm
        jsr allstats
        jsr allloads
        jsr pause
        jmp @l
@paid:  jsr showgold
        jmp @l
@r:     jmp cleartext
; say: character tv_i's name, then the text at A/Y
wsay:   sta p1
        sty p1+1
        ldx tv_i
        jsr charptr
        ldy #10
@t:     dey
        lda (p5),y
        cmp #32
        beq @t
        iny
        sty tv_n
        ldy #0
@n:     lda (p5),y
        sta msgbuf,y
        iny
        cpy tv_n
        bne @n
        ldx tv_n
        ldy #0
@c:     lda (p1),y
        sta msgbuf,x
        inx
        iny
        cmp #$ff
        bne @c
        jsr cleartext
        jsr setp2i
        .word msgbuf
        jmp say
n_wages:.text "WAGES"
        .byte 0
txt_wants: .scr " WANTS THE WAGES."
        .byte $ff
txt_quits: .scr " LEAVES THE PARTY, UNPAID."
        .byte $ff
txt_paysus: .scr " PAYS THE PARTY AND LEAVES."
        .byte $ff

; empty place X (all arrays)
partyclear:
        stx tv_ch
        lda #0
        sta tv_j
@a:     ldx tv_ch
        jsr arrp
        lda #0
        tay
@c:     sta (p2),y
        iny
        dex
        bne @c
        inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        rts

; ---- writing a character's file -------------------------------------------------
; byte A to the file at tvzp
xput:   ldy #0
        sta (tvzp),y
        inc tvzp
        bne @r
        inc tvzp+1
@r:     rts

; character X -> XBUF..tvzp
export: stx tv_ch
        ldy #64+41+4-1          ; nothing wanted yet
        lda #0
@cl:    sta imap,y
        dey
        bpl @cl
        lda #<XBUF
        sta tvzp
        lda #>XBUF
        sta tvzp+1
        lda #'A'
        jsr xput
        lda #'C'
        jsr xput
        lda #7                  ; (version 7: charisma, intelligence)
        jsr xput
        lda TVTYPE              ; the transfer marker (bit 0), not shown to the player
        beq @fl
        lda #1
@fl:    jsr xput
        ldx #0                  ; this adventure
@ad:    lda S_ADVID,x
        stx tv_i
        jsr xput
        ldx tv_i
        inx
        cpx #4
        bne @ad
        lda #0                  ; the arrays, in order (not S_LOAD: worked out again)
        sta tv_j
@a:     ldx tv_ch
        jsr arrp
        stx tv_n
        ldy #0
@b:     lda (p2),y
        sty tv_i
        jsr xput
        ldy tv_i
        iny
        cpy tv_n
        bne @b
        inc tv_j
        lda tv_j
        cmp #arr_n
        bne @a
        ; the items: worn and in the pack
        ldy #C_WEAP
@w:     lda XBUF+XF_CHAR,y
        tax
        inc imap,x
        iny
        cpy #C_SHLD+1
        bne @w
        ldy #7
@p:     lda XBUF+XF_PACK,y
        tax
        inc imap,x
        dey
        bpl @p
        ; the spells: memorised, in the book, on scrolls
        ldy #MEMN-1
@sm:    lda XBUF+XF_MEMO,y
        tax
        inc smap,x
        dey
        bpl @sm
        ldx #0
@sb:    stx tv_i
        txa
        lsr a
        lsr a
        lsr a
        tay
        txa
        and #7
        tax
        lda bits,x
        and XBUF+XF_BOOKO,y
        beq @nb
        ldx tv_i
        inc smap+1,x
@nb:    ldx tv_i
        inx
        cpx #40
        bne @sb
        lda #1                  ; scrolls' spells and books' kinds
        sta tv_i
@it:    ldx tv_i
        lda imap,x
        beq @in
        txa
        jsr itemptr
        ldy #I_TYPE
        lda (p1),y
        ldy #22
        cmp #8                  ; scroll
        bne @bk
        lda (p1),y
        tax
        inc smap,x
        bne @in
@bk:    cmp #7                  ; book
        bne @in
        lda (p1),y
        tax
        inc kmap,x
@in:    inc tv_i
        lda tv_i
        cmp #64
        bne @it
        lda #1                  ; spells' kinds
        sta tv_i
@sk:    ldx tv_i
        lda smap,x
        beq @sn
        txa
        jsr spptr
        ldy #SP_KIND
        lda (spp),y
        and #3
        tax
        inc kmap,x
@sn:    inc tv_i
        lda tv_i
        cmp #41
        bne @sk
        ; the kinds of magic
        jsr xcount
        lda #0
        sta tv_i
@kk:    ldx tv_i
        lda kmap,x
        beq @kn
        jsr xone
        txa                     ; name 12
        ldx #12
        jsr mul8
        lda num
        clc
        adc #<SP_KN
        sta p2
        lda num+1
        adc #>SP_KN
        sta p2+1
        lda #12
        jsr xcopy
        lda tv_i                ; slots 12
        ldx #12
        jsr mul8
        lda num
        clc
        adc #<SP_SL
        sta p2
        lda num+1
        adc #>SP_SL
        sta p2+1
        lda #12
        jsr xcopy
@kn:    inc tv_i
        lda tv_i
        cmp #4
        bne @kk
        ; the spells
        jsr xcount
        lda #1
        sta tv_i
@ss:    ldx tv_i
        lda smap,x
        beq @s2
        jsr xone
        txa
        jsr spptr
        lda spp
        sta p2
        lda spp+1
        sta p2+1
        lda #24
        jsr xcopy
@s2:    inc tv_i
        lda tv_i
        cmp #41
        bne @ss
        ; the items
        jsr xcount
        lda #1
        sta tv_i
@ii:    ldx tv_i
        lda imap,x
        beq @i2
        jsr xone
        txa
        jsr itemptr
        lda p1
        sta p2
        lda p1+1
        sta p2+1
        lda #24
        jsr xcopy
@i2:    inc tv_i
        lda tv_i
        cmp #64
        bne @ii
        rts

; a count byte here, counted up by xone
xcount: lda tvzp
        sta tv_cnt
        lda tvzp+1
        sta tv_cnt+1
        lda #0
        jmp xput
xone:   ldy #0                  ; one more; and its number (tv_i)
        lda (tv_cnt),y
        clc
        adc #1
        sta (tv_cnt),y
        lda tv_i
        jsr xput
        ldx tv_i
        rts
; A bytes from p2 to the file
xcopy:  sta tv_n
        ldy #0
@c:     lda (p2),y
        sty tv_t
        jsr xput
        ldy tv_t
        iny
        cpy tv_n
        bne @c
        rts
