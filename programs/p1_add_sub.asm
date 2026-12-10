; =============================================================
; Program 1 : a + b and a - b            (Group 3, K = 4)
; a = 109 (Mansour), b = 162 (Usman)
; Result : memory[200] = a + b = 271
;          memory[201] = a - b = -53  (FFCBh, N flag = 1)
; =============================================================
DATA 128: 109, 162          ; a at 128, b at 129

        LD   R1, 128        ; R1 = a
        LD   R2, 129        ; R2 = b
        MOV  R3, R1         ; R3 = a
        ADD  R3, R2         ; R3 = a + b
        ST   R3, 200        ; memory[200] = a + b
        MOV  R4, R1         ; R4 = a
        SUB  R4, R2         ; R4 = a - b
        ST   R4, 201        ; memory[201] = a - b
        HLT                 ; stop
