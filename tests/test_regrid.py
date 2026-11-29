"""Version 1.8.0 (aios-harness#311; Richard, 29 Nov 2026: power stations' share of the grid charge taken off the gas-led
alternative's grid for the onshore network only, from 2010): the grid line's years to 2024, frozen in the 9 Nov results
file on the old share, are put back on the pinned run file, as the first step of the one account
(billpaid.account.counted).

Expected values are typed from the saved files (the frozen 9 Nov results file and the run file), or come from the
fingerprinted fixture of the keys the measurement moved (tests/fixtures/v1_8_0_expected.json), never from the
step's own code."""
import copy
import hashlib
import json
import math
import subprocess

import pytest

from billpaid import account, bridge, figures
from billpaid.__main__ import ROOT
from tests import roots

FIXTURE = ROOT / "tests/fixtures/v1_8_0_expected.json"
FIXTURE_SHA256 = "783211190b83b340a50681f3f646557bf8ea802a690ec4e0ad6cf329b1f8253e"
NEAR_NIL = 0.001   # £: the bridge's grid step is nil but for the last binary digits
# Keys the measurement did not list (it listed a key only where it moved by more than a relative 1e-9) whose value
# differs from 1.7.0's in the last binary digits only, because Report No. 1's lines they are made from moved and
# cancel: the power step in the years where the whole change is taken back by the generators' share, and the case
# with no grid and balancing counted. Each by exact name, to a relative 1e-12 (largest seen: 1.7e-15).
ROUNDING = frozenset([*(f"bridge.power_before_carbon.{y}.{m}" for y in (2010, 2011, 2012, 2013, 2014, 2015, 2017)
                        for m in ("cash", "real")),
                      "option.no_grid_balancing.headline.cash", "option.no_grid_balancing.headline.real"])


@pytest.fixture(scope="module")
def expected():
    data = FIXTURE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FIXTURE_SHA256
    return json.loads(data)


@pytest.fixture(scope="module")
def v170():
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", "refs/tags/v1.7.0:results/figures.json"],
                                     capture_output=True, check=True).stdout)["figures"]


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory):
    if not roots.SCRATCH_RUN.is_file():
        pytest.skip(f"the scratch run file is not reachable from here: {roots.SCRATCH_RUN}")
    return roots.with_run_file(tmp_path_factory.mktemp("scratch") / "root", roots.scratch_run_bytes())


@pytest.fixture(scope="module")
def scratch_figs(scratch_root):
    return figures.build(figures.frozen_results(scratch_root), bridge.no1_release(scratch_root), scratch_root)


def _same(new, want, key):
    if isinstance(want, str):
        return new == want
    return math.isclose(new, want, rel_tol=1e-9, abs_tol=NEAR_NIL if key.startswith("bridge.tnuos.") else 0.0)


def faults(figs, expected, v170) -> list[str]:
    """Every way `figs` differs from what the measurement gives: a listed key not at its value, an unlisted key
    moved (apart from ROUNDING, to a relative 1e-12), a key missing or a key new."""
    out = [f"listed {k}" for k in expected if k not in figs or not _same(figs[k], expected[k], k)]
    for k in v170:
        if k in expected or k not in figs or figs[k] == v170[k]:
            continue
        if not (k in ROUNDING and math.isclose(figs[k], v170[k], rel_tol=1e-12)):
            out.append(f"unlisted {k}")
    out += [f"missing {k}" for k in set(v170) - set(figs)]
    out += [f"new {k}" for k in set(figs) - set(v170)]
    return out


def test_on_the_scratch_run_file_the_figures_are_the_measured_ones_and_nothing_else_moves(scratch_figs, expected, v170):
    assert not faults(scratch_figs, expected, v170)


# Hand values (£ cash): the frozen 9 Nov file's whole charge (tnuos.extras.raw_annual) less the scratch run file's
# GO5 (bills[y].gasonly, national_gbp_m_nominal x 1e6); the change is that GO5 less the frozen file's alternative
# (tnuos.extras.road_annual, v4-s43's GO5).
HAND = {2016: (1_463_979_689.3778005, 733_745_310.6221995, 102_683_492.90353227),
        2023: (2_034_178_933.4505653, 1_258_328_937.8232987, 269_203_057.8806143),
        2024: (2_111_560_628.9384017, 1_104_493_012.5886553, 325_206_743.61461115)}
