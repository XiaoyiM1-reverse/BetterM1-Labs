"""Run with python tests/test_layout.py [path/to/MAIN.ELF]. Mutations stay in memory."""
from pathlib import Path
import struct
import sys
import unittest

if __package__:
    from .check_elf import check
else:
    from check_elf import check


class LayoutTests(unittest.TestCase):
    path = Path(__file__).resolve().parents[1] / 'build/arm-local/MAIN.ELF'

    @classmethod
    def setUpClass(cls):
        cls.image = cls.path.read_bytes()
        check(cls.image)
        cls.rx = struct.unpack_from('<I', cls.image, 28)[0]
        cls.rw = cls.rx + 32
        cls.code, _, _, cls.code_size = struct.unpack_from('<4I', cls.image, cls.rx + 4)
        cls.data, cls.addr, _, cls.size, cls.memory = struct.unpack_from('<5I', cls.image, cls.rw + 4)

    def changed(self, *patches):
        image = bytearray(self.image)
        for offset, value in patches:
            struct.pack_into('<I', image, offset, value)
        return image

    def reject(self, reason, *patches):
        with self.subTest(patches=patches), self.assertRaisesRegex(AssertionError, reason):
            check(self.changed(*patches))

    def test_truncation(self):
        for length in (0, 51, self.rw + 31, self.code + self.code_size - 1, self.data + self.size - 1):
            with self.subTest(length=length), self.assertRaises(AssertionError):
                check(self.image[:length])
        # Section/symbol metadata beyond the last PT_LOAD is not needed.
        check(self.image[:self.data + self.size])

    def test_headers(self):
        self.reject('ELF32', (0, 0))
        self.reject('ARM executable', (24, 4))
        for offset in (40, 44):
            self.reject('header sizes or count', (offset, 0))
        for value in (0, 53, 0xfffffffc):
            self.reject('program table', (28, value))

    def test_segment_fields(self):
        for ph in (self.rx, self.rw):
            self.reject('PT_LOAD', (ph, 0))
            self.reject('flags', (ph + 24, 7))
            self.reject('memory range', (ph + 12, 1))
            self.reject('file range', (ph + 4, 0))
            self.reject('file range', (ph + 4, 0xfffff000))
            self.reject('sizes', (ph + 16, 0))
            self.reject('sizes', (ph + 20, 0))
            for align in (0, 1, 4095, 4097):
                self.reject('alignment', (ph + 28, align))
        self.reject('file range', (self.rw + 4, self.code))
        self.reject('memory range', (self.rw + 8, 0x2000), (self.rw + 12, 0x2000))
        self.reject('fully file-backed', (self.rx + 16, self.code_size - 1))
        unaligned = self.changed((self.rw + 4, self.data + 4),
                                 (self.rw + 8, self.addr + 4), (self.rw + 12, self.addr + 4))
        unaligned[self.data:self.data] = bytes(4)
        with self.assertRaisesRegex(AssertionError, 'page boundary'):
            check(unaligned)

    def test_stack_and_limit(self):
        check(self.changed((self.rw + 20, 0x100000 - self.addr)))
        self.reject('memory range', (self.rw + 20, 0x100008 - self.addr))
        self.reject('BSS or stack', (self.rw + 20, self.size + 4096))
        self.reject('BSS or stack', (self.rw + 20, self.memory - 1))

    def test_vectors(self):
        self.reject('reset must branch', (self.code, 0xea0007ff))
        for i in range(1, 8):
            self.reject(f'vector {i}: expected ARM B', (self.code + 4 * i, 0xeb000800))
        for target in (0, 0x1ffc, 0x2000, self.code_size & ~3, self.addr):
            branch = 0xea000000 | (((target - 12) // 4) & 0xffffff)
            self.reject('invalid handler', (self.code + 4, branch))
        # Distinct handler targets are legal. Only check layout, never run the mutation.
        check(self.changed(*[(self.code + 4 * i, 0xea0007fe) for i in range(1, 8)]))

    def test_model_markers(self):
        self.reject('DATA cookie', (self.data, 0))
        marker = self.image.index(b'BetterM1 offline v1\0', self.code + 0x2000, self.code + self.code_size)
        self.reject('model version', (marker, 0))


if __name__ == '__main__':
    if len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
        LayoutTests.path = Path(sys.argv.pop(1))
    unittest.main()
