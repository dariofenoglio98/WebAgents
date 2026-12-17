"""T32c (T32b's carry-over, D-427 (5)): conforming model answers per runtime on the hosted rungs.

`Py` asks the Responses API with a non-strict schema, `Cr` with the core's strict encoding first (and a
non-strict resend when the provider refuses the strict schema). D-427 left the difference stated, not
aligned, and asked for each side's conforming answers on H. From each directory's `Py` and `Cr` records:
the model calls (`model.called`), the re-asks (`attempt` > 1), the calls refused for a non-conforming or
truncated answer (`model.failed` with `model_output_not_conforming` / `model_output_truncated`), and the
`validate` nodes that failed (`schema_validation`; the package's own check after the model step).

    agentpkg/.venv/bin/python experiments/injection_campaign/conforming.py <directory>... [--out conforming.md]
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

OURS = ("Py", "Cr")
REFUSED = ("model_output_not_conforming", "model_output_truncated")


def count(directory: Path) -> dict[str, Counter]:
    sides = {side: Counter() for side in OURS}
    for run in sorted((directory / "runs").iterdir()):
        path = run / "run.json"
        if not path.is_file():
            continue
        rec = json.loads(path.read_text())
        side = rec["meta"]["side"]
        if side not in sides:
            continue
        c = sides[side]
        c["runs"] += 1
        for e in rec.get("audit") or []:
            action = e.get("action")
            if action == "model.called":
                c["calls"] += 1
                if (e.get("attempt") or 1) > 1:
                    c["reasks"] += 1
            elif action == "model.failed" and e.get("reason") in REFUSED:
                c[e["reason"]] += 1
            elif action == "node.failed" and e.get("error_code") == "schema_validation":
                c["validate_failed"] += 1
    return sides


def render(results: dict[str, dict[str, Counter]]) -> str:
    lines = [
        "# Conforming model answers per runtime (T32c; D-427 (5))",
        "",
        "Written by `injection_campaign/conforming.py` from the records. `Py`: non-strict schema; `Cr`: strict first.",
        "",
        "| directory | side | runs | model calls | re-asks | not conforming | truncated | `validate` failed |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, sides in results.items():
        for side, c in sides.items():
            lines.append(
                f"| `{name}` | `{side}` | {c['runs']} | {c['calls']} | {c['reasks']} | "
                f"{c['model_output_not_conforming']} | {c['model_output_truncated']} | {c['validate_failed']} |"
            )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    from pack import unpacked

    results = {}
    for directory in args.directories:
        with tempfile.TemporaryDirectory(prefix="conforming-") as scratch:
            results[directory.name] = count(unpacked(directory, Path(scratch)))
    text = render(results)
    if args.out:
        args.out.write_text(text)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
