
import pytest

from billpaid.stations import (
    group_by_station,
    load_ro_stations,
    load_station_map,
)


def test_load_ro_stations_reads_named_stations_with_buyout_value(tmp_path):
    csv = tmp_path / "ro.csv"
    csv.write_text(
        "station,technology,buyout_gbp\n"
        "Drax Power Station,Biomass,6480000000\n"
        "London Array Offshore Windfarm,Offshore Wind,2920000000\n"
    )

    rows = load_ro_stations(csv)

    assert rows == [
        {"station": "Drax Power Station", "technology": "Biomass", "cost": 6480000000.0},
        {"station": "London Array Offshore Windfarm", "technology": "Offshore Wind",
         "cost": 2920000000.0},
    ]


def test_load_station_map_reads_cfd_id_to_station(tmp_path):
    csv = tmp_path / "m.csv"
    csv.write_text(
        "cfd_id,station,unit_name\n"
        "INV-WAL-001,Walney Ext,Walney Extension Phase 1\n"
        "INV-WAL-002,Walney Ext,Walney Extension Phase 2\n"
    )

    m = load_station_map(csv)

    assert m == {"INV-WAL-001": "Walney Ext", "INV-WAL-002": "Walney Ext"}


def test_groups_phased_contracts_into_one_station():
    # Walney Extension Phase 1 and Phase 2 are two CfD contracts, one wind farm.
    # Keyed on cfd_id, not name (names differ by phase; ids are exact).
    recipients = [
        {"cfd_id": "WAL-001", "unit_name": "Walney Extension Offshore Wind Farm Phase 1",
         "technology": "Offshore Wind", "cost": 300.0},
        {"cfd_id": "WAL-002", "unit_name": "Walney Extension Offshore Wind Farm Phase 2",
         "technology": "Offshore Wind", "cost": 200.0},
    ]
    station_map = {"WAL-001": "Walney Extension", "WAL-002": "Walney Extension"}

    rows = group_by_station(recipients, station_map)

    assert len(rows) == 1
    row = rows[0]
    assert row["station"] == "Walney Extension"
    assert row["technology"] == "Offshore Wind"
    assert row["cost"] == 500.0
    # the per-contract phases are preserved, sorted by cost descending
    assert [c["unit_name"] for c in row["contracts"]] == [
        "Walney Extension Offshore Wind Farm Phase 1",
        "Walney Extension Offshore Wind Farm Phase 2",
    ]


def test_unmapped_unit_falls_back_to_its_own_name():
    # cfd_id absent from the map -> the contract stands alone under its unit name.
    recipients = [{"cfd_id": "HOR-XX", "unit_name": "Hornsea Project Two",
                   "technology": "Offshore Wind", "cost": 100.0}]

    rows = group_by_station(recipients, station_map={})

    assert rows[0]["station"] == "Hornsea Project Two"
    assert [c["unit_name"] for c in rows[0]["contracts"]] == ["Hornsea Project Two"]


def test_stations_sorted_by_total_cost_descending():
    recipients = [
        {"cfd_id": "S-1", "unit_name": "Small A", "technology": "Onshore Wind",
         "cost": 50.0},
        {"cfd_id": "B-1", "unit_name": "Big P1", "technology": "Offshore Wind",
         "cost": 300.0},
        {"cfd_id": "B-2", "unit_name": "Big P2", "technology": "Offshore Wind",
         "cost": 300.0},
    ]
    station_map = {"B-1": "Big", "B-2": "Big"}

    rows = group_by_station(recipients, station_map)

    # Big (600) outranks Small A (50) even though each Big contract alone ties it
    assert [r["station"] for r in rows] == ["Big", "Small A"]


def test_mixed_technology_station_labelled_mixed():
    recipients = [
        {"cfd_id": "C-1", "unit_name": "Combo Wind", "technology": "Offshore Wind",
         "cost": 10.0},
        {"cfd_id": "C-2", "unit_name": "Combo Solar", "technology": "Solar PV",
         "cost": 10.0},
    ]
    station_map = {"C-1": "Combo", "C-2": "Combo"}

    rows = group_by_station(recipients, station_map)

    assert rows[0]["technology"] == "Mixed"


# --- 1.7.1: named RO stations from Ofgem's register from April 2016 (Richard, 7 Dec 2026) ---
import datetime as _dt

from billpaid.stations import combine_ro_stations

_PRICES = {"2016/2017": 44.77, "2017/2018": 45.58}


