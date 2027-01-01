/* Offline ELF fixture, not a verified camera memory map. */
ENTRY(_start)
PHDRS {
  code PT_LOAD FLAGS(5);
  data PT_LOAD FLAGS(6);
}
SECTIONS {
  .vectors 0 : { __vectors_start = .; KEEP(*(.vectors)) __vectors_end = .; } :code
  .text 0x2000 : { KEEP(*(.text.reset)) *(.text .text.*) } :code
  .rodata : { KEEP(*(.rodata.firmware_version)) *(.rodata .rodata.*) } :code
  . = ALIGN(0x1000);
  .data : { __data_start = .; *(.data .data.*) __data_end = .; } :data
  .bss (NOLOAD) : {
    . = ALIGN(4);
    __bss_start = .;
    *(.bss .bss.* COMMON)
    . = ALIGN(32);
    __stack_guard = .;
    . += 32;
    __bss_end = .;
  } :data
  .stack (NOLOAD) : {
    __stack_bottom = .;
    . += 4096;
    __stack_top = .;
  } :data
  ASSERT(_start == 0 && SIZEOF(.vectors) == 32, "invalid ARM vectors")
  ASSERT(reset == 0x2000 && SIZEOF(.rodata) > 0, "missing reset or rodata")
  ASSERT(SIZEOF(.data) > 0 && LOADADDR(.data) == ADDR(.data), "loader must initialize data in place")
  ASSERT(SIZEOF(.bss) > 0 && (__stack_top & 7) == 0, "invalid BSS or stack")
  .retained (NOLOAD) : {
    __retained_start = .;
    KEEP(*(.retained))
    __retained_end = .;
  } :data
  ASSERT(__retained_start == __stack_top && SIZEOF(.retained)==32, "retained record layout")
  __image_end = __retained_end;
  ASSERT(__vectors_start == _start && (__vectors_start & 31) == 0, "vector base")
  ASSERT(__data_end == __bss_start && (__bss_start & 3) == 0, "invalid DATA/BSS boundary")
  ASSERT(__stack_guard + 32 == __stack_bottom && (__stack_bottom & 31) == 0, "guard alignment")
  ASSERT(__stack_top - __stack_bottom == 4096 && (__stack_top & 7) == 0, "invalid SVC stack")
  ASSERT(__image_end <= 0x5000, "isolated model slot overflow")
}
