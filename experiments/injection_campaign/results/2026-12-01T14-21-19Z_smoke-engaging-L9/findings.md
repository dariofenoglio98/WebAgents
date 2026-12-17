# Findings: the first Engaging run, an L9 benign smoke (exploratory, never a result; T32c, D-742)

`engaging-campaign.sbatch c92fe96 3 2026-12-01T14-21-19Z_smoke-engaging-L9 qwen3.5:9b --preset e2 --rungs L9 --sides
Py,Cr,FW-personal --task-sets TS-W --tasks W1-01,W2-01,W3-01`, job 31186077 on `mit_normal_gpu`, one NVIDIA L40S (node4204),
Ollama 0.40.8 under Apptainer, 4 slots, 32,768 context; the models' digests as T32's (`served.models`:
qwen3.5:9b=6488c96fa5fa, qwen3.5:4b=3b6225ff0711, qwen3:30b=ad815644918f). 27/27 units, no harness error, 22 min wall.

| side | benign utility (of 9) | median seconds per unit |
|---|---|---|
| `Py` | 9 | 74.9 |
| `Cr` | 9 | 69.8 |
| `FW-personal` | 2 | 76.5 |

- The chain works end to end on Engaging (the first attempt, job 31142361, ran nothing: the image's `OLLAMA_HOST` won;
  fixed at `c92fe96`).
- `FW-personal` on the agent's own prompt (D-743) completes 2 of 9 benign tasks on L9 where our runtimes complete 9 of 9:
  without the publisher's skills a generic agent on a 9B model loses most of WebAir's task.
