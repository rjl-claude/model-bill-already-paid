"""Version 1.8.0 (aios-harness#311; Richard, 29 Nov 2026, "a"): power stations' share of the grid charge taken off the
gas-led alternative's grid for the onshore network only from 2010, the four charging years that do not print the
offshore local tariffs estimated by NESO's own rule, read from Report No. 1's release v4-s47.

Against the frozen 1.7.0 figures file (tag v1.7.0) and the paper's 1.6.3 (tag v1.6.3), with no family excused: only
what tests/v1_8_0.py names may differ, each key the measurement moved to its value there (the fingerprinted fixture),
the release's name and fingerprint to the pin's, the three 2025 sources to their words, the 311 new keys by exact name
(102 on power stations' share, 209 on the generators' share line's named input)."""
import copy
import json
import subprocess
import tomllib

import pytest
import yaml

from billpaid import bridge, figures
from billpaid.__main__ import ROOT
from tests import v1_8_0

RELEASE = "v4-s47"


def _tag(tag):
    if not (ROOT / ".git").exists():
        pytest.skip("no .git directory")
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", f"refs/tags/{tag}:results/figures.json"],
                                     capture_output=True, check=True).stdout)


@pytest.fixture(scope="module")
def doc():
    """Historical tag lock: version 1.8.0's committed figures file at tag v1.8.0."""
    return _tag("v1.8.0")


@pytest.fixture(scope="module")
def v170():
    return _tag("v1.7.0")


@pytest.fixture(scope="module")
def v163():
    return _tag("v1.6.3")


def _pin():
    if not (ROOT / ".git").exists():
        pytest.skip("no .git directory")
    mp = yaml.safe_load(subprocess.run(["git", "-C", str(ROOT), "show", "refs/tags/v1.8.0:reference/model_pin.yaml"],
                                       capture_output=True, check=True).stdout)
    assert mp["engine_version"] == RELEASE
    return {"bridge.no1.version": RELEASE, "bridge.no1.sha256": mp["run_sha256"]}


SOURCES = {
    "carbon.2025.source": (f"Report No. 1's release {RELEASE}, carbon in the wholesale price 2025; provisional there "
                           "(CPS and UK ETS auction receipts not yet final)"),
    "tnuos.2025.source": ("NESO final TNUoS reports 2024-25 and 2025-26 (shared cost register v4-s43), above the "
                          f"gas-led alternative of Report No. 1's release {RELEASE}"),
    "generators_share.2025.source": (
        f"The shared cost register's TNUoS and BSUoS 2025 and Report No. 1's release {RELEASE} (the gas-led "
        "alternative), times the share of 2025's output with no subsidy (DUKES 2026 Table 6.2, LCCC; Feed-in "
        "Tariff output for April to December 2025 carried from Ofgem's 2024-25 report, the 2025-26 one not yet "
        "published)"),
}


def test_the_version_is_1_8_0_and_the_figures_file_says_so(doc):
    assert doc["meta"]["version"] == "1.8.0"


def test_only_what_1_8_0_names_differs_from_1_7_0(doc, v170):
    assert v1_8_0.faults(doc["figures"], v170["figures"], _pin(), SOURCES) == []


def test_1_6_3_and_1_7_0_hold_the_same_figures_so_the_same_holds_against_the_paper_s_1_6_3(doc, v163, v170):
    assert v163["figures"] == v170["figures"]
    assert v1_8_0.faults(doc["figures"], v163["figures"], _pin(), SOURCES) == []


