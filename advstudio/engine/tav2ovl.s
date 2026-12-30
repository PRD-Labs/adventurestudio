; the second overlay (file TAV2), in the same room as the tavern's (TAV): the screens of a shop
; buying from the party and of the pawnbrokers.  Assembled on its own with the engine's symbols.
        * = $b200
        .include "tvvars.s"
        jmp sellmode            ; $b200
        jmp falsenotes          ; $b203 (camp: the forged notes the party knows of)
        jmp npcop               ; $b206 (op_tavern, kinds 3-5: an NPC joins, leaves; pay wages)
        jmp payday              ; $b209 (paychk: pay day)
        .include "sell.s"
        .include "pwio.s"
        .include "savef.s"
        .include "fnotes.s"
        .include "npc.s"
        .include "arrs.s"
; fname = the name at A/X + the adventure's id in hex -> Y its length (as grave.s's, in TAV)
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
tav2_end:
        .assert tav2_end <= engine9, "the second overlay is too big"
