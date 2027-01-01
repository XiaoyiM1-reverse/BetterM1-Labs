.syntax unified
.arm
.section .firmware,"a",%progbits
.global slot_entry
slot_entry:
    .incbin "slot.bin"
.section .host_call,"ax",%progbits
.global run_fixed
.type run_fixed,%function
run_fixed:
    push {r4-r11,ip,lr}
    mov r4,sp
    mrs r1,cpsr
    and r1,r1,#255
    cmp r1,#0x13
    bne fail
    mrc p15,0,r1,c1,c0,0
    and r1,r1,#0x81
    cmp r1,#1
    bne fail
    @ PLUS supplied all bytes before entry. No runtime code stores.
    mov r0,#0
    mcr p15,0,r0,c7,c10,4
    mcr p15,0,r0,c7,c5,0
    mcr p15,0,r0,c7,c5,4
    bl slot_entry
    cmp sp,r4
    bne fail
    ldr r1,=slot_result
    str r0,[r1]
    ldr sp,=__stack_top
    bl main
    mov sp,r4
    pop {r4-r11,ip,pc}
fail:
    mov sp,r4
    mov r0,#64
    pop {r4-r11,ip,pc}
.ltorg