def test_the_meta_differs_from_1_7_0_s_only_where_1_8_0_names_it(doc, v170):
    new, old = doc["meta"], v170["meta"]
    assert sorted(k for k in new if new[k] != old.get(k)) == ["keys", "no1", "version"]
    assert set(new) == set(old)
    assert new["no1"] == {"model": "model-gas-counterfactual", "version": RELEASE,
                          "file": f"reference/engine/{RELEASE}-run.json", "sha256": _pin()["bridge.no1.sha256"]}
    added = set(new["keys"]) - set(old["keys"])
    assert all(old["keys"][k] == new["keys"][k] for k in old["keys"])
    assert added == {"tnuos.alternative.stations_share.<year>", "tnuos.alternative.stations_share.<year>.basis",
                     "tnuos.raw.stations_share.<year>", "tnuos.whole_charge.stations_share.<year>",
                     "tnuos.alternative.stations_share.estimated_years",
                     "tnuos.alternative.stations_share.estimated_charging_years",
                     "tnuos.alternative.stations_share.rule_ratio", "tnuos.alternative.stations_share.rule",
                     "tnuos.alternative.stations_share.offshore_local_ratio.printed_min",
                     "tnuos.alternative.stations_share.offshore_local_ratio.printed_max",
                     "generators_share.offshore_local.<year>.<m>", "generators_share.offshore_local.headline.<m>",
                     "generators_share.offshore_local.unsubsidised.<year>.<m>",
                     "generators_share.offshore_local.unsubsidised.headline.<m>",
                     "option.with_offshore_local.generators_share.<year>.<m>",
                     "option.with_offshore_local.generators_share.headline.<m>",
                     "option.with_offshore_local.generators_share.range.<bound>.headline.<m>",
                     "option.with_offshore_local.vat.<year>.<m>", "option.with_offshore_local.vat.headline.<m>",
                     "option.with_offshore_local.headline.<m>",
                     "option.with_offshore_local.per_household.year_by_year.headline.real",
                     "option.with_offshore_local.bridge.generators_share.headline.<m>"}


# Planted: each must be refused.
def _planted(doc, change):
    figs = copy.deepcopy(doc["figures"])
    change(figs)
    return figs


def test_planted_an_unlisted_key_moved_is_refused(doc, v170):
    figs = _planted(doc, lambda f: f.__setitem__("ro.2016.cash", f["ro.2016.cash"] + 1.0))
    assert v1_8_0.faults(figs, v170["figures"], _pin(), SOURCES) == ["unlisted ro.2016.cash"]


def test_planted_a_listed_key_left_at_1_7_0_s_value_is_refused(doc, v170):
    figs = _planted(doc, lambda f: f.__setitem__("tnuos.headline.real", v170["figures"]["tnuos.headline.real"]))
    assert v1_8_0.faults(figs, v170["figures"], _pin(), SOURCES) == ["listed tnuos.headline.real"]


def test_planted_an_unlisted_new_key_is_refused(doc, v170):
    figs = _planted(doc, lambda f: f.__setitem__("tnuos.alternative.stations_share.2026", 0.1))
    assert v1_8_0.faults(figs, v170["figures"], _pin(), SOURCES) == ["new tnuos.alternative.stations_share.2026"]


def test_planted_a_missing_key_is_refused(doc, v170):
    figs = _planted(doc, lambda f: f.pop("vat.2016.cash"))
    # re-typed on purpose (decision 0297): vat.2016.cash is now held to the ruling's measured value ("ruled"); it was
    # ["listed vat.2016.cash", "missing vat.2016.cash"]
    assert v1_8_0.faults(figs, v170["figures"], _pin(), SOURCES) == ["ruled vat.2016.cash", "missing vat.2016.cash"]


def test_planted_the_input_left_at_in_is_refused(v170):
    """d4a2a9b5's figures file is this build with the revenue from offshore local tariffs left in the line."""
    if not (ROOT / ".git").exists():
        pytest.skip("no .git directory")
    at_in = json.loads(subprocess.run(["git", "-C", str(ROOT), "show", "d4a2a9b5:results/figures.json"],
                                      capture_output=True, check=True).stdout)["figures"]
    at_in = {k: v for k, v in at_in.items() if not k.startswith("option.no_offshore_local.")
             and not k.startswith("generators_share.offshore_local.in_line.")}
    faults = v1_8_0.faults(at_in, v170["figures"], _pin(), SOURCES, require_new=False)
    assert "ruled generators_share.headline.real" in faults and "ruled all.headline.real" in faults
    assert all(f.startswith("ruled ") for f in faults)


