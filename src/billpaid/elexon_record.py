"""Wind switch-off (constraint) payments from primary records only (versions 1.2.0 and 1.5.0; Richard's standing
ruling: primary sources).

The frozen results file (1.0.0) holds an earlier third-party series for 2010-2023 and Elexon's settlement stacks
from 2024 (FROZEN_ELEXON_FROM). The stacks start on 6 Nov 2015 (billpaid.elexon.STACK_FIRST_DAY) and the store
holds every day since. So each calendar year the store holds whole is taken from Elexon: 2016-2023 (1.2.0). The
years before have no Elexon record (its API returns no settlement stack, acceptance or bid-offer data before
November 2015, checked 11 and 19 Nov 2026) and are National Grid's own record, the Monthly Balancing Services
Summary (1.5.0; billpaid.mbss, held as calendar years in reference/annual_scheme_costs.yaml, constraints_history).
`constraints.national_grid_years` names them.

The store is read as it stood when the frozen results file was written (each day's latest version retrieved at or
before the file's `generated_at`), so the figure does not depend on a later fetch.

The three balancing lines (constraints, constraint turn-up, BSUoS) are one measured total split three ways: the
BSUoS charge above the gas-led alternative's (billpaid.schemes.bsuos). 1.0.0's own split rule is applied again with
the new constraint figure: uplift = that total less constraint payments; turn-up = its measured figure, never more
than the uplift nor below zero; BSUoS = the rest. So all, the bridge and VAT do not move; money moves between the
direct layer (constraints) and the indirect (turn-up, BSUoS).
"""
from __future__ import annotations

import copy
import functools
import math
import glob
from datetime import date
from pathlib import Path

import polars as pl

from billpaid import mbss
from billpaid import register as reg_mod
from billpaid.money import add_real
from billpaid.reference import load_annual_costs

TABLE = ("constraints", "daily")
TURNUP_TABLE = ("constraint_turnup", "daily")
FROZEN_ELEXON_FROM = 2024   # the frozen file already takes Elexon from this year: only the years before are replaced


def _cutoff(doc: dict) -> str:
    """The frozen file's `generated_at` as a store version name (20261109T063941.720314)."""
    return doc["meta"]["generated_at"][:26].replace("-", "").replace(":", "")


def bsuos_gen_share(root: Path) -> dict[int, float]:
    """{year: generators' share of BSUoS (0 to 1)}, 2002-2025, from the pinned shared cost register.
    0.0 from 2024 onwards (CMP308 moved BSUoS 100% to demand on 1 April 2023)."""
    reg = reg_mod.load_pinned(root)["register"]
    whole = reg.series("BSUOS")
    share_out = reg.adjustments("BSUOS", "rb")["rb.BSUOS.generators_share_out"]
    return {y: max(0.0, -share_out.get(y, 0.0) / whole[y]) for y in whole}


@functools.lru_cache(maxsize=16)
def _elexon_by_year_cached(cut: str, root_str: str) -> tuple[tuple[int, tuple[float, int]], ...]:
    root = Path(root_str)
    out: dict[int, list] = {}
    for d in sorted(glob.glob(str(root / "data/raw" / TABLE[0] / TABLE[1] / "2*"))):
        versions = [v for v in sorted(glob.glob(d + "/*/data.parquet")) if Path(v).parent.name <= cut]
        if not versions:
            continue
        y = int(Path(d).name[:4])
        t = out.setdefault(y, [0.0, 0])
        t[0] += math.fsum(pl.read_parquet(versions[-1])["cost_gbp"].to_list())   # exact, order-free
        t[1] += 1
    return tuple((y, (v[0], v[1])) for y, v in sorted(out.items()))


def elexon_by_year(doc: dict, root: Path) -> dict[int, tuple[float, int]]:
    """{year: (£ cash, days held)}: Elexon's wind bids accepted, as the store held them at the frozen file's
    writing."""
    return dict(_elexon_by_year_cached(_cutoff(doc), str(root.resolve())))


@functools.lru_cache(maxsize=16)
def _elexon_so_share_cached(cut: str, root_str: str) -> tuple[tuple[int, float], ...]:
    root = Path(root_str)
    con_vol: dict[int, float] = {}
    con_days: dict[int, int] = {}
    for d in sorted(glob.glob(str(root / "data/raw" / TABLE[0] / TABLE[1] / "2*"))):
        versions = [v for v in sorted(glob.glob(d + "/*/data.parquet")) if Path(v).parent.name <= cut]
        if not versions:
            continue
        y = int(Path(d).name[:4])
        con_vol[y] = con_vol.get(y, 0.0) + math.fsum(pl.read_parquet(versions[-1])["volume_mwh"].to_list())
        con_days[y] = con_days.get(y, 0) + 1
    so_vol: dict[int, float] = {}
    for d in sorted(glob.glob(str(root / "data/raw" / TURNUP_TABLE[0] / TURNUP_TABLE[1] / "2*"))):
        versions = [v for v in sorted(glob.glob(d + "/*/data.parquet")) if Path(v).parent.name <= cut]
        if not versions:
            continue
        y = int(Path(d).name[:4])
        df = pl.read_parquet(versions[-1]).filter(pl.col("basis") == "wind_bids_so")
        if df.height:
            so_vol[y] = so_vol.get(y, 0.0) + math.fsum(df["volume_mwh"].to_list())
    out: dict[int, float] = {}
    for y, days in sorted(con_days.items()):
        if _whole_year(y, days) and abs(con_vol.get(y, 0.0)) > 0 and y in so_vol:
            out[y] = min(1.0, max(0.0, abs(so_vol[y]) / abs(con_vol[y])))
    return tuple(sorted(out.items()))


