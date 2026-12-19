"""The paper's figures file (version 1.1.0, part 1, aios-harness#222): every figure Report No. 2 prints from
the bill already paid, flat and read by key, like model-bill-still-to-come's `results/figures.json`.

It is built from the frozen results file the paper pins (`results/clock.json` as committed at FROZEN_REF,
9 Nov 2026, sha256 FROZEN_SHA256), not from a new run, through the one account (billpaid.account.counted): each key
is a 1.0.0 value, or a sum, ratio or product of them by 1.0.0's own rules, except where a later version puts a
1.0.0 value back on a primary record or on Report No. 1's pinned release (wind constraint payments, 1.2.0 and
1.5.0; the grid line's gas-led alternative, 1.8.0). The keys are listed in docs/figures.md.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import polars as pl

from billpaid import (account, bridge, calendar_years, checks, elexon_record, generators_share, mbss, outline,
                      outline_sources, provisional, ranges)
from billpaid.money import REAL_BASE_YEAR, add_real
from billpaid.results import MODEL, model_version
from billpaid.schemes import vat as vat_mod

FROZEN_REF = "2a63b034"
FROZEN_PATH = "results/clock.json"
FROZEN_FILE = "reference/frozen/clock-1.0.0.json"
FROZEN_SHA256 = "738ac005d5fca69015139cbf6857fa1cf87320c6e16a8a234fcdf1557f2f059b"
LAST_CLOSED_YEAR = 2024          # the headline runs 2002-2024; 2025, the provisional year: billpaid.provisional


def frozen_bytes(root: Path) -> bytes:
    """The frozen 1.0.0 results file, read directly from its vendored snapshot on disk (1.9.0, M2A-08:
    zero .git dependency)."""
    return (root / FROZEN_FILE).read_bytes()


def frozen_results(root: Path) -> dict:
    """The frozen results file, refused if its fingerprint is not the pinned one."""
    data = frozen_bytes(root)
    fp = hashlib.sha256(data).hexdigest()
    if fp != FROZEN_SHA256:
        raise ValueError(f"{FROZEN_FILE} (frozen {FROZEN_PATH} at {FROZEN_REF}) has sha256 {fp}, not the pinned {FROZEN_SHA256}")
    return json.loads(data)


# Each line's basis (aios-harness#222), read from 1.0.0's own account of the line: measured (payments or
# receipts as recorded), modelled (a share or alternative taken from the pinned gas model) or estimated.
BASIS = {
    "cfd_renewable": "measured",      # LCCC settlement payments
    "constraints": "measured",        # Elexon's accepted wind bids from 2016; National Grid's record 2010-2015
    "ro": "measured",                 # Ofgem annual reports
    "fit": "measured",                # the levelisation fund, Ofgem
    "ccl": "measured",                # HMRC receipts, electricity's published share
    "capacity_market": "modelled",    # LCCC payments times the gas model's net-zero share
    "carbon": "modelled",             # the gas model's carbon in the price (2005-2012 estimated: carbon.<year>.basis)
    "tnuos": "modelled",              # the charge above the gas model's alternative
    "bsuos": "modelled",              # the same, net of the constraint lines
    "vat": "modelled",                # 5% on households' share, the share from the gas model
    "constraint_turnup": "estimated",  # 1.0.0: "Estimated cost of paying other stations..."
    "sizewell_c": "measured",         # 2025 only (part 3): suppliers' levy payments to LCCC, from 1 Dec 2025
    # 1.6.0 (ADR 0264): the generators' share above the alternative times the share of output with no subsidy
    "generators_share": "estimated",
}
NO_CONFIDENCE = "high"   # 1.0.0 gives no confidence for the direct lines: counted in full, as paid

# Every kind of key, with its meaning: the file's `meta.keys`, and docs/figures.md lists the same.
# A <name> stands for any of PLACEHOLDERS[name]; each key in the file matches exactly one template.
PLACEHOLDERS = {
    "line": "|".join(BASIS),
    "total": "direct|indirect|all|cash_and_tax|modelled_uplifts|measured_ledgers|allocated_tax_and_vat",
    "year": r"\d{4}",
    "m": "real|cash",
    "part": "tax_collected|rest_in_price", "grid": "tnuos|bsuos", "side": "raw|alternative",
    "end": "central|low|high", "bound": "low|high", "technology": "[a-z0-9_]+", "tm": "cash|mwh|share",
    "rec": r"divergence_pct|bottom_up\.cash|official\.cash|tolerance_pct|matched_days",
    "cc": "estimate|accepted_offers|accepted_offers_wind", "when": "from|to", "d": "cpih|to_2024",
    "step": "|".join([bridge.START, *(name for name, _, _ in bridge.STEPS), bridge.END]),
    "basis": "measured|modelled|estimated",
    "ranged": "carbon|constraint_turnup|generators_share|tnuos|bsuos",
    "gen": "ro|cfd|fit|renewables|total",
    "check": r"hmrc\.ccl|ofgem\.ro|ofgem\.fit|obr\.levies|ofgem\.price_cap_policy_costs",
    "cs": "model|reference|gap|ratio",
    "area": "gb|uk",
    "pt": "2005_2012|2013_2020|2021_on",
    "ptw": "method|sources|vat",
    "nc": "whd|crc",
    "gl": "ro|cfd",
    "obl": "ro|fit",
    "gsopt": "with_offshore_local|with_onshore_tnuos_gen_share",
    "option": ("carbon_tax_only|no_carbon|ccl_above_2001|no_ccl|grid_whole|cm_whole_levy|energy_saving_schemes"
               "|no_grid_balancing|no_generators_share|uk_unilateral"),
}
MONEY = "real: £ in 2024 prices (CPIH); cash: £ as paid"
KEYS = {
    "<line>.<year>.<m>": (f"each line, each year, 2002-2024 where 1.0.0 has the year, and 2025, the provisional "
                          f"year, for every line ({MONEY})"),
    "<line>.2025.source": "where the line's 2025 figure comes from, and why it is provisional",
    "all.2025.<basis>.<m>": "the 2025 total's measured, modelled and estimated parts (each line's basis); they add up",
    "<line>.headline.<m>": "each line, 2002-2024",
    "<total>.<year>.<m>": "the direct lines, the indirect lines, or all together, each year (2025 provisional)",
    "<total>.headline.<m>": "the same, 2002-2024",
    "<line>.basis": "measured, modelled or estimated",
    "<line>.confidence": "1.0.0's confidence (high, medium or low); high for the direct lines, which it leaves blank",
    "<line>.layer": "direct or indirect",
    "carbon.<year>.basis": "the carbon line's basis that year (2005-2012 estimated; 2025 modelled, provisional)",
    "carbon.<part>.<year>.<m>": "carbon split: the tax collected by the Treasury, and the rest of the carbon in the price",
    "carbon.<part>.headline.<m>": "the same, 2002-2024",
    "<grid>.<side>.<year>.<m>": "grid (TNUoS) or balancing (BSUoS): the whole charge (raw) and the gas-led alternative's",
    "<grid>.<side>.headline.<m>": "the same, 2002-2024",
    "<grid>.alternative.<year>.basis": "the alternative's basis that year",
    "capacity_market.raw.<year>.<m>": "the Capacity Market levy paid in full",
    "capacity_market.raw.headline.<m>": "the same, 2002-2024",
    "capacity_market.netzero_share.<year>.<end>": "the share of the levy net zero caused (0 to 1)",
    "capacity_market.range.<bound>.<year>.<m>": "the line at the low or high share",
    "capacity_market.range.<bound>.headline.<m>": "the same, 2002-2024",
    "vat.rate": "the VAT rate on households' bills (0 to 1)",
    "vat.domestic_share.<year>": "households' share of the lines VAT is charged on (0 to 1)",
    "cfd_renewable.by_technology.<technology>.<tm>": ("CfD by technology from the first payment to the data's "
                                                     "end: £ cash, MWh, share of the total (all: every technology)"),
    "cfd_renewable.by_technology.to": "the data's end for CfD by technology (a date)",
    "cfd_renewable.reconciliation.<rec>": ("the contract-by-contract CfD payments against LCCC's own daily totals "
                                           "over the matched days: divergence and tolerance in per cent, £ cash"),
    "constraint_turnup.cross_check.<cc>.cash": ("the turn-up estimate beside the offers accepted (all, and while "
                                                "wind was constrained) over the measured window, £ cash"),
    "constraint_turnup.cross_check.<when>": "the measured window's first and last day (dates)",
    "bill.<year>.<m>": "the whole UK electricity bill (DUKES 1.3, ex-VAT)",
    "bill.headline.<m>": "the same, 2002-2024",
    "share_of_bill.<year>": "all lines ex-VAT over the whole UK bill ex-VAT (DUKES 1.3), 2024 prices (0 to 1)",
    "share_of_bill.headline": "the same, 2002-2024",
    "share_of_bill.incl_vat.<year>": ("all lines incl. VAT over the whole UK bill incl. 5% domestic VAT on "
                                      "households' share, 2024 prices (0 to 1)"),
    "share_of_bill.incl_vat.headline": "the same, 2002-2024",
    "households": "Great Britain's households in 2024 (ONS Labour Force Survey)",
    "per_household.headline": "all lines 2002-2024 per GB household, year by year (2024 prices)",
    "per_household.<year>": "all lines that year per GB household (2024 prices)",
    "deflator.<year>.<d>": "CPIH (2015 = 100), and the factor to 2024 prices",
    "bridge.<step>.<year>.<m>": ("the bridge with Report No. 1: each step of the walk from No. 2's money paid "
                                 "(no2_money_paid) to No. 1's extra cost (no1_extra_cost); the steps add up"),
    "bridge.<step>.headline.<m>": "the same, 2002-2024",
    "bridge.<step>.label": "the step's row label in the bridge table",
    "bridge.<step>.kind": "total (the two ends), same, counted_differently or no1_only",
    "bridge.steps": "the steps' names in the walk's order, comma-separated",
    "bridge.no1.version": "the Report No. 1 release the bridge reads (the gas model's version)",
    "bridge.no1.sha256": "that release's run file's fingerprint",
    "<ranged>.range.<bound>.<year>.<m>": ("an estimated line at its low or high, each year it has a range (part 4: "
                                          "constraint turn-up, carbon's estimated years)"),
    "<ranged>.range.<bound>.headline.<m>": "2002-2024, each year with a range at its low or high, central elsewhere",
    "<ranged>.range.years": "the years the line has a range for, comma-separated",
    "<ranged>.range.method": "how the range is made, in words (docs/figures.md, \"The ranges\")",
    "carbon.allowance_price.<end>.<year>": "the allowance price carbon is priced at, central, low and high (EUR/t)",
    "all.headline.<basis>.<m>": ("the 2002-2024 headline's measured, modelled and estimated parts, each line "
                                 "counted by its basis year by year (carbon 2005-2012 estimated); they add up"),
    "range.<bound>.headline.<m>": ("the headline's range (ADR 0234, changed by rulings 13b and 14c in 1.4.0): the "
                                   "headline with the one range of range.lines that moves it furthest, at that end"),
    "range.<bound>.headline.line": "the line that sets that end of the headline's range",
    "range.lines": ("the lines whose ranges set the headline's range, comma-separated (1.4.0: turn-up out, "
                    "ruling 14c)"),
    "bsuos.turnup_range.<bound>.<year>.<m>": ("the BSUoS line with turn-up at its low or high (ruling 14c): turn-up's "
                                              "change taken off it, so their total does not move"),
    "bsuos.turnup_range.<bound>.headline.<m>": "the same, 2002-2024",
    "carbon.pass_through.<pt>.<end>": ("ruling 13b (1.4.0): the share of the carbon charge passed into the price in "
                                       "that period, central, low and high (0 to 1)"),
    "carbon.pass_through.<pt>.years": "the period's years (2021_on runs to 2025, provisional)",
    "carbon.pass_through.<pt>.basis": "where the period's settings come from, in words",
    "carbon.pass_through.<ptw>": "the pass-through bracket's method, sources and VAT, in words",
    "carbon.pass_through.range.<bound>.<year>.<m>": "the carbon line at the low or high pass-through, 2005-2025",
    "carbon.pass_through.range.<bound>.headline.<m>": "the same, 2002-2024",
    "carbon.pass_through.swing.<bound>.<m>": ("the headline's move with the pass-through at its low or high, the VAT "
                                              "on the carbon moved with it, 2002-2024"),
    "carbon.pass_through.headline.<bound>.<m>": "the headline with the pass-through at its low or high, 2002-2024",
    "households.<year>": "Great Britain's households that year (the same as households.gb.<year>), 2002-2025",
    "households.<area>.<year>": "households that year, Great Britain (gb) or the UK (uk), ONS, 2002-2025",
    "per_household.<year>.real": ("money paid per household that year, 2024 prices: each line over its own area's "
                                  "households that year, VAT with its line, added up (ADR 0242); 2025 provisional"),
    "per_household.year_by_year.headline.real": "the per-household figures of 2002-2024 added up",
    "own_bills.per_household.<year>.real": ("on a household's own bills that year: households' share of every line "
                                            "but the CCL, plus VAT, each over its own area's households, 2024 prices"),
    "own_bills.per_household.headline.real": "the same, 2002-2024 added up",
    "who_paid.households.<year>.real": ("1.6.3: the money paid that year on households' own bills, a national "
                                        "total, 2024 prices: households' share of every line but the CCL, plus "
                                        "the VAT line (the money behind own_bills.per_household.<year>.real)"),
    "who_paid.businesses.<year>.real": ("1.6.3: the rest of that year's bill, paid by businesses and the public "
                                        "sector, the whole of the CCL included; households and businesses add up "
                                        "to all.<year>.real"),
    "who_paid.households.headline.real": "the households' total, 2002-2024 added up",
    "who_paid.businesses.headline.real": "the businesses' total, 2002-2024 added up",
    "who_paid.households.headline.share": "households' part of all.headline.real (0 to 1)",
    "option.<option>.headline.<m>": ("the headline under another counting option (outline §6, §8): its lines "
                                     "changed, with the VAT on them; never the paper's figure"),
    "option.no_grid_balancing.less_than_headline.<m>": ("ruling 12e (1.4.0): the headline less the case with none "
                                                        "of the grid and balancing cost above the gas-led "
                                                        "alternative counted, nor its VAT (TNUoS and BSUoS)"),
    "option.no_grid_balancing.words": "that case in words, to print beside the headline",
    "option.uk_unilateral.2025.<m>": ("1.9.1 (M-20): 2025 provisional gross bill under UK-unilateral scope "
                                      "(EU ETS ended 2020, so equal to all.2025)"),
    "option.uk_unilateral.less_than_headline.<m>": ("1.9.1 (M-20): 2002-2024 EU ETS carbon charges and their 5% "
                                                    "domestic VAT excluded under UK-unilateral scope"),
    "option.uk_unilateral.words": "the UK-unilateral counting option in words, matching Report No. 1's scope",
    "measured_ledgers.share_of_all": ("1.9.1 (M-7): strictly measured external ledgers (RO, FiT, CfD, wind "
                                      "constraints, CCL) as a share of all.headline.real (0 to 1)"),
    "energy_saving_schemes.<year>.<m>": ("suppliers' energy-saving schemes on electricity bills (EEC to GBIS), "
                                         "Report No. 1's figure gross of the 2001 scheme; not counted (ADR 0233)"),
    "energy_saving_schemes.headline.<m>": "the same, 2002-2024",
    "energy_saving_schemes.basis": "estimated (the lower end of each scheme's range, as Report No. 1 holds it)",
    "energy_saving_schemes.range.<bound>.<year>.<m>": ("the schemes' line at Report No. 1's lower or upper end of "
                                                       "each scheme (the shared cost register's low and high)"),
    "energy_saving_schemes.range.<bound>.headline.<m>": "the same, 2002-2024",
    "cfd_renewable.by_technology.<technology>.headline.<m>": ("CfD by technology, 2002-2024 (payments from 2016), "
                                                              "LCCC's payments by calendar year (all: every one)"),
    "check.<check>.headline.<cs>": ("a check against a published total, £ cash, over the years both cover: the "
                                      "model, the reference, gap (model less reference), ratio (model over it)"),
    "check.<check>.years": "the years the check covers",
    "check.ofgem.price_cap_policy_costs.<year>.<cs>": ("the price-cap check each financial year from its April, £ "
                                                       "per typical household (ADR 0241)"),
    "check.ofgem.price_cap_policy_costs.<year>.note": "why that year's price-cap ratio stands out, in words",
    "check.ofgem.price_cap_policy_costs.schemes": "the schemes the price-cap check matches, comma-separated",
    "check.ofgem.price_cap_policy_costs.typical_consumption_mwh": "the typical consumption both sides use, MWh a year",
    "check.obr.levies.reference_whole": "the OBR's environmental levies outturn as published, the years of the check",
    "check.obr.levies.not_counted.<nc>": ("a scheme in the OBR's figure the model does not count, ONS's series "
                                          "(whd: Warm Home Discount; crc: CRC Energy Efficiency Scheme), taken off"),
    "check.obr.levies.ons_parts_less_obr": "ONS's series of the OBR figure's parts added up, less the OBR's figure",
    "check.obr.levies.gap.<gl>": "the model's line less ONS's series of it (ro: the RO; cfd: CfDs), the gap's parts",
    "check.<check>.basis": "what each side of the check holds, in words",
    "constraints.national_grid_years": ("the years of wind constraint payments from National Grid's Monthly "
                                        "Balancing Services Summary, comma-separated: every other year is "
                                        "Elexon's own record (1.5.0)"),
    "constraints.spread_years": ("the years among them holding part of an April-March total National Grid printed "
                                 "without months, spread across calendar years by rule (1.5.0)"),
    "generators_share.<grid>.<year>.<m>": ("ADR 0264: the generators' share of the grid (tnuos) or whole balancing "
                                           "(bsuos, switch-off payments and turn-up included, from 1.6.1) cost above "
                                           "the gas-led alternative, before the part paid out of subsidy is taken "
                                           "off; signed"),
    "generators_share.<grid>.headline.<m>": "the same, 2002-2024",
    "generators_share.unsubsidised_share.<year>.<end>": ("the share of the year's output from stations with no "
                                                         "subsidy (0 to 1): central, low and high"),
    "generators_share.generation.<gen>.<year>": ("the output that share is read from, GWh: eligible for the RO, "
                                                 "CfD, Feed-in Tariffs, all renewables, all sources"),
    "generators_share.onshore_tnuos.<year>.<m>": ("1.9.0: onshore locational generator TNUoS above the alternative "
                                                  "(offshore local tariffs out), excluded from the central "
                                                  "bsuos_only generators_share line and kept for transparency"),
    "generators_share.onshore_tnuos.headline.<m>": "the same, 2002-2024",
    "generators_share.offshore_local.<year>.<m>": ("the revenue from offshore local tariffs that year, which only "
                                                   "offshore wind farms pay for their own links to shore, inside the "
                                                   "generators' part of the grid charge as paid; NESO's printed "
                                                   "figure by charging year (75% of the offshore revenue where it is "
                                                   "not printed), by the calendar rule; nil before 2010"),
    "generators_share.offshore_local.headline.<m>": "the same, 2002-2024",
    "generators_share.offshore_local.unsubsidised.<year>.<m>": ("that revenue times the share of output from "
                                                                "stations with no subsidy: what the generators' "
                                                                "share line would hold of it, were it kept in"),
    "generators_share.offshore_local.unsubsidised.headline.<m>": "the same, 2002-2024",
    "option.<gsopt>.generators_share.<year>.<m>": ("the generators' share line under an alternative generator TNUoS "
                                                   "option (with_onshore_tnuos_gen_share or with_offshore_local); "
                                                   "never the paper's central figure"),
    "option.<gsopt>.generators_share.headline.<m>": "the same, 2002-2024",
    "option.<gsopt>.generators_share.range.<bound>.headline.<m>": ("that line at the low or high share of GB output "
                                                                   "with no subsidy, 2002-2024"),
    "option.<gsopt>.vat.<year>.<m>": "the VAT line with that option in place of the central generators' share line",
    "option.<gsopt>.vat.headline.<m>": "the same, 2002-2024",
    "option.<gsopt>.headline.<m>": ("the headline with that option and its VAT in place of the central generators' "
                                    "share line and its VAT, 2002-2024"),
    "option.<gsopt>.per_household.year_by_year.headline.real": ("the per-household figures of 2002-2024 added up, "
                                                                "with that option and its VAT"),
    "option.<gsopt>.bridge.generators_share.headline.<m>": ("the bridge's generators' share step with that option, "
                                                            "2002-2024"),
    "<obl>.obligation_year.<year>.<m>": ("1.9.0 memo: RO or FiT on April-March obligation/scheme years (keyed by "
                                         "start year, deflated on obligation_apr CPIH) for Ofgem/OBR checks"),
    "<obl>.obligation_year.headline.<m>": "the same, obligation years 2002-03 (or 2010-11) to 2024-25",
    "ro.gb_share.<year>": ("1.9.0 (M2A-05): GB share of UK Renewables Obligation ROC obligations by calendar year "
                           "(0 to 1), from Ofgem annual reports and total obligation notices"),
    "ro.gb.<year>.<m>": "1.9.0 (M2A-05): GB-only calendarised Renewables Obligation (ro x ro.gb_share)",
    "ro.gb.headline.<m>": "the same, 2002-2024",
    "all.range.<bound>.headline.<m>": ("1.9.0 (M2A-04): combined multi-line low or high range across all ranged lines "
                                       "(carbon price x pass-through, CM, generators' share, TNUoS, BSUoS) incl. VAT"),
    "constraints.gross.<year>.<m>": ("1.9.0 (M2A-07): gross wind switch-off payments paid to wind farms (demand + "
                                     "generator BSUoS funded), before the demand-side (1 - g) incidence split"),
    "constraints.gross.headline.<m>": "the same, 2010-2024",
    "constraints.so_share.<year>": ("1.9.0 (M2A-07): share of Elexon wind bid volume flagged soFlag=True (system "
                                    "constraints vs energy-balancing bids, 0 to 1), 2016-2025"),
    "constraints.so_flagged.<year>.<m>": ("1.9.0 (M2A-07): system-constraint (soFlag=True) share of gross wind "
                                          "switch-off payments, 2016-2025"),
    "constraints.so_flagged.headline.<m>": "the same, 2016-2024",
    "constraints.energy_balancing.<year>.<m>": ("1.9.0 (M2A-07): energy-balancing (soFlag=False) share of gross "
                                                "wind switch-off payments, 2016-2025"),
    "constraints.energy_balancing.headline.<m>": "the same, 2016-2024",
    "constraint_turnup.gross.<year>.<m>": ("1.9.0 (M2A-07): gross wind constraint turn-up estimate before the "
                                           "demand-side (1 - g) incidence split, 2015-2025"),
    "constraint_turnup.gross.headline.<m>": "the same, 2015-2024",
    "tnuos.alternative.stations_share.<year>": ("power stations' share of the grid charge taken off the gas-led "
                                                "alternative's grid that year (0 to 1): the same share as the "
                                                "actual charge's to 2009, and from 2010 the share of the onshore "
                                                "network alone, offshore wind farms' charges for their own links "
                                                "to shore left out, as the gas-led alternative has no offshore "
                                                "wind; 2002-2025, read from Report No. 1's release"),
    "tnuos.alternative.stations_share.<year>.basis": ("that share's basis that year: measured, or estimated where "
                                                      "it takes a charging year whose revenue from offshore local "
                                                      "tariffs is not printed"),
    "tnuos.raw.stations_share.<year>": ("power stations' share taken off the charge as paid that year (0 to 1), "
                                        "2002-2025: the shared cost register's power stations' part over the whole "
                                        "charge, as the grid line counts it; the charge as paid loses its share "
                                        "charging year by charging year, so it can differ from "
                                        "tnuos.whole_charge.stations_share.<year> by up to about 0.28 points"),
    "tnuos.whole_charge.stations_share.<year>": ("power stations' whole share of the grid charge that year (0 to 1), "
                                                 "2002-2025, from Report No. 1's release by the calendar rule (a "
                                                 "quarter of the charging year before and three quarters of its "
                                                 "own): the like-for-like figure beside the gas-led alternative's "
                                                 "share, tnuos.alternative.stations_share.<year>"),
    "tnuos.alternative.stations_share.estimated_years": "the calendar years whose share is estimated, in words",
    "tnuos.alternative.stations_share.estimated_charging_years": ("the charging years (April to March) that do not "
                                                                  "print the revenue from offshore local tariffs, "
                                                                  "in words"),
    "tnuos.alternative.stations_share.rule_ratio": ("NESO's rule for those years: the share of offshore revenue "
                                                    "taken as recovered from offshore local tariffs (0 to 1)"),
    "tnuos.alternative.stations_share.rule": "that rule in words, with NESO's own sentence and its document",
    "tnuos.alternative.stations_share.offshore_local_ratio.printed_min": ("in the charging years that print both, "
                                                                          "the lowest ratio of the revenue from "
                                                                          "offshore local tariffs to the offshore "
                                                                          "revenue (one year whose offshore row "
                                                                          "nets off the interconnectors left out)"),
    "tnuos.alternative.stations_share.offshore_local_ratio.printed_max": "the same, the highest",
    "constraints.<year>.basis": ("the line's basis that year where it differs from the line's own: estimated in "
                                 "the spread years (their total is measured, its split between years is not)"),
}


def template_regex(template: str) -> str:
    """A key template as a regular expression (each <name> one of PLACEHOLDERS[name])."""
    parts = re.split(r"(<[a-z]+>)", template)
    return "".join(f"(?:{PLACEHOLDERS[p[1:-1]]})" if p.startswith("<") else re.escape(p) for p in parts)


MEASURES = {"real": "cost_gbp_2024", "cash": "cost_gbp"}
LAYERS = ("direct", "indirect")


def _add(out: dict, key: str, v: float) -> None:
    out[key] = out.get(key, 0.0) + v


def _deflators(doc: dict) -> pl.DataFrame:
    t = doc["deflators"]
    return pl.DataFrame(t["rows"], schema={k: getattr(pl, v) for k, v in t["schema"].items()}, orient="row")


def _part(out: dict, doc: dict, key: str, cash: dict[int, float]) -> None:
    """`<key>.<year>.cash|real` and `<key>.headline.cash|real` for a part of a calendar-year line, priced to
    2024 by the model's own rule (billpaid.money.add_real)."""
    years = sorted(y for y in cash if y <= LAST_CLOSED_YEAR)
    t = add_real(pl.DataFrame({"year": years, "cost_gbp": [float(cash[y]) for y in years]},
                              schema={"year": pl.Int64, "cost_gbp": pl.Float64}), _deflators(doc))
    for r in t.iter_rows(named=True):
        for m, col in MEASURES.items():
            out[f"{key}.{r['year']}.{m}"] = cash[r["year"]] if m == "cash" else r[col]
            _add(out, f"{key}.headline.{m}", out[f"{key}.{r['year']}.{m}"])