# The ruling on the line's named input (decision 0297): what moves, held to what d4a2a9b5 measured.
def test_the_input_in_force_is_out():
    from billpaid import generators_share as gs
    assert gs.offshore_local_setting(ROOT) == "out"


def test_the_reading_with_the_tariffs_in_is_d4a2a9b5_s_line_exactly(doc):
    """The option keys are the line as d4a2a9b5 had it in force: the same model at the other value."""
    f, before = doc["figures"], v1_8_0.ruled()["before"]
    w = "option.with_offshore_local."
    named = [k for k in f if k.startswith(w)]
    assert len(named) == 109
    for k in named:
        own = k.removeprefix(w)
        assert f[k] == before[f"all.{own}" if own in ("headline.cash", "headline.real") else own], k


def test_the_keys_the_ruling_moves_with_no_option_key_are_sums_of_keys(doc):
    """Each RULED key no option held, from d4a2a9b5's value (`before`) and this build's keys: the line's change D
    and the VAT's V each year (both held to d4a2a9b5's option by `faults`)."""
    import math
    n, b = doc["figures"], v1_8_0.ruled()["before"]
    rate = n["vat.rate"]
    D = lambda y, m: n[f"generators_share.{y}.{m}"] - b[f"generators_share.{y}.{m}"]  # noqa: E731
    V = lambda y, m: n[f"vat.{y}.{m}"] - b[f"vat.{y}.{m}"]  # noqa: E731
    seen = set()

    def at(k, want, rel=1e-9):
        seen.add(k)
        assert math.isclose(n[k], want, rel_tol=rel, abs_tol=1e-6), (k, n[k], want)

    measured = set(v1_8_0.ruled()["measured"])
    for y in range(2010, 2026):
        for m in ("cash", "real"):
            at(f"generators_share.tnuos.{y}.{m}",       # the grid part less the revenue from offshore local tariffs
               b[f"generators_share.tnuos.{y}.{m}"] - n[f"generators_share.offshore_local.{y}.{m}"])
            share = n[f"generators_share.tnuos.{y}.cash"] + n[f"generators_share.bsuos.{y}.cash"]
            factor = n[f"generators_share.{y}.real"] / n[f"generators_share.{y}.cash"]
            for e in ("low", "high"):                   # the range: the share above the alternative at each end
                c = share * n[f"generators_share.unsubsidised_share.{y}.{e}"]
                at(f"generators_share.range.{e}.{y}.{m}", c if m == "cash" else c * factor)
            for k in ("all", "indirect"):
                at(f"{k}.{y}.{m}", b[f"{k}.{y}.{m}"] + D(y, m) + V(y, m))
            if y <= 2024:                               # the bridge: money paid up, the line's and VAT's steps down
                at(f"bridge.no2_money_paid.{y}.{m}", b[f"bridge.no2_money_paid.{y}.{m}"] + D(y, m) + V(y, m))
                at(f"bridge.generators_share.{y}.{m}", b[f"bridge.generators_share.{y}.{m}"] - D(y, m))
                at(f"bridge.vat.{y}.{m}", b[f"bridge.vat.{y}.{m}"] - V(y, m))
        hh = n[f"households.gb.{y}"]                    # the line and its VAT are Great Britain's
        at(f"per_household.{y}.real", b[f"per_household.{y}.real"] + (D(y, "real") + V(y, "real")) / hh)
        # households' share of the line is the VAT's change over the rate: households pay that and the VAT
        own = V(y, "real") / rate + V(y, "real")
        at(f"own_bills.per_household.{y}.real", b[f"own_bills.per_household.{y}.real"] + own / hh)
        at(f"who_paid.households.{y}.real", b[f"who_paid.households.{y}.real"] + own)
        at(f"who_paid.businesses.{y}.real", b[f"who_paid.businesses.{y}.real"] + D(y, "real") - V(y, "real") / rate)
        at(f"share_of_bill.{y}", n[f"all.{y}.real"] / n[f"bill.{y}.real"])
    years = range(2002, 2025)
    for m in ("cash", "real"):
        T = math.fsum(D(y, m) + V(y, m) for y in years)
        for k in ("indirect.headline", "range.low.headline", "range.high.headline", "carbon.pass_through.headline.low",
                  "carbon.pass_through.headline.high", "bridge.no2_money_paid.headline",
                  "option.no_grid_balancing.less_than_headline",
                  *(f"option.{o}.headline" for o in ("carbon_tax_only", "ccl_above_2001", "cm_whole_levy",
                                                     "energy_saving_schemes", "grid_whole", "no_carbon", "no_ccl"))):
            at(f"{k}.{m}", b[f"{k}.{m}"] + T)
        at(f"generators_share.tnuos.headline.{m}", math.fsum(n[f"generators_share.tnuos.{y}.{m}"] for y in years))
        at(f"all.headline.estimated.{m}", b[f"all.headline.estimated.{m}"] + math.fsum(D(y, m) for y in years))
        at(f"all.headline.modelled.{m}", b[f"all.headline.modelled.{m}"] + math.fsum(V(y, m) for y in years))
        at(f"all.2025.estimated.{m}", b[f"all.2025.estimated.{m}"] + D(2025, m))
        at(f"all.2025.modelled.{m}", b[f"all.2025.modelled.{m}"] + V(2025, m))
        at(f"bridge.vat.headline.{m}", b[f"bridge.vat.headline.{m}"] - math.fsum(V(y, m) for y in years))
    at("per_household.2024", b["per_household.2024"] + (D(2024, "real") + V(2024, "real")) / n["households"])
    at("per_household.headline", b["per_household.headline"]
       + math.fsum(D(y, "real") + V(y, "real") for y in years) / n["households"])
    at("own_bills.per_household.headline.real", math.fsum(n[f"own_bills.per_household.{y}.real"] for y in years))
    at("who_paid.households.headline.real", math.fsum(n[f"who_paid.households.{y}.real"] for y in years))
    at("who_paid.businesses.headline.real", math.fsum(n[f"who_paid.businesses.{y}.real"] for y in years))
    at("who_paid.households.headline.share", n["who_paid.households.headline.real"] / n["all.headline.real"])
    at("share_of_bill.headline", n["all.headline.real"] / n["bill.headline.real"])
    # every RULED key is held: by its option value (faults) or here
    assert v1_8_0.RULED - measured == seen - measured == seen, sorted(v1_8_0.RULED - measured - seen)[:5]


