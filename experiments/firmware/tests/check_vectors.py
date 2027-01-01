"""Synthetic ARM926 vector entries, not hardware exception delivery.

Run with Python, Unicorn 2.x and GNU Arm nm: check_vectors.py MAIN.ELF [chain_model.exe].
The optional YILoader host model supplies the entire isolated slot via stdout.
We supply the exception mode, LR and SPSR; a direct branch alone does not.
Slot 5 has no architectural exception; use SVC as its test register bank.
"""
from pathlib import Path
import struct
import subprocess
import sys
import zlib

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (UC_CPU_ARM_926, UC_ARM_REG_CPSR, UC_ARM_REG_LR,
                               UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_SPSR)
from check_elf import PROGRAM, check


SLOT_BYTES = 20480  # YILoader yl_capacity.h: YL_SLOT_BYTES
VECTORS = (('undefined', 0x1b), ('svc', 0x13), ('prefetch_abort', 0x17),
           ('data_abort', 0x17), ('reserved', 0x13), ('irq', 0x12), ('fiq', 0x11))


def load(cpu, path, image, model):
    expected = bytearray(b'\xa5' * SLOT_BYTES) if model is not None else None
    phoff, = struct.unpack_from('<I', image, 28)
    for i in range(2):
        _, offset, addr, _, size, memory, _, _ = PROGRAM.unpack_from(image, phoff + PROGRAM.size * i)
        data = image[offset:offset + size]
        if expected is None:
            cpu.mem_write(addr, data)
        else:
            assert addr + memory <= SLOT_BYTES, 'segment exceeds YILoader slot'
            expected[addr:addr + memory] = data + bytes(memory - size)
    if expected is not None:
        slot = subprocess.check_output([model, path, f'{zlib.crc32(image):08x}'])
        assert len(slot) == SLOT_BYTES, f'YILoader slot length: {len(slot)}'
        assert slot == expected, 'YILoader slot differs from ELF segments or guard bytes'
        cpu.mem_write(0, slot)
        print(f'YILoader: verified and mapped {len(slot)} isolated slot bytes')


def run(path, model=None):
    image = path.read_bytes()
    check(image)
    lines = subprocess.check_output(['arm-none-eabi-nm', '--defined-only', path], text=True)
    sy = {a[2]: int(a[0], 16) for line in lines.splitlines() if len(a := line.split()) == 3}
    record = sy['fault_record']
    assert record % 4 == 0 and sy['__bss_start'] <= record <= sy['__bss_end'] - 16
    assert sy['reset'] == 0x2000

    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_926)
    extent = sy['__stack_top'] if model is None else SLOT_BYTES
    cpu.mem_map(0, (extent + 4095) & ~4095)
    load(cpu, path, image, model)

    writes = []

    def trace_write(uc, access, addr, size, value, user_data):
        writes.append((addr - record, size, value))

    cpu.hook_add(UC_HOOK_MEM_WRITE, trace_write)
    cpu.mem_write(record, b'\xa5' * 16)
    for index, (name, mode) in enumerate(VECTORS, 1):
        writes.clear()
        lr = 0x12340000 + 4 * index
        spsr = 0xa0000010 | ((index & 1) << 5)
        cpu.reg_write(UC_ARM_REG_CPSR, mode | 0x80)
        cpu.reg_write(UC_ARM_REG_SP, 0xdead0000)  # Deliberately unmapped.
        cpu.reg_write(UC_ARM_REG_LR, lr)
        cpu.reg_write(UC_ARM_REG_SPSR, spsr)
        cpu.emu_start(4 * index, sy['halt'], count=64)
        assert cpu.reg_read(UC_ARM_REG_PC) == sy['halt'], name
        cpu.emu_start(sy['halt'], sy['halt'] + 4, count=3)
        assert cpu.reg_read(UC_ARM_REG_PC) == sy['halt'], name
        assert cpu.reg_read(UC_ARM_REG_SP) == 0xdead0000, name
        assert cpu.reg_read(UC_ARM_REG_CPSR) & 0xff == mode | 0xc0, name
        assert [w for w in writes if 0<=w[0]<16] == [(0, 4, 0), (4, 4, index), (8, 4, lr),
                          (12, 4, spsr), (0, 4, 1)], (name, writes)
        assert struct.unpack('<4I', cpu.mem_read(record, 16)) == (1, index, lr, spsr), name

    cpu.emu_start(0, sy['main'], count=100000)
    assert cpu.reg_read(UC_ARM_REG_PC) == sy['main']
    assert cpu.mem_read(record, 16) == bytes(16)
    print('Synthetic ARM926: 7 vector slots recorded and halted; reset cleared record')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    if len(sys.argv) not in (2, 3):
        raise SystemExit('usage: check_vectors.py MAIN.ELF [chain_model.exe]')
    run(Path(sys.argv[1]), Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else None)
