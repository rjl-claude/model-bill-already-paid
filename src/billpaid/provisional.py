"""2025, the provisional year (version 1.1.0, part 3, aios-harness#224; ADR 0226).

Every line's 2025 figure for the paper, kept out of the 2002-2024 headline. A line 1.0.0 holds the whole of 2025
for keeps its 1.0.0 value. A line 1.0.0 stops before 2025 takes its published 2025 figure, read the way 1.0.0 reads
the line's closed years. The method is written down in docs/figures.md, "2025, the provisional year".
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

import polars as pl
import yaml

from billpaid import register as reg_mod
from billpaid.calendar_years import OBLIGATION_YEAR_LINES
from billpaid.money import add_real
from billpaid.schemes import vat as vat_mod

ROOT = Path(__file__).resolve().parents[2]
YEAR = 2025
MEASURES = {"real": "cost_gbp_2024", "cash": "cost_gbp"}
# 1.0.0 holds the whole of 2025 for these lines: their data run into 2026
FROM_1_0_0 = ("cfd_renewable", "constraints", "capacity_market", "constraint_turnup", "bsuos",
              "generators_share")   # 1.6.0: its 2025 row is billpaid.generators_share's, from the same sources
# where each line's 2025 figure comes from: `<line>.2025.source`, for the paper's annexes
SOURCES = {
    "cfd_renewable": "1.0.0 (LCCC settlement), the whole year",
    "constraints": "1.0.0 (Elexon), the whole year",
    "capacity_market": "LCCC payments x Report No. 1 release {no1} net-zero share, the whole year",
    "constraint_turnup": "1.0.0 (Elexon, estimated), the whole year",
    "bsuos": "NESO settled daily BSUoS 2025 above Report No. 1 release {no1} gas-led alternative, the whole year",
    "ro": ("Calendarised 2025 (0.25 x FY 2024-25 + 0.75 x FY 2025-26, ending 31 Dec 2025) from Ofgem ROCs "
           "presented and buy-out fund redistributed; provisional: 2025-26 late-payment fund not yet paid out"),
    "fit": ("Calendarised 2025 (0.25 x FY 2024-25 + 0.75 x FY 2025-26, ending 31 Dec 2025) from Ofgem FiT "
            "levelisation fund and quarterly reports 61-64; provisional: before 2025-26 annual reconciliation"),
    "ccl": ("HMRC Environmental Taxes Bulletin, 31 Mar 2026, Table 1b, electricity, calendar 2025 (shared cost "
            "register v4-s43); provisional"),
    "carbon": ("Report No. 1's release {no1}, carbon in the wholesale price 2025; provisional there (CPS and "
               "UK ETS auction receipts not yet final)"),
    "tnuos": ("NESO final TNUoS reports 2024-25 and 2025-26 (shared cost register v4-s43), above the gas-led "
              "alternative of Report No. 1's release {no1}"),
    "vat": "1.0.0's rule on every calendarised 2025 line above, the Climate Change Levy apart",
    "generators_share": ("The shared cost register's volumetric generator BSUoS 2025 (zero post-CMP308) and Report "
                         "No. 1's release {no1}, times the share of GB 2025 output with no subsidy"),
    "sizewell_c": ("Sizewell C First Charging Year statutory allocation (4 Nov–31 Dec 2025, 58 days; £198.23m "
                   "nominal reconciling with model-bill-still-to-come v1.6.1 from 1 Jan 2026; LCCC actual Dec 2025 "
                   "supplier cash receipts £85.36m)"),
}
# lines read from the shared cost register, as 1.0.0 reads their closed years (billpaid.register.REF_LINES)
FROM_REGISTER = ("ccl",)


def _pinned(root: Path) -> dict:
    """The pinned shared cost register with the Clock's findings applied, exactly as 1.0.0's build reads it."""
    from billpaid import findings as findings_mod
    pinned = reg_mod.load_pinned(root)
    pinned["selection"] = findings_mod.load(root / "reference" / "clock_findings.yaml", pinned["register"],
                                            product=pinned["product"])
    return pinned


def register_line(root: Path, line: str) -> dict[int, float]:
    """£ cash by year: the line as the pinned shared cost register holds it for the Clock, every year it has."""
    pinned = _pinned(root)
    vals = reg_mod.line_values(pinned["register"], pinned["product"], reg_mod.REF_LINES[line],
                               pinned["selection"])
    return {y: v * 1e6 for y, v in vals.items()}


def sources(root: Path = ROOT) -> dict:
    """The saved sources 2025 reads beyond the frozen file, as pinned (for the figures file's meta)."""
    return yaml.safe_load((root / "reference" / "provisional_2025.yaml").read_text())["sources"]


def source(root: Path, name: str) -> bytes:
    """A saved source named in reference/provisional_2025.yaml, refused if its fingerprint is not the pinned one."""
    pin = sources(root)[name]
    data = (root / pin["file"]).read_bytes()
    fp = hashlib.sha256(data).hexdigest()
    if fp != pin["sha256"]:
        raise ValueError(f"{pin['file']} has sha256 {fp}, not the pinned {pin['sha256']}")
    return data


def _page_text(data: bytes) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", data.decode("utf-8"), flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def ro_outturn(root: Path, year: str) -> float:
    """£ cash: the RO's value for an obligation year (`year` like "2025-26") by Ofgem's definition, ROCs presented
    x (buy-out price + recycle value), from Ofgem's ROCs-presented and buy-out redistribution page (UK total row):
    ROCs presented x buy-out price + the buy-out fund redistributed. The late-payment fund, paid out later, is
    not in it."""
    t = _page_text(source(root, f"ofgem-ro-{year}"))
    price = re.search(r"making a buy-out payment of £(\d+\.\d{2}) per Renewables Obligation Certificate", t)
    total = re.search(r"\bTotal ([\d,]+) ([\d,]+) [\d.]+% £[\d,.]+ £([\d,]+)", t)
    if not (price and total):
        raise ValueError(f"Ofgem RO {year}: buy-out price or the total row moved")
    rocs, redistributed = (int(total.group(i).replace(",", "")) for i in (2, 3))
    pence = round(float(price.group(1)) * 100)
    return rocs * pence / 100 + redistributed


def _deflators(doc: dict) -> pl.DataFrame:
    t = doc["deflators"]
    return pl.DataFrame(t["rows"], schema={k: getattr(pl, v) for k, v in t["schema"].items()}, orient="row")


def _real(doc: dict, line: str, cash: float, *, basis: str = "calendar") -> float:
    """2024 prices: calendar years at their calendar CPIH index; obligation-year memos by quarter."""
    t = add_real(pl.DataFrame({"year": [YEAR], "cost_gbp": [float(cash)]},
                              schema={"year": pl.Int64, "cost_gbp": pl.Float64}), _deflators(doc), basis)
    return t["cost_gbp_2024"][0]


def carbon(run: dict) -> dict[str, float]:
    """£ cash, 2025: the carbon in the wholesale price (NZ1c, GB) and the part collected as tax on power, from
    No. 1's pinned run file (provisional there), read as billpaid.register.carbon_from_engine reads 2002-24."""
    row, bill = run["carbon_crosscheck"][str(YEAR)], run["bills"][str(YEAR)]["nz1c"]
    if bill.get("geo") != "GB" or abs(bill["national_gbp_m_nominal"] - row["in_wholesale_gbp_m"]) > 1e-6:
        raise ValueError(f"carbon {YEAR}: run file's NZ1c and carbon_crosscheck disagree, or not GB")
    total, tax = row["in_wholesale_gbp_m"] * 1e6, row["collected_gbp_m"] * 1e6
    return {"carbon": total, "carbon.tax_collected": tax, "carbon.rest_in_price": total - tax}


def tnuos_parts(root: Path) -> tuple[dict[int, float], dict[int, float]]:
    """(raw, alternative), £ cash by year: the whole TNUoS charge less the generators' share, as the register
    holds it for the Clock, and the gas-led alternative's (the engine's GO5, power stations' share removed: from
    2010 the onshore network's share alone, 1.8.0), each
    read as 1.0.0 reads them (billpaid.register)."""
    return register_line(root, "tnuos"), reg_mod.road_from_engine(root)["tnuos"]["years"]


# 1.9.1 (N-1): Sizewell C First Charging Year (4 Nov 2025 – 31 Mar 2027, FIRST_CY_AR = £1,443,625,216.26 nominal)
# exact 58-day 4 Nov – 31 Dec 2025 statutory allocation (`szc.elapsed_2025.nominal` in model-bill-still-to-come v1.6.1),
# so billpaid (through 31 Dec 2025) + billtocome (from 1 Jan 2026) cover 100.00% of First Charging Year with zero days
# and zero pounds missed or double-counted.
SZC_FIRST_CY_2025_NOMINAL = 198_230_486.1037212


def sizewell_c_lccc_december(root: Path) -> float:
    """£ cash, Dec 2025: actual supplier cash payments to LCCC in December 2025 (Actual_Supplier_Payments_GBP),
    verifying the pinned LCCC source file."""
    doc = json.loads(source(root, "lccc-nuclear-rab-actual"))
    rows = [r for r in doc["result"]["records"] if r["Month"].startswith(f"{YEAR}-")]
    if [r["Month"][:7] for r in rows] != [f"{YEAR}-12"]:
        raise ValueError(f"Sizewell C levy: expected December {YEAR} only, got {[r['Month'] for r in rows]}")
    return float(rows[0]["Actual_Supplier_Payments_GBP"])


def sizewell_c(root: Path) -> float:
    """£ cash (nominal), 2025 (1.9.1, N-1): exact 58-day (4 Nov – 31 Dec 2025) statutory allocation of Sizewell C's
    First Charging Year Allowed Revenue (£1,443,625,216.26 nominal, matching `model-bill-still-to-come` v1.6.1's
    `szc.elapsed_2025.nominal` = £198,230,486.10). Also validates the pinned LCCC December 2025 cash receipts file."""
    sizewell_c_lccc_december(root)
    return SZC_FIRST_CY_2025_NOMINAL


def vat(lines: dict[str, float], share: float) -> float:
    """£ cash: VAT on households' share of `lines` ({line: £ cash}), 1.0.0's rule (billpaid.schemes.vat): 5% of
    households' share, the Climate Change Levy apart, which households do not pay."""
    return vat_mod.RATE * share * sum(v for line, v in lines.items() if line not in vat_mod.NOT_IN_BASE)


def _put(out: dict, doc: dict, key: str, line: str, cash: float, *, basis: str = "calendar") -> None:
    out[f"{key}.{YEAR}.cash"], out[f"{key}.{YEAR}.real"] = cash, _real(doc, line, cash, basis=basis)


def build(out: dict, doc: dict, run: dict, root: Path = ROOT) -> None:
    """Add the 2025 keys to `out` from `doc`, the frozen results file (through account.counted), `run`, No. 1's
    pinned run file, and the pinned sources under `root`.
    1.9.0 (M2A-02 & X-01): RO and FiT are strictly calendarised to calendar year 2025 (0.25 x FY 2024-25 + 0.75 x
    FY 2025-26, ending 31 Dec 2025) and deflated on calendar CPIH; obligation-year 2025-26 totals are retained as
    explicit memo keys (`ro.obligation_year.2025.*`, `fit.obligation_year.2025.*`)."""
    from billpaid import outline_sources
    for s in doc["model"]["schemes"]:
        if s["scheme_id"] not in FROM_1_0_0:
            continue
        r = next(r for r in s["annual"]["rows"] if r["year"] == YEAR)
        for m, col in MEASURES.items():
            out[f"{s['scheme_id']}.{YEAR}.{m}"] = r[col]
    for line in FROM_REGISTER:
        _put(out, doc, line, line, register_line(root, line)[YEAR])
    # RO and FiT: record FY 2025-26 obligation-year memos and calendarise CY 2025 = 0.25 * FY24 + 0.75 * FY25
    ro_fy25 = ro_outturn(root, "2025-26")
    fit_fy25 = register_line(root, "fit")[YEAR]
    _put(out, doc, "ro.obligation_year", "ro", ro_fy25, basis="obligation_apr")
    _put(out, doc, "fit.obligation_year", "fit", fit_fy25, basis="obligation_apr")
    ro_cy25 = 0.25 * out[f"ro.obligation_year.{YEAR - 1}.cash"] + 0.75 * ro_fy25
    fit_cy25 = 0.25 * out[f"fit.obligation_year.{YEAR - 1}.cash"] + 0.75 * fit_fy25
    _put(out, doc, "ro", "ro", ro_cy25)
    _put(out, doc, "fit", "fit", fit_cy25)
    ro_gb_sh = outline_sources.ro_gb_share_cy(root, [YEAR])[YEAR]
    out[f"ro.gb_share.{YEAR}"] = ro_gb_sh
    _put(out, doc, "ro.gb", "ro", ro_cy25 * ro_gb_sh)
    # Carbon, TNUoS, Sizewell C
    for key, cash in carbon(run).items():
        _put(out, doc, key, "carbon", cash)
    raw, alt = (v[YEAR] for v in tnuos_parts(root))
    _put(out, doc, "tnuos.raw", "tnuos", raw)
    _put(out, doc, "tnuos.alternative", "tnuos", alt)
    _put(out, doc, "tnuos", "tnuos", raw - alt)
    out[f"tnuos.alternative.{YEAR}.basis"] = "modelled"
    # BSUoS raw & alternative 2025 (from doc after account.rebalance)
    bs_s = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == "bsuos")
    bs_raw_25 = next(r["cost"] for r in bs_s["extras"]["raw_annual"] if r["year"] == YEAR)
    bs_alt_25 = next(r["cost"] for r in bs_s["extras"]["road_annual"] if r["year"] == YEAR)
    _put(out, doc, "bsuos.raw", "bsuos", bs_raw_25)
    _put(out, doc, "bsuos.alternative", "bsuos", bs_alt_25)
    out[f"bsuos.alternative.{YEAR}.basis"] = "modelled"
    _put(out, doc, "sizewell_c", "sizewell_c", sizewell_c(root))
    out.update({"sizewell_c.basis": "measured", "sizewell_c.confidence": "high", "sizewell_c.layer": "direct"})
    # VAT: 1.0.0's rule on every calendarised 2025 line above (incl. Sizewell C), CCL apart
    v = next(s for s in doc["model"]["schemes"] if s["scheme_id"] == "vat")["extras"]
    share = next(r["share"] for r in v["domestic_share"] if r["year"] == YEAR)
    base = {line: out[f"{line}.{YEAR}.cash"] for line in [*v["base_lines"], "sizewell_c"]}
    _put(out, doc, "vat", "vat", vat(base, share))
    out[f"vat.domestic_share.{YEAR}"] = share
    out[f"carbon.{YEAR}.basis"] = "modelled"
    _totals(out, run["meta"]["engine_version"])
    # Ruling D5 & M-7 split (measured_ledgers + allocated_tax_and_vat == cash_and_tax; + modelled_uplifts == all)
    for m in MEASURES:
        direct_25 = sum(out[f"{k}.{YEAR}.{m}"] for k in ("ro", "fit", "cfd_renewable", "sizewell_c", "constraints"))
        ccl_25 = out[f"ccl.{YEAR}.{m}"]
        ctax_25 = out[f"carbon.tax_collected.{YEAR}.{m}"]
        ct_pre_vat = direct_25 + ctax_25
        mu_pre_vat = out[f"carbon.rest_in_price.{YEAR}.{m}"] + sum(
            out[f"{k}.{YEAR}.{m}"] for k in ("tnuos", "bsuos", "constraint_turnup", "capacity_market", "generators_share"))
        ml_25 = direct_25 + ccl_25
        atv_25 = ctax_25 + vat_mod.RATE * share * ct_pre_vat
        out[f"measured_ledgers.{YEAR}.{m}"] = ml_25
        out[f"allocated_tax_and_vat.{YEAR}.{m}"] = atv_25
        out[f"cash_and_tax.{YEAR}.{m}"] = ml_25 + atv_25
        out[f"modelled_uplifts.{YEAR}.{m}"] = mu_pre_vat * (1.0 + vat_mod.RATE * share)


def _totals(out: dict, no1: str) -> None:
    """direct, indirect and all for 2025, and all's measured, modelled and estimated parts (each line's basis)."""
    for line, text in SOURCES.items():
        out[f"{line}.{YEAR}.source"] = text.replace("{no1}", no1)   # 1.8.0: the pinned release's name
        for m in MEASURES:
            v = out[f"{line}.{YEAR}.{m}"]
            for key in (f"{out[f'{line}.layer']}.{YEAR}.{m}", f"all.{YEAR}.{m}",
                        f"all.{YEAR}.{out[f'{line}.basis']}.{m}"):
                out[key] = out.get(key, 0.0) + v
