"""Version 1.6.0 (report-series ADR 0264; Richard, 19 Nov 2026): the part of the generators' share of grid (TNUoS) and
balancing (BSUoS) charges not paid out of subsidy, above the gas-led alternative, labelled estimated.

Expected values come from outside this model's code: Report No. 1's own figure for the net-zero part of the
generators' share (its pinned run file, `fleet.<year>.gen_nz_charge`), the publishers' printed figures (DUKES 6.2,
Ofgem's FIT reports, read by hand on 19 Nov 2026), and 1.5.0's frozen figures file."""
import math

import pytest

from billpaid import bridge, figures, generators_share as gs
from billpaid.__main__ import ROOT

YEARS = range(2002, 2026)


@pytest.fixture(scope="module")
def no1():
    return bridge.no1_release(ROOT).run


@pytest.fixture(scope="module")
def charges():
    doc, _, _ = figures.elexon_record.apply(figures.frozen_results(ROOT), ROOT, figures.LAST_CLOSED_YEAR)
    return gs.charges(doc, ROOT)


def test_the_grid_share_above_the_alternative_is_report_no_1s_own_figure_less_the_offshore_local_tariffs(charges, no1):
    """1.9.0 (M2A-03): aligned with v4-s48 gen_nz_charge='bsuos_only', central generator TNUoS is 0.0;
    tnuos_gen_share='onshore_only' holds onshore TNUoS (offshore local tariffs out) and 'in' holds all TNUoS."""
    doc, _, _ = figures.elexon_record.apply(figures.frozen_results(ROOT), ROOT, figures.LAST_CLOSED_YEAR)
    kept_in = gs.charges(doc, ROOT, "in", "in")
    onshore = gs.charges(doc, ROOT, "out", "onshore_only")
    for y in YEARS:
        assert charges[y]["tnuos"] == 0.0, y
        assert no1["fleet"][str(y)]["gen_nz_charge"]["tnuos_gbp_m"] == 0.0, y
        assert math.isclose(onshore[y]["tnuos"], kept_in[y]["tnuos"] - charges[y]["offshore_local"], abs_tol=1.0), y
        assert math.isclose(charges[y]["onshore_tnuos"], onshore[y]["tnuos"], abs_tol=1.0), y


def test_the_balancing_share_is_the_whole_charges_share_above_the_alternative(charges, no1):
    """1.6.1 (the coordinator's ruling of 19 Nov 2026 on 1.6.0's judgement 6, under ADR 0264): the generators' share
    of the whole BSUoS charge above the alternative, switch-off payments and turn-up included, since the model's
    balancing lines take that share off and count it nowhere else. It is No. 1's figure, to a pound, every year.
    The share is nil from April 2023 (CMP308), so 2024 and 2025 are nil."""
    for y in YEARS:
        assert math.isclose(charges[y]["bsuos"], no1["fleet"][str(y)]["gen_nz_charge"]["bsuos_gbp_m"] * 1e6,
                            abs_tol=1.0), y
    assert abs(charges[2024]["bsuos"]) < 1.0 and abs(charges[2025]["bsuos"]) < 1.0   # nil, to float noise


def test_balancing_is_now_counted_whole_less_only_the_subsidised_stations_part(figs, no1):
    """The three balancing lines (switch-off, turn-up, BSUoS) plus the new line's balancing part equal the whole BSUoS
    charge above the alternative with the generators' share in, less the subsidised stations' part of that share,
    every year 2002-2024. Whole charge: the register's BSUOS series; the alternative: No. 1's Clock export; the
    share: No. 1's own figure."""
    from billpaid import register as R
    whole = R.load_pinned(ROOT)["register"].series("BSUOS")
    ex, _ = R.engine_export(ROOT)
    for y in range(2002, 2025):
        share = no1["fleet"][str(y)]["gen_nz_charge"]["bsuos_gbp_m"] * 1e6
        u = figs[f"generators_share.unsubsidised_share.{y}.central"]
        three = sum(figs.get(f"{line}.{y}.cash", 0.0) for line in ("constraints", "constraint_turnup", "bsuos"))
        expect = whole[y] * 1e6 - ex["balancing"]["years"][str(y)]["central_gbp"] - (1 - u) * share
        assert math.isclose(three + u * figs[f"generators_share.bsuos.{y}.cash"], expect, abs_tol=1.0), y


