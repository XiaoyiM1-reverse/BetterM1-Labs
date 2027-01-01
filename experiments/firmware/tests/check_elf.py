"""Check the final offline model, independently of section names and locale."""
from pathlib import Path
import struct
import sys


HEADER = struct.Struct('<16sHH5I6H')
PROGRAM = struct.Struct('<8I')
RESET = 0x2000
PAGE = 0x1000
STACK = 4096
LIMIT = 0x100000


def require(condition, message):
    # Keep the same failure type even when invoked with python -O.
    if not condition:
        raise AssertionError(message)


def check_vectors(code):
    require(len(code) >= RESET + 4, 'missing reset instruction')
    vectors = struct.unpack_from('<8I', code)
    require(vectors[0] == 0xea0007fe, 'reset must branch to 0x2000')
    for i, word in enumerate(vectors[1:], 1):
        require(word >> 24 == 0xea, f'vector {i}: expected ARM B')
        # A32 B uses PC+8 and a signed 24-bit displacement in words.
        displacement = (word & 0x7fffff) - (word & 0x800000)
        target = 4 * i + 8 + 4 * displacement
        require(RESET < target and target + 4 <= len(code),
                f'vector {i}: invalid handler address {target:#x}')
    require(b'BetterM1 offline v1\0' in code[RESET:], 'missing model version')


def check(image):
    require(len(image) >= HEADER.size, 'truncated ELF header')
    ident, kind, machine, version, entry, phoff, _, _, ehsize, stride, count, *_ = HEADER.unpack_from(image)
    require(ident[:7] == b'\x7fELF\x01\x01\x01', 'expected little-endian ELF32')
    require((kind, machine, version, entry) == (2, 40, 1, 0), 'expected ARM executable at zero')
    require((ehsize, stride, count) == (HEADER.size, PROGRAM.size, 2), 'invalid header sizes or count')
    file_end = phoff + count * stride
    require(ehsize <= phoff and phoff % 4 == 0 and file_end <= len(image), 'invalid program table')

    end = 0
    for i, permissions in enumerate((5, 6)):
        kind, offset, addr, phys, size, memory, flags, align = PROGRAM.unpack_from(image, phoff + stride * i)
        require(kind == 1 and flags == permissions, f'segment {i}: expected PT_LOAD flags {permissions}')
        require(file_end <= offset and offset + size <= len(image), f'segment {i}: invalid file range')
        require(0 < size <= memory, f'segment {i}: invalid sizes')
        require(end <= addr == phys and addr + memory <= LIMIT, f'segment {i}: invalid memory range')
        require(align >= PAGE and not (align & (align - 1)) and (offset - addr) % align == 0,
                f'segment {i}: invalid alignment')
        file_end = offset + size
        end = addr + memory
        data = image[offset:file_end]
        if i == 0:
            require(addr == entry and size == memory, 'RX must start at zero and be fully file-backed')
            check_vectors(data)
        else:
            require(addr % PAGE == 0, 'RW must start on a page boundary')
            require(data.startswith(struct.pack('<I', 0x314d4244)), 'missing DATA cookie')
            require(memory - size > STACK and end % 8 == 0, 'invalid BSS or stack')
    print(f'Offline ARM ELF: {len(image)} bytes, model end {end:#x}')


if __name__ == '__main__':
    check(Path(sys.argv[1]).read_bytes())
