OUTPUT_ARCH(mips)
ENTRY(head)
SECTIONS {
  . = 0x801F6C00;
  .head : { KEEP(*(.head)) }
  .text : { *(.text*) }
  .rodata : { *(.rodata*) }
  .got : { *(.got*) }
  .data : { *(.data*) *(.sdata*) *(.sbss*) *(.bss*) *(COMMON) LONG(0x444E4553) }
  /DISCARD/ : { *(.MIPS.*) *(.comment) *(.pdr) *(.reginfo) *(.gnu.attributes) *(.note*) }
}
