"""Version 1.8.0: power stations' share of the grid charge as Report No. 1's pinned release takes it off, printed by
key (the 102 keys tnuos.alternative.stations_share.*, tnuos.whole_charge.stations_share.* and
tnuos.raw.stations_share.*): the onshore network's share off the gas-led alternative's grid from 2010, Report No. 1's
whole share by the calendar rule beside it, the share this model takes off the charge as paid (the pinned register's
own row over the charge), each year's basis, and NESO's rule for the four charging years that do not print the
offshore local tariffs. Read from the pinned run file's `stations_share` block and the pinned register, never typed in
the model; the tie tests show each printed share is the one used."""
import pytest

from billpaid import bridge, figures
from billpaid import register as R
from billpaid.__main__ import ROOT

YEARS = range(2002, 2026)
ALT, RAW = "tnuos.alternative.stations_share", "tnuos.raw.stations_share"
WHOLE = "tnuos.whole_charge.stations_share"


@pytest.fixture(scope="module")
def figs():
    return figures.build(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


def test_there_are_102_new_keys_and_no_grid_year_basis_key(figs):
    new = [k for k in figs if k.startswith((ALT, RAW, WHOLE))]
    assert len(new) == 102
    assert not [k for k in figs if k.startswith("tnuos.") and k.endswith(".basis")
                and k.split(".")[1].isdigit()]          # the grid line's basis stays the line's own, "modelled"
    assert figs["tnuos.basis"] == "modelled"


def test_the_shares_by_hand(figs):
    # the measurement's calendar table (whole share; normal system's share), to the printed two decimals
    for y, whole, normal in ((2005, 0.27, 0.27), (2016, 0.1835, 0.1220), (2024, 0.2429, 0.1050), (2025, 0.2297, 0.0956)):
        assert figs[f"{WHOLE}.{y}"] == pytest.approx(whole, abs=5e-5), y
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
        assert figs[f"{WHOLE}.{y}"] == s["whole"]["cy"][str(y)]
        assert figs[f"{ALT}.{y}.basis"] == s["basis"]["normal_cy"][str(y)]
    assert figs[f"{ALT}.rule"] == s["words"]["rule"]
    assert figs[f"{ALT}.rule_ratio"] == s["rule"]["ratio"]


def test_the_share_included_grid_less_the_printed_share_is_the_alternative_used_every_year(figs):
    ex, _ = R.engine_export(ROOT)
    road = R.road_from_engine(ROOT)["tnuos"]["years"]
    for y in YEARS:
        included = ex["grid"]["years"][str(y)]["central_gbp"]
        assert included * (1 - figs[f"{ALT}.{y}"]) == pytest.approx(road[y], rel=1e-9), y



def test_the_share_off_the_charge_as_paid_is_the_register_s_own_row_over_the_charge(figs):
    """The charge as paid (tnuos.raw) is the register's TNUoS less its row rb.TNUOS.generators_share_out: the share
    printed is that row over the charge, every year, and the charge as paid is the charge times one less it."""
    reg = R.load_pinned(ROOT)["register"]
    whole, out = reg.series("TNUOS"), reg.adjustments("TNUOS", "rb")["rb.TNUOS.generators_share_out"]
    for y in YEARS:
        assert figs[f"{RAW}.{y}"] == pytest.approx(-out[y] / whole[y], rel=1e-12), y
    # 2021 by hand, from the register's rows: generators' share out -£673.5455m of the charge £3,199.25m
    assert figs[f"{RAW}.2021"] == pytest.approx(673.5455 / 3199.25, rel=1e-12)
    assert round(figs[f"{RAW}.2021"], 4) == 0.2105
    assert figs["tnuos.raw.2021.cash"] == pytest.approx(3199.25e6 * (1 - figs[f"{RAW}.2021"]), rel=1e-9)
    # up to about 0.28 points from Report No. 1's calendar-year whole share (2021: 20.77%)
    assert max(abs(figs[f"{RAW}.{y}"] - figs[f"{WHOLE}.{y}"]) for y in YEARS) == pytest.approx(0.0028, abs=5e-5)
