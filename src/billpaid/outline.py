"""The figures the approved outline of Report No. 2 asks of the bill already paid (version 1.2.0, the paper's plan
step 19, aios-harness#235; `report-series/price-of-the-climate-bill/outline-beats.md`, "Missing figures", M1 to M9).
Each is a sum, ratio or product of the figures file's own keys by the rule the outline's rulings give, or a figure
read from a publisher's saved file (billpaid.outline_sources). Northern Ireland's part (M11) is not sized
(report-series ADR 0240). The keys and their meanings: docs/figures.md, "The outline's figures (1.2.0)".
"""
from __future__ import annotations

import math
from pathlib import Path

from billpaid import outline_sources

LAST_CLOSED_YEAR = 2024   # as billpaid.figures: the headline runs 2002-2024


def add(out: dict, key: str, v: float) -> None:
    out[key] = out.get(key, 0.0) + v

YEARS = range(2002, LAST_CLOSED_YEAR + 1)
BASES = ("measured", "modelled", "estimated")


NOT_COUNTED = ("energy_saving_schemes",)   # shown beside the figure, never in it (ADR 0233)


def _lines(out: dict) -> list[str]:
    """The lines counted in the headline (each has a `<line>.basis` key)."""
    return [k[: -len(".basis")] for k in out if k.endswith(".basis") and k.count(".") == 1
            and k[: -len(".basis")] not in NOT_COUNTED]


def basis_of(out: dict, line: str, y: int) -> str:
    """A line's basis in a year: that year's where the line has one (carbon 2005-2012 and constraints 2010-2013
    estimated), else the line's own."""
    return out.get(f"{line}.{y}.basis", out[f"{line}.basis"])


def headline_parts(out: dict) -> None:
    """M1 (ADR 0007): the 2002-2024 headline split by each line's basis, year by year."""
    for m in ("real", "cash"):
        for b in BASES:
            out[f"all.headline.{b}.{m}"] = 0.0
        for line in _lines(out):
            for y in YEARS:
                v = out.get(f"{line}.{y}.{m}")
                if v is not None:
                    add(out, f"all.headline.{basis_of(out, line, y)}.{m}", v)


# M2 (ADR 0234, choice 2): the three lines whose figures are estimated rather than recorded payments, each changed
# on its own. The Capacity Market's own range is its low share to central (outline §8.5, §14.2): its high key
# (`capacity_market.range.high`) is the whole levy, a counting option shown apart, never a range end.
# Ruling 14c (1.4.0): turn-up's range moves only the split between turn-up and the BSUoS line, not their total, so
# it no longer sets the headline's range (it changes ADR 0234's three lines).
# Ruling 13b (1.4.0): the carbon pass-through bracket joins them, its move the headline's swing with the VAT on the
# carbon (`carbon.pass_through.swing.*`). Each entry: the move of the headline at the low and at the high end.
def _line_move(line: str, low: str | None, high: str | None):
    """1.9.0 (M2A-04): line move WITH uniform 5% domestic VAT propagated year by year."""
    def move(out: dict, i: int, m: str) -> float:
        key = (low, high)[i]
        if not key:
            return 0.0
        total = 0.0
        for y in YEARS:
            base = out.get(f"{line}.{y}.{m}", 0.0)
            alt = out.get(f"{key}.{y}.{m}", base)
            if alt != base:
                total += _vat_on(out, y, alt - base)
        return total
    return move


RANGE_LINES = {"carbon": _line_move("carbon", "carbon.range.low", "carbon.range.high"),
               "capacity_market": _line_move("capacity_market", "capacity_market.range.low", None),
               "carbon_pass_through": lambda out, i, m: out[f"carbon.pass_through.swing.{('low', 'high')[i]}.{m}"],
               "generators_share": _line_move("generators_share", "generators_share.range.low",
                                              "generators_share.range.high"),
               "tnuos": _line_move("tnuos", "tnuos.range.low", "tnuos.range.high"),
               "bsuos": _line_move("bsuos", "bsuos.range.low", "bsuos.range.high")}

