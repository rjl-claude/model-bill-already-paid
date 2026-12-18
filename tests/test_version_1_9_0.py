"""Version 1.9.0 (Phase 1B Pre-Crisis Rebuild, pinned to Report No. 1 v4-s48).

Verifies all v1.9.0 invariants:
- M2A-01 / Ruling D5: cash_and_tax + modelled_uplifts == all (<£0.001) for every year 2002-2025 and headline.
- M2A-02 & X-01: calendarisation of RO & FiT (incl. CY 2025 = 0.25*FY24/25 + 0.75*FY25/26, ending 31 Dec 2025)
  and exact 2024 base-year CPIH deflation (all.2024.real == all.2024.cash to <£0.001).
- M2A-03: generators_share aligned to v4-s48 bsuos_only (central TNUoS = 0) and GB generation denominator,
  with onshore-only and offshore-local sensitivities preserved.
- M2A-04: tnuos & bsuos counterfactual ranges imported from v4-s48, uniform 5% domestic VAT propagation,
  and combined multi-line range (all.range.{low,high}.headline.{cash,real}).
- M2A-05: ex-VAT share_of_bill (+ incl_vat memo), exact Ofgem GB-only RO split (ro.gb), dynamic ONS GB households.
- M2A-07: soFlag=True vs soFlag=False wind-bid separation and demand-side (1 - g) balancing split preserving
  constraints + constraint_turnup + bsuos == NZ6 - GO4 (bridge.balancing == 0).
- M2A-08: vendored frozen clock-1.0.0.json (zero .git dependency on build).
- X-02: bridge closes <£0.001 for every year 2002-2024, headline (£112.544bn), and 2025 provisional (£9.738bn).
"""
import hashlib
import json
import math
import shutil
import tomllib

import pytest
import yaml

from billpaid import bridge, figures, generators_share as gs, results
from billpaid.__main__ import ROOT

YEARS = range(2002, 2025)
ALL_YEARS = range(2002, 2026)

V4_S48_CLOCK_SHA = "2aee0d0ef58419bc2dce80bc8447a6df8cf1c595370be09277315e427387471b"
V4_S48_RUN_SHA = "f0fb0d9c77748c037a7c8dcb7fb9d6352fbd80ac157dfc3e1ab504854dc944c2"
V4_S48_COMMIT = "2e67d29e154ff2b98d60a8451f829758a0713632"
FROZEN_1_0_0_SHA = "738ac005d5fca69015139cbf6857fa1cf87320c6e16a8a234fcdf1557f2f059b"


