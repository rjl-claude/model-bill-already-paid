"""1.8.0 (aios-harness#311): the generators' share line built two ways, by a named input in its pinned file
(`reference/generators_share.yaml`, `offshore_local_tariffs`).

The line's grid part is the generators' share of the charge as paid (the shared cost register's row, which holds the
revenue from offshore local tariffs: NESO's tariff documents count it inside the revenue recovered from generation)
less the gas-led alternative's (the onshore network's share), times the share of output from stations with no
subsidy. Only offshore wind farms pay offshore local tariffs, and they are built under the Renewables Obligation or a
Contract for Difference.
- `out` (the value in force: Richard's ruling "b", report-series decision 0297): the tariffs are taken off the grid
  part before the unsubsidised share is applied.
- `in` (the line as first measured for 1.8.0): they stay in the grid part; its results are the option keys
  `option.with_offshore_local.*`.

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


def test_the_input_in_force_takes_the_tariffs_out():
    assert gs.offshore_local_setting(ROOT) == "out"
    assert gs.tnuos_gen_share_setting(ROOT) == "out"
    assert gs.OFFSHORE_LOCAL == ("in", "out")
    assert gs.TNUOS_GEN_SHARE == ("out", "onshore_only", "in")


def test_each_value_gives_the_hand_values(figs):
    for y, (olt, _line_in, _line_out, _inside) in HAND.items():
        u = figs[f"generators_share.unsubsidised_share.{y}.central"]
        bs = figs[f"generators_share.bsuos.{y}.cash"]
        on = figs[f"generators_share.onshore_tnuos.{y}.cash"]
        assert figs[f"generators_share.offshore_local.{y}.cash"] == pytest.approx(olt * 1e6, rel=1e-12), y
        # 1.9.0 central: volumetric BSUoS only (bs * u)
        assert figs[f"generators_share.{y}.cash"] == pytest.approx(bs * u, rel=1e-9), y
        # option with onshore TNUoS: (on + bs) * u
        assert figs[f"option.with_onshore_tnuos_gen_share.generators_share.{y}.cash"] == pytest.approx(
            (on + bs) * u, rel=1e-9), y
        # option with offshore local kept in: (on + olt + bs) * u
        assert figs[f"option.with_offshore_local.generators_share.{y}.cash"] == pytest.approx(
            (on + olt * 1e6 + bs) * u, rel=1e-9), y
        assert figs[f"generators_share.offshore_local.unsubsidised.{y}.cash"] == pytest.approx(olt * 1e6 * u, rel=1e-9), y


def _switched(tmp_path, value, key="offshore_local_tariffs"):
    """A root whose pinned file differs from the repository's in the named input's value only."""
    from tests import roots
    text = (ROOT / gs.PIN).read_text()
    old = f"\n{key}: out\n"
    assert text.count(old) == 1
    return roots.with_pin(tmp_path / "root", {gs.PIN: text.replace(old, f"\n{key}: {value}\n").encode()})


def test_the_model_at_in_gives_the_option_s_figures(figs, tmp_path):
    """With tnuos_gen_share='in' / 'onshore_only', the full model equals the option keys exactly."""
    for setting, prefix in (("in", "option.with_offshore_local."), ("onshore_only", "option.with_onshore_tnuos_gen_share.")):
        root = _switched(tmp_path / setting, setting, key="tnuos_gen_share")
        assert gs.tnuos_gen_share_setting(root) == setting
        other = figures.build(figures.frozen_results(ROOT), bridge.no1_release(root), root)
        named = [k for k in figs if k.startswith(prefix)]
        assert len(named) == 109
        for k in named:
            own = k.removeprefix(prefix)
            assert other[own if own not in ("headline.cash", "headline.real") else f"all.{own}"] == pytest.approx(
                figs[k], rel=1e-12, abs=1e-6), k


def test_any_other_value_is_refused(tmp_path):
    root = _switched(tmp_path, "half")
    with pytest.raises(ValueError, match="offshore_local_tariffs"):
        gs.offshore_local_setting(root)


def test_the_changelog_s_figures_are_their_keys(figs):
    """The 1.9.0 changelog entry's figures match their live keys."""
    text = (ROOT / "CHANGELOG.md").read_text()
    bn3 = lambda k: f"£{figs[k] / 1e9:,.3f}bn"  # noqa: E731
    for words in (bn3("all.headline.real"), bn3("cash_and_tax.headline.real"), bn3("modelled_uplifts.headline.real"),
                  bn3("all.2025.real"), bn3("generators_share.headline.real"),
                  bn3("all.range.low.headline.real"), bn3("all.range.high.headline.real"),
                  f"£{figs['per_household.year_by_year.headline.real']:,.2f}",
                  f"£{figs['own_bills.per_household.headline.real']:,.2f}"):
        assert words in text, words