def _carbon(out: dict, doc: dict, s: dict) -> None:
    parts = s["extras"]["parts"]
    _part(out, doc, "carbon.tax_collected", {p["year"]: p["tax_collected"] for p in parts})
    _part(out, doc, "carbon.rest_in_price", {p["year"]: p["rest_of_carbon_in_price"] for p in parts})
    for p in parts:
        if p["year"] <= LAST_CLOSED_YEAR:
            out[f"carbon.{p['year']}.basis"] = p["basis"]


def _road(out: dict, doc: dict, s: dict) -> None:
    """The whole charge as paid (`raw`) and what the gas-led alternative would have paid (`alternative`)."""
    line = s["scheme_id"]
    _part(out, doc, f"{line}.raw", {r["year"]: r["cost"] for r in s["extras"]["raw_annual"]})
    _part(out, doc, f"{line}.alternative", {r["year"]: r["cost"] for r in s["extras"]["road_annual"]})
    for r in s["extras"]["road_annual"]:
        if r["year"] <= LAST_CLOSED_YEAR:
            out[f"{line}.alternative.{r['year']}.basis"] = r["basis"]


def _capacity_market(out: dict, doc: dict, s: dict) -> None:
    """The levy paid in full (`raw`), the share net zero caused (central, low, high) and the line at the low
    and high shares (`range`): each year's levy times that year's share, 1.0.0's rule for its range."""
    raw = {r["year"]: r["cost"] for r in s["extras"]["raw_annual"]}
    share = {r["year"]: r for r in s["extras"]["netzero_share"]}
    _part(out, doc, "capacity_market.raw", raw)
    for y, r in share.items():
        if y <= LAST_CLOSED_YEAR:
            for end, col in (("central", "share"), ("low", "share_low"), ("high", "share_high")):
                out[f"capacity_market.netzero_share.{y}.{end}"] = r[col]
    for end in ("low", "high"):
        _part(out, doc, f"capacity_market.range.{end}", {y: raw[y] * share[y][f"share_{end}"] for y in raw})


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _vat(out: dict, doc: dict, s: dict) -> None:
    out["vat.rate"] = s["extras"]["rate"]
    for r in s["extras"]["domestic_share"]:
        if r["year"] <= LAST_CLOSED_YEAR:
            out[f"vat.domestic_share.{r['year']}"] = r["share"]