def elexon_so_share_by_year(doc: dict, root: Path) -> dict[int, float]:
    """{year: share of Elexon wind bid volume flagged soFlag=True (0 to 1)}, for every full Elexon year
    (2016-2025). Uses unscaled MWh volume in both tables so transmission-loss-multiplier differences do not
    distort the share."""
    return dict(_elexon_so_share_cached(_cutoff(doc), str(root.resolve())))


def _whole_year(y: int, days: int) -> bool:
    return days == (date(y + 1, 1, 1) - date(y, 1, 1)).days


def _scheme(doc: dict, line: str) -> dict:
    return next(s for s in doc["model"]["schemes"] if s["scheme_id"] == line)


def apply(doc: dict, root: Path, last_year: int) -> tuple[dict, list[int], list[int]]:
    """A copy of the results file with every year before FROZEN_ELEXON_FROM, up to `last_year`, from a
    primary record (Elexon where the store holds the whole year, National Grid before), and the balancing split
    applied on a demand-side (1 - g) basis (1.9.0, M2A-07):
      - whole-BSUoS uplift U_whole = (NZ6 - GO4) / (1 - g);
      - gross turn-up TU_whole = min(measured_turnup, max(0, U_whole - gross_constraints)) (no premature cap);
      - demand-side lines: constraints = (1 - g) * gross_constraints, constraint_turnup = (1 - g) * TU_whole,
        bsuos = (NZ6 - GO4) - constraints - constraint_turnup.
    Strictly preserves constraints + constraint_turnup + bsuos == NZ6 - GO4 in every year.
    Also records gross_annual and soFlag=True/False shares on extras.
    Returns (doc, years from Elexon, years from National Grid)."""
    doc = copy.deepcopy(doc)
    con, tu, bs = (_scheme(doc, line) for line in ("constraints", "constraint_turnup", "bsuos"))
    measured = {r["year"]: r["cost"] for r in tu["extras"]["measured_annual"]}
    rows = {line["scheme_id"]: {r["year"]: r for r in line["annual"]["rows"]} for line in (con, tu, bs)}
    elexon = elexon_by_year(doc, root)
    gen_sh = bsuos_gen_share(root)
    from_elexon, from_national_grid = [], []
    delta = dict.fromkeys(rows, 0.0)
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    hist = load_annual_costs(root / "reference/annual_scheme_costs.yaml")["constraints_history"]
    history = dict(zip(hist.annual["year"].to_list(), hist.annual["cost_gbp"].to_list()))
    con_gross: dict[int, float] = {}
    tu_gross_map: dict[int, float] = {}
    for y in sorted(rows["constraints"]):
        if y <= last_year and y < FROZEN_ELEXON_FROM:
            if y in elexon and _whole_year(y, elexon[y][1]):
                gross_con = elexon[y][0]
                from_elexon.append(y)
            elif y in history and y in mbss.YEARS:
                gross_con = history[y]
                from_national_grid.append(y)
            else:
                raise ValueError(f"no primary record of wind constraint payments for {y}")
        else:
            gross_con = rows["constraints"][y]["cost_gbp"]
        con_gross[y] = gross_con
        if y > last_year and y not in rows["bsuos"]:
            continue
        g = gen_sh.get(y, 0.0)
        old = {line: rows[line][y]["cost_gbp"] if y in rows[line] else 0.0 for line in rows}
        tot_dem = old["bsuos"] + old["constraint_turnup"] + old["constraints"]
        u_whole = tot_dem / (1.0 - g) if g < 1.0 else tot_dem
        tu_whole = min(measured.get(y, 0.0), max(0.0, u_whole - gross_con))
        if y in rows["constraint_turnup"]:
            tu_gross_map[y] = tu_whole
        con_dem = (1.0 - g) * gross_con
        tu_dem = (1.0 - g) * tu_whole
        cash = {"constraints": con_dem, "constraint_turnup": tu_dem, "bsuos": tot_dem - con_dem - tu_dem}
        for line, v in cash.items():
            if line in rows and y in rows[line]:
                r = rows[line][y]
                delta[line] += v - r["cost_gbp"]
                r["cost_gbp"] = v
                r["cost_gbp_2024"] = _real(v, y, deflators)
            elif v:
                raise ValueError(f"{line} has no {y} row to take {v}")
    for s in (con, tu, bs):
        s["cumulative_gbp"] += delta[s["scheme_id"]]   # each line's own total moves by what its years moved
    con["extras"]["gross_annual"] = [{"year": y, "cost": c} for y, c in sorted(con_gross.items())]
    con["extras"]["so_share_by_year"] = elexon_so_share_by_year(doc, root)
    tu["extras"]["gross_annual"] = [{"year": y, "cost": c} for y, c in sorted(tu_gross_map.items())]
    return doc, from_elexon, from_national_grid


def _real(cash: float, y: int, deflators: pl.DataFrame) -> float:
    """£ in 2024 prices by the model's own rule for a calendar-year line (billpaid.money.add_real)."""
    t = add_real(pl.DataFrame({"year": [y], "cost_gbp": [float(cash)]},
                              schema={"year": pl.Int64, "cost_gbp": pl.Float64}), deflators)
    return float(t["cost_gbp_2024"][0])

