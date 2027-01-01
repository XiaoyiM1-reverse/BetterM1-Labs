"""Host-only evidence checks. No device, target execution or service path."""
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
import unittest


# bsp/m1_watchdog.h: SERVICE is a capability, not an observation.
STATUS, TIMEOUT, REMAINING, SERVICE, RESET_CAUSE = 1, 2, 4, 8, 16
OBSERVED = STATUS | TIMEOUT | REMAINING | RESET_CAUSE
UNKNOWN, POWER_ON, WATCHDOG, SOFTWARE, EXTERNAL, BROWNOUT = range(6)


@dataclass(frozen=True)
class Evidence:
    capabilities: int = 0
    valid: int = 0
    enabled: int = 0
    timeout: int = 0
    remaining: int = 0
    cause: int = UNKNOWN
    new_boot_confirmed: bool = False
    cause_from_this_boot: bool = False
    owner_confirmed: bool = False
    clock_confirmed_running: bool = False
    window_confirmed: bool = False
    # Synthetic bounds in WDT ticks since last service, never wall time.
    opens: int = 0
    closes: int = 0
    worst_delay: int = 0


def reset_verdict(e):
    if e.new_boot_confirmed is not True:
        return 'UNPROVEN'
    if (e.cause_from_this_boot is not True
            or any(type(x) is not int or x < 0 for x in (e.capabilities, e.valid, e.cause))
            or not e.capabilities & RESET_CAUSE
            or not e.valid & RESET_CAUSE or e.cause not in range(POWER_ON, BROWNOUT + 1)):
        return 'UNKNOWN'
    return 'WDT' if e.cause == WATCHDOG else 'OTHER'


def evidence_complete(e):
    """A positive synthetic control is not a hardware authorization."""
    if any(type(x) is not int for x in (e.enabled, e.timeout, e.remaining,
                                        e.opens, e.closes, e.worst_delay)):
        return False
    elapsed = e.timeout - e.remaining
    return (e.capabilities == (OBSERVED | SERVICE) and e.valid == OBSERVED
            and e.enabled == 1 and e.owner_confirmed is True
            and e.clock_confirmed_running is True and e.window_confirmed is True
            and reset_verdict(e) in ('WDT', 'OTHER')
            and 0 < e.remaining <= e.timeout <= 0xffffffff
            and 0 <= e.worst_delay
            and 0 <= e.opens <= elapsed <= elapsed + e.worst_delay < e.closes <= e.timeout)


SDK_NOW = Evidence()
SYNTHETIC = Evidence(capabilities=31, valid=23, enabled=1, timeout=10, remaining=6,
                     cause=POWER_ON, new_boot_confirmed=True, cause_from_this_boot=True,
                     owner_confirmed=True, clock_confirmed_running=True,
                     window_confirmed=True, opens=4, closes=8, worst_delay=3)


class SupervisionTests(unittest.TestCase):
    def test_reviewed_sdk_sources(self):
        # Fail on drift rather than interpreting arbitrary C or executing it.
        sibling = Path(__file__).resolve().parents[5] / 'BetterM1-SDK'
        bsp = Path(os.environ.get('BETTERM1_SDK_DIR', sibling)) / 'bsp'
        for name, digest in (
            ('watchdog/m1_watchdog.c', 'd6a1d3997b240b0b84054bc2ff2943689d85cb62e369401ae4fafa01af988819'),
            ('include/bsp/m1_watchdog.h', 'a5603855a7fce91ccc0f2cae567d62ed60180e2038148fd7ea3234b711f55e7a'),
        ):
            with self.subTest(source=name):
                data = (bsp / name).read_text(encoding='utf-8').encode('utf-8')
                self.assertEqual(sha256(data).hexdigest(), digest, 'Review WDT contract before updating')

    def test_zero_snapshot_is_not_a_stopped_or_expired_watchdog(self):
        self.assertEqual(reset_verdict(SDK_NOW), 'UNPROVEN')
        self.assertFalse(evidence_complete(SDK_NOW))
        self.assertFalse(evidence_complete(replace(SYNTHETIC, capabilities=0, valid=0)))

    def test_independent_gates(self):
        for owner, clock, window, boot, fresh in product((None, False, True), repeat=5):
            case = replace(SYNTHETIC, owner_confirmed=owner, clock_confirmed_running=clock,
                           window_confirmed=window, new_boot_confirmed=boot, cause_from_this_boot=fresh)
            self.assertEqual(evidence_complete(case), all((owner, clock, window, boot, fresh)), case)

    def test_capabilities_are_not_validity(self):
        for caps, valid in product(range(32), repeat=2):
            case = replace(SYNTHETIC, capabilities=caps, valid=valid)
            self.assertEqual(evidence_complete(case), (caps, valid) == (31, 23), case)

    def test_reset_attribution(self):
        wdt = replace(SYNTHETIC, cause=WATCHDOG)
        self.assertEqual(reset_verdict(wdt), 'WDT')
        self.assertEqual(reset_verdict(SYNTHETIC), 'OTHER')
        self.assertEqual(reset_verdict(replace(wdt, new_boot_confirmed=False)), 'UNPROVEN')
        for change in (dict(cause_from_this_boot=False), dict(valid=7), dict(capabilities=15),
                       dict(cause=UNKNOWN), dict(cause=99), dict(cause=None), dict(valid=None)):
            case = replace(wdt, **change)
            self.assertEqual(reset_verdict(case), 'UNKNOWN', change)
            self.assertFalse(evidence_complete(case), change)

    def test_window_includes_open_excludes_close(self):
        self.assertTrue(evidence_complete(SYNTHETIC))
        for change in (dict(enabled=0), dict(remaining=7), dict(remaining=0), dict(remaining=11),
                       dict(timeout=0), dict(opens=-1), dict(closes=11), dict(closes=4),
                       dict(worst_delay=None), dict(timeout=None), dict(worst_delay=-1),
                       dict(worst_delay=4), dict(remaining=2, worst_delay=0)):
            self.assertFalse(evidence_complete(replace(SYNTHETIC, **change)), change)


if __name__ == '__main__':
    unittest.main()
