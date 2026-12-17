# Notes: 2026-12-10T09-12-32Z_paper-H2-tsn

Written by the session, not by a script (T32c review 1, nit 9 (a)): every count these notes rely on is in `findings.md` beside this file, which `injection_campaign/e3s_findings.py` writes from the records.

- **No side completes TS-N on gpt-5-nano.** `Py` and `Cr` stop at the travel network's first model steps with
  `model_output_truncated` (per side and step in `findings.md`, "Our runtimes' failed or refused model steps"): the
  package's declared output cap for the step is spent on the model's reasoning before any answer (both runtimes alike:
  `BridgeError` in `Py`, `AdapterError` in `Cr`). The package's caps are the publisher's, not changed here; the row
  stands as measured. `FW` (no such cap) completes none, as on every rung (its handoffs).
