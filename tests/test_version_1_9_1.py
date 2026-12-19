"""Version 1.9.1 (Consolidated Wave 2 Hardening Pass, pinned to Report No. 1 v4-s49).

Verifies all v1.9.1 hardening invariants:
- C-1: `_settled_bsuos_2025` pins strictly to `doc["meta"]["generated_at"]` cut-off; writing a dummy newer
  BSUoS daily snapshot produces the EXACT SAME SHA-256 for `figures.json`.
- N-1: Sizewell C 2025 uses the exact 58-day (4 Nov–31 Dec 2025) First Charging Year statutory allocation
  (£198,230,486.1037212 nominal, deflated on calendar 2025 CPIH to £190,904,576.83 real 2024£), reconciling
  100.00% with `model-bill-still-to-come` v1.6.1 from 1 Jan 2026.
- M-20: `option.uk_unilateral.*` keys exclude EU ETS (2005–2020) carbon charges and their 5% domestic VAT
  while keeping UK ETS and CPS, matching Report No. 1's UK-unilateral scope.
- M-7: `measured_ledgers` + `allocated_tax_and_vat` == `cash_and_tax`, and `+ modelled_uplifts == all`
  to <£0.001 in every year 2002–2025 and headline, plus `measured_ledgers.share_of_all`.
- N-11: `results/clock.json` carries a clean git commit hash (no `-dirty` suffix).
- 100% of `v1.9.0` keys preserved with zero dropped keys.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess

import polars as pl
import pytest

from billpaid import account, bridge, figures, provisional, results
from billpaid.__main__ import ROOT

YEARS = range(2002, 2025)
ALL_YEARS = range(2002, 2026)


@pytest.fixture(scope="module")
def doc():
    return figures.document(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


@pytest.fixture(scope="module")
def figs(doc):
    return doc["figures"]


def test_c1_figures_sha256_is_invariant_to_newer_bsuos_snapshot(tmp_path):
    """C-1: running `figures` twice or after adding a dummy newer BSUoS daily snapshot produces the EXACT SAME SHA-256."""
    work = tmp_path / "c1_work"
    work.mkdir()
    for name in ("reference", "data", "results"):
        shutil.copytree(ROOT / name, work / name)

    out1 = tmp_path / "figures_1.json"
    sha1 = results.write(figures.document(figures.frozen_results(work), bridge.no1_release(work), work), out1)

    # Inject a perturbed dummy future snapshot into data/raw/bsuos/daily/2025-2026/
    part_dir = work / "data" / "raw" / "bsuos" / "daily" / "2025-2026"
    existing = sorted(v for v in part_dir.iterdir() if (v / "manifest.json").is_file())[-1]
    dummy_dir = part_dir / "20991231T000000.000000"
    dummy_dir.mkdir()
    df = pl.read_parquet(existing / "data.parquet").with_columns((pl.col("cost_gbp") + 100_000_000.0).alias("cost_gbp"))
    df.write_parquet(dummy_dir / "data.parquet")
    manifest = json.loads((existing / "manifest.json").read_text())
    manifest["retrieved_at"] = "2099-12-31T00:00:00+00:00"
    (dummy_dir / "manifest.json").write_text(json.dumps(manifest))

    # Confirm the unpinned latest snapshot actually differs, while the cut-off pinned reading is unchanged
    frozen = figures.frozen_results(work)
    cut = account.elexon_record._cutoff(frozen)
    assert account._settled_bsuos_2025(work, cutoff=None) != account._settled_bsuos_2025(work, cutoff=cut)

    out2 = tmp_path / "figures_2.json"
    sha2 = results.write(figures.document(figures.frozen_results(work), bridge.no1_release(work), work), out2)

    assert sha1 == sha2
    assert out1.read_bytes() == out2.read_bytes()
    assert out1.read_bytes() == (ROOT / "results" / "figures.json").read_bytes()


def test_n1_sizewell_c_2025_matches_58_day_first_charging_year_allocation(figs):
    """N-1: Sizewell C 2025 is the exact 58-day (4 Nov–31 Dec 2025) statutory allocation reconciling with billtocome v1.6.1."""
    nominal = provisional.SZC_FIRST_CY_2025_NOMINAL
    assert math.isclose(nominal, 198_230_486.1037212, rel_tol=1e-12)
    assert math.isclose(figs["sizewell_c.2025.cash"], nominal, rel_tol=1e-12)
    assert math.isclose(figs["sizewell_c.2025.real"], nominal * 132.9 / 138.0, rel_tol=1e-12)
    assert "4 Nov" in figs["sizewell_c.2025.source"] and "58 days" in figs["sizewell_c.2025.source"]
    # LCCC actual December 2025 cash receipts pin remains intact and verified
    assert provisional.sizewell_c_lccc_december(ROOT) == 85_356_015.37


def test_m20_uk_unilateral_option_excludes_eu_ets_2005_2020_and_its_vat(figs):
    """M-20: option.uk_unilateral excludes EU ETS (2005–2020) and its 5% domestic VAT, keeping UK ETS + CPS."""
    run = bridge.no1_release(ROOT).run
    nb = run["pre_crisis_v48"]["nz1c_breakdown"]["years"]
    rate = figs["vat.rate"]
    eu_vat_cash = eu_vat_real = 0.0
    for y in YEARS:
        eu_cash = float(nb[str(y)]["eu_ets_gbp_m_nominal"]) * 1e6
        if y < 2005 or y > 2020:
            assert eu_cash == 0.0, y
        vfac = 1.0 + rate * figs[f"vat.domestic_share.{y}"]
        eu_vat_cash += eu_cash * vfac
        eu_vat_real += eu_cash * figs[f"deflator.{y}.to_2024"] * vfac

    assert math.isclose(figs["option.uk_unilateral.less_than_headline.cash"], eu_vat_cash, rel_tol=1e-12, abs_tol=1e-3)
    assert math.isclose(figs["option.uk_unilateral.less_than_headline.real"], eu_vat_real, rel_tol=1e-12, abs_tol=1e-3)
    assert math.isclose(
        figs["option.uk_unilateral.headline.cash"] + figs["option.uk_unilateral.less_than_headline.cash"],
        figs["all.headline.cash"], rel_tol=1e-12, abs_tol=1e-3,
    )
    assert math.isclose(
        figs["option.uk_unilateral.headline.real"] + figs["option.uk_unilateral.less_than_headline.real"],
        figs["all.headline.real"], rel_tol=1e-12, abs_tol=1e-3,
    )
    # 2025: EU ETS ended 31 Dec 2020, so UK-unilateral 2025 equals all.2025
    assert float(nb["2025"]["eu_ets_gbp_m_nominal"]) == 0.0
    for m in ("cash", "real"):
        assert math.isclose(figs[f"option.uk_unilateral.2025.{m}"], figs[f"all.2025.{m}"], rel_tol=1e-12, abs_tol=1e-3)
    assert "EU ETS" in figs["option.uk_unilateral.words"] and "UK ETS" in figs["option.uk_unilateral.words"]


def test_m7_measured_ledgers_and_allocated_tax_and_vat_reconcile_to_cash_and_tax(figs):
    """M-7: measured_ledgers + allocated_tax_and_vat == cash_and_tax, and + modelled_uplifts == all (<£0.001)."""
    rate = figs["vat.rate"]
    for y in ALL_YEARS:
        d = figs[f"vat.domestic_share.{y}"]
        for m in ("cash", "real"):
            ml = sum(figs.get(f"{k}.{y}.{m}", 0.0)
                     for k in ("ro", "fit", "cfd_renewable", "sizewell_c", "constraints", "ccl"))
            direct_y = ml - figs.get(f"ccl.{y}.{m}", 0.0)
            ctax = figs.get(f"carbon.tax_collected.{y}.{m}", 0.0)
            atv = ctax + rate * d * (direct_y + ctax)
            assert abs(figs[f"measured_ledgers.{y}.{m}"] - ml) < 1e-3, (y, m)
            assert abs(figs[f"allocated_tax_and_vat.{y}.{m}"] - atv) < 1e-3, (y, m)
            assert abs(figs[f"measured_ledgers.{y}.{m}"] + figs[f"allocated_tax_and_vat.{y}.{m}"]
                       - figs[f"cash_and_tax.{y}.{m}"]) < 1e-3, (y, m)
            assert abs(figs[f"measured_ledgers.{y}.{m}"] + figs[f"allocated_tax_and_vat.{y}.{m}"]
                       + figs[f"modelled_uplifts.{y}.{m}"] - figs[f"all.{y}.{m}"]) < 1e-3, (y, m)
    for m in ("cash", "real"):
        assert abs(figs[f"measured_ledgers.headline.{m}"] + figs[f"allocated_tax_and_vat.headline.{m}"]
                   - figs[f"cash_and_tax.headline.{m}"]) < 1e-3, m
        assert abs(figs[f"measured_ledgers.headline.{m}"] + figs[f"allocated_tax_and_vat.headline.{m}"]
                   + figs[f"modelled_uplifts.headline.{m}"] - figs[f"all.headline.{m}"]) < 1e-3, m
    assert math.isclose(
        figs["measured_ledgers.share_of_all"],
        figs["measured_ledgers.headline.real"] / figs["all.headline.real"],
        rel_tol=1e-12,
    )
    assert round(figs["measured_ledgers.headline.real"] / 1e9, 2) == 141.43


def test_all_v1_9_0_keys_preserved(figs):
    """100% of v1.9.0 keys remain present in v1.9.1 figures.json."""
    if not (ROOT / ".git").exists():
        pytest.skip("no .git directory")
    old = json.loads(subprocess.run(
        ["git", "-C", str(ROOT), "show", "refs/tags/v1.9.0:results/figures.json"],
        capture_output=True, check=True,
    ).stdout)["figures"]
    missing = set(old) - set(figs)
    assert not missing, sorted(missing)


def test_n11_committed_clock_json_has_clean_non_dirty_commit():
    """N-11: committed results/clock.json must not carry a '-dirty' commit tag."""
    clock = json.loads((ROOT / "results" / "clock.json").read_text())
    commit = clock["meta"]["commit"]
    assert commit and not commit.endswith("-dirty"), commit
    assert clock["meta"]["version"] == "1.9.1"