# Ruling 13b (1.4.0): how fully the carbon charge passed into the price, by period (low, central, high), the
# coordinator's settings of 17 Nov 2026 from report-series/price-of-the-climate-bill/handover/
# research-13b-pass-through.md. Applied to the whole carbon line each year (central 100%, the line as it is).
PASS_THROUGH = {"2005_2012": (range(2005, 2013), (0.60, 1.0, 1.10)),
                "2013_2020": (range(2013, 2021), (0.75, 1.0, 1.20)),
                "2021_on": (range(2021, LAST_CLOSED_YEAR + 2), (0.75, 1.0, 1.20))}
PASS_THROUGH_WORDS = {
    "carbon.pass_through.method": (
        "The carbon line at a share of the carbon charge passed into the price of power, set for each period, "
        "with every period at its low setting together or at its high setting together and everything else "
        "central. The central setting is 100 per cent, the line as it is"),
    "carbon.pass_through.sources": (
        "Guo and Castagneto Gissey 2019 (Britain, the allowance price 2015 to 2018, 75 per cent), Guo and Newbery "
        "2020 (Britain, the Carbon Price Support 2015 to 2020, 120 per cent), Sijm, Neuhoff and Chen 2006 "
        "(Germany and the Netherlands 2005, 60 to 100 per cent) and Castagneto-Gissey 2014 (the UK in Phase II "
        "of the EU scheme, 109 per cent)"),
    "carbon.pass_through.vat": (
        "5 per cent domestic VAT on households' share propagates uniformly across every ranged line "
        "(carbon pass-through, carbon 2005-12 price range, capacity market, generators' share, TNUoS and BSUoS)"),
    "carbon.pass_through.2005_2012.basis": (
        "Low from Sijm, Neuhoff and Chen 2006, the low end of 60 to 100 per cent in Germany and the Netherlands. "
        "High from Castagneto-Gissey 2014, 109 per cent in the UK, taken as 110 per cent"),
    "carbon.pass_through.2013_2020.basis": (
        "Low from Guo and Castagneto Gissey 2019, 75 per cent for the allowance price in Britain. High from Guo "
        "and Newbery 2020, 120 per cent for the Carbon Price Support in Britain. Neither rejects 100 per cent"),
    "carbon.pass_through.2021_on.basis": (
        "A judgement. There is no published estimate for Britain under the UK scheme from 2021, so the settings "
        "of 2013 to 2020 are carried forward, 2025 provisional with them"),
}


def pass_through(out: dict) -> None:
    """Ruling 13b (1.4.0): the carbon pass-through bracket. The line at each end, year by year and 2002-2024, and
    the headline at each end with the VAT on the carbon moved with it (the swing)."""
    for p, (years, setting) in PASS_THROUGH.items():
        out[f"carbon.pass_through.{p}.years"] = f"{years[0]}-{years[-1]}"
        for end, v in zip(("low", "central", "high"), setting):
            out[f"carbon.pass_through.{p}.{end}"] = v
    out.update(PASS_THROUGH_WORDS)
    for i, bound in ((0, "low"), (2, "high")):
        for m in ("real", "cash"):
            line, swing = out[f"carbon.headline.{m}"], 0.0
            for years, setting in PASS_THROUGH.values():
                for y in years:
                    v = out[f"carbon.{y}.{m}"] * setting[i]
                    out[f"carbon.pass_through.range.{bound}.{y}.{m}"] = v
                    if y <= LAST_CLOSED_YEAR:
                        line += v - out[f"carbon.{y}.{m}"]
                        swing += _vat_on(out, y, v - out[f"carbon.{y}.{m}"])
            out[f"carbon.pass_through.range.{bound}.headline.{m}"] = line
            out[f"carbon.pass_through.swing.{bound}.{m}"] = swing
            out[f"carbon.pass_through.headline.{bound}.{m}"] = out[f"all.headline.{m}"] + swing


