; =============================================================
; Program 3 (Option 3) : count of elements equal to 25
; Array at 128: a, b, 25, N, a+b, 60, 25, 7
;             = 109, 162, 25, 6, 271, 60, 25, 7
; Answer : 2 at address 251
; =============================================================
DATA 128: 109, 162, 25, 6, 271, 60, 25, 7

        LDI  R1, 128        ; R1 = pointer to the first element
        LDI  R2, 8          ; R2 = elements left
        LDI  R3, 0          ; R3 = count
        LDI  R4, 25         ; R4 = value we are looking for
        LDI  R5, 1          ; R5 = constant 1
loop:   LDX  R6, R1         ; R6 = memory[pointer]
        CMP  R6, R4         ; element == 25 ?
        JNZ  skip           ; no -> skip the increment
        ADD  R3, R5         ; yes -> count = count + 1
skip:   ADD  R1, R5         ; pointer = pointer + 1
        SUB  R2, R5         ; elements left - 1
        JNZ  loop           ; more elements? go again
        ST   R3, 251        ; memory[251] = count
        HLT
