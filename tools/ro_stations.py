"""Build reference/ro_stations.csv: named RO stations, Ofgem from April 2016, Turver before (1.7.1).

Settings and sources: reference/ro_stations_ofgem.yaml. Method: billpaid.stations.combine_ro_stations.

Usage:
  uv run --frozen python tools/ro_stations.py extract <RO_Certificates.csv> <Accredited_RO.csv>
      remake the saved source files (the table's stations only) from Ofgem's full register files
  uv run --frozen python tools/ro_stations.py build
      write reference/ro_stations.csv from the saved files
"""
import csv
import datetime
import hashlib
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from billpaid.stations import combine_ro_stations, ofgem_ro_certificates  # noqa: E402

CFG = ROOT / "reference" / "ro_stations_ofgem.yaml"
OUT = ROOT / "reference" / "ro_stations.csv"
CERT_COLS = ["Station name", "Compliance Period", "Output period", "Number of certificates",
             "Cert status"]
ACC_COLS = ["Accreditation reference", "Station name", "Commissioning date"]


def config():
    return yaml.safe_load(CFG.read_text())


def turver(cfg):
    with (ROOT / cfg["turver"]["file"]).open(newline="", encoding="utf-8") as f:
        return {r["station"]: (r["technology"], float(r["buyout_gbp"])) for r in csv.DictReader(f)}


def _names(cfg):
    """Ofgem station names that belong to the table (its own names and the aliases)."""
    return set(turver(cfg)) | set(cfg["aliases"])


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(cert_path, acc_path):
    cfg = config()
    reg = cfg["register"]
    for path, key in ((cert_path, "certificates"), (acc_path, "accredited")):
        if _sha(path) != reg[key]["sha256"]:
            sys.exit(f"{path}: fingerprint is not the one in {CFG.name} ({key})")
    names, periods = _names(cfg), set(cfg["buy_out_price"]["prices"])
    for src, cols, dest, keep in (
        (cert_path, CERT_COLS, reg["certificates"]["saved"],
         lambda r: r["Station name"] in names and r["Compliance Period"] in periods),
        (acc_path, ACC_COLS, reg["accredited"]["saved"], lambda r: r["Station name"] in names),
    ):
        with open(src, newline="", encoding="utf-8-sig") as f, \
                (ROOT / dest).open("w", newline="", encoding="utf-8") as out:
            w = csv.writer(out, lineterminator="\n")
            w.writerow(cols)
            rows = sorted(tuple(r[c] for c in cols) for r in csv.DictReader(f) if keep(r))
            w.writerows(rows)
        print(f"{dest}: {len(rows)} rows")


def build():
    cfg = config()
    reg, aliases = cfg["register"], cfg["aliases"]
    t = turver(cfg)
    with (ROOT / reg["certificates"]["saved"]).open(newline="", encoding="utf-8") as f:
        ofgem = ofgem_ro_certificates(csv.DictReader(f), aliases, set(t))
    commissioned = {}
    with (ROOT / reg["accredited"]["saved"]).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            name = aliases.get(r["Station name"], r["Station name"])
            try:
                d = datetime.datetime.strptime(r["Commissioning date"], "%d/%m/%Y").date()
            except ValueError:
                continue
            commissioned[name] = min(commissioned.get(name, d), d)
    prices = {str(k): float(v) for k, v in cfg["buy_out_price"]["prices"].items()}
    rows = combine_ro_stations(t, ofgem, commissioned, prices)
    cols = ["station", "technology", "buyout_gbp", "basis", "turver_before_2016_gbp",
            "ofgem_from_2016_gbp"]
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({**r, **{k: round(r[k]) for k in cols[2:3] + cols[4:]}})
    print(f"{OUT.name}: {len(rows)} stations")


if __name__ == "__main__":
    if sys.argv[1:2] == ["extract"] and len(sys.argv) == 4:
        extract(sys.argv[2], sys.argv[3])
    elif sys.argv[1:] == ["build"]:
        build()
    else:
        sys.exit(__doc__)
