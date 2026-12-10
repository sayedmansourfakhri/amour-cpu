; =============================================================
; Extra-instruction demo : XOR  (assigned row 3)
; 1) F0h XOR 3Ch = CCh   2) XOR swap of R1 and R2 without a 3rd register
; Results: memory[210] = CCh (204), then R1 = 3Ch, R2 = CCh
; =============================================================
        LDI  R1, 0xF0       ; R1 = 1111 0000
        LDI  R2, 0x3C       ; R2 = 0011 1100
        XOR  R1, R2         ; R1 = 1100 1100 = CCh
        ST   R1, 210        ; memory[210] = CCh
        XOR  R1, R2         ; } three XORs swap R1 and R2
        XOR  R2, R1         ; }   R1 = 3Ch
        XOR  R1, R2         ; }   R2 = CCh
        HLT