def _cfd(out: dict, doc: dict, s: dict) -> None:
    """By technology, as 1.0.0 holds it: paid from the first contract to the data's end, not by year."""
    techs = s["extras"]["by_technology"]
    total = sum(t["cost"] for t in techs)
    out["cfd_renewable.by_technology.all.cash"] = total
    out["cfd_renewable.by_technology.to"] = s["data_to"]
    for t in techs:
        k = f"cfd_renewable.by_technology.{_slug(t['technology'])}"
        out[f"{k}.cash"], out[f"{k}.mwh"], out[f"{k}.share"] = t["cost"], t["generation_mwh"], t["cost"] / total
    rec = doc["reconciliation"]
    k = "cfd_renewable.reconciliation"
    out[f"{k}.divergence_pct"] = rec["overall"]["divergence_pct"]
    out[f"{k}.bottom_up.cash"] = rec["overall"]["bottom_up"]
    out[f"{k}.official.cash"] = rec["overall"]["official"]
    out[f"{k}.tolerance_pct"] = rec["tolerance_pct"]
    out[f"{k}.matched_days"] = rec["matched_days"]


def _constraints_extras(out: dict, doc: dict, s: dict) -> None:
    """1.9.0 (M2A-07): export gross wind switch-off payments (before demand-side (1 - g) split) and
    soFlag=True vs soFlag=False separation (2016-2025)."""
    cpih = {r["year"]: r["index"] for r in doc["deflators"]["rows"]}
    base = cpih[REAL_BASE_YEAR]
    gross = {r["year"]: r["cost"] for r in s["extras"].get("gross_annual", [])}
    so_sh = s["extras"].get("so_share_by_year", {})
    for y in sorted(gross):
        if y > LAST_CLOSED_YEAR + 1:
            continue
        fac = base / cpih[y]
        g_cash = gross[y]
        out[f"constraints.gross.{y}.cash"] = g_cash
        out[f"constraints.gross.{y}.real"] = g_cash * fac
        if y <= LAST_CLOSED_YEAR:
            _add(out, "constraints.gross.headline.cash", g_cash)
            _add(out, "constraints.gross.headline.real", g_cash * fac)
        if y in so_sh:
            sh = so_sh[y]
            out[f"constraints.so_share.{y}"] = sh
            so_c, eb_c = g_cash * sh, g_cash * (1.0 - sh)
            out[f"constraints.so_flagged.{y}.cash"] = so_c
            out[f"constraints.so_flagged.{y}.real"] = so_c * fac
            out[f"constraints.energy_balancing.{y}.cash"] = eb_c
            out[f"constraints.energy_balancing.{y}.real"] = eb_c * fac
            if y <= LAST_CLOSED_YEAR:
                _add(out, "constraints.so_flagged.headline.cash", so_c)
                _add(out, "constraints.so_flagged.headline.real", so_c * fac)
                _add(out, "constraints.energy_balancing.headline.cash", eb_c)
                _add(out, "constraints.energy_balancing.headline.real", eb_c * fac)


