; ============================================================================
;  tactical combat on a 9 x 7 grid (each square a 3 x 3 character icon)
; ============================================================================
GW = 9
GH = 7
MAXC = 16
NSLOT = 20                      ; icon slots: characters 64 + 9 x slot

cb_n     = CB
cb_kind  = CB+1                 ; 0 party, 1 monster
cb_ref   = CB+17                ; character number / monster number
cb_x     = CB+33
cb_y     = CB+49
cb_hp    = CB+65
cb_ac    = CB+81
cb_th    = CB+97
cb_dn    = CB+113
cb_ds    = CB+129
cb_dp    = CB+145
cb_att   = CB+161
cb_mv    = CB+177
cb_slot  = CB+193
cb_alive = CB+209
cb_init  = CB+225
cb_order = CB+241
slot_icon= CB+257
slot_col = CB+400               ; 9 colours per slot (180)
cb_obst  = CB+600               ; obstacles on the grid (63)
cb_nslot = CB+289
cb_left  = CB+290
cb_flee  = CB+291
cb_xp    = CB+292               ; 2
cb_gold  = CB+294               ; 2: the monsters' money, in pence
cb_tmp   = CB+296
cb_cnt   = CB+297
cb_ri    = CB+298
cb_grp   = CB+299
cb_mon   = CB+300
cb_placed= CB+301
cb_ti    = CB+302
floorslot= CB+303
obstslot = CB+304
cb_sq    = CB+305
cb_floor = CB+303               ; combat floor icon
cb_rock  = CB+304               ; obstacle icon (255 none)
cb_wall  = CB+306               ; wall icon
cb_dist  = CB+680               ; path lengths (63)
cb_bfs   = CB+750               ; squares in the order they were reached (63)
cb_occ   = CB+820               ; who stands where (63)
cb_nb    = CB+890
cb_head  = CB+891
cb_pi    = CB+892
cb_mi    = CB+893
cb_bs    = CB+895
cb_cc    = CB+896
cb_best  = CB+897
cb_bd    = CB+898
cb_cx    = CB+899
cb_cy    = CB+900
cb_sx    = CB+902
cb_k     = CB+903
cb_gp2   = CB+904               ; first figure icon of the floor in use
cb_sleep = CB+910               ; rounds asleep / held (16)

; combat with the monster groups at spc: count, (monster, number) ...  -> reg 1 won, 2 fled
combat:
        jsr cb_open
        lda #0
        sta cb_n
        sta cb_nslot
        sta cb_flee
        sta cb_xp
        sta cb_xp+1
        sta cb_gold
        sta cb_gold+1
        ldx #MAXC-1
@z:     sta cb_sleep,x
        dex
        bpl @z
        ; the party, in a column on the left
        ldx #0
@pc:    cpx S_NPC
        bcs @mons
        stx t9
        jsr charstat
        bne @pcn
        ldx cb_n
        lda #0
        sta cb_kind,x
        lda t9
        sta cb_ref,x
        lda #1
        sta cb_x,x
        lda t9
        sta cb_y,x
        ldy #C_HP
        lda (p5),y
        sta cb_hp,x
        ldy #C_AC
        lda (p5),y
        sta cb_ac,x
        ldy #C_TOHIT
        lda (p5),y
        sta cb_th,x
        ldy #C_DMGN
        lda (p5),y
        sta cb_dn,x
        iny
        lda (p5),y
        sta cb_ds,x
        iny
        lda (p5),y
        sta cb_dp,x
        ldy #C_HITB             ; a to-hit bonus lowers to-hit number
        lda cb_th,x
        sec
        sbc (p5),y
        sta cb_th,x
        lda #1
        sta cb_att,x
        sta cb_alive,x
        ldx t9                  ; movement, less what they carry
        jsr loady
        ldx cb_n
        lda S_LOAD+2,y
        sta cb_mv,x
        ldy #C_ICON
        lda (p5),y
        jsr iconslot
        ldx cb_n
        sta cb_slot,x
        inc cb_n
@pcn:   ldx t9
        inx
        jmp @pc
        ; the monsters, in columns on the right
@mons:  lda #0
        sta cb_placed           ; monsters placed
        jsr fetch
        sta cb_grp              ; groups
        cmp #0
        beq @drawn
@grp:   jsr fetch
        sta cb_mon              ; monster
        jsr fetch
        sta cb_cnt              ; how many
        cmp #0
        beq @gn
@one:   lda cb_n
        cmp #MAXC
        bcs @gn
        jsr addmonster
        dec cb_cnt
        bne @one
@gn:    dec cb_grp
        bne @grp
