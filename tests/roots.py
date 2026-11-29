"""A copy of the repository's root that reads another run file of Report No. 1 by its pin, for tests: every entry
of the root is linked as it is, but `reference/` is copied, the pinned run file replaced and its fingerprint pin
moved (as the measurement of the past years ran the model on a scratch run file)."""
from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

from billpaid.__main__ import ROOT

# The scratch run of Report No. 1's model, the onshore-only share in every year by way 1, the four part-printed
# charging years estimated ("printed plus estimated, way 1"): what version 1.8.0's figures were measured on.
SCRATCH_RUN = Path("/srv/aios/projects/report-series/cost-of-net-zero/checks/model/past-years-share/scratch-e1/"
                   "v4-s43-run.json")
SCRATCH_RUN_SHA256 = "ae1e66c4095beba6c67337fd54af65eef5b89a9696b77021ad7bd025d982fa6d"


def with_run_file(dest: Path, run_bytes: bytes) -> Path:
    """`dest`, a root whose pinned run file (model_pin.yaml's run_file) holds `run_bytes`, pinned by their sha256."""
    dest.mkdir(parents=True, exist_ok=True)
    for entry in ROOT.iterdir():
        if entry.name != "reference":
            (dest / entry.name).symlink_to(entry)
    shutil.copytree(ROOT / "reference", dest / "reference")
    pin = dest / "reference/model_pin.yaml"
    text = pin.read_text()
    run_file = re.search(r"^run_file: (\S+)$", text, re.M).group(1)
    (dest / run_file).write_bytes(run_bytes)
    fp = hashlib.sha256(run_bytes).hexdigest()
    text, n = re.subn(r"^run_sha256: \S+$", f"run_sha256: {fp}", text, flags=re.M)
    assert n == 1
    pin.write_text(text)
    return dest


def with_pin(dest: Path, files: dict[str, bytes] | None = None, **pin: str) -> Path:
    """`dest`, a root whose `reference/` holds `files` ({path under the root: bytes}) and whose model pin has the
    fields `pin` in place of its own (engine_version, clock_export_file, sha256, run_file, run_sha256, ...)."""
    dest.mkdir(parents=True, exist_ok=True)
    for entry in ROOT.iterdir():
        if entry.name != "reference":
            (dest / entry.name).symlink_to(entry)
    shutil.copytree(ROOT / "reference", dest / "reference")
    for path, data in (files or {}).items():
        (dest / path).write_bytes(data)
    p = dest / "reference/model_pin.yaml"
    text = p.read_text()
    for field, value in pin.items():
        text, n = re.subn(rf"^{field}: .*$", f"{field}: {value}", text, flags=re.M)
        assert n == 1, field
    p.write_text(text)
    return dest


def scratch_run_bytes() -> bytes:
    data = SCRATCH_RUN.read_bytes()
    assert hashlib.sha256(data).hexdigest() == SCRATCH_RUN_SHA256
    return data
