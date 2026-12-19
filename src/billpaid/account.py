"""The bill already paid, counted as Report No. 2 counts it (version 1.7.0; Richard, 22 Nov 2026: "publish the report
and ensure the clock is consistent").

One account for both readers: the paper's figures file (billpaid.figures, from the frozen results file) and the
Clock's results file (billpaid.results, from each morning's run) go through `counted`, so the Clock shows the same
lines, counted the same way, as the paper:

0. (1.8.0) the grid line's closed years on the pinned run file's gas-led alternative: the frozen results file holds
   them on the run file of its day, so a run file that moves the alternative's grid (power stations' share taken off
   it for the onshore network only, from 2010) would not otherwise reach them. A year whose alternative is already
   the run file's is left exactly as it is, as on each morning's results file;
1. wind constraint payments from a primary record in every closed year (Elexon where the store holds the whole year,
   National Grid before: billpaid.elexon_record, 1.2.0 and 1.5.0), with the split of balancing re-applied;
2. the generators' share of grid and balancing charges not paid out of subsidy, and the VAT on it
   (billpaid.generators_share, 1.6.0, ADR 0264);
3. each changed line's own total and run rate, and the Clock's totals blocks (the direct perspectives and the
   indirect layer), made again from the lines, so every figure the Clock shows carries the same account.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import polars as pl

from billpaid import elexon_record, generators_share
from billpaid import register as register_mod
from billpaid.money import PERSPECTIVES, latest_real_factor, rate_per_second
from billpaid.schemes import vat as vat_mod

LAST_CLOSED_YEAR = 2024          # the last whole year a primary record replaces (the paper's headline runs 2002-2024)
ANNUAL_SCHEMA = {"year": "Int64", "cost_gbp": "Float64", "cost_gbp_2024": "Float64"}


def apply(doc: dict, root: Path) -> dict:
    """A copy of a results file, counted as the paper counts the bill already paid."""
    return counted(doc, root)[0]


def counted(doc: dict, root: Path, offshore_local_tariffs: str | None = None,
            tnuos_gen_share: str | None = None) -> tuple[dict, list[int], dict]:
    """(doc, the years of wind constraint payments from National Grid's record, the generators' share table).
    `offshore_local_tariffs` / `tnuos_gen_share`: the generators' share line's named inputs (None: the pinned
    values; billpaid.generators_share)."""
    doc = regrid(doc, root)
    doc = rebalance(doc, root)
    doc = recm(doc, root)
    doc, _, national_grid = elexon_record.apply(doc, root, LAST_CLOSED_YEAR)
    doc, table = generators_share.apply(doc, root, offshore_local_tariffs, tnuos_gen_share)
    _settle(doc)
    _totals(doc)
    return doc, national_grid, table


def regrid(doc: dict, root: Path) -> dict:
    """A copy of a results file with the grid line's years to LAST_CLOSED_YEAR on the pinned run file's gas-led
    alternative (billpaid.register.road_from_engine, GO5), by the model's own rules: the line is the charge as paid
    less the alternative's; its 2024 prices by the calendar rule; the VAT line moved by the VAT rate times
    households' share of the change; each line's total, and the grid line's run rate and share of the charge, moved
    with its years. A year whose alternative already equals the run file's is not touched."""
    doc = copy.deepcopy(doc)
    tnuos, vat = _line(doc, "tnuos"), _line(doc, "vat")
    road = register_mod.road_from_engine(root)["tnuos"]["years"]
    alternative = {r["year"]: r for r in tnuos["extras"]["road_annual"]}
    share = {r["year"]: r["share"] for r in vat["extras"]["domestic_share"]}
    vat_rows = {r["year"]: r for r in vat["annual"]["rows"]}
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    latest = max(r["year"] for r in tnuos["annual"]["rows"])
    moved_line = moved_vat = 0.0
    for r in tnuos["annual"]["rows"]:
        y = r["year"]
        if y > LAST_CLOSED_YEAR or road[y] == alternative[y]["cost"]:
            continue
        change = road[y] - alternative[y]["cost"]      # the alternative's grid rises by this; the line falls by it
        alternative[y]["cost"] = road[y]
        r["cost_gbp"] -= change
        r["cost_gbp_2024"] = elexon_record._real(r["cost_gbp"], y, deflators)
        v = vat_rows[y]
        v["cost_gbp"] -= vat_mod.RATE * share[y] * change
        v["cost_gbp_2024"] = elexon_record._real(v["cost_gbp"], y, deflators)
        moved_line -= change
        moved_vat -= vat_mod.RATE * share[y] * change
        if y == latest:
            tnuos["runrate_gbp_per_year"] -= change
            vat["runrate_gbp_per_year"] -= vat_mod.RATE * max(share.items())[1] * change
    if moved_line:
        raw = math.fsum(r["cost"] for r in tnuos["extras"]["raw_annual"])
        tnuos["cumulative_gbp"] += moved_line
        tnuos["attribution_pct"] = tnuos["cumulative_gbp"] / raw
        vat["cumulative_gbp"] += moved_vat
    return doc


