; =============================================================
; EMU8086 check - Program 3 : count of elements equal to 25 (Group 3)
; Array: 109, 162, 25, 6, 271, 60, 25, 7  ->  answer 2
; After running: DX = 0002h and variable COUNT = 2
; =============================================================
org 100h

    lea si, arr        ; SI = address of first element
    mov cx, 8          ; 8 elements
    xor dx, dx         ; count = 0
next:
    mov ax, [si]       ; AX = current element
    cmp ax, 25         ; equal to 25 ?
    jne skip
    inc dx             ; count = count + 1
skip:
    add si, 2          ; next word (2 bytes)
    loop next          ; repeat for all 8
    mov count, dx      ; count = 2
    ret

arr   dw 109, 162, 25, 6, 271, 60, 25, 7
count dw 0
