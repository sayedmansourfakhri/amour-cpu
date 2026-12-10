; =============================================================
; EMU8086 check - Program 1 : a + b and a - b   (Group 3)
; a = 109, b = 162  ->  sum = 271 (010Fh), diff = -53 (FFCBh)
; After running: look at variables SUM and DIFF (View > Variables)
; =============================================================
org 100h

    mov ax, a          ; AX = a
    add ax, b          ; AX = a + b
    mov sum, ax        ; sum = 271

    mov ax, a          ; AX = a
    sub ax, b          ; AX = a - b
    mov diff, ax       ; diff = -53 (FFCBh)
    ret

a    dw 109
b    dw 162
sum  dw 0
diff dw 0
