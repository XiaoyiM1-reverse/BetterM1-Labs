"""Host-only replay of the staged MAIN snapshots; no USB or hardware access."""
import json
import struct
import sys
import zlib
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(TESTS))
from check_chain_trace import check

BUILD = TESTS.parent / 'build' / 'arm-local'
BODY = struct.Struct('<HHIHHI')  # snapshot index, event index, bm_trace_event_t
CRC = struct.Struct('<I')
FRAME = BODY.size + CRC.size


def encode(row):
    payload = BODY.pack(*row)
    return payload + CRC.pack(zlib.crc32(payload))


class Receiver:
    def __init__(self, expected):
        self.expected = expected
        self.count = 0
        self.partial = bytearray()

    def feed(self, data):
        self.partial.extend(data)
        while len(self.partial) >= FRAME:
            payload = self.partial[:BODY.size]
            if CRC.unpack_from(self.partial, BODY.size)[0] != zlib.crc32(payload):
                raise ValueError('bad CRC')
            if self.count == len(self.expected) or BODY.unpack(payload) != self.expected[self.count]:
                raise ValueError(f'unexpected record at {self.count}')
            self.count += 1
            del self.partial[:FRAME]

    def finish(self):
        if self.partial or self.count != len(self.expected):
            raise ValueError('incomplete stream')


class InjectedCDC:
    def __init__(self, receiver):
        self.receiver = receiver
        self.connected = True
        self.tx = bytearray()
        self.short = self.full = self.offline = 0

    def write(self, data):
        if not self.connected:
            self.offline += 1
            return 0
        n = min(len(data), 128 - len(self.tx), 17)
        if not n:
            self.full += 1
        elif n < len(data):
            self.short += 1
        self.tx.extend(data[:n])
        return n

    def read(self, size):
        assert self.connected and 0 < size <= 64
        self.receiver.feed(self.tx[:size])
        del self.tx[:size]

    def disconnect(self):
        self.connected = False
        self.tx.clear()  # bytes accepted by the stack need not reach the host


def replay(rows, lose_pending=False):
    receiver = Receiver(rows)
    cdc = InjectedCDC(receiver)
    wire = b''.join(map(encode, rows))
    # Stop at a frame boundary with a nonempty FIFO; the host has not read yet.
    offset = 0
    for _ in range(8):
        offset += cdc.write(wire[offset:6 * FRAME])
    assert offset == 6 * FRAME == len(cdc.tx)
    cdc.read(1)
    cdc.read(59)
    if not lose_pending:
        cdc.read(60)
    cdc.disconnect()
    assert cdc.write(wire[offset:offset + 64]) == 0 and not cdc.tx
    cdc.connected = True

    sizes = (1, 7, 64, 13, 32)
    for tick in range(4 * len(wire)):
        if offset < len(wire):
            offset += cdc.write(wire[offset:offset + 64])
        # Hold off reads until the FIFO fills, then alternate split/coalesced reads.
        if tick >= 12:
            cdc.read(sizes[tick % len(sizes)])
        if offset == len(wire) and not cdc.tx:
            break
    else:
        raise AssertionError('stalled sender')
    receiver.finish()
    assert cdc.short and cdc.full and cdc.offline
    return f'bytes={offset} short={cdc.short} full={cdc.full} offline={cdc.offline}'


def main():
    trace = (BUILD / 'trace.json').read_text(encoding='utf8')
    check((BUILD / 'MAIN.ELF').read_bytes(), trace)
    samples = json.loads(trace)['samples']
    rows = [(i, j, *event) for i, sample in enumerate(samples)
            for j, event in enumerate(sample['events'])]
    stats = replay(rows)
    try:
        replay(rows, lose_pending=True)
    except ValueError as error:
        assert str(error) == 'unexpected record at 3', error
    else:
        raise AssertionError('undetected loss after reconnect')
    bad = bytearray(encode(rows[0]))
    bad[12] ^= 1
    try:
        Receiver(rows).feed(bad)
    except ValueError as error:
        assert str(error) == 'bad CRC', error
    else:
        raise AssertionError('undetected corruption')
    print(f'OFFLINE injected CDC PASS (no hardware): snapshots={len(samples)} '
          f'frames={len(rows)} {stats} reconnect=ok loss=detected corruption=detected')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    main()
