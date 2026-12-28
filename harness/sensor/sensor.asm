; Synthetic level sensor. BL is the displayed level, BH tracks connectivity.
bits 16
org 0x7c00
cli
xor ax, ax
mov ds, ax
mov ss, ax
mov sp, 0x7c00
cld
mov si, commands
mov bx, 0x0135
next:
    lodsb
    test al, al
    jz done
    cmp al, 'X'
    je invalid
    cmp al, 'C'
    je connect
    cmp al, 'D'
    je disconnect
    test bh, bh
    jz offline
    cmp al, '+'
    je up
    cmp al, '-'
    jne report
    cmp bl, '4'
    je report
    dec bl
    jmp report
up:
    cmp bl, '6'
    je report
    inc bl
    jmp report
connect:
    mov bh, 1
report:
    mov al, bl
    jmp emit
disconnect:
    xor bh, bh
offline:
    mov al, '_'
    jmp emit
invalid:
    mov al, '?'
emit:
    out 0xe9, al
    jmp next
done:
    mov al, 0x10
    out 0xf4, al
    hlt
commands: incbin "commands.bin"
db 0
times 510-($-$$) db 0
dw 0xaa55
