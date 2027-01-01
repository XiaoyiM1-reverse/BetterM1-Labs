import unittest
from dataclasses import replace
from hashlib import sha256

from retention_model import (COUNTERS, EVENT, FAULT, Evidence, Snapshot,
                             assess, fingerprint)


IMAGE = sha256(b'synthetic MAIN').digest()
BOOT = EVENT.pack(0, 1, 0, 123)
ERROR = EVENT.pack(0, 2, 1, 3)
EMPTY = bytes(12)
FAULT_DATA = FAULT.pack(1, 4, 0x2108, 0xd3)
TRACE_DATA = BOOT + ERROR + EMPTY * 126 + ERROR + COUNTERS.pack(2, 2, 0)
SAMPLES = (Snapshot('fault_record', 41, IMAGE, 7, FAULT_DATA),
           Snapshot('trace', 41, IMAGE, 7, TRACE_DATA))


def witness(snapshot):
    # Fixed before introducing any corruption or stale replay.
    return Evidence('warm', True, True, 41, 42, IMAGE, 7, fingerprint(snapshot))


class RetentionTests(unittest.TestCase):
    def test_transition(self):
        for s in SAMPLES:
            self.assertEqual(assess(s.kind, s, Evidence()), 'reset_unproven')
            for expected, changes in (
                ('valid', {}), ('cold', dict(reset='cold')),
                ('reset_unproven', dict(reset='unknown')),
                ('reset_unproven', dict(new_boot_confirmed=False)),
                ('ram_unproven', dict(ram_preserved=False)),
                ('stale', dict(current_boot=41)), ('stale', dict(previous_boot=40)),
                ('stale', dict(latest_sequence=8)), ('stale', dict(latest_sequence=6)),
                ('image_mismatch', dict(current_image=sha256(b'other').digest())),
                ('image_mismatch', dict(current_image=b'')),
                ('incomplete', dict(committed_digest=b'')),
            ):
                with self.subTest(kind=s.kind, changes=changes):
                    self.assertEqual(assess(s.kind, s, replace(witness(s), **changes)), expected)

    def test_torn_or_mixed(self):
        for s in SAMPLES:
            e = witness(s)
            for i in range(len(s.data)):
                data = s.data
                for broken in (data[:i], data[:i] + bytes([data[i] ^ 1]) + data[i+1:]):
                    self.assertEqual(assess(s.kind, replace(s, data=broken), e), 'incomplete', i)
            self.assertEqual(assess(s.kind, s, replace(e, latest_sequence=8,
                             committed_digest=fingerprint(replace(s, sequence=8)))), 'stale')
            self.assertEqual(assess(s.kind, replace(s, sequence=8),
                                    replace(e, latest_sequence=8)), 'incomplete')
        self.assertEqual(assess('trace', SAMPLES[0], witness(SAMPLES[0])), 'wrong_kind')

    def check_structure(self, sample, data, expected):
        s = replace(sample, data=data)
        # Even an accurately witnessed byte array must satisfy the payload ABI.
        self.assertEqual(assess(s.kind, s, witness(s)), expected)

    def test_fault_publication(self):
        for valid, vector in ((0, 4), (2, 4), (1, 0), (1, 5), (1, 8)):
            self.check_structure(SAMPLES[0], FAULT.pack(valid, vector, 1, 2), 'bad_fault')
        self.check_structure(SAMPLES[0], FAULT_DATA[:-4], 'bad_fault')

    def test_trace_metadata(self):
        for counters in ((0, 0, 0), (128, 128, 0), (1, 129, 1), (1, 2, 0),
                         (2, 2, 1), (0, 128, 1)):
            self.check_structure(SAMPLES[1], TRACE_DATA[:-12] + COUNTERS.pack(*counters),
                                 'bad_trace')
        self.check_structure(SAMPLES[1], TRACE_DATA[:-1], 'bad_trace')
        self.check_structure(SAMPLES[1], TRACE_DATA[:-24] + EMPTY + TRACE_DATA[-12:],
                             'bad_trace')
        self.check_structure(SAMPLES[1], BOOT * 128 + EVENT.pack(0, 2, 2, 3)
                             + COUNTERS.pack(1, 128, 1), 'bad_trace')

    def test_trace_logical_reset_and_wrap(self):
        self.check_structure(SAMPLES[1], BOOT + ERROR * 127 + BOOT + COUNTERS.pack(1, 1, 0),
                             'valid')
        for lost in (1, 0xffffffff):
            self.check_structure(SAMPLES[1], BOOT * 128 + ERROR + COUNTERS.pack(1, 128, lost),
                                 'valid')


if __name__ == '__main__':
    unittest.main()