def _turnup(out: dict, doc: dict, s: dict) -> None:
    """The estimate beside the offers actually accepted, over the measured window (from 6 Nov 2015),
    plus 1.9.0 gross turn-up before the demand-side (1 - g) incidence split."""
    cc = s["extras"]["cross_check_cumulative"]
    out["constraint_turnup.cross_check.estimate.cash"] = s["cumulative_gbp"]
    out["constraint_turnup.cross_check.accepted_offers.cash"] = cc["accepted_offers"]
    out["constraint_turnup.cross_check.accepted_offers_wind.cash"] = cc["accepted_offers_wind"]
    out["constraint_turnup.cross_check.from"] = s["extras"]["measured_from"]
    out["constraint_turnup.cross_check.to"] = s["data_to"]
    cpih = {r["year"]: r["index"] for r in doc["deflators"]["rows"]}
    base = cpih[REAL_BASE_YEAR]
    for r in s["extras"].get("gross_annual", []):
        y = r["year"]
        if y > LAST_CLOSED_YEAR + 1:
            continue
        fac = base / cpih[y]
        out[f"constraint_turnup.gross.{y}.cash"] = r["cost"]
        out[f"constraint_turnup.gross.{y}.real"] = r["cost"] * fac
        if y <= LAST_CLOSED_YEAR:
            _add(out, "constraint_turnup.gross.headline.cash", r["cost"])
            _add(out, "constraint_turnup.gross.headline.real", r["cost"] * fac)


