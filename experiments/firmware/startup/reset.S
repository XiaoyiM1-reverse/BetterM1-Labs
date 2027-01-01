.syntax unified
.arm
.section .vectors, "ax", %progbits
.global _start
.type _start, %function
_start:
    b reset
    b .Lundefined
    b .Lsvc
    b .Lprefetch_abort
    b .Ldata_abort
    b .Lreserved
    b .Lirq
    b .Lfiq
.size _start, . - _start

.section .text.reset, "ax", %progbits
.global reset
.type reset, %function
reset:
#ifdef BM_SLOT
    mrs r1, cpsr
    and r1, r1, #255
    cmp r1, #0x13
    movne r0, #64
    bxne lr
    push {r4,lr}
    mov r4, sp
#else
    @ Privileged ARM model: SVC, IRQ and FIQ masked. PT_LOAD supplied .data.
    msr cpsr_c, #0xd3
#endif
    ldr sp, =__stack_top
    ldr r0, =__bss_start
    ldr r1, =__bss_end
    mov r2, #0
1:  cmp r0, r1
    strlo r2, [r0], #4
    blo 1b
    @ The dedicated low guard is outside the usable 4096-byte SVC stack.
    ldr r0, =__stack_guard
    ldr r2, =0xa6a6a6a6
2:  str r2, [r0], #4
    cmp r0, r1
    blo 2b
    ldr r3, =boot_cp15
    mrc p15, 0, r0, c1, c0, 0
    mrc p15, 0, r1, c2, c0, 0
    mrc p15, 0, r2, c3, c0, 0
    stmia r3, {r0-r2}
    bl boot_diagnostics
    bl main
#ifdef BM_SLOT
    mov sp, r4
    pop {r4,pc}
#endif
.size reset, . - reset
.global halt
.type halt, %function
halt:
    b halt
.size halt, . - halt
.ltorg

@ Offline ARM926 model only. Branch without link to preserve banked LR.
@ Slot 5 is synthetic: no architectural exception supplies its LR/SPSR.
.Lundefined:      mov r0, #1
                  b .Lrecord
.Lsvc:            mov r0, #2
                  b .Lrecord
.Lprefetch_abort: mov r0, #3
                  b .Lrecord
.Ldata_abort:     mov r0, #4
                  b .Lrecord
.Lreserved:       mov r0, #5
                  b .Lrecord
.Lirq:            mov r0, #6
                  b .Lrecord
.Lfiq:            mov r0, #7
.Lrecord:
    mrs r1, cpsr
    orr r1, r1, #0xc0
    msr cpsr_c, r1             @ Mask IRQ/FIQ without changing banks.
    mrs r1, spsr
    ldr r2, =fault_record
    mov r3, #0
    str r3, [r2]
    str r0, [r2, #4]
    str lr, [r2, #8]           @ Raw exception LR, not a fault PC.
    str r1, [r2, #12]
    mov r3, #1
    str r3, [r2]               @ Publish last in the single-CPU model.
    @ Separate journal; no stack. Invalidate before payload, magic last.
    ldr r2, =retained
    mov r3, #0
    str r3, [r2]
    ldr r3, [r2,#4]
    str r3, [r2,#12]
    str r0, [r2,#16]
    str lr, [r2,#20]
    str r1, [r2,#24]
    eor r3, r3, r0, ror #7
    eor r3, r3, lr, ror #13
    eor r3, r3, r1, ror #19
    mvn r3, r3
    str r3, [r2,#28]
    ldr r3, =0x52455431
    str r3, [r2]
    b halt
.ltorg

.section .bss.fault_record, "aw", %nobits
.balign 4
.global fault_record
.type fault_record, %object
fault_record:
    .space 16                  @ uint32_t valid, vector_index, lr, spsr
.size fault_record, . - fault_record
