"""The Clock's before and after: two results files made on the same data (the same `meta.generated_at`) by two
versions of this model, set side by side for a reader: each line whose total to date or run rate moves, and the
Clock's total (the direct lines and the indirect lines together) and its counter, cash and 2024 prices.

    uv run --frozen python tools/clock_against.py <old results file> <new results file> <page.md>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOTAL_BLOCKS = (("perspectives", "renewables"), ("indirect",))   # the direct lines, then the indirect lines


def _bn(v: float) -> str:
    return f"{'−' if v < 0 else ''}£{abs(v) / 1e9:,.3f}bn"


def _m(v: float) -> str:
    return f"{'−' if v < 0 else ''}£{abs(v) / 1e6:,.1f}m"


def _pounds(v: float) -> str:
    return f"{'−' if v < 0 else ''}£{abs(v):,.2f}"


def _total(doc: dict, field: str) -> float:
    m = doc["model"]
    total = 0.0
    for path in TOTAL_BLOCKS:
        block = m
        for p in path:
            block = block[p]
        total += block[field]
    return total


def report(old: dict, new: dict) -> str:
    if old["meta"]["generated_at"] != new["meta"]["generated_at"]:
        raise ValueError("the two results files must be made on the same data, at the same time "
                         f"({old['meta']['generated_at']} and {new['meta']['generated_at']})")
    a, b = old["meta"]["version"], new["meta"]["version"]
    out = [f"# The Clock under version {b} against version {a}", "",
           f"Two results files made on the same data (as fetched up to {old['meta']['generated_at']}), one by each "
           f"version. Nothing here is the live Clock's figure: it is what a morning's file would show if version {b} "
           "ran in place of version " + a + ".", "",
           "## The lines that move", "",
           f"Each line's total to date (cash, as paid) and its run rate (what the Clock adds a year, cash), {a} then {b}.",
           "",
           f"| Line | Total to date, {a} | {b} | Change | Run rate, {a} | {b} | Change |",
           "|---|---|---|---|---|---|---|"]
    before = {s["scheme_id"]: s for s in old["model"]["schemes"]}
    for s in new["model"]["schemes"]:
        o = before.get(s["scheme_id"])
        c0, c1 = (o["cumulative_gbp"] if o else 0.0), s["cumulative_gbp"]
        r0, r1 = (o["runrate_gbp_per_year"] if o else 0.0), s["runrate_gbp_per_year"]
        if o is not None and c0 == c1 and r0 == r1:
            continue
        out.append(f"| {s['label']} ({s['scheme_id']}) | {_bn(c0)} | {_bn(c1)} | {_bn(c1 - c0)} | {_m(r0)} | "
                   f"{_m(r1)} | {_m(r1 - r0)} |")
    after = {s["scheme_id"] for s in new["model"]["schemes"]}
    for s in old["model"]["schemes"]:   # a line the new version no longer has
        if s["scheme_id"] not in after:
            c0, r0 = s["cumulative_gbp"], s["runrate_gbp_per_year"]
            out.append(f"| {s['label']} ({s['scheme_id']}), not in {b} | {_bn(c0)} | {_bn(0.0)} | {_bn(-c0)} | "
                       f"{_m(r0)} | {_m(0.0)} | {_m(-r0)} |")
    out += ["", "## The Clock's total and its counter", "",
            "The direct lines and the indirect lines together, as the Clock adds them.", "",
            f"| Figure | {a} | {b} | Change |", "|---|---|---|---|"]
    for label, field, fmt in (("Total to date, cash", "cumulative_gbp", _bn),
                              ("Total to date, 2024 prices", "cumulative_gbp_2024", _bn),
                              ("Run rate, £ a year, cash", "runrate_gbp_per_year", _m),
                              ("Run rate, £ a year, 2024 prices", "runrate_gbp_per_year_2024", _m),
                              ("Counter, £ a second, cash", "rate_gbp_per_sec", _pounds),
                              ("Counter, £ a second, 2024 prices", "rate_gbp_per_sec_2024", _pounds)):
        v0, v1 = _total(old, field), _total(new, field)
        out.append(f"| {label} | {fmt(v0)} | {fmt(v1)} | {fmt(round(v1 - v0, 9))} |")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    old, new, dest = (Path(p) for p in argv)
    dest.write_text(report(json.loads(old.read_text()), json.loads(new.read_text())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