PARTS = {"carbon": _carbon, "capacity_market": _capacity_market, "vat": _vat, "cfd_renewable": _cfd,
         "constraints": _constraints_extras, "constraint_turnup": _turnup, "tnuos": _road, "bsuos": _road}


def _calendarise_and_vat(doc: dict, out: dict, root: Path) -> None:
    """1.9.0 (M2A-02 & X-01): calendarise RO and FiT via calendar_years.calendar_annual
    (CY(y) = 0.25 * FY(y-1) + 0.75 * FY(y)), preserve obligation-year totals as `<obl>.obligation_year.*`
    memo keys, deflate all calendar-year lines strictly on calendar CPIH (guaranteeing
    all.2024.real == all.2024.cash to <£0.001), compute exact GB-only RO (`ro.gb.*`), and recompute VAT
    on the calendarised lines."""
    defl = _deflators(doc)
    cpih = {r["year"]: r["index"] for r in doc["deflators"]["rows"]}
    base = cpih[REAL_BASE_YEAR]
    schemes = {s["scheme_id"]: s for s in doc["model"]["schemes"]}
    # 1. Preserve obligation-year memos and replace RO & FiT rows with calendarised calendar-CPIH series
    for line in calendar_years.OBLIGATION_YEAR_LINES:
        s = schemes[line]
        for r in s["annual"]["rows"]:
            y = r["year"]
            if y > LAST_CLOSED_YEAR:
                continue
            for m, col in MEASURES.items():
                out[f"{line}.obligation_year.{y}.{m}"] = r[col]
                _add(out, f"{line}.obligation_year.headline.{m}", r[col])
        df = pl.DataFrame(s["annual"]["rows"])
        cy_df, _ = calendar_years.calendar_annual(line, df, 2002, LAST_CLOSED_YEAR)
        cy_real = add_real(cy_df, defl, "calendar")
        s["annual"]["rows"] = [
            {"year": int(r["year"]), "cost_gbp": float(r["cost_gbp"]), "cost_gbp_2024": float(r["cost_gbp_2024"])}
            for r in cy_real.iter_rows(named=True)
        ]
    # 2. Export exact GB-only RO (Ofgem ROC obligation split) for 2002-2024
    ro_gb_sh = outline_sources.ro_gb_share_cy(root, range(2002, LAST_CLOSED_YEAR + 1))
    for r in schemes["ro"]["annual"]["rows"]:
        y = r["year"]
        if y <= LAST_CLOSED_YEAR:
            sh = ro_gb_sh[y]
            out[f"ro.gb_share.{y}"] = sh
            gb_cash = r["cost_gbp"] * sh
            gb_real = gb_cash * base / cpih[y]
            out[f"ro.gb.{y}.cash"] = gb_cash
            out[f"ro.gb.{y}.real"] = gb_real
            _add(out, "ro.gb.headline.cash", gb_cash)
            _add(out, "ro.gb.headline.real", gb_real)
    # 3. Recompute VAT on the calendarised series, deflated strictly on calendar CPIH
    vat_s = schemes["vat"]
    share_map = {r["year"]: r["share"] for r in vat_s["extras"]["domestic_share"]}
    base_schemes = [s for s in doc["model"]["schemes"]
                    if s["scheme_id"] not in ("vat", *vat_mod.NOT_IN_BASE)]
    by_year: dict[int, float] = {}
    for s in base_schemes:
        for r in s["annual"]["rows"]:
            if r["year"] <= LAST_CLOSED_YEAR:
                by_year[r["year"]] = by_year.get(r["year"], 0.0) + r["cost_gbp"]
    for r in vat_s["annual"]["rows"]:
        y = r["year"]
        if y <= LAST_CLOSED_YEAR:
            cash = vat_mod.RATE * share_map[y] * by_year.get(y, 0.0)
            r["cost_gbp"] = cash
            r["cost_gbp_2024"] = cash * base / cpih[y]


