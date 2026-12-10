; =============================================================
; EMU8086 check - Program 2 : N x 7 by repeated addition (Group 3)
; N = 6  ->  answer 42 (002Ah)
; After running: AX = 002Ah and variable RESULT = 42
; =============================================================
org 100h

    mov ax, 0          ; result = 0
    mov bx, 7          ; number to add
    mov cx, 6          ; N (loop counter)
    jcxz done          ; if N = 0, answer is 0
again:
    add ax, bx         ; result = result + 7
    loop again         ; CX = CX - 1, repeat while CX != 0
done:
    mov result, ax     ; result = 42
    ret

result dw 0
