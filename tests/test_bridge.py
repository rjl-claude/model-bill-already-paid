"""The bridge with Report No. 1 (version 1.1.0, part 2, aios-harness#223; ADR 0222, 0036): the walk from
No. 2's money paid to No. 1's extra cost, every year and the headline, each step named.

Expected values come from the two frozen releases themselves (the 9 Nov results file's 1.0.0 tables; No. 1's
pinned run file and its published figures; from 1.8.0 v4-s47's, each re-typed on purpose with the v4-s43 value it
replaces), never from the bridge's code."""
import pytest

from billpaid import bridge, figures
from billpaid.__main__ import ROOT


@pytest.fixture(scope="module")
def frozen():
    return figures.frozen_results(ROOT)


@pytest.fixture(scope="module")
def figs(frozen):
    return figures.build(frozen, bridge.no1_release(ROOT))


def test_the_walk_starts_at_no2s_money_paid_and_ends_at_no1s_extra_cost(figs):
    assert figs["bridge.no2_money_paid.2024.cash"] == figs["all.2024.cash"]
    assert figs["bridge.no2_money_paid.2024.real"] == figs["all.2024.real"]
    assert figs["bridge.no2_money_paid.2024.real"] == pytest.approx(figs["bridge.no2_money_paid.2024.cash"], abs=1e-3)
    # No. 1's v4-s48 run file, gap.2024.national_gbp_m_nominal: £8,374.1669589117155m
    run = bridge.no1_release(ROOT).run
    gap24 = run["gap"]["2024"]["national_gbp_m_nominal"] * 1e6
    assert figs["bridge.no1_extra_cost.2024.cash"] == pytest.approx(gap24, abs=1e-3)
    assert figs["bridge.no1_extra_cost.2024.real"] == pytest.approx(gap24, abs=1e-3)


# The walk, in order: the lines the two reports count alike, the lines they count differently, what only
# No. 1 counts, and what the policies saved or cost in the price of power itself.
STEPS = ["cfd_renewable", "capacity_market", "carbon", "tnuos", "balancing", "ro", "fit", "ccl", "vat",
         "generators_share", "sizewell_c", "energy_saving_schemes", "power_before_carbon"]
YEARS = range(2002, 2025)
ALL_YEARS = range(2002, 2026)
A_TENTH_OF_A_PENNY = 0.001   # £; the figures are sums of up to £22bn held as floats


def _walk(figs, when, m):
    total = figs[f"bridge.no2_money_paid.{when}.{m}"]
    for step in STEPS:          # a fixed order, so the sum does not depend on how a table was sorted
        total += figs[f"bridge.{step}.{when}.{m}"]
    return total


def test_the_steps_add_up_exactly_every_year_and_in_the_headline(figs):
    assert figs["bridge.steps"] == ",".join(["no2_money_paid", *STEPS, "no1_extra_cost"])
    for m in ("cash", "real"):
        for when in [*ALL_YEARS, "headline"]:
            assert abs(_walk(figs, when, m) - figs[f"bridge.no1_extra_cost.{when}.{m}"]) < A_TENTH_OF_A_PENNY, (when, m)
    # and no step is left out of the file's list: every bridge money key belongs to a named step
    named = {"no2_money_paid", *STEPS, "no1_extra_cost"}
    assert {k.split(".")[1] for k in figs if k.startswith("bridge.")} - {"steps", "no1"} == named


def test_the_headline_ends_are_the_two_reports_own_headlines(figs):
    for m in ("cash", "real"):
        assert figs[f"bridge.no2_money_paid.headline.{m}"] == pytest.approx(figs[f"all.headline.{m}"], abs=0.001)
    # No. 1 v4-s49 2002-2024 headline (2024 CPIH £): £110.045438bn
    assert figs["bridge.no1_extra_cost.headline.real"] == pytest.approx(110.045438e9, rel=1e-5)
    assert round(figs["bridge.no1_extra_cost.headline.real"] / 1e9, 1) == 110.0
    assert round(figs["bridge.no2_money_paid.headline.real"] / 1e9, 1) == 250.0


def test_the_lines_both_reports_count_alike_are_steps_of_nothing(figs):
    # CfD, the Capacity Market's net-zero part, carbon, grid and balancing: one cost register, one gas model
    for step in ("cfd_renewable", "capacity_market", "carbon", "tnuos", "balancing"):
        for m in ("cash", "real"):
            for y in YEARS:
                assert abs(figs[f"bridge.{step}.{y}.{m}"]) < 0.01, (step, y, m)   # under a penny every year
            assert abs(figs[f"bridge.{step}.headline.{m}"]) < 0.23, (step, m)     # so under 23p in 23 years