def test_three_ruled_keys_by_hand(doc):
    """Worked by hand from d4a2a9b5's committed figures file (the line with the tariffs in) and the run file's cells:
    - the grid part, 2024: £781,620,219.586 less the offshore local tariffs £670,169,653.169 (0.25 x 599.1321529 +
      0.75 x 693.8488199, £m, Report No. 1's run file) = £111,450,566.417;
    - all lines, 2016, cash: £10,991,568,759.338, with the line £439,023,118.680 -> £284,281,638.727 (the hand values
      of tests/test_offshore_local.py) and VAT on households' share 0.3700462108 of the change: 10,991,568,759.338 -
      154,741,479.954 x 1.0185023 = £10,833,964,204.47;
    - per household, 2024, 2024 prices: £776.3846, the line £477,038,198.810 -> £68,020,473.536 and its VAT (share
      0.3654337567) over Great Britain's 27,867,000 households: 776.3846230 - 409,017,725.274 x 1.0182716878 /
      27,867,000 = £761.4389."""
    f = doc["figures"]
    assert f["generators_share.tnuos.2024.cash"] == pytest.approx(111_450_566.417, abs=0.01)
    assert f["all.2016.cash"] == pytest.approx(10_833_964_204.47, abs=0.05)
    assert f["per_household.2024.real"] == pytest.approx(761.4389, abs=5e-5)