def test_the_grid_part_is_zero_in_central_and_options_hold_tnuos_sensitivities(figs):
    """1.9.0 (M2A-03): aligned with v4-s48 gen_nz_charge='bsuos_only', central generator TNUoS is 0.0 every year;
    the onshore-only and offshore-local sensitivities remain exported as option keys."""
    for y in YEARS:
        for m in ("cash", "real"):
            assert figs[f"generators_share.tnuos.{y}.{m}"] == 0.0, (y, m)
    for m in ("cash", "real"):
        assert figs[f"option.with_onshore_tnuos_gen_share.headline.{m}"] > figs[f"all.headline.{m}"]
        assert (figs[f"option.with_offshore_local.headline.{m}"]
                > figs[f"option.with_onshore_tnuos_gen_share.headline.{m}"])


@pytest.fixture(scope="module")
def output():
    return gs.generation(figures.frozen_results(ROOT), ROOT)


def test_the_output_series_are_the_publishers_printed_figures_scaled_to_gb(output):
    """DUKES 2026 Table 6.2 (GWh, UK) scaled to GB by the GB share of UK electricity (M2A-03), while FIT and CfD
    are already GB-only. FIT by calendar year: a quarter of the FIT year ending in it and three quarters of the one
    starting in it (2024: 8,340 and 7,970 GWh, Ofgem SY14 and SY15). CfD: LCCC's daily generation, 31.14 TWh in 2024."""
    from billpaid import outline_sources as osrc
    g = output
    gb_share = osrc.gb_consumption_share(ROOT)
    assert g[2024]["ro"] == pytest.approx(72260.35 * gb_share[2024])
    assert g[2024]["renewables"] == pytest.approx(144484.73 * gb_share[2024])
    assert g[2024]["total"] == pytest.approx(286027.5332 * gb_share[2024])
    assert g[2002]["ro"] == pytest.approx(5755.11 * gb_share[2002])
    assert g[2002]["total"] == pytest.approx(387245 * gb_share[2002])
    assert g[2002]["renewables"] == pytest.approx(11126.81 * gb_share[2002])
    assert g[2024]["fit"] == pytest.approx(0.25 * 8340 + 0.75 * 7970)
    assert g[2010]["fit"] == pytest.approx(0.75 * 68.5594) and g[2009]["fit"] == 0.0
    assert g[2025]["fit"] == pytest.approx(7970)   # FIT year 2025-26 not yet reported: SY15 carried forward
    assert round(g[2024]["cfd"] / 1e3, 2) == 31.14 and g[2015]["cfd"] == 0.0


def test_each_fit_figure_is_in_its_saved_report():
    import re
    for y, row in gs.fit_generation(ROOT).items():
        text = re.sub(r"\s+", " ", gs.pdf_text(ROOT, row["source"]))
        assert row["quote"] in text, (y, row["source"])


def test_the_unsubsidised_share_of_output(output):
    """1 - (RO-eligible_GB + CfD + FIT) / total_GB (central); every GB renewable station subsidised (low);
    FIT left out (high)."""
    u = gs.unsubsidised_share(output)
    g24 = output[2024]
    assert u[2024]["central"] == pytest.approx(1 - (g24["ro"] + g24["cfd"] + g24["fit"]) / g24["total"])
    assert u[2024]["low"] == pytest.approx(1 - g24["renewables"] / g24["total"])
    assert u[2024]["high"] == pytest.approx(1 - (g24["ro"] + g24["cfd"]) / g24["total"])
    assert round(u[2002]["central"], 3) == 0.985
    for y in YEARS:
        assert 0 < u[y]["low"] <= u[y]["central"] <= u[y]["high"] < 1, y