def _d5_split(out: dict) -> None:
    """1.9.0 / 1.9.1 (Ruling D5, M2A-01 & M-7): split 2002-2024 and headline into strictly measured external
    ledgers (`measured_ledgers`: RO, FiT, CfD, Sizewell C, constraints, CCL), allocated tax & VAT
    (`allocated_tax_and_vat`: collected carbon tax + 5% domestic VAT on recorded cash/tax), their sum
    `cash_and_tax`, and `modelled_uplifts`, summing identically to `all` (<£0.001) in every year."""
    rate = out["vat.rate"]
    for y in range(2002, LAST_CLOSED_YEAR + 1):
        d = out[f"vat.domestic_share.{y}"]
        for m in MEASURES:
            direct_y = sum(out.get(f"{k}.{y}.{m}", 0.0)
                           for k in ("ro", "fit", "cfd_renewable", "sizewell_c", "constraints"))
            ccl_y = out.get(f"ccl.{y}.{m}", 0.0)
            ctax_y = out.get(f"carbon.tax_collected.{y}.{m}", 0.0)
            ct_pre_vat = direct_y + ctax_y
            mu_pre_vat = (out.get(f"carbon.rest_in_price.{y}.{m}", 0.0)
                          + sum(out.get(f"{k}.{y}.{m}", 0.0)
                                for k in ("tnuos", "bsuos", "constraint_turnup", "capacity_market", "generators_share")))
            ml = direct_y + ccl_y
            atv = ctax_y + rate * d * ct_pre_vat
            ct = ml + atv
            mu = mu_pre_vat * (1.0 + rate * d)
            out[f"measured_ledgers.{y}.{m}"] = ml
            out[f"allocated_tax_and_vat.{y}.{m}"] = atv
            out[f"cash_and_tax.{y}.{m}"] = ct
            out[f"modelled_uplifts.{y}.{m}"] = mu
            _add(out, f"measured_ledgers.headline.{m}", ml)
            _add(out, f"allocated_tax_and_vat.headline.{m}", atv)
            _add(out, f"cash_and_tax.headline.{m}", ct)
            _add(out, f"modelled_uplifts.headline.{m}", mu)
    out["measured_ledgers.share_of_all"] = out["measured_ledgers.headline.real"] / out["all.headline.real"]