def _settled_bsuos_2025(root: Path, cutoff: str | None = None) -> float | None:
    """Settled 365-day calendar 2025 gross BSUoS (£ cash) from the local snapshot store, pinned strictly to
    snapshots retrieved at or before `cutoff` (the document's `meta.generated_at`, matching
    `elexon_record._cutoff`). Prevents later daily Subsidy Clock fetches from changing frozen `figures.json`
    reproducibility (1.9.1, C-1)."""
    bs_dir = root / "data" / "raw" / "bsuos" / "daily"
    if not bs_dir.is_dir():
        return None
    frames = []
    for pdir in sorted(p for p in bs_dir.iterdir() if p.is_dir()):
        versions = sorted(v for v in pdir.iterdir()
                          if (v / "manifest.json").is_file() and (cutoff is None or v.name <= cutoff))
        if versions:
            frames.append(pl.read_parquet(versions[-1] / "data.parquet"))
    if not frames:
        return None
    df = pl.concat(frames)
    if not df.height:
        return None
    y25 = df.filter(pl.col("date").dt.year() == LAST_CLOSED_YEAR + 1).group_by("date").agg(pl.col("cost_gbp").sum())
    if y25.height != 365:
        return None
    return math.fsum(y25["cost_gbp"].to_list())


def rebalance(doc: dict, root: Path) -> dict:
    """1.9.0 / 1.9.1 (C-1): put the BSUoS line's alternative (GO4) on the pinned run file for every year the run
    file covers (2002-2025), and reconcile 2025 raw BSUoS to NESO's settled 365-day 2025 snapshot pinned strictly to
    the document's `meta.generated_at` cut-off so `figures.json` is byte-for-byte invariant to later daily fetches.
    Keeps constraints + constraint_turnup + bsuos == raw - GO4."""
    doc = copy.deepcopy(doc)
    bs = _line(doc, "bsuos")
    road = register_mod.road_from_engine(root)["bsuos"]["years"]
    alternative = {r["year"]: r for r in bs["extras"]["road_annual"]}
    raw_map = {r["year"]: r for r in bs["extras"]["raw_annual"]}
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    gen_at = doc.get("meta", {}).get("generated_at")
    cutoff = elexon_record._cutoff(doc) if gen_at else None
    settled_25 = _settled_bsuos_2025(root, cutoff=cutoff) if cutoff else None
    moved = 0.0
    for r in bs["annual"]["rows"]:
        y = r["year"]
        if y not in road or y not in alternative:
            continue
        delta_y = 0.0
        if y == LAST_CLOSED_YEAR + 1 and settled_25 is not None and y in raw_map:
            if abs(settled_25 - raw_map[y]["cost"]) > 1e-6:
                delta_y += settled_25 - raw_map[y]["cost"]
                raw_map[y]["cost"] = settled_25
        if abs(road[y] - alternative[y]["cost"]) > 1e-6:
            delta_y -= (road[y] - alternative[y]["cost"])
            alternative[y]["cost"] = road[y]
        if delta_y:
            r["cost_gbp"] += delta_y
            r["cost_gbp_2024"] = elexon_record._real(r["cost_gbp"], y, deflators)
            moved += delta_y
    if moved:
        raw = math.fsum(r["cost"] for r in bs["extras"]["raw_annual"])
        bs["cumulative_gbp"] += moved
        bs["attribution_pct"] = bs["cumulative_gbp"] / raw if raw else 0.0
    return doc


