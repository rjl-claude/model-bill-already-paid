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
6. RULED: the keys the ruling on that input moves, by exact name (below).
No family is excused by pattern."""
import functools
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
# The generators' share line's named input (reference/generators_share.yaml, offshore_local_tariffs; in force `out`
# from Richard's ruling "b", report-series decision 0297): the revenue from offshore local tariffs, its part at the
# share of output with no subsidy, and the line with that revenue left in as an option (WITH).
_YEARS, _M = range(2002, 2026), ("cash", "real")
_GS, WITH = "generators_share.offshore_local", "option.with_offshore_local"
OFFSHORE_LOCAL = frozenset([
    *(f"{k}.{y}.{m}" for k in (_GS, f"{_GS}.unsubsidised", f"{WITH}.generators_share", f"{WITH}.vat") for y in _YEARS
      for m in _M),
    *(f"{k}.headline.{m}" for k in (_GS, f"{_GS}.unsubsidised", f"{WITH}.generators_share", f"{WITH}.vat", WITH,
                                    f"{WITH}.bridge.generators_share") for m in _M),
    *(f"{WITH}.generators_share.range.{b}.headline.{m}" for b in ("low", "high") for m in _M),
    f"{WITH}.per_household.year_by_year.headline.real"])
assert len(OFFSHORE_LOCAL) == 209
NEW = NEW | OFFSHORE_LOCAL
assert len(NEW) == 311

# 6. RULED: the keys the ruling moves (the line's grid part less that revenue, from 2010, the first year with any),
#    by exact name: 454. RULED_FIXTURE (tests/fixtures/v1_8_0_ruled.json, made by tools/v1_8_0_ruled.py from the
#    figures file committed at d4a2a9b5, the build that measured the ruling's reading as an option): `measured`, for
#    each key that build's option held, the value it measured; `before`, that file's value of every RULED key, for
#    the sums tests/test_version_1_8_0.py works for the keys with no option key. A key both the measurement and the
#    ruling move is held to the ruling's value.
_R = range(2010, 2026)
_B = range(2010, 2025)
RULED = frozenset([
    *(f"{k}.{y}.{m}" for k in ("generators_share", "generators_share.tnuos", "generators_share.range.low",
                               "generators_share.range.high", "vat", "all", "indirect") for y in _R for m in _M),
    *(f"bridge.{k}.{y}.{m}" for k in ("generators_share", "no2_money_paid", "vat") for y in _B for m in _M),
    *(f"{k}.{y}.real" for k in ("per_household", "own_bills.per_household", "who_paid.households",
                                "who_paid.businesses") for y in _R),
    *(f"share_of_bill.{y}" for y in _R),
    *(f"{k}.{m}" for k in ("generators_share.headline", "generators_share.tnuos.headline",
                           "generators_share.range.low.headline", "generators_share.range.high.headline",
                           "vat.headline", "all.headline", "indirect.headline", "all.headline.estimated",
                           "all.headline.modelled", "all.2025.estimated", "all.2025.modelled",
                           "bridge.generators_share.headline", "bridge.no2_money_paid.headline", "bridge.vat.headline",
                           "range.low.headline", "range.high.headline", "carbon.pass_through.headline.low",
                           "carbon.pass_through.headline.high",
                           *(f"option.{o}.headline" for o in ("carbon_tax_only", "ccl_above_2001", "cm_whole_levy",
                                                              "energy_saving_schemes", "grid_whole", "no_carbon",
                                                              "no_ccl")),
                           "option.no_grid_balancing.less_than_headline") for m in _M),
    "per_household.2024", "per_household.headline", "per_household.year_by_year.headline.real",
    "own_bills.per_household.headline.real", "who_paid.households.headline.real",
    "who_paid.businesses.headline.real", "who_paid.households.headline.share", "share_of_bill.headline"])
assert len(RULED) == 454
RULED_FIXTURE = Path(__file__).parent / "fixtures" / "v1_8_0_ruled.json"
RULED_FIXTURE_SHA256 = "8a324c5f0dbdb7dada36d1dc1c98e3a54218f3a210964fe3adbcb6a3d3fc6213"


@functools.cache
def ruled() -> dict:
    """{"measured": {key: value}, "before": {key: value}}, the fingerprinted fixture."""
    data = RULED_FIXTURE.read_bytes()
    if hashlib.sha256(data).hexdigest() != RULED_FIXTURE_SHA256:
        raise ValueError(f"{RULED_FIXTURE}: not the fixture made from d4a2a9b5's figures file")
    return json.loads(data)


def moved(key: str) -> bool:
    """A key of an earlier version that 1.8.0 may change."""
    return key in EXPECTED or key in PIN or key in SOURCES or key in ROUNDING or key in RULED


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
        if (pin is not None and k in pin) or k in RULED:
            continue
        if k not in figs or not _at(figs[k], want, k):
            out.append(f"listed {k}")
    for k, want in ruled()["measured"].items():
        if k in RULED and (k not in figs or not math.isclose(figs[k], want, rel_tol=1e-12)):
            out.append(f"ruled {k}")
    for k, want in [*(pin or {}).items(), *(sources or {}).items()]:
        if figs.get(k) != want:
            out.append(f"named {k}")
    for k, v in old.items():
        if k in EXPECTED or k in PIN or k in SOURCES or k in RULED or k not in figs or figs[k] == v:
            continue
        if not (k in ROUNDING and math.isclose(figs[k], v, rel_tol=1e-12)):
            out.append(f"unlisted {k}")
    out += [f"missing {k}" for k in sorted(set(old) - set(figs))]
    out += [f"new {k}" for k in sorted(set(figs) - set(old) - NEW)]
    if require_new:
        out += [f"absent {k}" for k in sorted(NEW - set(figs))]
    return out
