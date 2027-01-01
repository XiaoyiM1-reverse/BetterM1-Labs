"""Check the staged CHAIN-01C offline reference, not execution provenance or hardware."""
import argparse
import hashlib
import json
from pathlib import Path


# Frozen together: a relink or a different instruction budget needs a new baseline.
SHA256 = 'c5f97ba1f5cdeb54c8641b40eb69594389793e1cbe082069a32a7eb52071877c'
WINDOWS = (124, 251, 377, 503, 630, 756, 883, 1009, 1136, 1262)
FAULTS = (1, 4, 5)
COOKIE = 0x314d4244


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'duplicate JSON field: {key!r}')
        obj[key] = value
    return obj


def expect(actual, expected, where):
    # JSON booleans and floats must not compare equal to integer event fields.
    if type(actual) is not type(expected):
        raise ValueError(f'{where}: expected {type(expected).__name__}')
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise ValueError(f'{where}: expected fields {list(expected)}')
        for key, value in expected.items():
            expect(actual[key], value, f'{where}.{key}')
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise ValueError(f'{where}: expected {len(expected)} entries, got {len(actual)}')
        for i, value in enumerate(expected):
            expect(actual[i], value, f'{where}[{i}]')
    elif actual != expected:
        raise ValueError(f'{where}: expected {expected!r}, got {actual!r}')


def reference_samples():
    state = COOKIE
    events = [[0, 1, 0, COOKIE], [0, 2, 0, 0]]
    samples = []
    for epoch in range(1, WINDOWS[-1] + 1):
        for _ in range(256):
            state = (1664525 * state + 1013904223) & 0xffffffff
        if epoch == 1 or epoch % 16 == 0:
            events.append([epoch, 3, 0, state])
        if epoch in WINDOWS:
            samples.append(dict(injected=0, stage=2, heartbeat=epoch, events=events[-128:]))

    for fault in FAULTS:
        cookie = 0 if fault & 1 else COOKIE
        samples.append(dict(injected=fault, stage=3, heartbeat=0,
                            events=[[0, 1, 0, cookie], [0, 2, 1, fault]]))
    return samples


def check(image, trace):
    digest = hashlib.sha256(image).hexdigest()
    expect(digest, SHA256, 'ELF SHA-256')
    data = json.loads(trace, object_pairs_hook=unique_fields)
    expect(data, dict(model='ARM926 Unicorn', staged=True, sha256=digest,
                      samples=reference_samples()), 'trace')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('trace', type=Path)
    args = parser.parse_args()
    try:
        check(args.elf.read_bytes(), args.trace.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(1, f'OFFLINE CHAIN-01C FAIL: {error}\n')
    print(f'OFFLINE CHAIN-01C PASS: sha256={SHA256} windows={len(WINDOWS)} '
          f'heartbeat={WINDOWS[0]}..{WINDOWS[-1]} faults={FAULTS}')
