"""The keys version 1.8.0 moves and the values they move to, as a test fixture (tests/fixtures/v1_8_0_expected.json).

Made from the measurement of the past years on the onshore-only share: the list of the bill already paid's keys
that move, run "estimated_way1" (power stations' share of the onshore network's grid charge taken off the gas-led
alternative's grid in every year from 2010, the four charging years that do not print the offshore local tariffs
estimated by NESO's own rule), each with its value after. Only the key and its value after are kept.

    uv run --frozen python tools/v1_8_0_expected.py <the key list (CSV)> tests/fixtures/v1_8_0_expected.json

The list is refused unless its sha256 is LIST_SHA256 and it holds exactly COUNT rows of the run.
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
    src, dest = Path(argv[0]), Path(argv[1])
    dest.write_text(json.dumps(expected(src), indent=1, sort_keys=True) + "\n")
    print(dest, hashlib.sha256(dest.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
