"""The keys version 1.8.0 moves and the values they move to, as a test fixture (tests/fixtures/v1_8_0_expected.json).

Made from the measurement of the past years on the onshore-only share: the list of the bill already paid's keys
that move, run "estimated_way1" (power stations' share of the onshore network's grid charge taken off the gas-led
alternative's grid in every year from 2010, the four charging years that do not print the offshore local tariffs
estimated by NESO's own rule), each with its value after. Only the key and its value after are kept.

    uv run --frozen python tools/v1_8_0_expected.py <the key list (CSV)> tests/fixtures/v1_8_0_expected.json

The list is refused unless its sha256 is LIST_SHA256 and it holds exactly COUNT rows of the run.

The same measurement's scratch run file of Report No. 1, read as this model reads a run file (`fields`: each year's
lines of both bills, households' share, the generators' charges, the gap and the carbon cross-check), is kept as a
second fixture, so a test can show the release this version pins holds the measured values:

    uv run --frozen python tools/v1_8_0_expected.py --run-fields <the scratch run file> tests/fixtures/v1_8_0_scratch_run_fields.json

refused unless the run file's sha256 is SCRATCH_RUN_SHA256.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

LIST_SHA256 = "390209210192701654d4c6722784bb3579ceaecf3ef4f744178fdaa43518a0b1"
RUN = "estimated_way1"
COUNT = 569
SCRATCH_RUN_SHA256 = "ae1e66c4095beba6c67337fd54af65eef5b89a9696b77021ad7bd025d982fa6d"


def fields(run: dict) -> dict[str, float]:
    """{name: value}: every field of a run file of Report No. 1 this model reads (billpaid.register, bridge,
    provisional, generators_share, outline), by year."""
    out: dict[str, float] = {}
    for y, bill in run["bills"].items():
        for side in ("netzero", "gasonly"):
            for item in bill[side]:
                out[f"bills.{y}.{side}.{item['id']}"] = item["national_gbp_m_nominal"]
        out[f"bills.{y}.nz1c"] = bill["nz1c"]["national_gbp_m_nominal"]
        out[f"bills.{y}.domestic_share"] = bill["netzero_on_household_bill_per_household"]["domestic_share"]
    for y, f in run["fleet"].items():
        for k in ("gbp_m", "tnuos_gbp_m", "bsuos_gbp_m"):
            out[f"fleet.{y}.gen_nz_charge.{k}"] = f["gen_nz_charge"][k]
    for y, g in run["gap"].items():
        out[f"gap.{y}"] = g["national_gbp_m_nominal"]
    for y, c in run["carbon_crosscheck"].items():
        if isinstance(c, dict) and "in_wholesale_gbp_m" in c:
            out[f"carbon_crosscheck.{y}"] = c["in_wholesale_gbp_m"]
            out[f"carbon_crosscheck.{y}.collected"] = c["collected_gbp_m"]
    return dict(sorted(out.items()))


def expected(path: Path) -> dict[str, float | str]:
    data = path.read_bytes()
    fp = hashlib.sha256(data).hexdigest()
    if fp != LIST_SHA256:
        raise ValueError(f"{path}: sha256 {fp}, not {LIST_SHA256}")
    out: dict[str, float | str] = {}
    for row in csv.DictReader(data.decode("utf-8").splitlines()):
        if row["run"] != RUN:
            continue
        if row["key"] in out:
            raise ValueError(f"{row['key']} listed twice")
        out[row["key"]] = float(row["after"]) if row["kind"] == "number" else row["after"]
    if len(out) != COUNT:
        raise ValueError(f"{len(out)} rows of {RUN}, not {COUNT}")
    return dict(sorted(out.items()))


def main(argv: list[str]) -> int:
    if argv[0] == "--run-fields":
        src, dest = Path(argv[1]), Path(argv[2])
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest() != SCRATCH_RUN_SHA256:
            raise ValueError(f"{src}: not the measurement's scratch run file")
        dest.write_text(json.dumps(fields(json.loads(data)), indent=1, sort_keys=True) + "\n")
        print(dest, hashlib.sha256(dest.read_bytes()).hexdigest())
        return 0
    src, dest = Path(argv[0]), Path(argv[1])
    dest.write_text(json.dumps(expected(src), indent=1, sort_keys=True) + "\n")
    print(dest, hashlib.sha256(dest.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