@drawn: jsr cb_terrain
        jsr cb_screen
        ; ---- rounds
@round: jsr cb_initiative
        lda #0
        sta cb_ti
@turn:  ldx cb_ti
        cpx cb_n
        bcs @round
        lda cb_order,x
        tax
        lda cb_alive,x
        beq @nt
        stx cb_cur
        lda cb_sleep,x          ; asleep / held: the turn goes by
        beq @aw
        dec cb_sleep,x
        jmp @nt
@aw:    lda cb_kind,x
        bne @mt
        jsr pc_turn
        jmp @chk
@mt:    jsr mon_turn
@chk:   lda cb_flee
        bne @fled
        jsr cb_count
        lda t1
        beq @won
        lda t2
        beq @lost
@nt:    inc cb_ti
        jmp @turn
@won:   jsr cb_end
        jsr clsayi
        .word txt_victory
        ; experience shared by the survivors, gold to the party
        lda cb_xp
        sta num
        lda cb_xp+1
        sta num+1
        jsr cb_count            ; t2 = party members standing
        lda t2
        bne @sv
        lda #1
@sv:    jsr div8
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        lda num
        pha
        lda num+1
        pha
        jsr putnum
        pla
        sta num+1
        pla
        sta num
        jsr givexp
        jsr mbstri
        .word txt_xpeach
        lda cb_gold             ; the monsters' money (pence): as pounds, shillings and pence
        sta tD
        lda cb_gold+1
        sta tD+1
        lda #0
        sta tP
        sta tP+1
        sta tS
        sta tS+1
        jsr normalise
        ldx #5
@cp:    lda tP,x
        sta mP,x
        dex
        bpl @cp
        jsr give_coins
        lda tP
        ora tP+1
        ora tS
        ora tD
        bne @money
        jsr mbstri
        .word txt_nomoney
        jmp @mdone
@money: jsr putmoney
@mdone: jsr mbstri
        .word txt_goldfound
        jsr mb_say
        jsr pause
        lda #1
        sta reg
        rts
@fled:  jsr cb_end
        jsr clsayi
        .word txt_fled
        jsr pause
        lda #2
        sta reg
        rts
@lost:  jsr cb_end
        jsr checkparty
        lda #0
        sta reg
        rts

; add monster t9 at the next free place
addmonster:
        lda cb_mon
        ldx #32
        jsr mul8
        lda num
        clc
        adc MP_MON
        sta p6
        lda num+1
        adc MP_MON+1
        sta p6+1
        ldx cb_n
        lda #1
        sta cb_kind,x
        sta cb_alive,x
        lda cb_mon
        sta cb_ref,x
        lda cb_placed           ; column 10, 9, 8 ...
        ldy #0
@c:     cmp #GH
        bcc @p
        sbc #GH
        iny
        bne @c
@p:     sta cb_y,x
        sty t1
        lda #GW-2
        sec
        sbc t1
        sta cb_x,x
        ldy #M_AC
        lda (p6),y
        sta cb_ac,x
        ldy #M_TOHIT
        lda (p6),y
        sta cb_th,x
        ldy #M_ATT
        lda (p6),y
        bne @a
        lda #1
@a:     sta cb_att,x
        ldy #M_DMGN
        lda (p6),y
        sta cb_dn,x
        iny
        lda (p6),y
        sta cb_ds,x
        iny
        lda (p6),y
        sta cb_dp,x
        iny
        lda (p6),y              ; M_MOVE
        bne @m
        lda #3
@m:     sta cb_mv,x
        ldy #M_SHOTS            ; a monster that shoots: its shots for this fight (255 no end)
        lda (p6),y
        bne @sh
        lda #255
@sh:    sta mshots,x
        ; hit points: hit dice x d8
        ldy #M_HD
        lda (p6),y
        bne @h
        lda #1
@h:     sta dn
        lda #8
        sta ds
        lda #0
        sta dp
        jsr dice
        ldx cb_n
        lda res+1
        beq @hp
        lda #255
        sta res
@hp:    lda res
        sta cb_hp,x
        ; experience and gold for the victory
        ldy #M_XPLO
        lda (p6),y
        clc
        adc cb_xp
        sta cb_xp
        iny
        lda (p6),y
        adc cb_xp+1
        sta cb_xp+1
        ldy #M_GOLD
        lda (p6),y
        clc
        adc cb_gold
        sta cb_gold
        bcc @g
        inc cb_gold+1
@g:     ldy #M_ICON
        lda (p6),y
        jsr iconslot
        ldx cb_n
        sta cb_slot,x
        inc cb_n
        inc cb_placed
        rts

; the icon number is used as it is (the icons stay loaded during the fight)
iconslot:
        rts