@pytest.fixture(scope="module")
def figs():
    return figures.build(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


def test_the_line_is_the_share_above_the_alternative_times_the_unsubsidised_share(figs, no1):
    """1.9.0 (M2A-03): aligned with v4-s48 bsuos_only, each year's line is No. 1's generator BSUoS share above the
    alternative times the GB unsubsidised share of output. Nil in 2024 and 2025 (CMP308). An indirect line, labelled
    estimated, low confidence."""
    for y in YEARS:
        bsuos_no1 = no1["fleet"][str(y)]["gen_nz_charge"]["bsuos_gbp_m"] * 1e6
        u = figs[f"generators_share.unsubsidised_share.{y}.central"]
        assert figs[f"generators_share.{y}.cash"] == pytest.approx(bsuos_no1 * u, rel=1e-6, abs=1.0), y
    assert abs(figs["generators_share.2024.cash"]) < 1.0
    assert abs(figs["generators_share.2025.cash"]) < 1.0
    assert (figs["generators_share.basis"], figs["generators_share.layer"],
            figs["generators_share.confidence"]) == ("estimated", "indirect", "low")
    for y in YEARS:
        assert f"generators_share.{y}.real" in figs and f"generators_share.{y}.cash" in figs
    assert figs["generators_share.2025.source"]


def test_option_no_generators_share_removes_the_line_and_its_vat(figs):
    """The counting option without the generators' share removes the line and 5% of households' share of it."""
    for m in ("cash", "real"):
        removed = sum(figs[f"generators_share.{y}.{m}"] * (1 + 0.05 * figs[f"vat.domestic_share.{y}"])
                      for y in range(2002, 2025))
        assert figs[f"option.no_generators_share.headline.{m}"] == pytest.approx(
            figs[f"all.headline.{m}"] - removed, rel=1e-12, abs=1e-3), m


def test_the_line_has_its_range_and_its_parts(figs, no1, output):
    """Each year at the low and high unsubsidised share, the headline at each end, and the parts."""
    bs16 = no1["fleet"]["2016"]["gen_nz_charge"]["bsuos_gbp_m"] * 1e6
    assert figs["generators_share.bsuos.2016.cash"] == pytest.approx(bs16, abs=1.0)
    assert figs["generators_share.tnuos.2024.cash"] == 0.0
    assert figs["generators_share.range.low.2016.cash"] == pytest.approx(
        bs16 * figs["generators_share.unsubsidised_share.2016.low"], rel=1e-6)
    assert figs["generators_share.range.high.2016.cash"] == pytest.approx(
        bs16 * figs["generators_share.unsubsidised_share.2016.high"], rel=1e-6)
    assert figs["generators_share.generation.ro.2024"] == pytest.approx(output[2024]["ro"])
    assert figs["generators_share.range.years"] == ",".join(str(y) for y in YEARS)
    assert "subsidised" in figs["generators_share.range.method"]
    for m in ("cash", "real"):
        assert (figs[f"generators_share.range.low.headline.{m}"] < figs[f"generators_share.headline.{m}"]
                < figs[f"generators_share.range.high.headline.{m}"])
        assert figs[f"generators_share.tnuos.headline.{m}"] + figs[f"generators_share.bsuos.headline.{m}"] > \
            figs[f"generators_share.headline.{m}"]
    assert "generators_share" in figs["range.lines"].split(",")
    # the headline's estimated part holds the line
    assert figs["all.headline.estimated.cash"] > figs["generators_share.headline.cash"]


def test_every_key_matches_one_template(figs):
    import re
    pats = [re.compile(figures.template_regex(t)) for t in figures.KEYS]
    for k in figs:
        assert sum(bool(p.fullmatch(k)) for p in pats) == 1, k
