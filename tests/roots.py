"""A copy of the repository's root pinned to another release of Report No. 1, for tests: every entry of the root is
linked as it is, but `reference/` is copied and the model pin's fields replaced."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from billpaid.__main__ import ROOT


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