@pytest.fixture(scope="module")
def doc():
    return figures.document(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


@pytest.fixture(scope="module")
def figs(doc):
    return doc["figures"]


def test_version_and_pin_are_1_9_0_and_v4_s48(doc):
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == "1.9.0"
    assert results.model_version() == "1.9.0"
    assert doc["meta"]["version"] == "1.9.0"
    mp = yaml.safe_load((ROOT / "reference/model_pin.yaml").read_text())
    assert mp["engine_version"] == "v4-s48"
    assert mp["engine_commit"] == V4_S48_COMMIT
    assert mp["sha256"] == V4_S48_CLOCK_SHA
    assert mp["run_sha256"] == V4_S48_RUN_SHA
    assert hashlib.sha256((ROOT / mp["clock_export_file"]).read_bytes()).hexdigest() == V4_S48_CLOCK_SHA
    assert hashlib.sha256((ROOT / mp["run_file"]).read_bytes()).hexdigest() == V4_S48_RUN_SHA
    assert doc["meta"]["no1"]["version"] == "v4-s48"
    assert doc["meta"]["no1"]["sha256"] == V4_S48_RUN_SHA


def test_committed_clock_and_figures_match_version_and_sha256():
    for name in ("clock.json", "figures.json"):
        path = ROOT / "results" / name
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        assert (ROOT / "results" / f"{name}.sha256").read_text() == f"{sha}  {name}\n"
        parsed = json.loads(data)
        assert parsed["meta"]["version"] == "1.9.0"


def test_m2a_02_base_year_2024_real_equals_cash_exactly(figs):
    """X-01 / M2A-02: all 2024 calendar-year lines deflate on calendar CPIH[2024]/CPIH[2024] == 1.0."""
    assert abs(figs["all.2024.real"] - figs["all.2024.cash"]) < 1e-3
    assert abs(figs["direct.2024.real"] - figs["direct.2024.cash"]) < 1e-3
    assert abs(figs["indirect.2024.real"] - figs["indirect.2024.cash"]) < 1e-3
    assert abs(figs["cash_and_tax.2024.real"] - figs["cash_and_tax.2024.cash"]) < 1e-3
    assert abs(figs["modelled_uplifts.2024.real"] - figs["modelled_uplifts.2024.cash"]) < 1e-3
    for line in ("ro", "fit", "cfd_renewable", "constraints", "carbon", "ccl",
                 "tnuos", "bsuos", "constraint_turnup", "capacity_market", "generators_share", "vat"):
        assert abs(figs[f"{line}.2024.real"] - figs[f"{line}.2024.cash"]) < 1e-3, line


def test_m2a_02_calendarisation_of_ro_and_fit_through_december_2025(figs):
    """CY(y) = 0.25 * FY(y-1) + 0.75 * FY(y) for every year 2002-2025, ending strictly 31 Dec 2025."""
    frozen = figures.frozen_results(ROOT)
    cpih = {r["year"]: r["index"] for r in frozen["deflators"]["rows"]}
    for obl, start in (("ro", 2002), ("fit", 2010)):
        for y in range(start, 2026):
            prev_fy = figs.get(f"{obl}.obligation_year.{y - 1}.cash", 0.0)
            curr_fy = figs[f"{obl}.obligation_year.{y}.cash"]
            want = 0.25 * prev_fy + 0.75 * curr_fy
            assert abs(figs[f"{obl}.{y}.cash"] - want) < 1e-3, (obl, y)
            assert abs(figs[f"{obl}.{y}.real"] - want * (cpih[2024] / cpih[y])) < 1e-3, (obl, y)
        # Obligation-year headline memos preserved for Ofgem reconciliation
        assert f"{obl}.obligation_year.headline.cash" in figs
        assert f"{obl}.obligation_year.headline.real" in figs


def test_m2a_01_ruling_d5_cash_and_tax_plus_modelled_uplifts_equals_all(figs):
    """Ruling D5: cash_and_tax + modelled_uplifts == all to <£0.001 for every year 2002-2025 and headline."""
    rate = figs["vat.rate"]
    for y in ALL_YEARS:
        d = figs[f"vat.domestic_share.{y}"]
        for m in ("cash", "real"):
            assert abs(figs[f"cash_and_tax.{y}.{m}"] + figs[f"modelled_uplifts.{y}.{m}"] - figs[f"all.{y}.{m}"]) < 1e-3
            ct_ex_vat = sum(figs.get(f"{k}.{y}.{m}", 0.0) for k in (
                "ro", "fit", "cfd_renewable", "sizewell_c", "constraints", "ccl", "carbon.tax_collected"))
            ct_vat = rate * d * (ct_ex_vat - figs.get(f"ccl.{y}.{m}", 0.0))
            assert abs(figs[f"cash_and_tax.{y}.{m}"] - (ct_ex_vat + ct_vat)) < 1e-3, (y, m)
    for m in ("cash", "real"):
        assert abs(figs[f"cash_and_tax.headline.{m}"] + figs[f"modelled_uplifts.headline.{m}"]
                   - figs[f"all.headline.{m}"]) < 1e-3
        assert abs(figs[f"cash_and_tax.headline.{m}"] - sum(figs[f"cash_and_tax.{y}.{m}"] for y in YEARS)) < 1e-3
        assert abs(figs[f"modelled_uplifts.headline.{m}"] - sum(figs[f"modelled_uplifts.{y}.{m}"] for y in YEARS)) < 1e-3


def test_m2a_03_generators_share_bsuos_only_and_sensitivities(figs):
    assert gs.tnuos_gen_share_setting(ROOT) == "out"
    for y in ALL_YEARS:
        for m in ("cash", "real"):
            assert figs[f"generators_share.tnuos.{y}.{m}"] == 0.0
    for m in ("cash", "real"):
        assert figs[f"all.headline.{m}"] < figs[f"option.with_onshore_tnuos_gen_share.headline.{m}"]
        assert (figs[f"option.with_onshore_tnuos_gen_share.headline.{m}"]
                < figs[f"option.with_offshore_local.headline.{m}"])


def test_m2a_04_ranges_counterfactual_bounds_vat_and_combined(figs):
    lines = figs["range.lines"].split(",")
    for required in ("carbon", "capacity_market", "carbon_pass_through", "generators_share", "tnuos", "bsuos"):
        assert required in lines
    for m in ("cash", "real"):
        assert (figs[f"all.range.low.headline.{m}"] < figs[f"range.low.headline.{m}"]
                < figs[f"all.headline.{m}"] < figs[f"range.high.headline.{m}"]
                < figs[f"all.range.high.headline.{m}"])
        assert figs[f"tnuos.range.low.headline.{m}"] < figs[f"tnuos.headline.{m}"] < figs[f"tnuos.range.high.headline.{m}"]
        assert figs[f"bsuos.range.low.headline.{m}"] < figs[f"bsuos.headline.{m}"] < figs[f"bsuos.range.high.headline.{m}"]


def test_m2a_05_ex_vat_share_of_bill_gb_ro_and_dynamic_households(figs):
    assert figs["households"] == figs["households.gb.2024"] == 27_867_000
    assert figs["households"] != 29_000_000
    for y in ALL_YEARS:
        assert 0.97 < figs[f"ro.gb_share.{y}"] <= 1.0
        for m in ("cash", "real"):
            assert abs(figs[f"ro.gb.{y}.{m}"] - figs[f"ro.{y}.{m}"] * figs[f"ro.gb_share.{y}"]) < 1e-3
        want_ex_vat = (figs[f"all.{y}.real"] - figs[f"vat.{y}.real"]) / figs[f"bill.{y}.real"]
        assert abs(figs[f"share_of_bill.{y}"] - want_ex_vat) < 1e-12
        assert f"share_of_bill.incl_vat.{y}" in figs
    assert abs(figs["share_of_bill.headline"]
               - (figs["all.headline.real"] - figs["vat.headline.real"]) / figs["bill.headline.real"]) < 1e-12


def test_m2a_07_so_flag_separation_and_demand_side_balancing(figs):
    for y in range(2016, 2026):
        assert 0.5 < figs[f"constraints.so_share.{y}"] <= 1.0
        for m in ("cash", "real"):
            assert abs(figs[f"constraints.so_flagged.{y}.{m}"] + figs[f"constraints.energy_balancing.{y}.{m}"]
                       - figs[f"constraints.gross.{y}.{m}"]) < 1e-3, (y, m)
            assert figs[f"constraints.{y}.{m}"] <= figs[f"constraints.gross.{y}.{m}"] + 1e-3, (y, m)
    # 2015 and 2018 turn-up are no longer prematurely capped on (1 - g) demand-side netting
    assert figs["constraint_turnup.2015.cash"] > 0.0
    assert figs["bsuos.2018.cash"] > 0.0
    # Balancing bridge closes identically for every closed year
    for y in YEARS:
        for m in ("cash", "real"):
            assert abs(figs[f"bridge.balancing.{y}.{m}"]) < 1e-3, (y, m)


def test_x02_bridge_closes_for_every_year_2002_to_2025_and_headline(figs):
    steps = ("no2_money_paid", "ro", "fit", "cfd_renewable", "capacity_market", "carbon", "ccl",
             "tnuos", "balancing", "vat", "generators_share", "sizewell_c",
             "energy_saving_schemes", "power_before_carbon")
    for k in [str(y) for y in ALL_YEARS] + ["headline"]:
        for m in ("cash", "real"):
            total = math.fsum(figs[f"bridge.{s}.{k}.{m}"] for s in steps)
            assert abs(total - figs[f"bridge.no1_extra_cost.{k}.{m}"]) < 1e-3, (k, m)
    assert round(figs["bridge.no1_extra_cost.headline.real"] / 1e9, 3) == 112.544
    assert round(figs["bridge.no1_extra_cost.2025.real"] / 1e9, 3) == 9.738


def test_m2a_08_non_git_workspace_build_is_byte_for_byte_identical(tmp_path):
    """Gate G2: figures.frozen_bytes and figures.build work with zero .git directory and reproduce
    results/figures.json byte-for-byte."""
    frozen = ROOT / "reference/frozen/clock-1.0.0.json"
    assert hashlib.sha256(frozen.read_bytes()).hexdigest() == FROZEN_1_0_0_SHA

    work = tmp_path / "nogit"
    work.mkdir()
    for name in ("reference", "data", "results"):
        shutil.copytree(ROOT / name, work / name)
    assert not (work / ".git").exists()

    out = tmp_path / "figures.json"
    results.write(figures.document(figures.frozen_results(work), bridge.no1_release(work), work), out)
    assert out.read_bytes() == (ROOT / "results/figures.json").read_bytes()
