; ============================================================================
; heavy.s - how much the party carries, for scripts:
;   if someone carries more than 100 lb     (a standing character's load over N)
;   if the party carries more than 300 lb   (all the standing characters' loads together)
;   if someone is poisoned                   (mode 2: afflicted with any of bits N)
; The ones carrying too much - for the party, everyone standing - count as "failed", so a
; script can go on with  damage failed 1d4  and  {who}  (the first of them), as after a check.
; It lives in the spells file's header, in bytes the spells don't use (file SPELLS, $7970).
; ============================================================================
op_heavy:
        jsr fetch
        sta o_t                 ; 0 someone, 1 the party
        jsr fetch
        sta o_t+1               ; N (lb)
        jsr fetch
        sta o_t+2
        lda #0
        sta ck_fail
        sta wt
        sta wt+1
        lda #255
        sta ck_who
        ldx #0
@l:     cpx S_NPC
        bcs @d
        jsr charstat
        bne @n
        lda o_t                 ; 2: afflicted with any of bits N instead (if someone is poisoned)
        cmp #2
        bcc @w
        lda S_AFFL,x
        and o_t+1
        beq @n
        jsr @mark
        bcs @n
@w:     jsr loady
        lda S_LOAD,y            ; the party's total
        clc
        adc wt
        sta wt
        lda S_LOAD+1,y
        adc wt+1
        sta wt+1
        lda o_t
        bne @n
        lda o_t+1               ; N < this load?
        cmp S_LOAD,y
        lda o_t+2
        sbc S_LOAD+1,y
        bcs @n
        jsr @mark
@n:     inx
        bne @l
@d:     lda o_t
        beq @r
        lda o_t+1               ; the party: N < the total?
        cmp wt
        lda o_t+2
        sbc wt+1
        bcs @r
        ldx #0                  ; then everyone standing
@e:     cpx S_NPC
        bcs @r
        jsr charstat
        bne @f
        jsr @mark
@f:     inx
        bne @e
@r:     lda ck_fail
        beq @z
        jmp setreg1
@z:     jmp setreg0
@mark:  lda bits,x
        ora ck_fail
        sta ck_fail
        lda ck_who
        bpl @m
        stx ck_who
@m:     rts

