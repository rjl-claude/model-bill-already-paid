"""Version 1.8.0: power stations' share of the grid charge as Report No. 1's pinned release takes it off, printed by
key (the 78 keys tnuos.alternative.stations_share.* and tnuos.raw.stations_share.*): the whole share off the charge as
paid, the onshore network's share off the gas-led alternative's grid from 2010, each year's basis, and NESO's rule for
the four charging years that do not print the offshore local tariffs. Every value is read from the pinned run file's
`stations_share` block, never typed in the model; the tie test shows the printed share is the one the grid line
used."""
import pytest

from billpaid import bridge, figures
from billpaid import register as R
from billpaid.__main__ import ROOT

YEARS = range(2002, 2026)
ALT, RAW = "tnuos.alternative.stations_share", "tnuos.raw.stations_share"


@pytest.fixture(scope="module")
def figs():
    return figures.build(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


def test_there_are_78_new_keys_and_no_grid_year_basis_key(figs):
    new = [k for k in figs if k.startswith((ALT, RAW))]
    assert len(new) == 78
    assert not [k for k in figs if k.startswith("tnuos.") and k.endswith(".basis")
                and k.split(".")[1].isdigit()]          # the grid line's basis stays the line's own, "modelled"
    assert figs["tnuos.basis"] == "modelled"


def test_the_shares_by_hand(figs):
    # the measurement's calendar table (whole share; normal system's share), to the printed two decimals
    for y, whole, normal in ((2005, 0.27, 0.27), (2016, 0.1835, 0.1220), (2024, 0.2429, 0.1050), (2025, 0.2297, 0.0956)):
        assert figs[f"{RAW}.{y}"] == pytest.approx(whole, abs=5e-5), y
        assert figs[f"{ALT}.{y}"] == pytest.approx(normal, abs=5e-5), y
    estimated = {2010, 2011, 2012, 2018, 2019, 2020, 2021}
    for y in YEARS:
        assert figs[f"{ALT}.{y}.basis"] == ("estimated" if y in estimated else "measured"), y
    assert figs[f"{ALT}.estimated_years"] == "2010, 2011, 2012, 2018, 2019, 2020 and 2021"
    assert figs[f"{ALT}.estimated_charging_years"] == "2010/11, 2011/12, 2018/19 and 2020/21"
    assert figs[f"{ALT}.rule_ratio"] == 0.75
    assert "Typically 75% of offshore revenues are recovered from offshore local tariffs." in figs[f"{ALT}.rule"]
    assert round(figs[f"{ALT}.offshore_local_ratio.printed_min"], 2) == 0.73
    assert round(figs[f"{ALT}.offshore_local_ratio.printed_max"], 2) == 0.79


def test_the_keys_are_the_run_file_s_own(figs):
    s = bridge.no1_release(ROOT).run["stations_share"]
    for y in YEARS:
        assert figs[f"{ALT}.{y}"] == s["normal"]["cy"][str(y)]
        assert figs[f"{RAW}.{y}"] == s["whole"]["cy"][str(y)]
        assert figs[f"{ALT}.{y}.basis"] == s["basis"]["normal_cy"][str(y)]
    assert figs[f"{ALT}.rule"] == s["words"]["rule"]
    assert figs[f"{ALT}.rule_ratio"] == s["rule"]["ratio"]


def test_the_share_included_grid_less_the_printed_share_is_the_alternative_used_every_year(figs):
    ex, _ = R.engine_export(ROOT)
    road = R.road_from_engine(ROOT)["tnuos"]["years"]
    for y in YEARS:
        included = ex["grid"]["years"][str(y)]["central_gbp"]
        assert included * (1 - figs[f"{ALT}.{y}"]) == pytest.approx(road[y], rel=1e-9), y

