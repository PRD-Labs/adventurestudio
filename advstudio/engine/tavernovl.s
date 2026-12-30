; the tavern overlay (file TAV), assembled on its own with the engine's symbols (see
; build.engine_files).  It runs in the wall set's room, which op_tavern loads again after it.
        * = $b200
        jmp tavern              ; $b200
        jmp graveyard           ; $b203
        jmp bury                ; $b206
        jmp ovsave              ; $b209
        jmp ovload              ; $b20c
        jmp ovtitle             ; $b20f
        jmp ovcont              ; $b212
        jmp winsave             ; $b215
        jmp payday              ; $b218 (the old entry: kept so the numbers stay)
        jmp payday              ; $b21b
        .include "tavern.s"
        .include "tavern2.s"
        .include "grave.s"
        .include "saveload.s"
        .include "pwio.s"
        .include "savef.s"
tav_end:
        .assert tav_end <= engine9, "the tavern is too big (GAME7 is at $cb00)"
