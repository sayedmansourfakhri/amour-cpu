; =============================================================
; Program 3 OPTIMIZED : count of 25s using DJNZ and XOR
; DJNZ replaces the SUB + JNZ pair at the end of every pass.
; Answer : 2 at address 251 (same as the original)
; =============================================================
DATA 128: 109, 162, 25, 6, 271, 60, 25, 7

        LDI  R1, 128        ; pointer
        LDI  R2, 8          ; elements left
        XOR  R3, R3         ; count = 0
        LDI  R4, 25         ; target
        LDI  R5, 1          ; constant 1
loop:   LDX  R6, R1         ; R6 = memory[pointer]
        CMP  R6, R4         ; element == 25 ?
        JNZ  skip
        ADD  R3, R5         ; count = count + 1
skip:   ADD  R1, R5         ; pointer = pointer + 1
        DJNZ R2, loop       ; elements left - 1, loop if not zero
        ST   R3, 251
        HLT
