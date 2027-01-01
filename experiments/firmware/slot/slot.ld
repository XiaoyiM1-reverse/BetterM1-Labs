ENTRY(_start)
PHDRS { rx PT_LOAD FLAGS(5); rw PT_LOAD FLAGS(6); }
SECTIONS {
 .vectors 0x015de000 : { KEEP(*(.vectors)) } :rx
 .text : { *(.text.reset .text .text.* .rodata .rodata.*) } :rx
 ASSERT(SIZEOF(.vectors)==32 && _start==0x015de000 && .<=0x015e0000,"slot rx")
 .data 0x415e0000 : AT(0x015e0000) { *(.data .data.*) } :rw
 .bss (NOLOAD) : {
   __bss_start = .; *(.bss .bss.* COMMON) . = ALIGN(32);
   __stack_guard = .; . += 32; __bss_end = .;
 } :rw
 .stack (NOLOAD) : { . += 4096; __stack_top = .; } :rw
 .retained (NOLOAD) : { KEEP(*(.retained)) } :rw
 ASSERT(.<=0x415e3000 && SIZEOF(.retained)==32 && retained==__stack_top,"slot rw")
 /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note* .ARM.attributes) }
}