def build(doc: dict, no1: bridge.No1Release, root: Path | None = None,
          offshore_local_tariffs: str | None = None,
          tnuos_gen_share: str | None = None) -> dict[str, float | str]:
    """Every figure: `doc` is the frozen results file, `no1` Report No. 1's pinned run file (the bridge). Wind
    constraint payments are Elexon's record wherever it holds the whole year (1.2.0) and National Grid's before
    (1.5.0), split on demand-side (1 - g) BSUoS incidence (1.9.0, M2A-07). RO and FiT are strictly calendarised
    through 31 Dec 2025 (1.9.0, M2A-02 & X-01)."""
    from billpaid.__main__ import ROOT
    root = root or ROOT
    frozen = doc
    doc, national_grid, gs_table = account.counted(doc, root, offshore_local_tariffs, tnuos_gen_share)
    out: dict[str, float | str] = {}
    _calendarise_and_vat(doc, out, root)
    out["constraints.national_grid_years"] = ",".join(str(y) for y in national_grid)
    spread = [y for y in mbss.SPREAD_YEARS if y in national_grid]
    out["constraints.spread_years"] = ",".join(str(y) for y in spread)
    for y in spread:
        out[f"constraints.{y}.basis"] = "estimated"
    for s in doc["model"]["schemes"]:
        line, layer = s["scheme_id"], s["layer"]
        if layer not in LAYERS:
            raise ValueError(f"line {line} is in layer {layer!r}, not one of {LAYERS}")
        for r in s["annual"]["rows"]:
            y = r["year"]
            if y > LAST_CLOSED_YEAR:
                continue
            for m, col in MEASURES.items():
                out[f"{line}.{y}.{m}"] = r[col]
                for head in (line, layer, "all"):
                    _add(out, f"{head}.headline.{m}", r[col])
                for head in (layer, "all"):
                    _add(out, f"{head}.{y}.{m}", r[col])
        if line not in BASIS:
            raise KeyError(f"line {line} has no basis in billpaid.figures.BASIS")
        out[f"{line}.basis"] = BASIS[line]
        out[f"{line}.confidence"] = s["attribution_confidence"] or NO_CONFIDENCE
        out[f"{line}.layer"] = layer
        if line in PARTS:
            PARTS[line](out, doc, s)
    _d5_split(out)
    generators_share.figures(out, doc, gs_table)
    _context(out, doc)
    _stations_share(out, no1.run, root)
    provisional.build(out, doc, no1.run, root)
    bridge.build(out, doc, no1)
    ranges.build(out, doc, root, no1.run)
    _bill_2025(out, doc)
    outline.build(out, root, no1.run, doc)
    checks.build(out, root, doc)
    if offshore_local_tariffs is None and tnuos_gen_share is None:
        _with_gs_option(out, WITH_ONSHORE_TNUOS, build(frozen, no1, root, "out", "onshore_only"))
        _with_gs_option(out, WITH_OFFSHORE_LOCAL, build(frozen, no1, root, "in", "in"))
    return out


WITH_OFFSHORE_LOCAL = "option.with_offshore_local"
WITH_ONSHORE_TNUOS = "option.with_onshore_tnuos_gen_share"


