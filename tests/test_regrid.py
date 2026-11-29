"""Version 1.8.0 (aios-harness#311; Richard, 29 Nov 2026: power stations' share of the grid charge taken off the gas-led
alternative's grid for the onshore network only, from 2010): the grid line's years to 2024, frozen in the 9 Nov results
file on the old share, are put back on the pinned run file (v4-s47), as the first step of the one account
(billpaid.account.counted). The figures it gives are tested against 1.7.0's in tests/test_version_1_8_0.py.

Expected values are typed from the saved files (the frozen 9 Nov results file and the run file), or come from the
fingerprinted fixture of the keys the measurement moved (tests/fixtures/v1_8_0_expected.json), never from the
step's own code."""
import copy
import json
import subprocess

import pytest
import yaml

from billpaid import account, bridge, figures
from billpaid.__main__ import ROOT
from tests import roots, v1_8_0

V4_S43 = {"engine_version": "v4-s43", "clock_export_file": "reference/engine/v4-s43.json",
          "sha256": "e1cf23af9fd6129cc7e4b1dc7b1a5b058c9f20d0e1a64077d6817decea3828cf",
          "run_file": "reference/engine/v4-s43-run.json",
          "run_sha256": "dccd97d56efa9b4b26bc68604b8ae7f0204e40a9c1126a653886e268d28b49e4"}


@pytest.fixture(scope="module")
def v170():
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", "refs/tags/v1.7.0:results/figures.json"],
                                     capture_output=True, check=True).stdout)["figures"]


@pytest.fixture(scope="module")
def v43_root(tmp_path_factory):
    """The repository's root pinned back to v4-s43 (its files are kept beside v4-s47's)."""
    return roots.with_pin(tmp_path_factory.mktemp("v43") / "root", **V4_S43)


def _pin():
    mp = yaml.safe_load((ROOT / "reference/model_pin.yaml").read_text())
    return {"bridge.no1.version": mp["engine_version"], "bridge.no1.sha256": mp["run_sha256"]}


def _build(root):
    return figures.build(figures.frozen_results(root), bridge.no1_release(root), root)


# Hand values (£ cash): the frozen 9 Nov file's whole charge (tnuos.extras.raw_annual) less the run file's GO5
# (bills[y].gasonly, national_gbp_m_nominal x 1e6; typed from the measurement's scratch run file, which v4-s47 equals
# in GO5); the change is that GO5 less the frozen file's alternative (tnuos.extras.road_annual, v4-s43's GO5).
HAND = {2016: (1_463_979_689.3778005, 733_745_310.6221995, 102_683_492.90353227),
        2023: (2_034_178_933.4505653, 1_258_328_937.8232987, 269_203_057.8806143),
        2024: (2_111_560_628.9384017, 1_104_493_012.5886553, 325_206_743.61461115)}
# The frozen file's VAT line and households' share (vat.extras.domestic_share) those years.
FROZEN_VAT = {2016: (182_864_782.45588294, 0.3700462108106384), 2023: (362_089_521.78393036, 0.360493276285297),
              2024: (376_530_345.1379554, 0.3654337567114319)}


@pytest.fixture(scope="module")
def counted():
    return account.counted(figures.frozen_results(ROOT), ROOT)[0]


def _rows(doc, line):
    s = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == line)
    return {r["year"]: r for r in s["annual"]["rows"]}


def test_the_grid_line_is_the_charge_less_the_run_file_s_alternative_by_hand(counted):
    tnuos = next(s for s in counted["model"]["schemes"] if s["scheme_id"] == "tnuos")
    alt = {r["year"]: r["cost"] for r in tnuos["extras"]["road_annual"]}
    rows, vat, gs = (_rows(counted, line) for line in ("tnuos", "vat", "generators_share"))
    for y, (go5, line, change) in HAND.items():
        assert alt[y] == pytest.approx(go5, abs=1e-3), y
        assert rows[y]["cost_gbp"] == pytest.approx(line, abs=1e-3), y
        old, share = FROZEN_VAT[y]
        # VAT: the frozen VAT, less 5% of households' share of the grid's fall, plus the VAT on the generators' share
        want = old - 0.05 * share * change + 0.05 * share * gs[y]["cost_gbp"]
        assert vat[y]["cost_gbp"] == pytest.approx(want, abs=1e-3), y
    assert tnuos["runrate_gbp_per_year"] == pytest.approx(1_104_493_012.5886553, abs=1e-3)   # 2024's line