def test_the_steps_that_differ_are_no1s_line_less_no2s(figs):
    run = bridge.no1_release(ROOT).run
    b24 = {x["id"]: x["national_gbp_m_nominal"] * 1e6 for x in [*run["bills"]["2024"]["netzero"], *run["bills"]["2024"]["gasonly"], run["bills"]["2024"]["nz1c"]]}
    gen24 = run["fleet"]["2024"]["gen_nz_charge"]["gbp_m"] * 1e6
    assert figs["bridge.energy_saving_schemes.2024.cash"] == pytest.approx(b24["NZ10"], abs=0.001)
    assert figs["bridge.power_before_carbon.2024.real"] == pytest.approx(
        b24["NZ1"] - b24["NZ1c"] - b24["GO1"] - b24["GO1k"] - gen24, abs=0.001)
    assert figs["bridge.generators_share.2024.cash"] == pytest.approx(gen24 - figs["generators_share.2024.cash"], abs=0.001)
    assert figs["bridge.ro.2024.cash"] == pytest.approx(b24["NZ2"] - figs["ro.2024.cash"], abs=0.001)
    assert figs["bridge.fit.2024.cash"] == pytest.approx(b24["NZ3"] - figs["fit.2024.cash"], abs=0.001)
    assert figs["bridge.ccl.2024.cash"] == pytest.approx(b24["NZ8"] - figs["ccl.2024.cash"], abs=0.001)
    assert figs["bridge.vat.2024.cash"] == pytest.approx(b24["NZ11"] - b24["GO7"] - figs["vat.2024.cash"], abs=0.001)
    # 2004 RO check
    nz2_04 = next(x["national_gbp_m_nominal"] * 1e6 for x in run["bills"]["2004"]["netzero"] if x["id"] == "NZ2")
    assert figs["bridge.ro.2004.real"] == pytest.approx(nz2_04 * 132.9 / 77.8 - figs["ro.2004.real"], abs=0.001)
    # what the policies saved in the price of power is the largest step, and it is a saving
    saved = figs["bridge.power_before_carbon.headline.real"]
    assert saved < 0 and all(abs(figs[f"bridge.{s}.headline.real"]) <= abs(saved) for s in STEPS)


def test_each_step_has_a_plain_label_and_says_which_report_it_comes_from(figs):
    for step in ["no2_money_paid", *STEPS, "no1_extra_cost"]:
        label = figs[f"bridge.{step}.label"]
        assert isinstance(label, str) and 10 < len(label) <= 120, step
        for word in ("counterfactual", "baseline", "the gap", "NZ", "GO", "Clock"):   # the series glossary; no codes
            assert word not in label, (step, label)
    assert figs["bridge.no2_money_paid.label"].startswith("Money paid")
    assert figs["bridge.no1_extra_cost.label"].startswith("Extra cost")
    for step in ("cfd_renewable", "capacity_market", "carbon", "tnuos", "balancing"):
        assert figs[f"bridge.{step}.kind"] == "same"
    for step in ("ro", "fit", "ccl", "vat", "generators_share", "sizewell_c"):
        assert figs[f"bridge.{step}.kind"] == "counted_differently"
    for step in ("energy_saving_schemes", "power_before_carbon"):
        assert figs[f"bridge.{step}.kind"] == "no1_only"
    assert figs["bridge.no1.version"] == "v4-s49"
    assert figs["bridge.no1.sha256"] == NO1_RUN_SHA256


NO1_RUN_SHA256 = "1a97654c08fb523084f5c9cde619308646e8be38a4e9f9bd872dc8dd66668d9f"   # No. 1's v4-s49 run file


def test_no1s_release_is_refused_if_it_is_not_the_pinned_file(tmp_path):
    import hashlib, shutil
    assert hashlib.sha256((ROOT / "reference/engine/v4-s49-run.json").read_bytes()).hexdigest() == NO1_RUN_SHA256
    (tmp_path / "reference/engine").mkdir(parents=True)
    shutil.copy(ROOT / "reference/model_pin.yaml", tmp_path / "reference/model_pin.yaml")
    (tmp_path / "reference/engine/v4-s49-run.json").write_text('{"gap": {}}')
    with pytest.raises(ValueError, match="not the pinned"):
        bridge.no1_release(tmp_path)


def test_the_figures_file_names_the_no1_release_it_read(tmp_path):
    import json
    from billpaid.__main__ import main
    out = tmp_path / "figures.json"
    assert main(["figures", "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    assert doc["meta"]["no1"] == {"model": "model-gas-counterfactual", "version": "v4-s49",
                                  "file": "reference/engine/v4-s49-run.json", "sha256": NO1_RUN_SHA256}
    gap24 = bridge.no1_release(ROOT).run["gap"]["2024"]["national_gbp_m_nominal"] * 1e6
    assert doc["figures"]["bridge.no1_extra_cost.2024.cash"] == pytest.approx(gap24, abs=1e-3)
