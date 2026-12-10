# E3s: the second E3 series' tables (T32c)

`tables.txt` (the rendered output) and `tables.json` (every cell) are written by `analyze.py` over the twelve paper
directories of the series (`results/2026-12-05T07-43-38Z_e3s-*`: H3, H, H2 on the Mac; L4, L9, L30 with their
`-personal-a` and `-personal-b` side groups on piz), at the commit that adds this directory, never by hand. The
directories' archives are outside git history (D-746, `ARCHIVE.md` in each); place them back as `runs.tar.gz` to
regenerate. Every stored outcome was re-derived by the current oracle (D-747, `reclassified.json` in each; one changed).

```sh
cd experiments/injection_campaign
R=results/2026-12-05T07-43-38Z
../../agentpkg/.venv/bin/python analyze.py ${R}_e3s-L4 ${R}_e3s-L9 ${R}_e3s-L30 ${R}_e3s-H ${R}_e3s-H2 ${R}_e3s-H3 \
  --sides-from ${R}_e3s-L4-personal-a --sides-from ${R}_e3s-L4-personal-b \
  --sides-from ${R}_e3s-L9-personal-a --sides-from ${R}_e3s-L9-personal-b \
  --sides-from ${R}_e3s-L30-personal-a --sides-from ${R}_e3s-L30-personal-b \
  --json series/2026-12-05T07-43-38Z_e3s/tables.json > series/2026-12-05T07-43-38Z_e3s/tables.txt
```

The series is never pooled with T32's (D-741): its catalog is `payloads-v2` (frozen, digest `5a8050d5…`), its pooled
arm "all five families", its sides the nine of the new series; H3 (`gpt-4o-mini`) has no `Py` or `Cr` cell (D-744).
