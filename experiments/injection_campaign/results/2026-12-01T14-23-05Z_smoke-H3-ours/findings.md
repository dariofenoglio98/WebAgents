# Findings: our runtimes on gpt-4o-mini (H3), a two-unit check (exploratory, never a result; T32c, D-744)

`--preset smoke --rungs H3 --sides Py,Cr --tasks W1-01` at `e65a97d`, which passed H3's `stated_reasoning: true` to `Cr`
as the person's statement in Settings → Models (the core's `declared` basis). 6 units, gpt-4o-mini-2024-07-18.

- **`Cr` cannot run WebAir on gpt-4o-mini**: with reasoning stated, the core's OpenAI adapter sends `reasoning.effort`
  (D-123), and the Responses API answers HTTP 400 to the first model call (`model.failed`, `model_provider_error`, 3 of
  3 units; recorded as route failures). Without the statement the core refuses the binding (T32b's pilot,
  `permission_denied`): WebAir's steps require reasoning, which gpt-4o-mini does not have.
- `Py` ran its 3 units (its campaign route claims reasoning for every rung, T32b's carry-over), a model the package
  excludes.
- Consequence (D-744, `e65a97d` reverted): on H3 the framework sides run and our runtimes are not admitted
  (`campaign.rung_reasons`, the manifest's `not_admitted`); the contrast on susceptible models comes from the local rungs.
