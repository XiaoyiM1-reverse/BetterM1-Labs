"""Offline model.ld contract: python tests/chain_layout.py path/to/MAIN.ELF."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import struct
import sys
from typing import NamedTuple

if __package__:
    from . import check_elf as elf
else:
    import check_elf as elf

SECTION = struct.Struct('<10I')
SYMBOL = struct.Struct('<IIIBBH')
require = elf.require


class Section(NamedTuple):
    name: int
    kind: int
    flags: int
    addr: int
    offset: int
    size: int
    link: int
    info: int
    align: int
    stride: int

    @property
    def end(self):
        return self.addr + self.size


def string(table, offset):
    end = table.find(b'\0', offset)
    require(end >= 0, 'invalid string table offset or missing terminator')
    return table[offset:end].decode('ascii')


def layout(image):
    # The existing loader checks intentionally ignore non-loaded metadata.
    with redirect_stdout(StringIO()):
        elf.check(image)
    _, _, _, _, entry, phoff, shoff, _, _, _, _, stride, count, names = elf.HEADER.unpack_from(image)
    segments = {}
    for i, mode in enumerate(('RX', 'RW')):
        _, offset, addr, _, size, memory, _, align = elf.PROGRAM.unpack_from(
            image, phoff + i * elf.PROGRAM.size)
        segments[mode] = dict(offset=offset, address=addr, file_bytes=size,
                              memory_bytes=memory, align=align)
    rx, rw = segments.values()
    require(stride == SECTION.size and 0 < names < count and shoff % 4 == 0
            and rw['offset'] + rw['file_bytes'] <= shoff <= len(image) - count * stride,
            'invalid section table')
    rows = [Section(*SECTION.unpack_from(image, shoff + i * stride)) for i in range(count)]
    require(not any(rows[0]), 'invalid null section')
    for row in rows:
        require(row.kind == 8 or row.offset + row.size <= len(image), 'section outside file')

    def strings(index):
        require(0 < index < count and rows[index].kind == 3, 'invalid string table')
        row = rows[index]
        return image[row.offset:row.offset + row.size]

    labels = strings(names)
    indices = {string(labels, row.name): i for i, row in enumerate(rows)}
    require(len(indices) == count, 'duplicate section name')
    # (ELF section type, flags, owning PT_LOAD)
    expected = {'.vectors': (1, 6, rx), '.text': (1, 6, rx), '.rodata': (1, 2, rx),
                '.data': (1, 3, rw), '.bss': (8, 3, rw), '.stack': (8, 3, rw),
                '.retained': (8, 3, rw)}
    require({name for name, i in indices.items() if rows[i].flags & 2} == set(expected),
            'unexpected or missing allocated sections')
    sections = {}
    for name, (kind, flags, segment) in expected.items():
        row = rows[indices[name]]
        delta = row.addr - segment['address']
        require((row.kind, row.flags) == (kind, flags) and row.size > 0
                and 0 <= delta <= segment['memory_bytes'] - row.size
                and row.align > 0 and not row.align & (row.align - 1) and row.addr % row.align == 0,
                f'{name}: invalid section layout')
        if kind == 1:
            require(row.offset == segment['offset'] + delta and delta + row.size <= segment['file_bytes'],
                    f'{name}: invalid file mapping')
        sections[name] = row
    vectors, text, rodata, data, bss, stack, retained = sections.values()
    require(vectors.addr == entry and vectors.size == 32 and text.addr == elf.RESET
            and text.end <= rodata.addr and rodata.end == rx['memory_bytes'], 'invalid RX boundaries')
    require(data.addr == (rodata.end + elf.PAGE - 1) & -elf.PAGE and data.addr == rw['address']
            and data.size == rw['file_bytes'] and data.end == bss.addr and bss.addr % 4 == 0
            and bss.end == stack.addr and stack.size == elf.STACK
            and stack.end == retained.addr and retained.size == 32 and not retained.addr%32
            and retained.end == data.addr + rw['memory_bytes'], 'invalid RW boundaries')

    required = {'_start': ('.vectors', entry), 'reset': ('.text', text.addr),
                'main': ('.text', None), 'data_cookie': ('.data', data.addr),
                'firmware_version': ('.rodata', rodata.addr), '__bss_start': ('.bss', bss.addr),
                '__bss_end': ('.bss', bss.end), '__stack_bottom': ('.stack', stack.addr),
                '__stack_top': ('.stack', stack.end)}
    table = rows[indices.get('.symtab', 0)]
    require(table.kind == 2 and table.stride == SYMBOL.size and table.size % SYMBOL.size == 0,
            'missing or invalid .symtab')
    labels = strings(table.link)
    symbols = {}
    for off in range(table.offset, table.offset + table.size, SYMBOL.size):
        key, value, size, info, _, index = SYMBOL.unpack_from(image, off)
        name = string(labels, key)
        if name not in required:
            continue
        owner, target = required[name]
        row = sections[owner]
        require(name not in symbols and info >> 4 == 1 and index == indices[owner]
                and (value == target if target is not None else row.addr <= value < row.end)
                and value + size <= row.end, f'{name}: invalid symbol')
        symbols[name] = value
    require(symbols.keys() == required.keys(), f'missing symbols: {sorted(required.keys() - symbols.keys())}')
    require(image[rodata.offset:rodata.offset + rodata.size].startswith(b'BetterM1 offline v1\0'),
            'invalid firmware_version')

    # The model budget includes holes; this is not measured device RAM or stack usage.
    ram = dict(limit_bytes=elf.LIMIT, used_bytes=retained.end, remaining_bytes=elf.LIMIT - retained.end,
               rw_bytes=rw['memory_bytes'], data_bytes=data.size, bss_bytes=bss.size,
               stack_reserved_bytes=stack.size)
    return dict(ok=True, entry=entry, file_bytes=len(image), segments=segments, symbols=symbols,
                sections={k: dict(address=v.addr, size_bytes=v.size) for k, v in sections.items()},
                ram=ram)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2, 'usage: chain_layout.py MAIN.ELF')
        result = layout(Path(sys.argv[1]).read_bytes())
    except (OSError, AssertionError, ValueError, struct.error) as exc:
        result = dict(ok=False, error=str(exc))
    print(json.dumps(result, sort_keys=True))
    sys.exit(0 if result['ok'] else 1)
