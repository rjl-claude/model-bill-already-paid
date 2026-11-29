"""1.8.0 (aios-harness#311): the generators' share line built two ways, by a named input in its pinned file
(`reference/generators_share.yaml`, `offshore_local_tariffs`).

The line's grid part is the generators' share of the charge as paid (the shared cost register's row, which holds the
revenue from offshore local tariffs: NESO's tariff documents count it inside the revenue recovered from generation)
less the gas-led alternative's (the onshore network's share), times the share of output from stations with no
subsidy. Only offshore wind farms pay offshore local tariffs, and each has a subsidy.
- `in` (the value in force, the line as measured and ruled): the tariffs stay in the grid part.
- `out`: they are taken off the grid part before the unsubsidised share is applied.
The value in force moves no figure; the other value's results are new keys, `option.no_offshore_local.*`.

Hand values (lessons log 64), worked from the saved files, not the model's code, £m cash:
- the register's `rb.TNUOS.generators_share_out` (v4-s43 register CSV): 2016 492.975, 2024 1,029.4257470576522,
  2025 1,111.5026648984158;
- Report No. 1's Clock export v4-s47 `grid.years[y].central_gbp` (the alternative with the share in): 2016
  1,667.31229717, 2024 2,359.36615641, 2025 2,438.94886611;
- its run file `bills[y].gasonly` GO5 (the alternative less the onshore share): 2016 1,463.9796893778005, 2024
  2,111.560628938402, 2025 2,205.691754962925;
- the run file's `stations_share.cells[fy].offshore_local` (NESO's printed revenue from offshore local tariffs, or
  75% of the offshore row where not printed), each calendar year a quarter of the charging year before and three
  quarters of its own: 2016 0.25 x 186.6 + 0.75 x 200.6 = 197.1; 2024 0.25 x 599.1321529000435 + 0.75 x
  693.8488199252938 = 670.1696531689812; 2025 0.25 x 693.8488199252938 + 0.75 x 755.7356918678718 =
  740.2639738822273;
- the unsubsidised share (1.8.0's `generators_share.unsubsidised_share.<y>.central`, not moved by this input): 2016
  0.7850912224958981, 2024 0.6103196755325511, 2025 0.5901290824168024; the balancing part 2016 269.55774415950884
  (nil from April 2023, CMP308).
Grid part = register row - (export - GO5): 2016 289.6423922078; 2024 781.6202195861; 2025 878.2455537513.
Line `in` = u x (grid + balancing); `out` = u x (grid - offshore local + balancing); inside the line = u x offshore
local."""
import pytest

from billpaid import bridge, figures, generators_share as gs
from billpaid.__main__ import ROOT

HAND = {  # year: (offshore local tariffs, line in, line out, the tariffs' part inside the line), £m cash
    2016: (197.1, 439.0231186804838, 284.2816387265422, 154.7414799539415),
    2024: (670.1696531689812, 477.0381988074419, 68.02047353358702, 409.01772527385486),
    2025: (740.2639738822273, 518.2782427719154, 81.42694311858081, 436.8512996533346),
}


@pytest.fixture(scope="module")
def figs():
    return figures.build(figures.frozen_results(ROOT), bridge.no1_release(ROOT))


def test_the_input_in_force_keeps_the_tariffs_in():
    assert gs.offshore_local_setting(ROOT) == "in"
    assert gs.OFFSHORE_LOCAL == ("in", "out")


def test_each_value_gives_the_hand_values(figs):
    for y, (olt, line_in, line_out, inside) in HAND.items():
        assert figs[f"generators_share.offshore_local.{y}.cash"] == pytest.approx(olt * 1e6, rel=1e-12), y
        assert figs[f"generators_share.{y}.cash"] == pytest.approx(line_in * 1e6, rel=1e-9), y
        assert figs[f"option.no_offshore_local.generators_share.{y}.cash"] == pytest.approx(line_out * 1e6,
                                                                                           rel=1e-9), y
        assert figs[f"generators_share.offshore_local.in_line.{y}.cash"] == pytest.approx(inside * 1e6, rel=1e-9), y


def _switched(tmp_path, value):
    """A root whose pinned file differs from the repository's in the one line of the input."""
    from tests import roots
    text = (ROOT / gs.PIN).read_text()
    assert text.count("\noffshore_local_tariffs: in\n") == 1
    return roots.with_pin(tmp_path / "root", {gs.PIN: text.replace("\noffshore_local_tariffs: in\n",
                                                                     f"\noffshore_local_tariffs: {value}\n").encode()})


def test_switching_the_value_in_force_is_one_line_and_gives_the_other_values_figures(figs, tmp_path):
    """With the input switched to `out`, the line, its range, the VAT, the headline, per household and the bridge's
    step are the `option.no_offshore_local.*` figures of the value in force, exactly."""
    root = _switched(tmp_path, "out")
    assert gs.offshore_local_setting(root) == "out"
    other = figures.build(figures.frozen_results(ROOT), bridge.no1_release(root), root)
    named = [k for k in figs if k.startswith("option.no_offshore_local.")]
    assert len(named) == 109   # the line and VAT 2002-2025 and 2002-2024 (100), range 4, bridge 2, per household 1, headline 2
    for k in named:
        own = k.removeprefix("option.no_offshore_local.")
        assert other[own if own not in ("headline.cash", "headline.real") else f"all.{own}"] == figs[k], k
    for y, (_, _, line_out, _) in HAND.items():
        assert other[f"generators_share.{y}.cash"] == pytest.approx(line_out * 1e6, rel=1e-9), y


def test_any_other_value_is_refused(tmp_path):
    root = _switched(tmp_path, "half")
    with pytest.raises(ValueError, match="offshore_local_tariffs"):
        gs.offshore_local_setting(root)


def test_the_changelog_s_figures_for_the_other_value_are_its_keys(figs):
    text = (ROOT / "CHANGELOG.md").read_text()
    no = "option.no_offshore_local."
    bn = lambda k: f"£{figs[k] / 1e9:,.2f}bn"  # noqa: E731
    for words in (f"the generators' share line {bn(no + 'generators_share.headline.real')} "
                  f"(cash {bn(no + 'generators_share.headline.cash')}), "
                  f"2025 £{figs[no + 'generators_share.2025.real'] / 1e6:,.1f}m",
                  f"the headline {bn(no + 'headline.real')} (cash {bn(no + 'headline.cash')})",
                  f"per household £{figs[no + 'per_household.year_by_year.headline.real']:,.0f}",
                  f"the bridge's generators' share step {bn(no + 'bridge.generators_share.headline.real')}",
                  f"inside the line in force is {bn('generators_share.offshore_local.in_line.headline.real')} "
                  f"(cash {bn('generators_share.offshore_local.in_line.headline.cash')})"):
        assert words in text, words
