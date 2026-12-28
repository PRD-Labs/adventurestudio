; ---- the spells' own words and scripts (file SPX: kept in the RAM under the I/O chips) -------
; $D000: 40 x (offset, length, hit text, save text, script: offsets in the record, -);
; each record: the cast text, the hit text and the save text ($ff after each), then the script
; (compiled to run at SCRBUF).
SPXT    = $d000
SCRBUF  = $7110                 ; the record of the spell being cast (up to 496 bytes)

sx_ent  = VARS+500              ; 8: the table entry
sx_eff  = VARS+508
sx_tgt  = VARS+509
sx_amt  = VARS+510
sx_save = VARS+511              ; percent
sx_none = VARS+446              ; a save means no effect (else half damage)
sx_col  = VARS+447
sx_rng  = VARS+448              ; squares (0: anywhere)

; spell mg_sp: its record to SCRBUF, its fields unpacked
spx_load:
        lda mg_sp
        sec
        sbc #1
        asl a
        asl a
        asl a
        sta p1
        lda #>SPXT
        sta p1+1
        lda #<sx_ent
        sta p2
        lda #>sx_ent
        sta p2+1
        lda #8
        sta num
        lda #0
        sta num+1
        jsr iocopy
        lda sx_ent
        sta p1
        lda sx_ent+1
        clc
        adc #>SPXT
        sta p1+1
        lda #<SCRBUF
        sta p2
        lda #>SCRBUF
        sta p2+1
        lda sx_ent+2
        sta num
        lda sx_ent+3
        sta num+1
        jsr iocopy
        lda mg_sp
        jsr spptr
        ldy #SP_EFF             ; effect | colour << 4
        lda (spp),y
        pha
        and #7
        sta sx_eff
        pla
        lsr a
        lsr a
        lsr a
        lsr a
        sta sx_col
        iny                     ; target | range << 3
        lda (spp),y
        pha
        and #7
        sta sx_tgt
        pla
        lsr a
        lsr a
        lsr a
        sta sx_rng
        ldy #SP_AMT             ; amount | save / 5 << 3
        lda (spp),y
        pha
        and #7
        sta sx_amt
        pla
        lsr a
        lsr a
        lsr a
        sta sx_save
        asl a
        asl a
        adc sx_save
        sta sx_save
        ldy #SP_WHEN
        lda (spp),y
        and #4
        sta sx_none
        rts

; run the spell's script, if it has one
spx_run:
        ldx sx_ent+6
        lda SCRBUF,x
        beq @r
        txa
        clc
        adc #<SCRBUF
        sta spc
        lda #>SCRBUF
        adc #0
        sta spc+1
        lda #0
        sta mapchg
        sta callsp
        lda #1
        sta inevent
        jsr script
        lda #0
        sta inevent
        lda mapchg
        beq @r
        jmp enter_map
@r:     rts

; damage with no dice (hurt, GAME): character X's afflictions kept (ds) and given (dp); X is who
afflit: lda S_AFFL,x
        and ds
        ora dp
        sta S_AFFL,x
        stx ck_who
        rts