def _with_gs_option(out: dict, prefix: str, other: dict) -> None:
    """Export an alternative generator TNUoS option (`with_onshore_tnuos_gen_share` or `with_offshore_local`),
    holding the whole model's own figures at that setting."""
    keys = [*(f"{line}.{y}.{m}" for line in (generators_share.LINE, "vat") for y in generators_share.YEARS
              for m in MEASURES),
            *(f"{line}.headline.{m}" for line in (generators_share.LINE, "vat") for m in MEASURES),
            *(f"{generators_share.LINE}.range.{b}.headline.{m}" for b in ("low", "high") for m in MEASURES),
            *(f"bridge.{generators_share.LINE}.headline.{m}" for m in MEASURES),
            "per_household.year_by_year.headline.real"]
    for k in keys:
        out[f"{prefix}.{k}"] = other[k]
    for m in MEASURES:
        out[f"{prefix}.headline.{m}"] = other[f"all.headline.{m}"]


def _years_in_words(years: list[str]) -> str:
    return years[0] if len(years) == 1 else f"{', '.join(years[:-1])} and {years[-1]}"


def _stations_share(out: dict, run: dict, root: Path) -> None:
    """1.8.0: power stations' share of the grid charge. From Report No. 1's pinned run file's `stations_share`
    block: the share off the gas-led alternative's grid (the onshore network's alone from 2010) and Report No. 1's
    whole share by the calendar rule beside it, each calendar year, with each year's basis, the years estimated by
    NESO's rule, the rule and the printed years' range of the ratio it stands in for. From the pinned shared cost
    register: the share this model takes off the charge as paid, its own row over the charge."""
    from billpaid import register as register_mod
    s = run["stations_share"]
    alt, whole = "tnuos.alternative.stations_share", "tnuos.whole_charge.stations_share"
    reg = register_mod.load_pinned(root)["register"]
    charge, share_out = reg.series("TNUOS"), reg.adjustments("TNUOS", "rb")["rb.TNUOS.generators_share_out"]
    for y in sorted(s["normal"]["cy"], key=int):
        if int(y) <= LAST_CLOSED_YEAR + 1:
            out[f"{alt}.{y}"] = s["normal"]["cy"][y]
            out[f"{alt}.{y}.basis"] = s["basis"]["normal_cy"][y]
            out[f"{whole}.{y}"] = s["whole"]["cy"][y]
            out[f"tnuos.raw.stations_share.{y}"] = -share_out[int(y)] / charge[int(y)]
    out[f"{alt}.estimated_years"] = _years_in_words([str(y) for y in s["estimated_cy"]])
    out[f"{alt}.estimated_charging_years"] = _years_in_words([f"{y}/{(y + 1) % 100:02d}" for y in s["estimated_fy"]])
    out[f"{alt}.rule_ratio"] = s["rule"]["ratio"]
    out[f"{alt}.rule"] = s["words"]["rule"]
    for end in ("printed_min", "printed_max"):
        out[f"{alt}.offshore_local_ratio.{end}"] = s["offshore_local_ratio"][end]


def _bill_2025(out: dict, doc: dict) -> None:
    """M5 (1.2.0, updated 1.9.0 M2A-05): the whole 2025 bill (DUKES 1.3, ex-VAT) and 2025's like-for-like
    ex-VAT share of bill (plus incl-VAT memo over VAT-inclusive bill)."""
    r = next(r for r in doc["bill"]["rows"] if r["year"] == LAST_CLOSED_YEAR + 1)
    y = r["year"]
    out[f"bill.{y}.real"], out[f"bill.{y}.cash"] = r["total_bill_gbp_2024"], r["total_bill_gbp"]
    out[f"share_of_bill.{y}"] = (out[f"all.{y}.real"] - out[f"vat.{y}.real"]) / r["total_bill_gbp_2024"]
    bill_incl = r["total_bill_gbp_2024"] * (1.0 + out["vat.rate"] * out[f"vat.domestic_share.{y}"])
    out[f"share_of_bill.incl_vat.{y}"] = out[f"all.{y}.real"] / bill_incl


def _context(out: dict, doc: dict) -> None:
    """The whole electricity bill (DUKES 1.3, ex-VAT), like-for-like ex-VAT share of it (+ incl-VAT memo),
    and CPIH deflators. Household divisors are set dynamically in outline.per_household (1.9.0, M2A-05)."""
    bill_incl_head = 0.0
    for r in doc["bill"]["rows"]:
        y = r["year"]
        if y <= LAST_CLOSED_YEAR:
            out[f"bill.{y}.real"], out[f"bill.{y}.cash"] = r["total_bill_gbp_2024"], r["total_bill_gbp"]
            _add(out, "bill.headline.real", r["total_bill_gbp_2024"])
            _add(out, "bill.headline.cash", r["total_bill_gbp"])
            out[f"share_of_bill.{y}"] = (out[f"all.{y}.real"] - out[f"vat.{y}.real"]) / out[f"bill.{y}.real"]
            bill_incl = out[f"bill.{y}.real"] * (1.0 + out["vat.rate"] * out[f"vat.domestic_share.{y}"])
            out[f"share_of_bill.incl_vat.{y}"] = out[f"all.{y}.real"] / bill_incl
            bill_incl_head += bill_incl
    out["share_of_bill.headline"] = (out["all.headline.real"] - out["vat.headline.real"]) / out["bill.headline.real"]
    out["share_of_bill.incl_vat.headline"] = out["all.headline.real"] / bill_incl_head
    cpih = {r["year"]: r["index"] for r in doc["deflators"]["rows"]}
    for y, v in cpih.items():
        if y <= LAST_CLOSED_YEAR:
            out[f"deflator.{y}.cpih"] = v
            out[f"deflator.{y}.to_2024"] = cpih[REAL_BASE_YEAR] / v


def document(doc: dict, no1: bridge.No1Release, root: Path | None = None) -> dict:
    """The figures file: the keys, and where they come from."""
    return {"figures": build(doc, no1, root),
            "meta": {"model": MODEL, "version": model_version(),
                     "built_from": {"file": FROZEN_PATH, "ref": FROZEN_REF, "sha256": FROZEN_SHA256,
                                    "version": doc["meta"]["version"], "generated_at": doc["meta"]["generated_at"]},
                     "no1": no1.meta(),
                     "provisional_2025": provisional.sources(), "ranges": ranges.sources(),
                     "outline_sources": outline_sources.sources(),
                     "headline_years": [2002, LAST_CLOSED_YEAR], "keys": KEYS, "placeholders": PLACEHOLDERS}}
