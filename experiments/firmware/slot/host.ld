ENTRY(_start)
__stack_top = 0x415f4000;
__stack_guard = __stack_top - 8192 - 32;
SECTIONS {
 .host_rx 0x015da020 : { KEEP(*(.yiloader_boot02_entry)) *(.host .host_call) . = ALIGN(32); }
 . = . + 0x40000000;
 .host_rw : AT(ADDR(.host_rw)-0x40000000) { *(.host_rw) . = ALIGN(32); }
 ASSERT(. <= 0x415ddfe0,"host overlaps slot")
 .firmware 0x015de000 : AT(0x015de000) { KEEP(*(.firmware)) }
 ASSERT(SIZEOF(.firmware)==20480 && .<=0x015e3fe0,"slot overlaps CDC")
 .text 0x015e4000 : AT(0x015e4000) { *(.text .text.* .rodata .rodata.*) . = ALIGN(4); }
 .ARM.extab : { *(.ARM.extab*) }
 .ARM.exidx : { *(.ARM.exidx*) }
 ASSERT(.<=0x015ee000,"CDC rx")
 .data 0x415ee000 : AT(0x015ee000) { *(.data .data.*) . = ALIGN(4); }
 .bss (NOLOAD) : { *(.bss .bss.* COMMON) . = ALIGN(4); }
 ASSERT(.<=__stack_guard,"CDC stack")
 .tail __stack_top : AT(0x015f4000) { LONG(0) . = ALIGN(32); }
 __image_end = . - 0x40000000;
 ASSERT(_start==0x015da020 && __image_end==0x015f4020,"PLUS span")
 /DISCARD/ : { *(.comment .note* .ARM.attributes) }
}