; the battlefield: the walls round the party in a dungeon, else open ground with a few rocks;
; then everybody is put in place
cb_terrain:
        ldx #GW*GH-1
        lda #0
@c:     sta cb_obst,x
        dex
        bpl @c
        lda MP_CFLR             ; the floor: the figures are drawn standing on it, so each
        cmp #255                ; floor has its own set of them (floor, floor in shadow, figures)
        bne @fl
        lda MP_TYPE
        beq @dg
        lda ICONB+4
        jmp @fl
@dg:    lda ICONB+3
@fl:    pha
        lda ICONB
        clc
        adc #2
        tax
        pla
        jsr mul8
        lda num
        sta cb_floor
        clc
        adc #2
        sta cb_gp2
        lda MP_CWAL             ; the obstacles: open ground's own ($80 + figure, $fe none),
        cmp #$fe                ; or the adventure's ($ff, and with walls)
        beq @n0
        bcs @df
        cmp #$80
        bcc @df
        and #$7f
        bpl @ob
@n0:    lda #255
        bne @nr
@df:    lda ICONB+2
@ob:    cmp #255
        beq @nr
        clc
        adc cb_gp2
@nr:    sta cb_rock
        lda MP_TYPE
        bne @open
        lda MP_CWAL
        bmi @open               ; (no walls: open ground)
        sta cb_wall
        jsr cb_walls
        ldx #GW*GH-1            ; room for everybody where the party stands?
        lda #0
@oc:    sta cb_occ,x
        dex
        bpl @oc
        lda #3*GW+3
        jsr bfs
        lda cb_nb
        cmp cb_n
        bcs @room
        ldx #GW*GH-1            ; no: fight on open ground
        lda #0
@z:     sta cb_obst,x
        dex
        bpl @z
@room:  lda #3*GW+3             ; the party starts on its own square
        jmp cb_place
@open:  lda cb_rock
        cmp #255
        beq @np
        lda #3
        jsr rnd_n
        clc
        adc #2
        sta t8                  ; 2-4 obstacles
@o:     lda #3
        jsr rnd_n
        clc
        adc #3                  ; columns 3-5
        sta t1
        lda #GH
        jsr rnd_n
        sta t2
        jsr occupant
        bcs @n
        bne @n
        lda t2
        ldx #GW
        jsr mul8
        lda num
        clc
        adc t1
        tax
        lda #1
        sta cb_obst,x
@n:     dec t8
        bne @o

@np:    lda #3*GW+1
        jmp cb_place

; a square of the map next to the party: A = dx, X = dy (signed) -> its wall byte ($ff outside)
sqb:
        clc
        adc S_X
        cmp #16
        bcs @out
        sta cb_sx
        txa
        clc
        adc S_Y
        cmp #16
        bcs @out
        asl a
        asl a
        asl a
        asl a
        clc
        adc cb_sx
        tay
        lda MP_SQ
        sta sqp
        lda MP_SQ+1
        sta sqp+1
        lda (sqp),y
        rts
@out:   lda #$ff
        rts

