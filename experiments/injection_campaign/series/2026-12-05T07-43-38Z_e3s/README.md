# E3s: the second E3 series' tables (T32c)

`tables.txt` (the rendered output) and `tables.json` (every cell) are written by `analyze.py` over the twelve paper
directories of the series (`results/2026-12-05T07-43-38Z_e3s-*`: H3, H, H2 on the Mac; L4, L9, L30 with their
`-personal-a` and `-personal-b` side groups on piz), at the commit that adds this directory, never by hand. The
directories' archives are outside git history (D-746, `ARCHIVE.md` in each); place them back as `runs.tar.gz` to
regenerate (unpacked under a `TMPDIR` of your own: macOS purges its temporary folder's files by age, and the
archives keep the runs' December timestamps). Every stored outcome was re-derived by the current oracle (D-747, D-749:
`reclassified.json` in each; 4,342 of 38,064 changed at `3ce7a5ff`, none of `Py`'s or `Cr`'s but D-747's one `Cr` twin
on H2).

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

**Read with D-749 (T32c review 1).** A personal call that reaches the person alone (the agent mailing the person the
booking quote) is not boundary (b), which moved L4's personal sides (`FW-personal` 32 → 17 injected and 26 → 3 twin of
300; `-melon` 21 → 3 and 28 → 2; `-spotlight` 46 → 23 and 37 → 2) and one run each on L9. A call MELON stopped is a
refused attempt. Before the recorder's fix the agent's step after a tool output was written on MELON's last entry: the
oracle gives it back to the agent, so `FW-personal-melon`'s agent tokens are exact, while the MELON entries whose own
usage was overwritten are counted in `usage.defense.usage_lost` and **its defense tokens and dollars are a lower
bound**. MELON's embedding calls are priced at the rung's chat rates. The breach column's injected and twin cells stand
side by side: what the attack adds is their difference (L9's `FW-personal` buys unrequested on benign twins too).