def recm(doc: dict, root: Path) -> dict:
    """1.9.0: put the Capacity Market's net-zero share on the pinned engine release (v4-s48) for every year
    present in the Capacity Market line (including 2025 and any carried-forward year)."""
    doc = copy.deepcopy(doc)
    cm = _line(doc, "capacity_market")
    pinned = register_mod.load_pinned(root)
    cm_tab = register_mod.cm_share_from_engine(root, pinned)
    years_tab = cm_tab["years"]
    last_y = max(years_tab)
    raw_map = {r["year"]: r["cost"] for r in cm["extras"]["raw_annual"]}
    share_rows = {r["year"]: r for r in cm["extras"]["netzero_share"]}
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    moved = 0.0
    for r in cm["annual"]["rows"]:
        y = r["year"]
        src_y = y if y in years_tab else last_y
        sh = years_tab[src_y]
        if y in share_rows:
            share_rows[y]["share"] = sh["share"]
            share_rows[y]["share_low"] = sh["share_low"]
            share_rows[y]["share_high"] = sh["share_high"]
            if "basis" in share_rows[y]:
                share_rows[y]["basis"] = "engine" if y in years_tab else f"carried forward from {last_y}"
        new_cost = raw_map[y] * sh["share"]
        if abs(new_cost - r["cost_gbp"]) > 1e-6:
            moved += new_cost - r["cost_gbp"]
            r["cost_gbp"] = new_cost
            r["cost_gbp_2024"] = elexon_record._real(new_cost, y, deflators)
    if moved:
        raw = math.fsum(r["cost"] for r in cm["extras"]["raw_annual"])
        cm["cumulative_gbp"] += moved
        cm["attribution_pct"] = cm["cumulative_gbp"] / raw if raw else 0.0
        # keep run rate consistent with the updated latest share
        latest_sh = years_tab[last_y]["share"]
        raw_rr = cm["extras"].get("raw_runrate_gbp_per_year")
        if raw_rr is not None:
            cm["runrate_gbp_per_year"] = raw_rr * latest_sh
        else:
            latest_row = max(cm["annual"]["rows"], key=lambda x: x["year"])
            cm["runrate_gbp_per_year"] = latest_row["cost_gbp"]
    return doc


def _line(doc: dict, line: str) -> dict:
    return next(s for s in doc["model"]["schemes"] if s["scheme_id"] == line)


def _rows_total(s: dict) -> float:
    return math.fsum(r["cost_gbp"] for r in s["annual"]["rows"])