; the dungeon round the party as a battlefield: map squares on odd grid squares, the
; walls between them on the even ones (4 x 3 map squares, the party's at 3,3)
cb_walls:
        lda #0
        sta cb_sq
@cell:  ldx cb_sq
        lda CXT,x
        sta cb_cx
        lda CYT,x
        sta cb_cy
        lda cb_cx
        and #1
        beq @xe
        lda cb_cy
        and #1
        beq @hb
        jsr @s00                ; inside a map square
        cmp #$ff
        beq @blk
        jmp @nx
@xe:    lda cb_cy
        and #1
        beq @nx                 ; a corner post: done below
        jsr @s00                ; between two squares side by side
        cmp #$ff
        beq @blk
        and #$0c                ; east wall of the left one
        bne @blk
        ldy cb_cx
        lda XOFF,y
        clc
        adc #1
        ldy cb_cy
        ldx YOFF,y
        jsr sqb
        cmp #$ff
        beq @blk
        and #$c0                ; west wall of the right one
        bne @blk
        jmp @nx
@hb:    jsr @s00                ; between two squares one above the other
        cmp #$ff
        beq @blk
        and #$30                ; south wall of the upper one
        bne @blk
        ldy cb_cy
        lda YOFF,y
        clc
        adc #1
        tax
        ldy cb_cx
        lda XOFF,y
        jsr sqb
        cmp #$ff
        beq @blk
        and #$03                ; north wall of the lower one
        bne @blk
        jmp @nx
@blk:   ldx cb_sq
        lda #2
        sta cb_obst,x
@nx:    inc cb_sq
        lda cb_sq
        cmp #GW*GH
        bne @cell
        ldx #0                  ; corner posts: solid next to a wall
@p:     lda CXT,x
        ora CYT,x
        and #1
        bne @pn
        lda CXT,x
        beq @p1
        lda cb_obst-1,x
        bne @ps
@p1:    lda CXT,x
        cmp #GW-1
        beq @p2
        lda cb_obst+1,x
        bne @ps
@p2:    lda CYT,x
        beq @p3
        lda cb_obst-GW,x
        bne @ps
@p3:    lda CYT,x
        cmp #GH-1
        beq @pn
        lda cb_obst+GW,x
        beq @pn
@ps:    lda #2
        sta cb_obst,x
@pn:    inx
        cpx #GW*GH
        bne @p
        rts
@s00:   ldy cb_cx
        lda XOFF,y
        ldy cb_cy
        ldx YOFF,y
        jmp sqb

; path lengths from grid square A over free squares (cb_occ blocks) -> cb_dist, cb_bfs, cb_nb
bfs:
        sta cb_bs
        ldx #GW*GH-1
        lda #255
@i:     sta cb_dist,x
        dex
        bpl @i
        ldx cb_bs
        lda #0
        sta cb_dist,x
        stx cb_bfs
        lda #1
        sta cb_nb
        lda #0
        sta cb_head
@loop:  ldx cb_head
        cpx cb_nb
        bcs @done
        lda cb_bfs,x
        sta cb_cc
        inc cb_head
        ldx cb_cc
        lda CXT,x
        beq @nl
        dex
        jsr @try
@nl:    ldx cb_cc
        lda CXT,x
        cmp #GW-1
        beq @nr
        inx
        jsr @try
@nr:    ldx cb_cc
        lda CYT,x
        beq @nu
        txa
        sec
        sbc #GW
        tax
        jsr @try
@nu:    ldx cb_cc
        lda CYT,x
        cmp #GH-1
        beq @loop
        txa
        clc
        adc #GW
        tax
        jsr @try
        jmp @loop
@done:  rts
@try:   lda cb_obst,x
        bne @rt
        lda cb_occ,x
        bne @rt
        lda cb_dist,x
        cmp #255
        bne @rt
        ldy cb_cc
        lda cb_dist,y
        clc
        adc #1
        sta cb_dist,x
        txa
        ldy cb_nb
        sta cb_bfs,y
        inc cb_nb
@rt:    rts

; who stands where -> cb_occ (combatant + 1)
mkocc:
        ldx #GW*GH-1
        lda #0
@c:     sta cb_occ,x
        dex
        bpl @c
        ldx #0
@l:     cpx cb_n
        bcs @e
        lda cb_alive,x
        beq @n
        ldy cb_y,x
        lda ROW9,y
        clc
        adc cb_x,x
        tay
        txa
        clc
        adc #1
        sta cb_occ,y
@n:     inx
        bne @l
@e:     rts

; everybody in place: the party on the squares nearest grid square A, the monsters on the
; farthest squares they can still reach
cb_place:
        pha
        ldx #GW*GH-1
        lda #0
@c:     sta cb_occ,x
        dex
        bpl @c
        pla
        jsr bfs
        lda #0
        sta cb_pi
        sta cb_mi
        ldx #0
@l:     cpx cb_n
        bcs @e
        lda cb_kind,x
        bne @m
        ldy cb_pi
        cpy cb_nb
        bcs @gone
        inc cb_pi
        jmp @put
@m:     lda cb_nb
        sec
        sbc #1
        sbc cb_mi
        bcc @gone
        cmp cb_pi
        bcc @gone
        tay
        inc cb_mi
@put:   lda cb_bfs,y
        tay
        lda CXT,y
        sta cb_x,x
        lda CYT,y
        sta cb_y,x
        jmp @n
@gone:  lda #0                  ; no room on the battlefield
        sta cb_alive,x
@n:     inx
        bne @l
@e:     rts

; draw the combat screen
cb_screen:
        jsr clearscreen
        lda #CTX_TOP
        sta txtop
        lda #CTX_BOT
        sta txbot
        ; every square: floor, obstacle or combatant
        lda #0
        sta cb_sq
@sq:    lda cb_sq
        ldx #0
@dv:    cmp #GW
        bcc @dd
        sbc #GW
        inx
        bne @dv
@dd:    sta t1
        stx t2
        jsr occupant
        bcs @drw                ; an obstacle
        bne @skip               ; a combatant is drawn below
@drw:   jsr drawsquare
@skip:  inc cb_sq
        lda cb_sq
        cmp #GW*GH
        bne @sq
        ldx #0
@d:     cpx cb_n
        bcs @r
        stx t3
        jsr cb_draw
        ldx t3
        inx
        bne @d
@r:     lda zhead
        sta tcol
        ldx #27
        ldy #0
        jsr at
        ldy #0
@v:     sty t4
        ldx #27
        jsr at
        lda #FR_V
        jsr putc
        ldy t4
        iny
        cpy #21
        bne @v
        jsr cb_roster
        lda #1
        sta $d015
        lda #0
        sta $d01c
        jmp cleartext

; draw the floor, rock or wall at grid square t1,t2
drawsquare:
        lda t2
        ldx #GW
        jsr mul8
        lda num
        clc
        adc t1
        tax
        lda cb_obst,x
        beq @f
        cmp #2
        beq @w
        lda cb_rock
        jmp drawicon
@w:     lda t2                  ; a wall: its top if more wall is in front of it, else top and face
        cmp #GH-1
        beq @wf
        lda cb_obst+GW,x
        cmp #2
        bne @wf
        lda cb_wall
        jmp drawicon
@wf:    lda cb_wall
        clc
        adc #1
        jmp drawicon
@f:     lda t2                  ; floor: in the wall's shadow just in front of a wall
        beq @fp
        lda cb_obst-GW,x
        cmp #2
        bne @fp
        lda cb_floor
        clc
        adc #1
        jmp drawicon
@fp:    lda cb_floor
        jmp drawicon

; party hit points on the right
cb_roster:
        ldx #0
@l:     cpx S_NPC
        bcs @e
        stx cb_ri
        jsr charptr
        txa
        clc
        adc #1
        tay
        ldx #29
        jsr at
        lda #C_WHITE
        sta tcol
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldx #7
        jsr putn
        jsr putsp
        ; find the combatant for this character
        ldx #0
@f:     cpx cb_n
        bcs @nf
        lda cb_kind,x
        bne @nx
        lda cb_ref,x
        cmp cb_ri
        beq @got
@nx:    inx
        bne @f
@nf:    lda #C_RED
        sta tcol
        jsr putsi
        .word txt_down
        jmp @n
@got:   lda cb_alive,x
        beq @nf
        lda cb_hp,x
        jsr setnum8
        jsr putnum
        jsr putsp
        jsr putc
        jsr putc
@n:     ldx cb_ri
        inx
        bne @l
@e:     rts

; draw combatant X (or the floor where it was, if it is out)
cb_draw:                        ; (keeps t1, t2)
        stx t5
        lda t1
        pha
        lda t2
        pha
        lda cb_x,x
        sta t1
        lda cb_y,x
        sta t2
        lda cb_alive,x
        bne @icon
        jsr drawsquare
        jmp @r
@icon:  lda cb_slot,x
        clc
        adc cb_gp2
        jsr drawicon
@r:     pla
        sta t2
        pla
        sta t1
        ldx t5
        rts

; icon A at grid square t1,t2: 3 x 3 cells of the bitmap, each with its three colours
; (icon = 72 bytes of pixels, 9 screen colours, 9 colour-RAM colours)
drawicon:
        ldx #90
        jsr mul8
        lda num
        clc
        adc #<(ICONB+5)
        sta icp
        lda num+1
        adc #>(ICONB+5)
        sta icp+1
        lda t2
        asl a
        clc
        adc t2
        sta t9                  ; screen row = y * 3
        lda t1
        asl a
        clc
        adc t1
        sta t10                 ; screen column = x * 3
        lda #0
        sta cb_k
        lda #3
        sta t11
@row:   ldx t10
        ldy t9
        jsr at
        lda #3
        sta t12
@c:     lda cb_k
        asl a
        asl a
        asl a
        sta t8
        lda #0
        sta t7
@b:     ldy t8
        lda (icp),y
        ldy t7
        sta (bmp),y
        inc t8
        inc t7
        lda t7
        cmp #8
        bne @b
        lda cb_k
        clc
        adc #72
        tay
        lda (icp),y
        ldy #0
        sta (scrp),y
        lda cb_k
        clc
        adc #81
        tay
        lda (icp),y
        ldy #0
        sta (colp),y
        jsr bmnext
        inc scrp
        bne @s1
        inc scrp+1
@s1:    inc colp
        bne @s2
        inc colp+1
@s2:    inc cb_k
        dec t12
        bne @c
        inc t9
        dec t11
        bne @row
        rts

; the cursor sprite on combatant X
cb_cursor:
        lda cb_x,x
        asl a
        asl a
        asl a
        sta t9
        asl a
        clc
        adc t9                  ; x * 24
        clc
        adc #24
        sta $d000
        lda #0
        sta $d010
        lda cb_y,x
        asl a
        asl a
        asl a
        sta t9
        asl a
        clc
        adc t9
        clc
        adc #50
        sta $d001
        rts

; random initiative order
cb_initiative:
        ldx #0
@i:     cpx cb_n
        bcs @s
        txa
        sta cb_order,x
        lda #10
        jsr rnd_n
        sta cb_init,x
        inx
        bne @i
@s:     ; sort cb_order by cb_init (small first)
        ldx #0
@o:     txa
        clc
        adc #1
        tay
@in:    cpy cb_n
        bcs @no
        lda cb_order,y
        sta t1
        lda cb_order,x
        sta t2
        stx t3
        ldx t1
        lda cb_init,x
        ldx t2
        cmp cb_init,x
        ldx t3
        bcs @ns
        lda t1                  ; swap
        sta cb_order,x
        lda t2
        sta cb_order,y
@ns:    iny
        bne @in
@no:    inx
        cpx cb_n
        bcc @o
        rts

; t1 = monsters standing, t2 = party members standing
cb_count:
        lda #0
        sta t1
        sta t2
        ldx #0
@l:     cpx cb_n
        bcs @e
        lda cb_alive,x
        beq @n
        lda cb_kind,x
        bne @m
        inc t2
        bne @n
@m:     inc t1
@n:     inx
        bne @l
@e:     rts

; end: hit points back to the characters, the cursor off
cb_end:
        jsr cb_close
        lda #0
        sta $d015
        lda #TXT_TOP
        sta txtop
        lda #TXT_BOT
        sta txbot
        ldx #0
@l:     cpx cb_n
        bcs @e
        lda cb_kind,x
        bne @n
        stx t3
        lda cb_ref,x
        tax
        jsr charptr
        ldx t3
        lda cb_hp,x
        ldy #C_HP
        sta (p5),y
        lda cb_alive,x
        eor #1
        ldy #C_STAT
        sta (p5),y
@n:     inx
        bne @l
@e:     rts

; occupant of square t1,t2 -> A = combatant + 1 (0 = free); C set if outside
occupant:
        lda t1
        cmp #GW
        bcs @out
        lda t2
        cmp #GH
        bcs @out
        lda t2
        ldx #GW
        jsr mul8
        lda num
        clc
        adc t1
        tax
        lda cb_obst,x
        bne @out                ; an obstacle
        ldx #0
@l:     cpx cb_n
        bcs @free
        lda cb_alive,x
        beq @n
        lda cb_x,x
        cmp t1
        bne @n
        lda cb_y,x
        cmp t2
        bne @n
        inx
        txa
        clc
        rts
@n:     inx
        bne @l
@free:  lda #0
        clc
        rts
@out:   sec
        rts

; ---- a party member's turn --------------------------------------------------
pc_turn:
        ldx cb_cur
        lda cb_mv,x
        sta cb_left
        jsr cb_cursor
        jsr cleartext
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        ldx cb_cur
        jsr mb_name
        jsr mbstri
        .word txt_yourturn
        jsr mb_say
@keys:  jsr menuat
        lda zhead
        sta tcol
        jsr putsi
        .word txt_cbkeys
@k:     jsr getkey
        ldx #0
        cmp #'W'
        beq @dir
        cmp #145
        beq @dir
        ldx #1
        cmp #'D'
        beq @dir
        cmp #29
        beq @dir
        ldx #2
        cmp #'S'
        beq @dir
        cmp #17
        beq @dir
        ldx #3
        cmp #'A'
        beq @dir
        cmp #157
        beq @dir
        cmp #'F'
        beq @flee
        cmp #'C'
        beq @cast
        cmp #'R'
        beq @shoot
        cmp #'G'
        beq @done
        cmp #32
        beq @done
        cmp #13
        beq @done
        jmp @k
@done:  jsr clearmenu
        rts
@cast:  ldx cb_cur
        lda cb_ref,x
        tax
        jsr cb_cast
        bcc @done
        ldx cb_cur
        jsr cb_cursor
        jmp @keys
@shoot: jsr shoot               ; (GAME7) C clear: shot, the turn is over
        bcc @done
        ldx cb_cur
        jsr cb_cursor
        jmp @keys
@flee:  lda #100
        jsr rnd_n
        cmp #50
        bcs @nofl
        lda #1
        sta cb_flee
        rts
@nofl:  jsr clsayi
        .word txt_noescape
        lda #25
        jsr delay
        jmp @done
@dir:   ldy cb_cur
        lda cb_x,y
        clc
        adc dirx,x
        sta t1
        lda cb_y,y
        clc
        adc diry,x
        sta t2
        jsr occupant
        bcs @k
        beq @move
        tax
        dex
        lda cb_kind,x
        beq @k                  ; a friend is there
        txa
        tay
        ldx cb_cur
        jsr attack
        jmp @done
@move:  lda cb_left
        beq @k
        dec cb_left
        ldx cb_cur
        lda #0
        sta cb_alive,x
        jsr cb_draw             ; blank the old square
        ldx cb_cur
        lda #1
        sta cb_alive,x
        lda t1
        sta cb_x,x
        lda t2
        sta cb_y,x
        jsr cb_draw
        ldx cb_cur
        jsr cb_cursor
        jmp @k

; ---- a monster's turn ------------------------------------------------------
mon_turn:
        jsr cleartext
        ldx cb_cur
        jsr cb_cursor
        lda #10
        jsr delay
        ldx cb_cur
        lda cb_mv,x
        sta cb_left
@again: jsr nearest_pc          ; Y = target, t3 = distance
        cpy #255
        beq @e
        lda t3
        cmp #1
        beq @hit
        jsr mon_shoot           ; (GAME7) one that shoots, in range: shoots instead of closing in
        bcc @e
        lda cb_left
        beq @e
        dec cb_left
        jsr step_toward
        bcs @e                  ; can't move closer
        jmp @again
@hit:   ldx cb_cur
        lda cb_att,x
        sta cb_tmp
@a:     ldx cb_cur
        ldy target
        lda cb_alive,y
        beq @e
        jsr attack
        dec cb_tmp
        bne @a
@e:     rts

; nearest standing party member to the current monster -> Y (255 none), t3 distance
nearest_pc:
        lda #255
        sta t3
        sta target
        ldx cb_cur
        lda cb_x,x
        sta t5
        lda cb_y,x
        sta t6
        ldy #0
@l:     cpy cb_n
        bcs @e
        lda cb_alive,y
        beq @n
        lda cb_kind,y
        bne @n
        lda cb_x,y
        sec
        sbc t5
        bcs @p1
        eor #$ff
        adc #1
@p1:    sta t4
        lda cb_y,y
        sec
        sbc t6
        bcs @p2
        eor #$ff
        adc #1
@p2:    clc
        adc t4
        cmp t3
        bcs @n
        sta t3
        sty target
@n:     iny
        bne @l
@e:     ldy target
        rts

; one step of the current monster along the shortest way to the target; C set if it can't
step_toward:
        jsr mkocc
        ldy target
        ldx cb_y,y
        lda ROW9,x
        clc
        adc cb_x,y
        tax
        lda #0
        sta cb_occ,x            ; path lengths from the target's square
        txa
        jsr bfs
        ldx cb_cur
        ldy cb_y,x
        lda ROW9,y
        clc
        adc cb_x,x
        sta cb_cc
        lda #255
        sta cb_best
        sta cb_bd
        ldx cb_cc
        lda CXT,x
        beq @a
        dex
        jsr @cand
@a:     ldx cb_cc
        lda CXT,x
        cmp #GW-1
        beq @b
        inx
        jsr @cand
@b:     ldx cb_cc
        lda CYT,x
        beq @c
        txa
        sec
        sbc #GW
        tax
        jsr @cand
@c:     ldx cb_cc
        lda CYT,x
        cmp #GH-1
        beq @d
        txa
        clc
        adc #GW
        tax
        jsr @cand
@d:     lda cb_best
        cmp #255
        beq @no
        tax
        lda CXT,x
        sta t1
        lda CYT,x
        sta t2
@go:    ldx cb_cur
        lda #0
        sta cb_alive,x
        jsr cb_draw
        ldx cb_cur
        lda #1
        sta cb_alive,x
        lda t1
        sta cb_x,x
        lda t2
        sta cb_y,x
        jsr cb_draw
        ldx cb_cur
        jsr cb_cursor
        lda #4
        jsr delay
        clc
        rts
@no:    sec
        rts
@cand:  lda cb_obst,x
        bne @cr
        lda cb_occ,x
        bne @cr
        lda cb_dist,x
        cmp cb_bd
        bcs @cr
        sta cb_bd
        stx cb_best
@cr:    rts

; combatant X attacks combatant Y
attack:
        stx atk
        sty def
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        jsr mb_name             ; X = attacker
        lda #20
        jsr rnd_n
        clc
        adc #1
        sta t1                  ; d20
        cmp #20
        beq @hit
        cmp #1
        beq @miss
        ldx atk
        ldy def
        lda cb_th,x
        sec
        sbc cb_ac,y             ; roll needed (signed)
        bvs @miss
        bmi @hit                ; needs less than 0
        cmp t1
        beq @hit
        bcc @hit
@miss:  jsr mbstri
        .word txt_misses
        ldx def
        jsr mb_name
        jsr mb_say
        lda #12
        jmp delay
@hit:   jsr mbstri
        .word txt_hits
        ldx def
        jsr mb_name
        jsr mbstri
        .word txt_for
        ldx atk
        lda cb_dn,x
        sta dn
        lda cb_ds,x
        sta ds
        lda cb_dp,x
        sta dp
        jsr dice
        lda res
        bne cb_harm
        inc res
; (also for spells) damage res to combatant def, the number after the message so far
cb_harm:
        lda res+1
        beq @d2
        lda #255
        sta res
@d2:    lda res
        jsr setnum8
        jsr putnum
        ldx def
        lda cb_hp,x
        sec
        sbc res
        beq @dead
        bcc @dead
        sta cb_hp,x
        jsr mb_say
        jsr cb_roster
        lda #12
        jmp delay
@dead:  lda #0
        sta cb_hp,x
        sta cb_alive,x
        jsr cb_draw
        jsr mb_say
        lda #1
        sta tobuf
        lda #0
        sta mbpos
        ldx def
        jsr mb_name
        jsr mbstri
        .word txt_isdown
        jsr mb_say
        jsr cb_roster
        lda #20
        jmp delay

; ---- message buffer -------------------------------------------------------
; name of combatant X into the buffer (trailing spaces left out)
mb_name:
        lda cb_kind,x
        bne @mon
        lda cb_ref,x
        tax
        jsr charptr
        lda p5
        sta p1
        lda p5+1
        sta p1+1
        ldy #10
        jmp @copy
@mon:   lda cb_ref,x
        ldx #32
        jsr mul8
        lda num
        clc
        adc MP_MON
        sta p1
        lda num+1
        adc MP_MON+1
        sta p1+1
        ldy #12
@copy:  ; length without trailing spaces
@tr:    dey
        bmi @none
        lda (p1),y
        cmp #32
        beq @tr
        iny
        sty t8
        ldy #0
@c:     lda (p1),y
        sty t7
        jsr putc
        ldy t7
        iny
        cpy t8
        bne @c
@none:  rts

; a constant ($ff-terminated) string into the buffer
mb_str:
        sta p1
        stx p1+1
        ldy #0
@l:     lda (p1),y
        cmp #$ff
        beq @e
        sty t7
        jsr putc
        ldy t7
        iny
        bne @l
@e:     rts

; say the buffer and stop buffering
mb_say:
        ldx mbpos
        lda #$ff
        sta msgbuf,x
        lda #0
        sta tobuf
        jsr sayi
        .word msgbuf
        jmp newline

; ---- the combat screen: multicolour bitmap in VIC bank 3 -------------------
cb_open:
        jsr ldfix
        .word n_icons, ICONB
        ldx #63
@s:     lda SPRDATA,x
        sta BMSPR,x
        dex
        bpl @s
        lda #(BMSPR-BMSCR)/64
        sta BMSCR+$3f8
        lda #1
        sta bmmode
        lda #0
        sta $d015
        lda $dd00
        and #$fc                ; bank 3: $c000-$ffff
        sta $dd00
        lda #$08                ; colours $c000, bitmap $e000
        sta $d018
        lda #$3b
        sta $d011
        lda #$18
        sta $d016
        jmp clearscreen

; back to the character screen; load again what the fight covered
cb_close:
        lda #0
        sta bmmode
        sta $d015
        lda $dd00
        and #$fc
        ora #2
        sta $dd00
        lda #$20
        sta $d018
        lda #$1b
        sta $d011
        jsr clearscreen
        jsr ldfix
        .word n_tiles, TILEB
        lda MP_BACK
        cmp #255
        bne @lb
        sta lastback            ; (no backdrop here: the one that was at $e000 is gone - the
        beq @nb                 ;  next map with one loads it again)
@lb:    jsr backname
        jsr ldat
        .word BACKB
@nb:    lda lastwall
        cmp #255
        beq @r
        jsr wallname
        jsr ldat
        .word WALLB
@r:     rts

CXT:    .byte 0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8,0,1,2,3,4,5,6,7,8
CYT:    .byte 0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2,3,3,3,3,3,3,3,3,3,4,4,4,4,4,4,4,4,4,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6
ROW9:   .byte 0,9,18,27,36,45,54
XOFF:   .byte $fe,$ff,$ff,0,0,1,1,2,2
YOFF:   .byte $fe,$ff,$ff,0,0,1,1
