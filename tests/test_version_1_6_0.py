"""Version 1.6.0 (report-series ADR 0264; Richard, 19 Nov 2026), as corrected by 1.6.1: what the new line moves from
1.5.0, the paper's pin, and that nothing else moves. 1.5.0's values come from its own frozen figures file at tag v1.5.0."""
import json
import math
import subprocess

import pytest

from billpaid import bridge, figures
from billpaid.__main__ import ROOT
from tests import v1_6_0, v1_8_0


def _tag(tag: str) -> dict:
    if not (ROOT / ".git").exists():
        pytest.skip("no .git directory")
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", f"refs/tags/{tag}:results/figures.json"],
                                     capture_output=True, check=True).stdout)["figures"]


@pytest.fixture(scope="module")
def v170():
    return _tag("v1.7.0")


@pytest.fixture(scope="module")
def old():
    return _tag("v1.5.0")


def _same(a, b) -> bool:
    return a == b or (isinstance(a, float) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-9))


def test_no_1_5_0_key_is_dropped_and_only_the_named_values_move(v170, old):
    assert set(old) <= set(v170)
    moved = {k for k in old if not _same(old[k], v170[k])}
    assert moved == {k for k in old if v1_6_0.moved(k)}, sorted(moved ^ {k for k in old if v1_6_0.moved(k)})
    from tests.test_version_1_6_3 import NEW as NEW_1_6_3   # 1.6.3 adds the who-paid keys and changes no other
    added = {k for k in set(v170) - set(old) if not NEW_1_6_3.fullmatch(k)}
    assert all(v1_6_0.NEW.fullmatch(k) for k in added), sorted(k for k in added if not v1_6_0.NEW.fullmatch(k))


def test_every_moved_total_moves_by_the_line_and_its_vat(v170, old):
    """Historical tag lock (v1.5.0 -> v1.7.0): all moves by the line plus 5% of households' share of it, each year."""
    for y in range(2002, 2026):
        for m in ("cash", "real"):
            added = v170[f"generators_share.{y}.{m}"] * (1 + 0.05 * v170[f"vat.domestic_share.{y}"])
            assert v170[f"all.{y}.{m}"] == pytest.approx(old[f"all.{y}.{m}"] + added, rel=1e-12, abs=1e-3)
            assert v170[f"bridge.no2_money_paid.{y}.{m}"] == v170[f"all.{y}.{m}"] if y < 2025 else True


def test_the_version_is_1_9_1():
    import tomllib
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == "1.9.1"
