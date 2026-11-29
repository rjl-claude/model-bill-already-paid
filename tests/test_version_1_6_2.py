"""Version 1.6.2 (the independent check of 1.6.1, 19 Nov 2026: three wording faults): words only, no number moves.
1.6.1's values come from its own figures file at tag v1.6.1."""
import json
import subprocess

import pytest

from billpaid import bridge, figures
from billpaid.__main__ import ROOT

# the text values 1.6.2 rewrites (docs/1.6.2-against-1.6.1.md)
CHANGED_TEXT = {"generators_share.range.method", "generators_share.2025.source"}


@pytest.fixture(scope="module")
def doc():
    return figures.document(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


@pytest.fixture(scope="module")
def v161():
    return json.loads(subprocess.run(["git", "-C", str(ROOT), "show", "refs/tags/v1.6.1:results/figures.json"],
                                     capture_output=True, check=True).stdout)


def test_every_number_is_1_6_1s_exactly_and_only_the_named_words_change(doc, v161):
    from tests.test_version_1_6_3 import NEW   # 1.6.3 adds the who-paid keys and changes no other
    from tests import v1_8_0   # 1.8.0 moves the keys it names, held to their values in tests/test_version_1_8_0.py
    new, old = doc["figures"], v161["figures"]
    assert {k for k in new if not NEW.fullmatch(k) and k not in v1_8_0.NEW} == set(old)
    for k, v in old.items():
        if v1_8_0.moved(k) and k not in CHANGED_TEXT:
            continue
        if isinstance(v, str):
            assert (new[k] != v) == (k in CHANGED_TEXT), k
        else:
            assert new[k] == v, k


def test_no_text_says_residual_balancing_or_points_to_a_superseded_section(doc):
    texts = [v for v in doc["figures"].values() if isinstance(v, str)] + list(doc["meta"]["keys"].values())
    for t in texts:
        assert "residual balancing" not in t and "Version 1.6.0" not in t and "Version 1.6.1" not in t, t
    assert "Version 1.6.2" in doc["figures"]["generators_share.range.method"]
    assert "switch-off" in doc["meta"]["keys"]["generators_share.<grid>.<year>.<m>"]
    src = (ROOT / "src/billpaid/generators_share.py").read_text()
    assert '"Version 1.6.0"' not in src and "Version 1.6.0" not in src.split('"""')[1]


def _fit_in_ro_row(f):
    """£ in 2024 prices: how much too small the line is if DUKES's RO row also holds FIT output, 2010-2014: FIT
    output over all output, times the generators' share above the alternative (both parts), each year."""
    return sum(f[f"generators_share.generation.fit.{y}"] / f[f"generators_share.generation.total.{y}"]
               * (f[f"generators_share.tnuos.{y}.real"] + f[f"generators_share.bsuos.{y}.real"])
               for y in range(2010, 2015))


def test_the_docs_have_one_current_account_and_state_the_limits(doc, v161):
    """The limits' sizes are held to the keys (the check of 1.8.0: a typed size went stale when the line moved):
    the FIT size worked from the keys, on this version and on 1.6.1's; the Northern Ireland estimate, made on 1.6.1's
    line, with the version it was sized on and scaled by the line."""
    docs = (ROOT / "docs" / "figures.md").read_text()
    current = docs[docs.index("## Version 1.6.2"):]
    for words in ("simplification", "spread by output", "Great Britain"):
        assert words in current, words
    f, old = doc["figures"], v161["figures"]
    assert (f"too small by about £{_fit_in_ro_row(f) / 1e6:.1f}m in 2024 prices (FIT output over all output, times "
            f"the share above the alternative, 2010-2014; 1.6.1 to 1.7.0: £{_fit_in_ro_row(old) / 1e6:.1f}m)") in current
    r = f["generators_share.headline.real"] / old["generators_share.headline.real"]
    assert (f"about £10-20m over 2002-2024 on 1.6.1's line of £{old['generators_share.headline.real'] / 1e9:.2f}bn "
            f"in 2024 prices") in current
    assert f"if it grows with the line, about £{10 * r:.0f}-{20 * r:.0f}m on this one" in current
    assert "actually on the RO" not in docs and "end of their 20 years" not in docs
