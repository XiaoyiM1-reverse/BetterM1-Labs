"""Host-only snapshot adjudication. No on-device envelope or storage ABI."""

from dataclasses import dataclass
from hashlib import sha256
from struct import Struct


FAULT = Struct('<4I')  # valid, vector index, raw LR, SPSR
EVENT = Struct('<IHHI')
COUNTERS = Struct('<3I')
CAPACITY = 128
TRACE_SIZE = (CAPACITY + 1) * EVENT.size + COUNTERS.size


@dataclass(frozen=True)
class Snapshot:
    kind: str
    boot: int
    image: bytes
    sequence: int
    data: bytes


@dataclass(frozen=True)
class Evidence:
    # Independent witness for this region, transition and last complete snapshot.
    reset: str = 'unknown'
    new_boot_confirmed: bool = False
    ram_preserved: bool = False
    previous_boot: int = 0
    current_boot: int = 0
    current_image: bytes = b''
    latest_sequence: int = 0
    committed_digest: bytes = b''


def fingerprint(s: Snapshot) -> bytes:
    """Host fixture identity, including provenance; not a device signature."""
    header = f'{s.kind}:{s.boot}:{s.sequence}:'.encode('ascii')
    return sha256(header + s.image + s.data).digest()


def trace_valid(data: bytes) -> bool:
    if len(data) != TRACE_SIZE:
        return False
    cursor, count, lost = COUNTERS.unpack_from(data, TRACE_SIZE - COUNTERS.size)
    if cursor >= CAPACITY or not 1 <= count <= CAPACITY:
        return False
    if count < CAPACITY and (lost or cursor != count):
        return False
    if count == CAPACITY and lost != 0xffffffff and cursor != lost % CAPACITY:
        return False

    # Ignore inactive slots: bm_trace_init only clears first_error.flags.
    first = EVENT.unpack_from(data, CAPACITY * EVENT.size)
    if first[2] and not (first[2] & 1):
        return False
    visible_error = None
    for i in range(count):
        slot = (cursor - count + i) % CAPACITY
        event = EVENT.unpack_from(data, slot * EVENT.size)
        if event[2] & 1:
            visible_error = event
            break
    if lost:
        # The original error may already have rolled off the ring.
        return visible_error is None or bool(first[2] & 1)
    return first == visible_error if visible_error else first[2] == 0


def assess(kind: str, s: Snapshot, e: Evidence) -> str:
    if kind not in ('fault_record', 'trace') or s.kind != kind:
        return 'wrong_kind'
    if e.reset == 'cold':
        return 'cold'
    if e.reset != 'warm' or e.new_boot_confirmed is not True:
        return 'reset_unproven'
    if e.ram_preserved is not True:
        return 'ram_unproven'
    if not (0 < e.previous_boot < e.current_boot and s.boot == e.previous_boot
            and s.sequence == e.latest_sequence > 0):
        return 'stale'
    if len(e.current_image) != 32 or s.image != e.current_image:
        return 'image_mismatch'
    if not e.committed_digest or fingerprint(s) != e.committed_digest:
        return 'incomplete'
    if kind == 'fault_record':
        if len(s.data) != FAULT.size:
            return 'bad_fault'
        valid, vector, _, _ = FAULT.unpack(s.data)
        if valid != 1 or vector not in (1, 2, 3, 4, 6, 7):
            return 'bad_fault'
    elif not trace_valid(s.data):
        return 'bad_trace'
    return 'valid'
