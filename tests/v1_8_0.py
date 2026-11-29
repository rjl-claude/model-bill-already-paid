"""What version 1.8.0 moves, by exact name, for its own test (tests/test_version_1_8_0.py) and the older versions'
"nothing else moves" tests: power stations' share taken off the gas-led alternative's grid for the onshore network
only from 2010, read from Report No. 1's release v4-s47.

1. The keys the measurement moved (tests/fixtures/v1_8_0_expected.json, made by tools/v1_8_0_expected.py), each to
   its value there (relative 1e-9; within £0.001 for the bridge's grid step, nil but for the last binary digits).
2. The release the bridge reads (its name and its run file's fingerprint: the pin's own).
3. The three 2025 sources that name Report No. 1's release.
4. ROUNDING: keys the measurement did not list (it listed a key only where it moved by more than a relative 1e-9)
   that differ in the last binary digits only, because Report No. 1's lines they are made from moved and cancel.
5. NEW: the 311 new keys, by exact name: 102 on power stations' share, 209 on the generators' share line's named
   input (OFFSHORE_LOCAL).
No family is excused by pattern."""
import hashlib
import json
import math
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "v1_8_0_expected.json"
FIXTURE_SHA256 = "783211190b83b340a50681f3f646557bf8ea802a690ec4e0ad6cf329b1f8253e"
NEAR_NIL = 0.001   # £


def expected() -> dict:
    data = FIXTURE.read_bytes()
    if hashlib.sha256(data).hexdigest() != FIXTURE_SHA256:
        raise ValueError(f"{FIXTURE}: not the fixture made from the measurement's list")
    return json.loads(data)


EXPECTED = expected()
PIN = frozenset(["bridge.no1.version", "bridge.no1.sha256"])
SOURCES = frozenset(["carbon.2025.source", "tnuos.2025.source", "generators_share.2025.source"])
ROUNDING = frozenset([*(f"bridge.power_before_carbon.{y}.{m}" for y in (2010, 2011, 2012, 2013, 2014, 2015, 2017)
                        for m in ("cash", "real")),
                      "option.no_grid_balancing.headline.cash", "option.no_grid_balancing.headline.real"])
_ALT, _RAW = "tnuos.alternative.stations_share", "tnuos.raw.stations_share"
_WHOLE = "tnuos.whole_charge.stations_share"
NEW = frozenset([*(f"{_ALT}.{y}" for y in range(2002, 2026)), *(f"{_ALT}.{y}.basis" for y in range(2002, 2026)),
                 *(f"{_RAW}.{y}" for y in range(2002, 2026)), *(f"{_WHOLE}.{y}" for y in range(2002, 2026)),
                 f"{_ALT}.estimated_years", f"{_ALT}.estimated_charging_years", f"{_ALT}.rule_ratio", f"{_ALT}.rule",
                 f"{_ALT}.offshore_local_ratio.printed_min", f"{_ALT}.offshore_local_ratio.printed_max"])
assert len(NEW) == 102
# the generators' share line's named input (reference/generators_share.yaml, offshore_local_tariffs): the revenue
# from offshore local tariffs and its part inside the line, and the figures with it taken off the grid part
_YEARS, _M = range(2002, 2026), ("cash", "real")
_GS, _NO = "generators_share.offshore_local", "option.no_offshore_local"
OFFSHORE_LOCAL = frozenset([
    *(f"{k}.{y}.{m}" for k in (_GS, f"{_GS}.in_line", f"{_NO}.generators_share", f"{_NO}.vat") for y in _YEARS
      for m in _M),
    *(f"{k}.headline.{m}" for k in (_GS, f"{_GS}.in_line", f"{_NO}.generators_share", f"{_NO}.vat", _NO,
                                    f"{_NO}.bridge.generators_share") for m in _M),
    *(f"{_NO}.generators_share.range.{b}.headline.{m}" for b in ("low", "high") for m in _M),
    f"{_NO}.per_household.year_by_year.headline.real"])
assert len(OFFSHORE_LOCAL) == 209
NEW = NEW | OFFSHORE_LOCAL
assert len(NEW) == 311


def moved(key: str) -> bool:
    """A key of an earlier version that 1.8.0 may change."""
    return key in EXPECTED or key in PIN or key in SOURCES or key in ROUNDING


def _at(new, want, key) -> bool:
    if isinstance(want, str):
        return new == want
    return math.isclose(new, want, rel_tol=1e-9, abs_tol=NEAR_NIL if key.startswith("bridge.tnuos.") else 0.0)


def faults(figs: dict, old: dict, pin: dict | None = None, sources: dict | None = None,
           require_new: bool = True) -> list[str]:
    """Every way `figs` (1.8.0's) differs from what 1.8.0 may do to `old` (1.7.0's figures): a listed key not at its
    value, an unlisted key moved (ROUNDING apart, to a relative 1e-12), a key missing, a key new but not in NEW.
    `pin`: {key: value} for PIN (the pinned release's name and fingerprint), checked in place of the measurement's
    (made on a scratch run file); `sources`: {key: text} for SOURCES. Left out, those keys are only allowed to move."""
    out = []
    for k, want in EXPECTED.items():
        if pin is not None and k in pin:
            continue
        if k not in figs or not _at(figs[k], want, k):
            out.append(f"listed {k}")
    for k, want in [*(pin or {}).items(), *(sources or {}).items()]:
        if figs.get(k) != want:
            out.append(f"named {k}")
    for k, v in old.items():
        if k in EXPECTED or k in PIN or k in SOURCES or k not in figs or figs[k] == v:
            continue
        if not (k in ROUNDING and math.isclose(figs[k], v, rel_tol=1e-12)):
            out.append(f"unlisted {k}")
    out += [f"missing {k}" for k in sorted(set(old) - set(figs))]
    out += [f"new {k}" for k in sorted(set(figs) - set(old) - NEW)]
    if require_new:
        out += [f"absent {k}" for k in sorted(NEW - set(figs))]
    return out