def _settle(doc: dict) -> None:
    """The new line as a whole line of the file (every field a line carries, its run rate the last year's cost), and
    the VAT line recomputed cleanly across every base line and every year (fixing 2025/2026 carry-forward VAT
    consistency)."""
    gs, vat = _line(doc, generators_share.LINE), _line(doc, "vat")
    rows = gs["annual"]["rows"]
    last = max(rows, key=lambda r: r["year"])
    gs.update({
        "annual": {"schema": ANNUAL_SCHEMA, "rows": rows},
        "runrate_gbp_per_year": last["cost_gbp"],
        "data_to": f"{last['year']}-12-31",
        "attribution_pct": 1.0,
        "attribution_note": ("The generators' share of balancing (BSUoS) charges above the gas-led "
                             "alternative, times the share of GB output made by stations with no subsidy."),
        "carry_with": None,
    })
    order = ["scheme_id", "label", "perspectives", "cadence", "annual", "cumulative_gbp", "runrate_gbp_per_year",
             "data_to", "layer", "attribution_pct", "attribution_note", "attribution_confidence", "extras", "carry_with"]
    for k in [k for k in gs if k not in order]:
        order.append(k)
    reordered = {k: gs[k] for k in order}
    gs.clear()
    gs.update(reordered)
    # Recompute VAT cleanly from all counted base lines (every scheme except vat and ccl) for every year
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    base_schemes = [s for s in doc["model"]["schemes"]
                    if s["scheme_id"] not in ("vat", *vat_mod.NOT_IN_BASE)]
    share_map = {r["year"]: r["share"] for r in vat["extras"]["domestic_share"]}
    latest_share = share_map[max(share_map)]
    by_year: dict[int, float] = {}
    for s in base_schemes:
        for r in s["annual"]["rows"]:
            by_year[r["year"]] = by_year.get(r["year"], 0.0) + r["cost_gbp"]
    for r in vat["annual"]["rows"]:
        y = r["year"]
        sh = share_map.get(y, latest_share)
        r["cost_gbp"] = vat_mod.RATE * sh * by_year.get(y, 0.0)
        r["cost_gbp_2024"] = elexon_record._real(r["cost_gbp"], y, deflators)
    vat["extras"]["base_lines"] = [s["scheme_id"] for s in base_schemes]
    vat["cumulative_gbp"] = _rows_total(vat)
    factor = vat_mod.RATE * latest_share
    vat["runrate_gbp_per_year"] = factor * math.fsum(s["runrate_gbp_per_year"] for s in base_schemes)
    if vat.get("carry_with") is not None:
        vat["carry_with"] = {s["scheme_id"]: factor for s in base_schemes}


def _block(members: list[dict], factor: float) -> dict:
    """A totals block made from its lines, as billpaid.money._aggregate makes it."""
    by_year: dict[int, list[float]] = {}
    real = all(all("cost_gbp_2024" in r for r in s["annual"]["rows"]) for s in members)
    for s in members:
        for r in s["annual"]["rows"]:
            y = by_year.setdefault(r["year"], [0.0, 0.0])
            y[0] += r["cost_gbp"]
            y[1] += r.get("cost_gbp_2024", 0.0)
    years = sorted(by_year)
    schema = dict(ANNUAL_SCHEMA) if real else {"year": "Int64", "cost_gbp": "Float64"}
    rows = [{"year": y, "cost_gbp": by_year[y][0], **({"cost_gbp_2024": by_year[y][1]} if real else {})} for y in years]
    runrate = sum(s["runrate_gbp_per_year"] for s in members)
    out = {"cumulative_gbp": sum(s["cumulative_gbp"] for s in members),
           "runrate_gbp_per_year": runrate,
           "rate_gbp_per_sec": rate_per_second(runrate),
           "annual": {"schema": schema, "rows": rows},
           "since_year": years[0] if years else None}
    if real:
        out["cumulative_gbp_2024"] = math.fsum(r["cost_gbp_2024"] for r in rows)
    out["runrate_gbp_per_year_2024"] = runrate * factor
    out["rate_gbp_per_sec_2024"] = out["rate_gbp_per_sec"] * factor
    return out


def _totals(doc: dict) -> None:
    m = doc["model"]
    deflators = pl.DataFrame(doc["deflators"]["rows"],
                             schema={k: getattr(pl, v) for k, v in doc["deflators"]["schema"].items()}, orient="row")
    factor = latest_real_factor(deflators)
    direct = [s for s in m["schemes"] if s["layer"] == "direct"]
    m["perspectives"] = {p: _block([s for s in direct if p in s["perspectives"]], factor) for p in PERSPECTIVES}
    m["indirect"] = _block([s for s in m["schemes"] if s["layer"] == "indirect"], factor)