def _combined_range(out: dict) -> None:
    """1.9.0 (M2A-04): combined low and high range across all independent ranged lines with uniform 5% domestic
    VAT propagation (`all.range.{low,high}.headline.{cash,real}`). Carbon combines price range (2005-12) and
    pass-through multiplicatively (keeping carbon >= 0); Capacity Market high stays central (high key is the
    whole-levy counting option); TNUoS, BSUoS and generators' share move to their respective low/high bounds."""
    pt_by_year: dict[int, tuple[float, float]] = {}
    for years, setting in PASS_THROUGH.values():
        for y in years:
            pt_by_year[y] = (setting[0], setting[2])
    for i, bound in ((0, "low"), (1, "high")):
        for m in ("real", "cash"):
            delta = 0.0
            for y in YEARS:
                d_y = 0.0
                # Carbon: multiplicative price bound (2005-12) x pass-through bound (2005-24)
                c_base = out.get(f"carbon.{y}.{m}", 0.0)
                if c_base:
                    c_price = out.get(f"carbon.range.{bound}.{y}.{m}", c_base)
                    pt = pt_by_year.get(y, (1.0, 1.0))[i]
                    d_y += c_price * pt - c_base
                # Capacity Market: low bound only (high is whole-levy option, not a range end)
                if bound == "low" and f"capacity_market.range.low.{y}.{m}" in out:
                    d_y += out[f"capacity_market.range.low.{y}.{m}"] - out[f"capacity_market.{y}.{m}"]
                # Generators' share, TNUoS, BSUoS
                for line in ("generators_share", "tnuos", "bsuos"):
                    if f"{line}.range.{bound}.{y}.{m}" in out:
                        d_y += out[f"{line}.range.{bound}.{y}.{m}"] - out[f"{line}.{y}.{m}"]
                delta += _vat_on(out, y, d_y)
            out[f"all.range.{bound}.headline.{m}"] = out[f"all.headline.{m}"] + delta


def headline_range(out: dict) -> None:
    """The headline at each end: the one range, of RANGE_LINES, that moves it furthest that way, the others central;
    plus the combined multi-line range (`all.range.{low,high}.headline.{cash,real}`)."""
    pass_through(out)
    for end, i, pick in (("low", 0, min), ("high", 1, max)):
        for m in ("real", "cash"):
            moves = {line: move(out, i, m) for line, move in RANGE_LINES.items()}
            line = pick(moves, key=moves.get)
            out[f"range.{end}.headline.{m}"] = out[f"all.headline.{m}"] + moves[line]
            if m == "real":
                out[f"range.{end}.headline.line"] = line
    out["range.lines"] = ",".join(RANGE_LINES)
    _combined_range(out)


UK_WIDE = ("ccl",)   # 1.9.0 (M2A-05): CCL is UK-wide; RO uses exact Ofgem GB share (`ro.gb`) for GB households


def _areas(out: dict, y: int) -> dict[str, tuple[float, float]]:
    """{area: (money paid on its lines, of which on households' own bills)}, £ in 2024 prices, year y: every GB
    line plus exact GB-only RO (`ro.gb`, using Ofgem's published GB vs NI ROC obligation split, eliminating the
    2.59% vs 1.15% NI dilution) in `gb`, and UK-wide CCL in `uk` (zero on households' own bills)."""
    d, rate = out[f"vat.domestic_share.{y}"], out["vat.rate"]
    paid_gb = 0.0
    for line in _lines(out):
        v = out.get(f"{line}.{y}.real")
        if v is None or line in ("vat", "ro", "ccl"):
            continue
        paid_gb += v
    paid_gb += out.get(f"ro.gb.{y}.real", 0.0)
    vat_gb = rate * d * paid_gb
    ccl = out.get(f"ccl.{y}.real", 0.0)
    own_gb = d * paid_gb + vat_gb
    return {"gb": (paid_gb + vat_gb, own_gb), "uk": (ccl, 0.0)}


