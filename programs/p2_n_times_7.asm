; =============================================================
; Program 2 (Option 1) : N x 7 by repeated addition
; N = 5 + (a mod 6) = 6   ->  answer 6 x 7 = 42 at address 250
; =============================================================
EQU N 6                     ; loop count (change here for a new N)
EQU MULTIPLIER 7

        LDI  R1, 0          ; R1 = result
        LDI  R2, MULTIPLIER ; R2 = 7, the number we keep adding
        LDI  R3, N          ; R3 = loop counter
        LDI  R4, 1          ; R4 = constant 1
        CMP  R3, R1         ; is N = 0 ?
        JZ   done           ; yes -> answer is 0
loop:   ADD  R1, R2         ; result = result + 7
        SUB  R3, R4         ; counter = counter - 1
        JNZ  loop           ; repeat while counter != 0
done:   ST   R1, 250        ; memory[250] = N x 7
        HLT