def test_on_the_v4_s43_pin_the_step_moves_nothing_and_the_figures_are_1_7_0_s(monkeypatch, v43_root, v170):
    """The released v4-s43 run file, the one the frozen file was made on: the step leaves the frozen file as it is, to
    the bit, and every key is 1.7.0's (v4-s43 has no stations_share block, so its keys are left out here; the one
    2025 source that named a decision has lost it)."""
    doc = figures.frozen_results(v43_root)
    assert account.regrid(doc, v43_root) == doc
    monkeypatch.setattr(figures, "_stations_share", lambda out, run, root: None)
    # the generators' share line's named input reads the same block for the revenue from offshore local tariffs, which
    # 1.7.0 did not take off (decision 0297 takes it off: the value in force is `out`); v4-s43 has no such block, so
    # here that revenue is nil, which leaves the line as 1.7.0 counted it, and its keys and the option's
    # (tests/v1_8_0.py, OFFSHORE_LOCAL, by exact name) are left out like the block's own (re-typed on purpose: the
    # value in force was `in`)
    from billpaid import generators_share
    assert generators_share.offshore_local_setting(v43_root) == "out"
    monkeypatch.setattr(generators_share, "offshore_local", lambda root: {y: 0.0 for y in generators_share.YEARS})
    monkeypatch.setattr(figures, "_with_offshore_local", lambda out, other: None)
    figs = {k: v for k, v in _build(v43_root).items() if k not in v1_8_0.OFFSHORE_LOCAL}
    assert set(figs) == set(v170)
    assert [k for k in v170 if figs[k] != v170[k]] == ["generators_share.2025.source"]
    assert v170["generators_share.2025.source"] == "ADR 0264: t" + figs["generators_share.2025.source"][1:]


def test_on_a_results_file_made_on_the_pinned_run_file_the_step_does_nothing(counted):
    """Each morning's results file takes the alternative from the pinned run file already (billpaid.build), as the
    frozen file, once put back, does: the step then moves nothing."""
    assert account.regrid(counted, ROOT) == counted


def test_applied_twice_the_step_moves_nothing_more():
    once = account.regrid(figures.frozen_results(ROOT), ROOT)
    assert once != figures.frozen_results(ROOT)
    assert account.regrid(once, ROOT) == once


def _planted(monkeypatch, step):
    monkeypatch.setattr(account, "regrid", step)
    return _build(ROOT)


def test_planted_the_step_left_out_is_refused_and_the_bridge_s_grid_step_opens(monkeypatch, v170):
    figs = _planted(monkeypatch, lambda doc, root: copy.deepcopy(doc))
    assert v1_8_0.faults(figs, v170, _pin())
    assert figs["bridge.tnuos.headline.real"] < -2e9      # the two reports no longer count the grid alike


def test_planted_the_change_applied_again_on_top_is_refused(monkeypatch, v170):
    real = account.regrid

    def again(doc, root):     # the alternative mirrored back past the frozen value, so the step moves it again
        once = real(doc, root)
        back = copy.deepcopy(once)
        t = next(s for s in back["model"]["schemes"] if s["scheme_id"] == "tnuos")
        old = {r["year"]: r["cost"] for r in next(s for s in doc["model"]["schemes"]
                                                  if s["scheme_id"] == "tnuos")["extras"]["road_annual"]}
        for r in t["extras"]["road_annual"]:
            r["cost"] = 2 * old[r["year"]] - r["cost"]
        return real(back, root)
    assert v1_8_0.faults(_planted(monkeypatch, again), v170, _pin())


def test_planted_the_step_on_the_grid_line_alone_is_refused(monkeypatch, v170):
    real = account.regrid

    def grid_only(doc, root):       # the VAT line left as the frozen file holds it
        out = real(doc, root)
        vat_old = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == "vat")
        vat_new = next(s for s in out["model"]["schemes"] if s["scheme_id"] == "vat")
        vat_new.update(copy.deepcopy(vat_old))
        return out
    found = v1_8_0.faults(_planted(monkeypatch, grid_only), v170, _pin())
    # re-typed on purpose (decision 0297): the VAT years from 2010 are held to the ruling's values ("ruled"; was "listed")
    assert any(f.startswith("ruled vat.") for f in found)