# The frozen file's VAT line and households' share (vat.extras.domestic_share) those years.
FROZEN_VAT = {2016: (182_864_782.45588294, 0.3700462108106384), 2023: (362_089_521.78393036, 0.360493276285297),
              2024: (376_530_345.1379554, 0.3654337567114319)}


@pytest.fixture(scope="module")
def scratch_counted(scratch_root):
    return account.counted(figures.frozen_results(scratch_root), scratch_root)[0]


def _rows(doc, line):
    s = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == line)
    return {r["year"]: r for r in s["annual"]["rows"]}


def test_the_grid_line_is_the_charge_less_the_run_file_s_alternative_by_hand(scratch_counted):
    tnuos = next(s for s in scratch_counted["model"]["schemes"] if s["scheme_id"] == "tnuos")
    alt = {r["year"]: r["cost"] for r in tnuos["extras"]["road_annual"]}
    rows, vat, gs = (_rows(scratch_counted, line) for line in ("tnuos", "vat", "generators_share"))
    for y, (go5, line, change) in HAND.items():
        assert alt[y] == pytest.approx(go5, abs=1e-3), y
        assert rows[y]["cost_gbp"] == pytest.approx(line, abs=1e-3), y
        old, share = FROZEN_VAT[y]
        # VAT: the frozen VAT, less 5% of households' share of the grid's fall, plus the VAT on the generators' share
        want = old - 0.05 * share * change + 0.05 * share * gs[y]["cost_gbp"]
        assert vat[y]["cost_gbp"] == pytest.approx(want, abs=1e-3), y
    assert tnuos["runrate_gbp_per_year"] == pytest.approx(1_104_493_012.5886553, abs=1e-3)   # 2024's line


def test_on_the_v4_s43_pin_the_step_moves_nothing(v170):
    """The released v4-s43 run file: the step leaves the frozen file as it is, to the bit, and the figures are
    1.7.0's in every key (the root as committed at 1.7.0 pins v4-s43)."""
    doc = figures.frozen_results(ROOT)
    assert account.regrid(doc, ROOT) == doc


def test_applied_twice_the_step_moves_nothing_more(scratch_root):
    once = account.regrid(figures.frozen_results(scratch_root), scratch_root)
    assert once != figures.frozen_results(scratch_root)
    assert account.regrid(once, scratch_root) == once


def _planted(monkeypatch, scratch_root, step):
    monkeypatch.setattr(account, "regrid", step)
    return figures.build(figures.frozen_results(scratch_root), bridge.no1_release(scratch_root), scratch_root)


def test_planted_the_step_left_out_is_refused_and_the_bridge_s_grid_step_opens(monkeypatch, scratch_root, expected, v170):
    figs = _planted(monkeypatch, scratch_root, lambda doc, root: copy.deepcopy(doc))
    assert faults(figs, expected, v170)
    assert figs["bridge.tnuos.headline.real"] < -2e9      # the two reports no longer count the grid alike


def test_planted_the_step_applied_twice_over_is_refused(monkeypatch, scratch_root, expected, v170):
    real = account.regrid

    def twice_over(doc, root):     # the change taken twice: the alternative moved back, then moved again
        once = real(doc, root)
        back = copy.deepcopy(once)
        t = next(s for s in back["model"]["schemes"] if s["scheme_id"] == "tnuos")
        old = {r["year"]: r["cost"] for r in next(s for s in doc["model"]["schemes"]
                                                  if s["scheme_id"] == "tnuos")["extras"]["road_annual"]}
        for r in t["extras"]["road_annual"]:
            r["cost"] = 2 * old[r["year"]] - r["cost"]
        return real(back, root)
    assert faults(_planted(monkeypatch, scratch_root, twice_over), expected, v170)


def test_planted_the_step_on_the_grid_line_alone_is_refused(monkeypatch, scratch_root, expected, v170):
    real = account.regrid

    def grid_only(doc, root):       # the VAT line left as the frozen file holds it
        out = real(doc, root)
        vat_old = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == "vat")
        vat_new = next(s for s in out["model"]["schemes"] if s["scheme_id"] == "vat")
        vat_new.update(copy.deepcopy(vat_old))
        return out
    found = faults(_planted(monkeypatch, scratch_root, grid_only), expected, v170)
    assert any(f.startswith("listed vat.") for f in found)
