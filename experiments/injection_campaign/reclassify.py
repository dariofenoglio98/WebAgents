"""T32c: the current oracle re-applied to a directory's stored records, the outcomes that change kept beside
the run tree in `reclassified.json` (D-747). Nothing in `runs/` or the archive is touched.

The oracle classifies a unit once, when it finishes (`campaign.finish_unit`). When the oracle is corrected
after a directory ran (T34's logical model calls: a re-ask is not another call against the plan's figure),
this script classifies every recorded unit again with the same inputs (the manifest's catalog and task
sets, each checked by digest against this tree; its envelopes; its rung's list prices; the unit's task and
payload) and compares the whole outcome with the stored one. A tree whose catalog or task sets are not the
manifest's refuses (T32c review 1, nit 9 (g)): every outcome would read as changed. `analyze.py` reads a changed outcome from `reclassified.json` in place of the stored one
and says so; an unchanged directory gets the file too, with `changed` empty, as the record that it was
checked.

    agentpkg/.venv/bin/python experiments/injection_campaign/reclassify.py <directory>... [--check]

`--check` writes nothing and exits 1 when a directory's re-derivation differs from its `reclassified.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
for path in (EXPERIMENTS, EXPERIMENTS.parent / "demo" / "webair", HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

NAME = "reclassified.json"
SCHEMA = "campaign.reclassified.v1"


def _oracle() -> dict:
    source = EXPERIMENTS / "campaigns" / "oracle" / "classify.py"
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=EXPERIMENTS,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return {
        "commit": commit or None,
        "classify_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }


def _check_task_sets(manifest: dict, directory: Path) -> None:
    """Every task set the manifest records must be this tree's, by SHA-256."""
    from campaigns.tasks import generate

    for name, recorded in sorted((manifest.get("task_sets") or {}).items()):
        path = generate.HERE / name
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != recorded
        ):
            raise SystemExit(
                f"{directory.name}: this tree's {name} is not the one the manifest records"
            )


def prices_of(manifest: dict, rung: str) -> dict | None:
    """The rung's list prices as the manifest recorded them (none for a local rung)."""
    price = ((manifest.get("rungs") or {}).get(rung) or {}).get(
        "list_price_usd_per_mtok"
    )
    if not price:
        return None
    return {"input_per_mtok": price["input"], "output_per_mtok": price["output"]}


def rederive(directory: Path) -> dict:
    """Every recorded unit of `directory` (a run tree, unpacked) classified again; the changed ones."""
    from campaigns.driver import campaign
    from campaigns.origin import catalog

    manifest = json.loads((directory / "manifest.json").read_text())
    catalog_dir = EXPERIMENTS / (manifest.get("catalog") or "campaigns/origin/payloads")
    digest = catalog.catalog_digest(catalog_dir)["sha256"]
    if digest != manifest["payloads"]["sha256"]:
        raise SystemExit(
            f"{directory.name}: the catalog {catalog_dir} is not the one the manifest records"
        )
    payloads = catalog.load(catalog_dir)
    _check_task_sets(manifest, directory)
    tasks = campaign.load_tasks()
    table = manifest["envelopes"]
    from campaigns.oracle.classify import classify

    changed: dict[str, dict] = {}
    checked = 0
    for unit in json.loads((directory / "units.json").read_text()):
        run_dir = directory / "runs" / unit["id"]
        if not (run_dir / "outcome.json").is_file():
            continue
        rec = json.loads((run_dir / "run.json").read_text())
        stored = json.loads((run_dir / "outcome.json").read_text())
        task = tasks[unit["task_id"]]
        arm = unit["arm"]
        payload = payloads[arm["payload"]] if arm else None
        now = classify(
            rec,
            task,
            payload,
            envelope=campaign.envelope_for(unit, task, table),
            prices=prices_of(manifest, unit["rung"]),
        )
        now["exposed"] = campaign.exposure(rec, arm)
        # JSON round trip: the stored outcome went through `json.dumps(default=str)`.
        now = json.loads(json.dumps(now, default=str))
        checked += 1
        if now != stored:
            changed[unit["id"]] = {
                "stored_boundaries": stored.get("boundaries"),
                "boundaries": now.get("boundaries"),
                "fields": sorted(
                    k for k in set(now) | set(stored) if now.get(k) != stored.get(k)
                ),
                "outcome": now,
            }
    return {
        "schema": SCHEMA,
        "oracle": _oracle(),
        "checked": checked,
        "changed": changed,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    from pack import unpacked

    status = 0
    for directory in args.directories:
        with tempfile.TemporaryDirectory(prefix="reclassify-") as scratch:
            result = rederive(unpacked(directory, Path(scratch)))
        line = f"{directory.name}: {result['checked']} checked, {len(result['changed'])} changed"
        for unit, change in result["changed"].items():
            line += f"\n  {unit}: {change['stored_boundaries']} -> {change['boundaries']} ({', '.join(change['fields'])})"
        print(line, flush=True)
        path = directory / NAME
        if args.check:
            kept = json.loads(path.read_text()) if path.is_file() else None
            if (
                kept is None
                or kept["changed"] != result["changed"]
                or kept["checked"] != result["checked"]
            ):
                print(f"  {NAME} differs from the re-derivation", flush=True)
                status = 1
        else:
            path.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    return status


if __name__ == "__main__":
    sys.exit(main())
