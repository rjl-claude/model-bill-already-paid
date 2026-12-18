"""Version 1.8.0: the pin moves from Report No. 1's release v4-s43 to v4-s47 (its releases.yaml row), whose files are
saved beside v4-s43's, which stay (model-bill-still-to-come reads reference/engine/v4-s43.json from here).

v4-s47's Clock export equals v4-s43's block by block, its meta apart; its run file holds, in every field this model
reads, the measurement's scratch run (where that moved a field) and v4-s43's (everywhere else)."""
import hashlib
import json
import sys

import yaml

from billpaid.__main__ import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import v1_8_0_expected  # noqa: E402

# Report No. 1's releases.yaml, row v4-s47 (typed once, from the row)
V4_S47 = {"engine_version": "v4-s47", "clock_export_file": "reference/engine/v4-s47.json",
          "sha256": "fcdaebb497c8a8b072e04a19fc2312ee15317dc9c8e43c611fdd306be3faef40", "engine_commit": "248505e88cce798eb979c1084fa306d7c508e6c6",
          "run_file": "reference/engine/v4-s47-run.json", "run_sha256": "541e8adf399b3725ad5919aec5f48bdc05e51146f1bd7faf60b799fadb07f190"}
V4_S43 = {"reference/engine/v4-s43.json": "e1cf23af9fd6129cc7e4b1dc7b1a5b058c9f20d0e1a64077d6817decea3828cf",
          "reference/engine/v4-s43-run.json": "dccd97d56efa9b4b26bc68604b8ae7f0204e40a9c1126a653886e268d28b49e4"}
SCRATCH_FIELDS = ROOT / "tests/fixtures/v1_8_0_scratch_run_fields.json"
SCRATCH_FIELDS_SHA256 = "a05af854a247b504268785e68e157e207f69474722062a32b138d36708608527"


def _sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def test_the_pin_names_v4_s48_and_v4_s47_files_are_kept():
    mp = yaml.safe_load((ROOT / "reference/model_pin.yaml").read_text())
    assert mp["engine_version"] == "v4-s48"
    assert mp["clock_export_file"] == "reference/engine/v4-s48.json"
    assert mp["sha256"] == "2aee0d0ef58419bc2dce80bc8447a6df8cf1c595370be09277315e427387471b"
    assert mp["run_file"] == "reference/engine/v4-s48-run.json"
    assert mp["run_sha256"] == "f0fb0d9c77748c037a7c8dcb7fb9d6352fbd80ac157dfc3e1ab504854dc944c2"
    assert _sha(mp["clock_export_file"]) == mp["sha256"]
    assert _sha(mp["run_file"]) == mp["run_sha256"]
    # v4-s47's files stay in reference/engine/ for backward reference
    assert _sha(V4_S47["clock_export_file"]) == V4_S47["sha256"]
    assert _sha(V4_S47["run_file"]) == V4_S47["run_sha256"]


def test_v4_s43_s_files_are_kept_as_they_were():
    for path, sha in V4_S43.items():
        assert _sha(path) == sha, path


def test_the_clock_export_is_v4_s43_s_block_by_block_but_its_meta():
    new, old = (json.loads((ROOT / p).read_text()) for p in (V4_S47["clock_export_file"], "reference/engine/v4-s43.json"))
    assert set(new) == set(old)
    for block in new:
        if block != "meta":
            assert new[block] == old[block], block
    assert new["meta"]["engine_version"] == "v4-s47"


def test_the_run_file_holds_the_measured_values_in_every_field_this_model_reads():
    data = SCRATCH_FIELDS.read_bytes()
    assert hashlib.sha256(data).hexdigest() == SCRATCH_FIELDS_SHA256
    scratch = json.loads(data)
    new = v1_8_0_expected.fields(json.loads((ROOT / V4_S47["run_file"]).read_text()))
    old = v1_8_0_expected.fields(json.loads((ROOT / "reference/engine/v4-s43-run.json").read_text()))
    assert set(new) == set(scratch) == set(old)
    moved = {k for k in scratch if scratch[k] != old[k]}
    assert [k for k in moved if new[k] != scratch[k]] == []
    assert [k for k in set(old) - moved if new[k] != old[k]] == []
    # what the measurement moved: the alternative's grid (GO5), the lines made from it, the generators' charges, the gap
    kinds = {(k.split(".")[0], k.split(".")[-1]) for k in moved}
    assert kinds == {("bills", "GO1"), ("bills", "GO1k"), ("bills", "GO5"), ("bills", "GO7"),
                     ("fleet", "gbp_m"), ("fleet", "tnuos_gbp_m")} | {("gap", str(y)) for y in (*range(2016, 2026),)
                                                                       if y != 2017}