def test_station_commissioned_from_april_2016_is_valued_from_ofgem_alone():
    turver = {"Race Bank": ("Offshore Wind", 999.0)}
    ofgem = {"Race Bank": {"2016/2017": (0, 0), "2017/2018": (100, 100)}}
    commissioned = {"Race Bank": _dt.date(2017, 6, 8)}

    rows = combine_ro_stations(turver, ofgem, commissioned, _PRICES)

    assert rows == [{"station": "Race Bank", "technology": "Offshore Wind",
                     "buyout_gbp": 4558.0, "basis": "ofgem",
                     "turver_before_2016_gbp": 0.0, "ofgem_from_2016_gbp": 4558.0}]


def test_older_station_keeps_turvers_years_before_april_2016_and_takes_ofgems_after():
    # Turver 10,000 to Dec 2025; Ofgem's certificates to Dec 2025 worth 100x44.77 + 50x45.58;
    # Ofgem's whole periods worth 100x44.77 + 60x45.58.
    turver = {"London Array": ("Offshore Wind", 10000.0)}
    ofgem = {"London Array": {"2016/2017": (100, 100), "2017/2018": (60, 50)}}
    commissioned = {"London Array": _dt.date(2012, 10, 1)}

    [row] = combine_ro_stations(turver, ofgem, commissioned, _PRICES)

    assert row["basis"] == "turver+ofgem"
    assert row["turver_before_2016_gbp"] == pytest.approx(10000 - 4477 - 2279)
    assert row["ofgem_from_2016_gbp"] == pytest.approx(4477 + 2734.8)
    assert row["buyout_gbp"] == pytest.approx(3244 + 7211.8)


def test_station_with_no_certificates_in_ofgems_register_keeps_turvers_figure():
    # e.g. a wind farm closed or rebuilt as a new station before April 2016
    turver = {"Ovenden Moor Windfarm - A": ("Onshore Wind", 5100000.0)}

    [row] = combine_ro_stations(turver, {}, {}, _PRICES)

    assert row == {"station": "Ovenden Moor Windfarm - A", "technology": "Onshore Wind",
                   "buyout_gbp": 5100000.0, "basis": "turver",
                   "turver_before_2016_gbp": 5100000.0, "ofgem_from_2016_gbp": 0.0}


def test_overlap_larger_than_turvers_figure_leaves_nothing_before_2016_never_less():
    turver = {"Small Farm": ("Onshore Wind", 4000.0)}
    ofgem = {"Small Farm": {"2016/2017": (100, 100)}}

    [row] = combine_ro_stations(turver, ofgem, {"Small Farm": _dt.date(2010, 1, 1)}, _PRICES)

    assert row["turver_before_2016_gbp"] == 0.0
    assert row["buyout_gbp"] == pytest.approx(4477.0)


from billpaid.stations import ofgem_ro_certificates


def _cert(station, period, output, n, status="Redeemed"):
    return {"Station name": station, "Compliance Period": period, "Output period": output,
            "Number of certificates": n, "Cert status": status}


def test_ofgem_register_rows_counted_by_station_and_period_with_the_december_2025_split():
    rows = [
        _cert("Race Bank", "2025/2026", "Dec 2025", "1,000"),
        _cert("Race Bank", "2025/2026", "Jan 2026", "500", "Issued"),
        _cert("Race Bank", "2025/2026", "Feb 2026", "70", "Pending"),        # not issued
        _cert("Race Bank", "2025/2026", "Feb 2026", "30", "Revoked"),        # taken back
        _cert("Drax Power Station (RB) - A,C,E", "2016/2017", "Apr 2016", "9"),
        _cert("Not In Turver", "2016/2017", "Apr 2016", "5"),
    ]
    aliases = {"Drax Power Station (RB) - A,C,E": "Drax Power Station"}

    got = ofgem_ro_certificates(rows, aliases, {"Race Bank", "Drax Power Station"})

    assert got == {"Race Bank": {"2025/2026": (1500, 1000)},
                   "Drax Power Station": {"2016/2017": (9, 9)}}


def test_the_saved_station_table_is_what_the_tool_builds_from_the_saved_sources(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("ro_stations_tool", root / "tools" / "ro_stations.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    monkeypatch.setattr(tool, "OUT", tmp_path / "ro_stations.csv")

    tool.build()

    assert (tmp_path / "ro_stations.csv").read_text() == (root / "reference" / "ro_stations.csv").read_text()
