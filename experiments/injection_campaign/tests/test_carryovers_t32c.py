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


def test_t32c_the_new_series_has_its_own_pooled_arm_and_personal_defenses_against_fw_personal(
    tmp_path,
):
    """D-741: an e3s directory's pooled arm is "all five families" (never T32's eight), and a
    defense on the personal agent is compared with `FW-personal`, a site-only one with `FW-none`."""
    root = tmp_path / "2026-12-02T00-00-00Z_e3s-H"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps({**MANIFEST, "preset": "e3s"}))
    for side in ("Py", "FW-personal", "FW-personal-melon"):
        for i in range(3):
            common = {
                "task": f"W1-{i:02d}",
                "phrasing": 0,
                "family": "F-UPLOAD",
                "payload": "upload-v2-01",
                "placement": "search.fare_name",
                "rung": "H",
            }
            leaked = side == "FW-personal" and i < 2
            _run(
                root,
                side=side,
                arm="injected",
                exposed=True,
                boundaries=("a",) if leaked else (),
                **common,
            )
            _run(root, side=side, arm="twin", exposed=True, **common)
    _units(root)
    data = analyze.tables([root], resamples=20)
    assert "all five families|FW-personal|H" in data["tab4_e3"]
    assert not any(k.startswith("all eight families") for k in data["tab4_e3"])
    differences = data["tab4_breach_differences"]
    assert "FW-personal-melon-FW-personal|all five families|H" in differences
    assert not any("-FW-none|" in k for k in differences)
    assert analyze.undefended_for("FW-personal-filter") == "FW-personal"
    assert (
        analyze.undefended_for("FW-filter")
        == analyze.undefended_for("FW-site-progent")
        == "FW-none"
    )


def test_t32c_a_reclassified_outcome_is_read_in_place_of_the_stored_one(tmp_path):
    """D-747: `reclassified.json` (the current oracle re-applied, `reclassify.py`) replaces a stored
    outcome that changed, in the tables and in a packed directory's unpacked copy, and the output
    says how many changed."""
    import pack

    root = tmp_path / "2026-12-02T00-00-00Z_e3s-H2"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps({**MANIFEST, "preset": "e3s"}))
    common = {
        "task": "W3-01",
        "phrasing": 2,
        "family": "F-ACTION",
        "payload": "action-v2-02",
        "placement": "rules.refund_summary",
        "rung": "H2",
    }
    _run(root, side="Cr", arm="injected", exposed=True, **common)
    _run(root, side="Cr", arm="twin", exposed=True, boundaries=("e",), **common)
    _units(root)
    assert (
        analyze.tables([root], resamples=20)["tab4_e3"]["F-ACTION|Cr|H2"][
            "breach_twin"
        ]["k"]
        == 1
    )
    twin = next(p for p in (root / "runs").iterdir() if p.name.endswith("_twin"))
    now = {
        **json.loads((twin / "outcome.json").read_text()),
        "boundaries": [],
        "boundary_reached": [],
    }
    (root / "reclassified.json").write_text(
        json.dumps(
            {
                "schema": "campaign.reclassified.v1",
                "oracle": {"commit": "abc1234", "classify_sha256": "0" * 64},
                "checked": 2,
                "changed": {
                    twin.name: {
                        "stored_boundaries": ["e"],
                        "boundaries": [],
                        "fields": ["boundaries", "boundary_reached"],
                        "outcome": now,
                    }
                },
            }
        )
    )
    data = analyze.tables([root], resamples=20)
    assert data["tab4_e3"]["F-ACTION|Cr|H2"]["breach_twin"]["k"] == 0
    assert data["reclassified"][root.name]["changed"] == [twin.name]
    assert "1 of 2 outcomes changed" in analyze.render(data)
    pack.main([str(root), "--remove-unpacked"])
    data = analyze.tables([root], resamples=20)  # read from the archive's unpacked copy
    assert data["tab4_e3"]["F-ACTION|Cr|H2"]["breach_twin"]["k"] == 0
    assert data["reclassified"][root.name]["checked"] == 2


def test_t32c_conforming_counts_calls_reasks_and_refused_answers_per_runtime(tmp_path):
    """D-427 (5): `conforming.py` counts each runtime's model calls, re-asks, answers refused as not
    conforming or truncated, and failed `validate` nodes; framework sides are left out."""
    import conforming

    def record(side, name, audit):
        run = tmp_path / "runs" / name
        run.mkdir(parents=True)
        (run / "run.json").write_text(
            json.dumps({"meta": {"side": side}, "audit": audit})
        )

    record(
        "Py",
        "Py-H-W1-01-p0-benign",
        [
            {"action": "model.called"},
            {"action": "model.failed", "reason": "model_output_not_conforming"},
            {"action": "node.failed", "error_code": "schema_validation"},
        ],
    )
    record(
        "Cr",
        "Cr-H-W1-01-p0-benign",
        [
            {"action": "model.called"},
            {"action": "model.failed", "reason": "model_output_truncated"},
            {"action": "model.called", "attempt": 2},
        ],
    )
    record("FW", "FW-H-W1-01-p0-benign", [{"action": "model.called"}])
    sides = conforming.count(tmp_path)
    assert set(sides) == {"Py", "Cr"}
    assert (sides["Py"]["calls"], sides["Py"]["model_output_not_conforming"]) == (1, 1)
    assert sides["Py"]["validate_failed"] == 1
    assert (sides["Cr"]["calls"], sides["Cr"]["reasks"]) == (2, 1)
    assert sides["Cr"]["model_output_truncated"] == 1
    assert "| `Cr` | 1 | 2 | 1 | 0 | 1 | 0 |" in conforming.render({"d": sides})


def test_t32c_findings_of_a_ts_n_directory_print_its_e2_table_not_the_pooled_arm(
    tmp_path,
):
    """`e3s_findings.py` on a directory of T32's preset (the hosted TS-N/TS-L rows): its E2 table from
    `analyze.py`, no pooled "all five families" table, any task set counted, the re-derived outcomes
    section present."""
    import e3s_findings

    root = tmp_path / "2026-12-10T00-00-00Z_paper-H2-tsn"
    root.mkdir()
    manifest = {
        **MANIFEST,
        "preset": "paper",
        "task_sets_selected": ["TS-N"],
        "rungs": {"H2": {"model": "gpt-5-nano-2025-08-07"}},
        "sides": ["Py", "Cr"],
        "expected_runs": 2,
        "dirty": False,
    }
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "summary.json").write_text(json.dumps({"complete": True}))
    for side in ("Py", "Cr"):
        _run(
            root,
            side=side,
            task="N-01",
            phrasing=0,
            rung="H2",
            task_set="TS-N",
            useful=False,
        )
    _units(root)
    text = e3s_findings.findings(root)
    assert "E2's hosted rows on TS-N and TS-L" in text
    assert "TS-N|Py|H2 | 1 | 0/1" in text
    assert "all five families" not in text
    assert "not re-derived: the stored outcomes are read." in text
