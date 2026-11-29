"""Version 1.8.0 (aios-harness#311; Richard, 29 Nov 2026, "a"): power stations' share of the grid charge taken off the
gas-led alternative's grid for the onshore network only from 2010, the four charging years that do not print the
offshore local tariffs estimated by NESO's own rule, read from Report No. 1's release v4-s47.

Against the frozen 1.7.0 figures file (tag v1.7.0) and the paper's 1.6.3 (tag v1.6.3), with no family excused: only
what tests/v1_8_0.py names may differ, each key the measurement moved to its value there (the fingerprinted fixture),
the release's name and fingerprint to the pin's, the three 2025 sources to their words, the 78 new keys by exact name."""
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
                     "tnuos.raw.stations_share.<year>", "tnuos.alternative.stations_share.estimated_years",
                     "tnuos.alternative.stations_share.estimated_charging_years",
                     "tnuos.alternative.stations_share.rule_ratio", "tnuos.alternative.stations_share.rule",
                     "tnuos.alternative.stations_share.offshore_local_ratio.printed_min",
                     "tnuos.alternative.stations_share.offshore_local_ratio.printed_max"}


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
