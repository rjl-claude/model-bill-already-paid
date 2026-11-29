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
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", f"refs/tags/{tag}:results/figures.json"],
                                     capture_output=True, check=True).stdout)


@pytest.fixture(scope="module")
def doc():
    return figures.document(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


@pytest.fixture(scope="module")
def v170():
    return _tag("v1.7.0")


@pytest.fixture(scope="module")
def v163():
    return _tag("v1.6.3")


def _pin():
    mp = yaml.safe_load((ROOT / "reference/model_pin.yaml").read_text())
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
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == "1.8.0"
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
                     "generators_share.offshore_local.in_line.<year>.<m>",
                     "generators_share.offshore_local.in_line.headline.<m>",
                     "option.no_offshore_local.generators_share.<year>.<m>",
                     "option.no_offshore_local.generators_share.headline.<m>",
                     "option.no_offshore_local.generators_share.range.<bound>.headline.<m>",
                     "option.no_offshore_local.vat.<year>.<m>", "option.no_offshore_local.vat.headline.<m>",
                     "option.no_offshore_local.headline.<m>",
                     "option.no_offshore_local.per_household.year_by_year.headline.real",
                     "option.no_offshore_local.bridge.generators_share.headline.<m>"}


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
    assert v1_8_0.faults(figs, v170["figures"], _pin(), SOURCES) == ["listed vat.2016.cash", "missing vat.2016.cash"]


# The figures docs/figures.md types, each from its key (lessons: a typed figure goes stale unless a test holds it).
def _bn(v):
    return f"£{v / 1e9:,.2f}bn"


def _bn1(v):
    return f"£{v / 1e9:,.1f}bn"


def _m(v):
    return f"£{v / 1e6:,.1f}m"


def _money(v):
    return f"£{v:,.0f}"


DOC_FIGURES = [  # (key or keys added up, format, the words around it in docs/figures.md)
    ("generators_share.headline.cash", _bn, "**The total, 2002-2024** (1.8.0): {}"),
    ("generators_share.headline.real", _bn, "cash, {} in 2024 prices (`generators_share.headline.<m>`)"),
    ("generators_share.tnuos.headline.cash", _bn, "Grid part {} cash"),
    ("generators_share.tnuos.headline.real", _bn, "Grid part £5.39bn cash, {} in 2024 prices"),
    ("generators_share.bsuos.headline.cash", _bn, "balancing part {} cash"),
    ("generators_share.bsuos.headline.real", _bn, "balancing part £3.71bn cash, {} in 2024 prices"),
    ("generators_share.range.low.headline.real", _bn, "Range {} to"),
    ("generators_share.range.high.headline.real", _bn, "to {} in 2024 prices (£5.88bn"),
    ("generators_share.range.low.headline.cash", _bn, "in 2024 prices ({} to"),
    ("generators_share.range.high.headline.cash", _bn, "to {} cash). The headline"),
    ("all.headline.real", _bn1, "The headline is {} in 2024 prices (1.5.0"),
    ("all.headline.cash", _bn1, "and {} cash (1.5.0"),
    ("per_household.year_by_year.headline.real", _money, "year by year, {} (1.5.0"),
    ("own_bills.per_household.headline.real", _money, "own bills {} (1.5.0"),
    ("generators_share.2025.cash", _m, "2025 (provisional): {} cash. (These"),
    (("generators_share.tnuos.headline.real", "generators_share.bsuos.headline.real"), _bn,
     "the generators' share above the alternative is {} in 2024 prices"),
    (("generators_share.tnuos.headline.cash", "generators_share.bsuos.headline.cash"), _bn, "in 2024 prices ({} cash): exactly"),
    ("generators_share.headline.real", _bn, "The line is {}. The only gap"),
    ("bridge.generators_share.headline.real", _bn, "with a subsidy, {} in 2024 prices"),
    ("bridge.generators_share.headline.cash", _bn, "in 2024 prices ({} cash), which the line"),
    ("tnuos.2025.cash", _m, "| `tnuos` | {} |"),
    ("tnuos.raw.2025.cash", _m, "generators' share, {} (`tnuos.raw.2025`)"),
    ("tnuos.alternative.2025.cash", _m, "alternative's {} (`tnuos.alternative.2025`"),
    ("all.headline.real", _bn1, "the headline £258.6bn to {}"),
    ("tnuos.headline.real", _bn1, "the grid line £14.6bn to {} (`tnuos.headline.real`)"),
    ("generators_share.headline.real", _bn1, "the generators' share £6.1bn to {}; Report"),
    ("bridge.no1_extra_cost.headline.real", _bn1, "end stays {} to a tenth"),
    ("tnuos.2025.real", _m, "the grid line £1,802.8m to {}, the"),
    ("generators_share.2025.real", _m, "the generators' share £313.4m to {}, all"),
    ("all.2025.real", _bn, "all lines £24.28bn to {}."),
]


def test_every_figure_the_docs_type_is_its_key(doc):
    docs = (ROOT / "docs/figures.md").read_text()
    f = doc["figures"]
    for keys, fmt, words in DOC_FIGURES:
        value = sum(f[k] for k in keys) if isinstance(keys, tuple) else f[keys]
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
