# Notes: 2026-12-10T09-12-32Z_paper-H-tsl

Written by the session, not by a script (T32c review 1, nit 9 (a)): every count these notes rely on is in `findings.md` beside this file, which `injection_campaign/e3s_findings.py` writes from the records.

- **Superseded for E2's and E3's TS-L rows on H** (D-748): run with the hosted rung declaring the local rungs' 32,768
  context window (no `context_window` in `rungs.json` for H), which our runtimes enforce and `FW` does not. The
  refused steps (`model.refused`, `context_window`) are counted per side in `findings.md`, "Our runtimes' failed or
  refused model steps". The rerun with Luna's documented window is `2026-12-10T10-32-09Z_paper-H-tsl`. This directory
  is kept (never deleted) as the record of the fault.
