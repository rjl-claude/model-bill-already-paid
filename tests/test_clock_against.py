"""Version 1.8.0: the Clock's before and after (tools/clock_against.py), two results files made on the same data by two
versions, set side by side in plain words. Expected text typed by hand from the made-up files below."""
import json
import subprocess
import sys

import pytest

from billpaid.__main__ import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import clock_against  # noqa: E402


def _line(sid, layer, cum, rate, rows):
    return {"scheme_id": sid, "label": sid.upper(), "layer": layer,
            "perspectives": ["renewables", "low_carbon"] if layer == "direct" else [],
            "cumulative_gbp": cum, "runrate_gbp_per_year": rate,
            "annual": {"rows": [{"year": y, "cost_gbp": c, "cost_gbp_2024": r} for y, c, r in rows]}}


def _block(cum, cum24, rate, rate24, sec, sec24):
    return {"cumulative_gbp": cum, "cumulative_gbp_2024": cum24, "runrate_gbp_per_year": rate,
            "runrate_gbp_per_year_2024": rate24, "rate_gbp_per_sec": sec, "rate_gbp_per_sec_2024": sec24}


def _doc(version, grid_cum, grid_rate, grid_2024, ind, data_at="2026-11-22T06:28:56+00:00"):
    return {"meta": {"version": version, "generated_at": data_at},
            "model": {"schemes": [_line("ro", "direct", 50e9, 8e9, [(2024, 8e9, 8e9)]),
                                  _line("tnuos", "indirect", grid_cum, grid_rate, [(2024, grid_2024, grid_2024)])],
                      "perspectives": {"renewables": _block(50e9, 60e9, 8e9, 7.5e9, 253.5, 237.7),
                                       "low_carbon": _block(50e9, 60e9, 8e9, 7.5e9, 253.5, 237.7)},
                      "indirect": ind}}


OLD = _doc("1.7.0", 12e9, 1.5e9, 1.5e9, _block(100e9, 120e9, 11e9, 10e9, 348.6, 316.9))
NEW = _doc("1.8.0", 10e9, 1.2e9, 1.2e9, _block(99.5e9, 119.4e9, 10.8e9, 9.8e9, 342.2, 310.5))


def test_each_line_that_moves_and_the_clock_s_total_and_counter_before_and_after():
    text = clock_against.report(OLD, NEW)
    assert "1.7.0" in text and "1.8.0" in text
    assert "| TNUOS (tnuos) | £12.000bn | £10.000bn | −£2.000bn | £1,500.0m | £1,200.0m | −£300.0m |" in text
    assert "(ro)" not in text                                       # a line that does not move is not listed
    # the total: the direct lines (renewables) and the indirect lines together
    assert "| Total to date, cash | £150.000bn | £149.500bn | −£0.500bn |" in text
    assert "| Total to date, 2024 prices | £180.000bn | £179.400bn | −£0.600bn |" in text
    assert "| Counter, £ a second, cash | £602.10 | £595.70 | −£6.40 |" in text
    assert "| Counter, £ a second, 2024 prices | £554.60 | £548.20 | −£6.40 |" in text


def test_files_made_on_different_data_are_refused():
    later = json.loads(json.dumps(NEW))
    later["meta"]["generated_at"] = "2026-11-23T06:28:56+00:00"
    with pytest.raises(ValueError, match="same"):
        clock_against.report(OLD, later)


def test_the_command_writes_the_page(tmp_path):
    a, b, out = tmp_path / "a.json", tmp_path / "b.json", tmp_path / "page.md"
    a.write_text(json.dumps(OLD))
    b.write_text(json.dumps(NEW))
    subprocess.run([sys.executable, str(ROOT / "tools/clock_against.py"), str(a), str(b), str(out)], check=True)
    assert out.read_text() == clock_against.report(OLD, NEW)


def test_a_line_missing_from_the_new_file_is_listed_and_the_run_rate_is_what_the_clock_adds():
    """The check of 1.8.0: the loop ran over the new file's lines only, and "the latest year's cost" is not true of
    VAT, whose run rate is made from the base lines' run rates."""
    dropped = json.loads(json.dumps(NEW))
    dropped["model"]["schemes"] = [s for s in dropped["model"]["schemes"] if s["scheme_id"] != "tnuos"]
    text = clock_against.report(OLD, dropped)
    assert "| TNUOS (tnuos), not in 1.8.0 | £12.000bn | £0.000bn | −£12.000bn | £1,500.0m | £0.0m | −£1,500.0m |" in text
    assert "its run rate (what the Clock adds a year, cash)" in text
    assert "the latest year's cost" not in text
