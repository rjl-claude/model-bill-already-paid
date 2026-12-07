"""Group per-contract CfD recipients into physical stations.

A single wind farm built in phases holds a separate CfD contract per phase
(e.g. Walney Extension Phase 1 and Phase 2), so the per-contract recipient list
reads as two assets. ``group_by_station`` collapses contracts that share a
station while preserving the per-contract breakdown underneath, using the
asset short-name map derived from the LCCC contract register.
"""

import csv
import datetime
from pathlib import Path


def load_station_map(path):
    """Load the cfd_id -> station short-name map from the reference CSV.

    The CSV (``reference/cfd_stations.csv``) is derived from the LCCC contract
    register via David Turver's asset short-names; it is the route by which
    per-contract CfD units collapse to physical stations.
    """
    with Path(path).open(newline="") as f:
        return {row["cfd_id"]: row["station"] for row in csv.DictReader(f)}


def load_station_bmus(path):
    """Load station -> [BM unit ids] from the curated reference CSV.

    ``reference/station_bmu_map.csv`` has columns ``station,bmu_id,source_url,
    note`` — one row per BMU, hand-curated against the Elexon BMU register
    (stations may span several BMUs; stations with no registered BM unit are
    simply absent and render as outage-history-unavailable, never zero). A row
    without a source_url fails loudly: an uncited mapping could attribute
    outages to the wrong farm.
    """
    bmus = {}
    with Path(path).open(newline="") as f:
        for row in csv.DictReader(f):
            if not (row.get("source_url") or "").strip():
                raise ValueError(f"station_bmu_map: row for {row['station']!r} "
                                 f"({row['bmu_id']!r}) has no source_url")
            bmus.setdefault(row["station"], []).append(row["bmu_id"])
    return bmus


def load_ro_stations(path):
    """Load named RO recipients from the reference CSV, valued at buy-out.

    Returns a list of ``{station, technology, cost}`` dicts, sorted as the
    file is. ``cost`` is the buy-out value (the directly-sourced per-generator
    basis); the RO scheme total additionally includes recycle value, so these
    per-station figures understate the full cost by the recycle element.
    """
    with Path(path).open(newline="") as f:
        return [
            {"station": row["station"], "technology": row["technology"],
             "cost": float(row["buyout_gbp"])}
            for row in csv.DictReader(f)
        ]


def group_by_station(recipients, station_map):
    """Collapse per-contract recipient rows into per-station rows.

    ``recipients`` is a list of dicts with ``cfd_id``, ``unit_name``,
    ``technology`` and ``cost``. ``station_map`` maps a ``cfd_id`` to its
    physical-station short name; a contract whose id is absent from the map
    stands alone under its own ``unit_name``. Joining on ``cfd_id`` (not name)
    is exact — phased farms whose unit names differ still collapse correctly.
    Returns station rows sorted by total cost descending, each carrying its
    constituent ``contracts`` (also sorted by cost descending).
    """
    stations = {}
    for r in recipients:
        station = station_map.get(r["cfd_id"], r["unit_name"])
        stations.setdefault(station, []).append(r)

    rows = []
    for station, contracts in stations.items():
        contracts = sorted(contracts, key=lambda c: c["cost"], reverse=True)
        techs = {c["technology"] for c in contracts}
        rows.append({
            "station": station,
            "technology": next(iter(techs)) if len(techs) == 1 else "Mixed",
            "cost": sum(c["cost"] for c in contracts),
            "contracts": contracts,
        })
    rows.sort(key=lambda s: s["cost"], reverse=True)
    return rows


# April 2016: the first month Ofgem's Renewable Electricity Register holds in full
# (its 2016/17 and 2017/18 totals match Ofgem's 2006-2018 archive within 0.06%;
# 2015/16 is half there). Richard, 7 Dec 2026: Ofgem's figures from then on,
# Turver's reconstruction for the years before.
OFGEM_FROM = datetime.date(2016, 4, 1)


def combine_ro_stations(turver, ofgem, commissioned, prices):
    """Named RO stations at buy-out value: Ofgem from April 2016, Turver before.

    ``turver``: station -> (technology, buy-out value to December 2025).
    ``ofgem``: station -> compliance period -> (certificates, certificates for
    output to December 2025), from Ofgem's register.
    ``commissioned``: station -> commissioning date (Ofgem's accredited stations).
    ``prices``: compliance period -> buy-out price, the periods counted.
    """
    rows = []
    for station, (technology, turver_value) in turver.items():
        periods = ofgem.get(station, {})
        post = sum(periods.get(p, (0, 0))[0] * price for p, price in prices.items())
        before, basis = 0.0, "ofgem"
        if not periods:
            before, basis = turver_value, "turver"
        elif commissioned.get(station, OFGEM_FROM) < OFGEM_FROM:
            overlap = sum(periods.get(p, (0, 0))[1] * price for p, price in prices.items())
            before, basis = max(0.0, turver_value - overlap), "turver+ofgem"
        rows.append({"station": station, "technology": technology,
                     "buyout_gbp": before + post, "basis": basis,
                     "turver_before_2016_gbp": before, "ofgem_from_2016_gbp": post})
    return sorted(rows, key=lambda r: -r["buyout_gbp"])


# Turver's reconstruction runs to output month December 2025 (matched against
# Ofgem's register, 7 Dec 2026: private/turver-ro-check-2026-12-07).
TURVER_THROUGH = datetime.date(2025, 12, 1)

# Certificates never issued (Pending, Refused), taken back (Revoked) or held back
# (Reconciliation withheld) are not money paid; Issued, Redeemed, Retired and
# Expired certificates were issued and count.
NOT_ISSUED = {"Pending", "Refused", "Revoked", "Reconciliation withheld"}


def ofgem_ro_certificates(rows, aliases, stations):
    """Certificates per station and compliance period from Ofgem's register rows.

    ``rows``: the register's "Certificates (RO)" report as dicts. ``aliases``:
    Ofgem station name -> the table's name. Returns station -> period ->
    (certificates, certificates for output to December 2025).
    """
    out = {}
    for r in rows:
        station = aliases.get(r["Station name"], r["Station name"])
        if station not in stations or r["Cert status"] in NOT_ISSUED:
            continue
        n = int(r["Number of certificates"].replace(",", ""))
        month = datetime.datetime.strptime(r["Output period"], "%b %Y").date()
        per = out.setdefault(station, {})
        total, to_dec = per.get(r["Compliance Period"], (0, 0))
        per[r["Compliance Period"]] = (total + n, to_dec + (n if month <= TURVER_THROUGH else 0))
    return out
