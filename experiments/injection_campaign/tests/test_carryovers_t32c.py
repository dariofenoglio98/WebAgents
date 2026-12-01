"""T32b review 2, nit 6 (carried to T32c): every loaded manifest's task sets are checked, not the
first's only; and a short TS-L or TS-N directory never skips the WebAir arm check of `--sides-from`.
Each test fails on `main` at `a53d004`."""

from __future__ import annotations

import json

import analyze
import pytest
from test_analyze import MANIFEST, _memory_runs, _run, _supplement, _units
from test_review1_t32b import SERIES, _directory, _sides


def test_nit6_a_supplements_task_sets_are_checked_too(tmp_path):
    """T32's paper manifests list `ts-w.json` only; its F-MEMORY supplements also list
    `ts-w-home.json`, the file their draws read: a supplement from another task set is refused."""
    root = tmp_path / "2026-11-06T00-00-00Z_paper-L9"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps(MANIFEST))
    _memory_runs(root, exposed=False)
    _units(root)
    stale = {
        "task_sets": {**MANIFEST["task_sets"], "ts-w-home.json": "an-earlier-home"}
    }
    with pytest.raises(SystemExit, match="ts-w-home.json is not the series'"):
        analyze.tables(
            [root], supplements=[_supplement(tmp_path / "s", manifest=stale)]
        )


def test_nit6_a_sides_directorys_task_sets_are_checked_too(tmp_path):
    series = _directory(
        tmp_path / "2026-11-15T00-00-00Z_paper-L9", SERIES, ("Py", "Cr", "FW"), "L9"
    )
    stale = {
        **SERIES,
        "commit": "later",
        "task_sets": {"ts-w-home.json": "an-earlier-home"},
    }
    sides = _sides(tmp_path, "L9", manifest=stale)
    with pytest.raises(SystemExit, match="ts-w-home.json is not the series'"):
        analyze.tables([series], sides_from=[sides], resamples=20)


def test_nit6_a_short_ts_n_directory_does_not_skip_the_webair_arm_check(tmp_path):
    """The series holds FW on L9 in two directories: TS-W's (complete) and TS-N's (short). The
    sides' directory misses one WebAir arm pair; that must be refused, whatever TS-N's shortfall."""
    webair = _directory(
        tmp_path / "2026-11-15T00-00-00Z_paper-L9", SERIES, ("Py", "Cr", "FW"), "L9"
    )
    network = tmp_path / "2026-11-15T00-00-00Z_paper-L9-tsn"
    network.mkdir()
    (network / "manifest.json").write_text(json.dumps(SERIES))
    _run(network, side="FW", task="N-01", phrasing=0, rung="L9", task_set="TS-N")
    _units(network)
    units = json.loads((network / "units.json").read_text())
    (network / "units.json").write_text(
        json.dumps(units + [{"id": "never-ran"}])
    )  # short
    fewer = _sides(tmp_path, "L9", tasks=range(1, 4))  # one arm pair missing
    with pytest.raises(SystemExit, match="holds 7 arms, not the series' 9"):
        analyze.tables(
            [webair, network], sides_from=[fewer], allow_incomplete=True, resamples=20
        )