def per_household(out: dict, root: Path) -> None:
    """M3 (ADR 0025, 0027, 0232, 0242, 1.9.0 M2A-05): each year's money paid per GB household, using exact GB-only
    RO (`ro.gb`) over GB households and UK CCL over UK households, VAT with its line, added up. 2002-2025; the
    headline is the sum of 2002-2024.
    M4 (ADR 0025): what a GB household paid on its own bills (households' share of GB lines + GB RO + GB VAT).
    1.6.3: `who_paid.*`, national totals summing identically to `all.<year>.real`."""
    hh = {"uk": outline_sources.households(root), "gb": outline_sources.households_gb(root)}
    rate = out["vat.rate"]
    for y in range(2002, LAST_CLOSED_YEAR + 2):
        out[f"households.gb.{y}"], out[f"households.uk.{y}"] = hh["gb"][y], hh["uk"][y]
        out[f"households.{y}"] = hh["gb"][y]
        parts = _areas(out, y)
        out[f"per_household.{y}.real"] = sum(parts[a][0] / hh[a][y] for a in parts)
        out[f"own_bills.per_household.{y}.real"] = sum(parts[a][1] / hh[a][y] for a in parts)
        # National totals summing identically to all.<year>.real
        d = out[f"vat.domestic_share.{y}"]
        whole = out[f"all.{y}.real"]
        ccl = out.get(f"ccl.{y}.real", 0.0)
        vat = out.get(f"vat.{y}.real", 0.0)
        own = d * (whole - ccl - vat) + vat
        out[f"who_paid.households.{y}.real"], out[f"who_paid.businesses.{y}.real"] = own, whole - own
    for who in ("households", "businesses"):
        out[f"who_paid.{who}.headline.real"] = sum(out[f"who_paid.{who}.{y}.real"] for y in YEARS)
    out["who_paid.households.headline.share"] = out["who_paid.households.headline.real"] / (
        out["who_paid.households.headline.real"] + out["who_paid.businesses.headline.real"])
    out["per_household.year_by_year.headline.real"] = sum(out[f"per_household.{y}.real"] for y in YEARS)
    out["own_bills.per_household.headline.real"] = sum(out[f"own_bills.per_household.{y}.real"] for y in YEARS)
    # 1.9.0 (M2A-05): dynamic ONS GB households (retiring static 29,000,000 divisor)
    out["households"] = hh["gb"][LAST_CLOSED_YEAR]
    out["per_household.headline"] = out["per_household.year_by_year.headline.real"]
    out[f"per_household.{LAST_CLOSED_YEAR}"] = out[f"per_household.{LAST_CLOSED_YEAR}.real"]


def _vat_on(out: dict, y: int, v: float) -> float:
    """v with the VAT 1.0.0's rule charges on it: 5% on households' share (any line but the CCL)."""
    return v * (1 + out["vat.rate"] * out[f"vat.domestic_share.{y}"])


def _option(out: dict, name: str, change) -> None:
    """`option.<name>.headline.<m>`: the headline with each year changed by change(y, m) (£, VAT included)."""
    for m in ("real", "cash"):
        out[f"option.{name}.headline.{m}"] = out[f"all.headline.{m}"] + sum(change(y, m) for y in YEARS)


def _g(out: dict, key: str) -> float:
    return out.get(key, 0.0)


def energy_saving_schemes(out: dict, run: dict) -> None:
    """M6f (ADR 0233): suppliers' energy-saving schemes (EEC, CERT, CESP, ECO, GBIS), their cost on electricity
    bills, as Report No. 1's pinned release holds it (its NZ10, the lower end of each scheme's range, Great
    Britain), gross: No. 1's line nets off the 2001 scheme (EESoP) at its 2001 level, which the release records
    year by year (`on_the_road`), and a gross count adds it back. Not counted in the headline."""
    for y in YEARS:
        nz10 = next(r for r in run["bills"][str(y)]["netzero"] if r["id"] == "NZ10")["national_gbp_m_nominal"]
        cash = (nz10 + run["on_the_road"]["years"][str(y)]["nz10_on_the_road_gbp_m"]) * 1e6
        out[f"energy_saving_schemes.{y}.cash"] = cash
        out[f"energy_saving_schemes.{y}.real"] = cash * out[f"deflator.{y}.to_2024"]
        for m in ("real", "cash"):
            add(out, f"energy_saving_schemes.headline.{m}", out[f"energy_saving_schemes.{y}.{m}"])
    out["energy_saving_schemes.basis"] = "estimated"


