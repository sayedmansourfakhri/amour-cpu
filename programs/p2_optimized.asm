; =============================================================
; Program 2 OPTIMIZED : N x 7 using our self-designed DJNZ
; DJNZ R3, loop = "R3 = R3 - 1, jump to loop if R3 != 0"
; It replaces SUB + JNZ, and we no longer need the constant 1 in R4.
; Answer : 42 at address 250 (same as the original)
; =============================================================
EQU N 6
EQU MULTIPLIER 7

        XOR  R1, R1         ; R1 = 0 (XOR with itself clears a register)
        LDI  R2, MULTIPLIER ; R2 = 7
        LDI  R3, N          ; R3 = loop counter
        CMP  R3, R1         ; is N = 0 ?
        JZ   done
loop:   ADD  R1, R2         ; result = result + 7
        DJNZ R3, loop       ; counter-1, repeat while counter != 0
done:   ST   R1, 250
        HLT