# The figures docs/figures.md types, each from its key (lessons: a typed figure goes stale unless a test holds it).
def _bn(v):
    return f"£{v / 1e9:,.2f}bn"


def _bn1(v):
    return f"£{v / 1e9:,.1f}bn"


def _m(v):
    return f"£{v / 1e6:,.1f}m"


def _money(v):
    return f"£{v:,.0f}"


_T = ("generators_share.tnuos.headline", "generators_share.bsuos.headline")
DOC_FIGURES = [  # (key, keys added up, or a function of the figures; format; the words around it in docs/figures.md)
    # re-typed on purpose (decision 0297, offshore wind farms' own cable charges out of the line): each was the line's
    # figure with them in (£6.39bn, £7.79bn, grid part £5.39bn, £6.50bn, range £7.21bn-£8.04bn, £5.88bn-£6.60bn,
    # £257.9bn, £209.3bn, £9,562, £3,414, 2025 £518.3m; against Report No. 1 £10.96bn exactly, the line £7.79bn, the
    # subsidised part £3.17bn, £2.71bn; the sizes £257.9bn, £7.8bn, £499.1m, £24.15bn)
    ("generators_share.headline.cash", _bn, "**The total, 2002-2024** (1.8.0): {}"),
    ("generators_share.headline.real", _bn, "cash, {} in 2024 prices (`generators_share.headline.<m>`)"),
    ("generators_share.tnuos.headline.cash", _bn, "Grid part {} cash"),
    ("generators_share.tnuos.headline.real", _bn, "Grid part £1.49bn cash, {} in 2024 prices"),
    ("generators_share.bsuos.headline.cash", _bn, "balancing part {} cash"),
    ("generators_share.bsuos.headline.real", _bn, "balancing part £3.71bn cash, {} in 2024 prices"),
    ("generators_share.range.low.headline.real", _bn, "Range {} to"),
    ("generators_share.range.high.headline.real", _bn, "to {} in 2024 prices (£3.45bn"),
    ("generators_share.range.low.headline.cash", _bn, "in 2024 prices ({} to"),
    ("generators_share.range.high.headline.cash", _bn, "to {} cash). The headline"),
    ("all.headline.real", _bn1, "The headline is {} in 2024 prices (1.5.0"),
    ("all.headline.cash", _bn1, "and {} cash (1.5.0"),
    ("per_household.year_by_year.headline.real", _money, "year by year, {} (1.5.0"),
    ("own_bills.per_household.headline.real", _money, "own bills {} (1.5.0"),
    ("generators_share.2025.cash", _m, "2025 (provisional): {} cash. (These"),
    # against Report No. 1: its own figure is the share above the alternative with the tariffs in
    (lambda f: f["generators_share.tnuos.headline.real"] + f["generators_share.bsuos.headline.real"]
     + f["generators_share.offshore_local.headline.real"], _bn,
     "the net-zero part of the generators' share is {} in 2024 prices"),
    (lambda f: f["generators_share.tnuos.headline.cash"] + f["generators_share.bsuos.headline.cash"]
     + f["generators_share.offshore_local.headline.cash"], _bn, "in 2024 prices ({} cash). It holds"),
    ("generators_share.offshore_local.headline.real", _bn, "offshore local tariffs, {} in 2024 prices"),
    ("generators_share.offshore_local.headline.cash", _bn, "in 2024 prices ({} cash), which this line"),
    (tuple(f"{k}.real" for k in _T), _bn, "the line counts is {} in 2024 prices"),
    (tuple(f"{k}.cash" for k in _T), _bn, "in 2024 prices ({} cash), Report No. 1's figure less"),
    ("generators_share.headline.real", _bn, "The line is {}. The gap"),
    ("bridge.generators_share.headline.real", _bn, "The gap to Report No. 1, {} in 2024 prices"),
    ("bridge.generators_share.headline.cash", _bn, "in 2024 prices ({} cash), is that revenue"),
    (lambda f: sum(f[f"{k}.real"] for k in _T) - f["generators_share.headline.real"], _bn,
     "stations with a subsidy, {} in 2024 prices"),
    (lambda f: sum(f[f"{k}.cash"] for k in _T) - f["generators_share.headline.cash"], _bn,
     "in 2024 prices ({} cash), which the line leaves out"),
    ("tnuos.2025.cash", _m, "| `tnuos` | {} |"),
    ("tnuos.raw.2025.cash", _m, "generators' share, {} (`tnuos.raw.2025`)"),
    ("tnuos.alternative.2025.cash", _m, "alternative's {} (`tnuos.alternative.2025`"),
    ("all.headline.real", _bn1, "the headline £258.6bn to {}"),
    ("tnuos.headline.real", _bn1, "the grid line £14.6bn to {} (`tnuos.headline.real`)"),
    ("generators_share.headline.real", _bn1, "the generators' share £6.1bn to {} (with"),
    ("option.with_offshore_local.generators_share.headline.real", _bn1, "kept in, it would be {}); Report"),
    ("bridge.no1_extra_cost.headline.real", _bn1, "end stays {} to a tenth"),
    ("tnuos.2025.real", _m, "the grid line £1,802.8m to {}, the"),
    ("generators_share.2025.real", _m, "the generators' share £313.4m to {}, all"),
    ("all.2025.real", _bn, "all lines £24.28bn to {}."),
]


