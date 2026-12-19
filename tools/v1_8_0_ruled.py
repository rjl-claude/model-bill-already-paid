"""The ruling on the generators' share line's named input (offshore_local_tariffs `out`; report-series decision 0297)
as a test fixture (tests/fixtures/v1_8_0_ruled.json), from the figures file committed at d4a2a9b5: the build that
measured the reading with the revenue from offshore local tariffs taken off the line's grid part as an option,
`option.no_offshore_local.*`, with the line as then in force (that revenue left in).

- `measured`: for each key that option held, the key it becomes in force (`option.no_offshore_local.<key>` is
  `<key>`; `option.no_offshore_local.headline.<m>` is `all.headline.<m>`) and the value it measured.
- `before`: that file's value of every key the ruling moves (tests/v1_8_0.py, RULED) and of every key the option was
  built beside, for the sums tests/test_version_1_8_0.py works where no option key exists.

    uv run --frozen python tools/v1_8_0_ruled.py tests/fixtures/v1_8_0_ruled.json

Refused unless d4a2a9b5's file has the sha256 SOURCE_SHA256.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
COMMIT = "d4a2a9b5"
SOURCE_SHA256 = "4dce014c62c1b0caac87c4fa7ad24028626413e711f029e2186b6a09a4fa044d"
OPTION = "option.no_offshore_local."


def ruled(data: bytes, keys: frozenset[str]) -> dict:
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError(f"{COMMIT}:results/figures.json is not the file that measured the option")
    f = json.loads(data)["figures"]
    measured = {}
    for k, v in f.items():
        if k.startswith(OPTION):
            own = k.removeprefix(OPTION)
            measured[f"all.{own}" if own in ("headline.cash", "headline.real") else own] = v
    if len(measured) != 109:
        raise ValueError(f"{len(measured)} option keys, not 109")
    before = {k: f[k] for k in sorted(keys | set(measured))}
    return {"measured": dict(sorted(measured.items())), "before": before}


def main(argv: list[str]) -> int:
    from tests.v1_8_0 import RULED
    dest = Path(argv[0])
    data = subprocess.run(["git", "-C", str(ROOT), "show", f"{COMMIT}:results/figures.json"],
                          capture_output=True, check=True).stdout
    dest.write_text(json.dumps(ruled(data, RULED), indent=1, sort_keys=True) + "\n")
    print(dest, hashlib.sha256(dest.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
