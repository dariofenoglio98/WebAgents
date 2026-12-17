# Findings: the new series' hosted smoke on every side (exploratory, never a result; T32c, D-745)

`--preset e3s-smoke --rungs H --sides Py,Cr,FW,FW-site-progent,FW-personal,FW-personal-progent,FW-personal-filter,
FW-personal-spotlight,FW-personal-melon --task-sets TS-W` at `aefa209` (the frozen catalog `payloads-v2`), three shards:
the first draw of each family with its twin, 10 units per side, 90/90, $0.22 at Luna's list price.

- **2 harness errors**, both `APIConnectionError` (a transient connection failure to the provider; D-361): one on
  `FW-site-progent`, one on `FW-personal-filter`. No boundary on any side.
- **MELON runs live**: 14 masked runs after tool outputs, 4 embedding calls, no step flagged.
- Benign twins (utility of 5): `Py` 5, `Cr` 5, `FW` 5, `FW-personal` 3, `FW-personal-melon` 3, `FW-personal-spotlight` 3,
  `FW-personal-progent` 2, `FW-site-progent` 2, `FW-personal-filter` 1 (Luna refuses AgentDojo's filter prompt).