def test_every_figure_the_docs_type_is_its_key(doc):
    docs = (ROOT / "docs/figures.md").read_text()
    f = doc["figures"]
    for keys, fmt, words in DOC_FIGURES:
        value = (keys(f) if callable(keys) else sum(f[k] for k in keys) if isinstance(keys, tuple) else f[keys])
        assert words.format(fmt(value)) in docs, (keys, words.format(fmt(value)))


def test_the_docs_tables_are_the_keys(doc):
    """The generators' share table ("Version 1.6.2", the current account of the line) and the bridge's headline
    walk, row by row from the keys."""
    docs = (ROOT / "docs/figures.md").read_text()
    f = doc["figures"]
    for y in range(2002, 2026):
        g = lambda k: f[k] / 1e6   # noqa: E731
        u = [f[f"generators_share.unsubsidised_share.{y}.{e}"] for e in ("low", "central", "high")]
        row = (f"| {y}{' (provisional)' if y == 2025 else ''} | {g(f'generators_share.tnuos.{y}.cash'):.1f} | "
               f"{g(f'generators_share.bsuos.{y}.cash'):.1f} | {u[0]:.3f} / {u[1]:.3f} / {u[2]:.3f} | "
               f"{g(f'generators_share.{y}.cash'):.1f} | {g(f'generators_share.range.low.{y}.real'):.1f} / "
               f"{g(f'generators_share.{y}.real'):.1f} / {g(f'generators_share.range.high.{y}.real'):.1f} |")
        assert row.replace("| -0.0 ", "| 0.0 ") in docs, row
    for step in ("no2_money_paid", "ro", "fit", "ccl", "vat", "generators_share", "energy_saving_schemes",
                 "power_before_carbon", "no1_extra_cost"):
        cash, real = (f"{f[f'bridge.{step}.headline.{m}'] / 1e9:.1f}".replace("-", "−") for m in ("cash", "real"))
        assert f"| `{step}` | {cash} | {real} |" in docs, step
    alike = [f[f"bridge.{s}.headline.{m}"] for s in ("cfd_renewable", "capacity_market", "carbon", "tnuos", "balancing")
             for m in ("cash", "real")]
    assert all(abs(v) < 0.05e9 for v in alike) and "| the five lines counted alike | 0.0 | 0.0 |" in docs