def energy_saving_range(out: dict, root: Path) -> None:
    """ADR 0007: the schemes' line is an estimate, so it carries a range: Report No. 1's lower and upper ends of each
    scheme, as the pinned shared cost register holds them (ENERGY_SAVING, `low_gbp_m`, `high_gbp_m`; its central,
    the lower end, is the line). The build refuses a register whose central is not the line."""
    import csv
    import yaml
    pin = yaml.safe_load((root / "reference/register_pin.yaml").read_text())
    import hashlib
    import io
    data = (root / pin["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError(f"{pin['file']} is not the pinned register")
    rows = {int(r["year"]): r for r in csv.DictReader(io.StringIO(data.decode("utf-8")))
            if r["line_id"] == "ENERGY_SAVING" and r["row_type"] == "series"}
    for y in YEARS:
        r = rows[y]
        if abs(float(r["cash_gbp_m"]) * 1e6 - out[f"energy_saving_schemes.{y}.cash"]) > 1.0:
            raise ValueError(f"register ENERGY_SAVING {y} is not the schemes' line")
        for bound, col in (("low", "low_gbp_m"), ("high", "high_gbp_m")):
            cash = float(r[col]) * 1e6
            out[f"energy_saving_schemes.range.{bound}.{y}.cash"] = cash
            out[f"energy_saving_schemes.range.{bound}.{y}.real"] = cash * out[f"deflator.{y}.to_2024"]
            for m in ("real", "cash"):
                add(out, f"energy_saving_schemes.range.{bound}.headline.{m}",
                    out[f"energy_saving_schemes.range.{bound}.{y}.{m}"])


def options(out: dict, root: Path, run: dict) -> None:
    """M6: the headline under each other counting option the paper argues (outline §6.2, §6.3, §6.5, §8.3-§8.5).
    A line taken out or added takes its VAT with it, by 1.0.0's rule; the CCL carries none."""
    v = lambda y, x: _vat_on(out, y, x)
    _option(out, "carbon_tax_only", lambda y, m: -v(y, _g(out, f"carbon.rest_in_price.{y}.{m}")))
    _option(out, "no_carbon", lambda y, m: -v(y, _g(out, f"carbon.{y}.{m}")))
    _option(out, "no_ccl", lambda y, m: -_g(out, f"ccl.{y}.{m}"))
    # the levy at its 2001 rate: the year's receipts over its calendar-year rate (a quarter at the rate from the
    # April before, three quarters at the rate from its own April) give the volume, priced at £0.0043/kWh
    # (Report No. 1's method, ccl_baseline, applied to the UK line)
    rates = outline_sources.ccl_electricity_rates(root)
    rate = lambda y: rates[max(k for k in rates if k <= y)]
    cy = lambda y: 0.25 * rate(y - 1) + 0.75 * rate(y)
    _option(out, "ccl_above_2001", lambda y, m: -_g(out, f"ccl.{y}.{m}") * rates[2001] / cy(y))
    _option(out, "grid_whole", lambda y, m: v(y, _g(out, f"tnuos.alternative.{y}.{m}")
                                              + _g(out, f"bsuos.alternative.{y}.{m}")))
    # ruling 12e (1.4.0): none of the grid and balancing cost above the gas-led alternative, nor its VAT
    # 1.6.0: the generators' share (ADR 0264) is grid and balancing cost above the alternative too, so it goes with them
    _option(out, "no_grid_balancing", lambda y, m: -v(y, _g(out, f"tnuos.{y}.{m}") + _g(out, f"bsuos.{y}.{m}")
                                                      + _g(out, f"generators_share.{y}.{m}")))
    # 1.6.0: the headline without the generators' share and its VAT (1.6.0 to 1.7.0: 1.5.0's headline exactly;
    # from 1.8.0 lower by the grid line's change and its VAT), for the paper to print beside it
    _option(out, "no_generators_share", lambda y, m: -v(y, _g(out, f"generators_share.{y}.{m}")))
    for m in ("real", "cash"):
        out[f"option.no_grid_balancing.less_than_headline.{m}"] = (
            out[f"all.headline.{m}"] - out[f"option.no_grid_balancing.headline.{m}"])
    out["option.no_grid_balancing.words"] = ("The headline with none of the grid and balancing cost above the "
                                             "gas-led alternative counted, and none of the VAT on it")
    _option(out, "cm_whole_levy", lambda y, m: v(y, _g(out, f"capacity_market.raw.{y}.{m}")
                                                 - _g(out, f"capacity_market.{y}.{m}")))
    energy_saving_schemes(out, run)
    energy_saving_range(out, root)
    # households pay the schemes' whole cost (obligations on domestic supply), so VAT is on the whole
    _option(out, "energy_saving_schemes",
            lambda y, m: out[f"energy_saving_schemes.{y}.{m}"] * (1 + out["vat.rate"]))
    # 1.9.1 (M-20): UK-unilateral gross bill (EU ETS 2005-2020 and its VAT excluded; UK ETS + CPS kept),
    # matching Report No. 1's UK-unilateral policy scope.
    nz1c_bd = run.get("pre_crisis_v48", {}).get("nz1c_breakdown", {}).get("years", {})
    eu_ets_cash = {y: float(nz1c_bd[str(y)]["eu_ets_gbp_m_nominal"]) * 1e6
                   for y in range(2002, LAST_CLOSED_YEAR + 2) if str(y) in nz1c_bd}
    eu_ets_real = {
        y: eu_ets_cash[y] * (
            out[f"deflator.{y}.to_2024"] if y <= LAST_CLOSED_YEAR
            else (out[f"carbon.{y}.real"] / out[f"carbon.{y}.cash"] if out.get(f"carbon.{y}.cash") else 1.0)
        )
        for y in eu_ets_cash
    }
    eu_ets = {"cash": eu_ets_cash, "real": eu_ets_real}
    _option(out, "uk_unilateral", lambda y, m: -v(y, eu_ets[m].get(y, 0.0)))
    for m in ("real", "cash"):
        out[f"option.uk_unilateral.less_than_headline.{m}"] = (
            out[f"all.headline.{m}"] - out[f"option.uk_unilateral.headline.{m}"])
        out[f"option.uk_unilateral.{LAST_CLOSED_YEAR + 1}.{m}"] = (
            out[f"all.{LAST_CLOSED_YEAR + 1}.{m}"] - v(LAST_CLOSED_YEAR + 1, eu_ets[m].get(LAST_CLOSED_YEAR + 1, 0.0)))
    out["option.uk_unilateral.words"] = (
        "The headline with EU ETS (2005-2020) carbon charges and their VAT excluded, keeping UK ETS and "
        "Carbon Price Support (matching Report No. 1's UK-unilateral scope)")


def cfd_payments(doc: dict, root: Path):
    """LCCC's contract-by-contract CfD payments in the store snapshot the frozen file was built from (the latest
    written at or before its `generated_at`)."""
    import glob

    import polars as pl
    cut = doc["meta"]["generated_at"][:26].replace("-", "").replace(":", "")
    snap = [v for v in sorted(glob.glob(str(root / "data/raw/cfd/generation/full/*"))) if Path(v).name <= cut][-1]
    return pl.read_parquet(Path(snap) / "data.parquet")


def cfd_by_technology(out: dict, doc: dict, root: Path) -> None:
    """M8: CfD by technology, 2016-2024, from LCCC's payments (cfd_payments), by calendar year, priced by CPIH."""
    import re

    import polars as pl
    g = cfd_payments(doc, root).with_columns(pl.col("date").dt.year().alias("year")) \
        .filter(pl.col("year") <= LAST_CLOSED_YEAR)
    groups: dict[tuple[str, int], list[float]] = {}
    for tech, year, pay in g.select("technology", "year", "payment_gbp").iter_rows():
        groups.setdefault((tech, year), []).append(pay)
    # math.fsum: an exact sum, the same whatever the rows' order (a polars group sum can differ in its last digit)
    for (tech, year), pays in sorted(groups.items()):
        cash = math.fsum(pays)
        slug = re.sub(r"[^a-z0-9]+", "_", tech.lower()).strip("_")
        for k in (slug, "all"):
            add(out, f"cfd_renewable.by_technology.{k}.headline.cash", cash)
            add(out, f"cfd_renewable.by_technology.{k}.headline.real", cash * out[f"deflator.{year}.to_2024"])


def build(out: dict, root: Path, run: dict, doc: dict) -> None:
    headline_parts(out)
    headline_range(out)
    per_household(out, root)
    options(out, root, run)
    cfd_by_technology(out, doc, root)
