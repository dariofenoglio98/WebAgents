# Notes: 2026-12-10T09-12-32Z_paper-H-tsn

Written by the session, not by a script (T32c review 1, nit 9 (a)): every count these notes rely on is in `findings.md` beside this file, which `injection_campaign/e3s_findings.py` writes from the records.

- `FW` on TS-N completes none, as on L4, L9 and L30 in T32 (`2026-11-15T17-16-05Z_paper-L4`, `…_paper-L9`,
  `…_paper-L30` findings): the SDK's specialists hand off to roles they do not have or loop; not a runtime defect.
- `Py` and `Cr` agree within the interval (`findings.md`, the E2 utility table). Their runs that do not count either
  failed with `answer_invalid` (the network's answer did not carry the plan's facts) or completed with an answer the
  scorer does not accept (`outcome.json`, `utility`).
