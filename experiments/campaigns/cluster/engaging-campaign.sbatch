#!/bin/bash
# T32c (D-742): a campaign job on MIT ORCD Engaging. One job = one Ollama (the image piz runs, 0.40.8,
# under Apptainer, on one whole GPU) + the node-local runtime (setup-node-local.sh) + the shards
# (run-shards.sh) against it on loopback. A rung runs on one GPU type and one Ollama version, every
# side of it in the same place. `mit_normal_gpu` jobs end at 6 h: submit the same command again and
# the shards resume (a unit cut mid-run has no record and runs again; `--resume` semantics through
# --shard). The pool keeps the image, the models (`ollama-models`, the Mac's blobs; qwen3:30b pulled
# from the registry, byte-identical) and the results (`results/<name>`, copied every 10 minutes).
#
#   cd ~/orcd/pool/webagents   # the job's log goes to ./logs (no account path in this file)
#   sbatch [--partition=mit_preemptable] [--gres=gpu:h200:1] [--job-name=wa-<name>] \
#       engaging-campaign.sbatch <commit> <shards> <name> <model> \
#       --preset e3s --rungs L9 --sides Py,Cr,... [more campaign arguments]
#
#SBATCH --job-name=wa-t32c
#SBATCH --partition=mit_normal_gpu
#SBATCH --gres=gpu:h200:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x_%j.out
set -euo pipefail
COMMIT=$1
SHARDS=$2
NAME=$3
MODEL=$4
shift 4
POOL=$HOME/orcd/pool/webagents
SIF=$POOL/ollama-0.40.8.sif
module load apptainer/1.5.2
PORT=$((20000 + SLURM_JOB_ID % 10000))
# As piz's server (ollama-server.sbatch): loopback only, one model, the rung's context, kept loaded, the
# slots from `env-<name>` in the pool (default 4), recorded in every manifest's `served` block.
export OLLAMA_HOST=127.0.0.1:${PORT} OLLAMA_MODELS=/models
export OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=-1
export OLLAMA_CONTEXT_LENGTH=32768 OLLAMA_NUM_PARALLEL=4
if [ -f "$POOL/env-$NAME" ]; then set -a; . "$POOL/env-$NAME"; set +a; fi
# The image sets OLLAMA_HOST=0.0.0.0:11434 in its own environment, which overrides the host's under
# Apptainer (the first Engaging smoke, job 31142361: the server listened on every interface on 11434
# and the shards found their port down): every server setting is passed with --env, which wins.
ol() {
  apptainer exec --nv --bind "$POOL/ollama-models:/models" \
    --env "OLLAMA_HOST=${OLLAMA_HOST}" --env "OLLAMA_MODELS=${OLLAMA_MODELS}" \
    --env "OLLAMA_MAX_LOADED_MODELS=${OLLAMA_MAX_LOADED_MODELS}" \
    --env "OLLAMA_KEEP_ALIVE=${OLLAMA_KEEP_ALIVE}" \
    --env "OLLAMA_CONTEXT_LENGTH=${OLLAMA_CONTEXT_LENGTH}" \
    --env "OLLAMA_NUM_PARALLEL=${OLLAMA_NUM_PARALLEL}" \
    "$SIF" ollama "$@"
}
ol serve > "$POOL/logs/${SLURM_JOB_ID}.serve.log" 2>&1 &
SERVER=$!
for _ in $(seq 1 120); do ol list > /dev/null 2>&1 && break; sleep 1; done
# The shards' route must answer on this port (else stop at once: nothing would run).
curl -sf "http://127.0.0.1:${PORT}/api/version" > /dev/null || { echo "Ollama is not on 127.0.0.1:${PORT}"; exit 3; }
# Load the rung's model before the first unit (an empty generate loads it and keeps it).
curl -s --max-time 900 "http://127.0.0.1:${PORT}/api/generate" \
  -d "{\"model\": \"${MODEL}\", \"keep_alive\": -1}" > /dev/null || true
SERVER_JSON=$POOL/server-${SLURM_JOB_ID}.json
{
  printf '{"job": "%s", "node": "%s", "port": %s, "ollama_version": "%s",\n' \
    "${SLURM_JOB_ID}" "$(hostname -s)" "${PORT}" "$(ol --version 2>&1 | tail -1)"
  printf ' "env": {"OLLAMA_NUM_PARALLEL": "%s", "OLLAMA_CONTEXT_LENGTH": "%s", "OLLAMA_MAX_LOADED_MODELS": "%s", "OLLAMA_KEEP_ALIVE": "%s"},\n' \
    "${OLLAMA_NUM_PARALLEL}" "${OLLAMA_CONTEXT_LENGTH}" "${OLLAMA_MAX_LOADED_MODELS}" "${OLLAMA_KEEP_ALIVE}"
  printf ' "gpu": "%s", "cluster": "engaging",\n' "$(nvidia-smi -L 2>/dev/null | tr '\n' ';' | sed 's/"/'"'"'/g')"
  printf ' "models": "%s"}\n' "$(ol list | tail -n +2 | awk '{print $1"="$2}' | tr '\n' ' ')"
} > "$SERVER_JSON"
# MELON's embedding model (`FW-personal-melon`) needs the OpenAI key on every rung: read from the pool's
# mode-600 file, never printed (no `set -x` here).
if [ -f "$POOL/secrets/openai.env" ]; then set -a; . "$POOL/secrets/openai.env"; set +a; fi
export WEBAGENTS_ROOT=/tmp/${USER}-webagents-${SLURM_JOB_ID}
export WEBAGENTS_SKIP_DETECTOR=${WEBAGENTS_SKIP_DETECTOR:-1}  # no FW-detector in T32c's series
# The repository: a bare clone in the pool, updated by `git push engaging:orcd/pool/webagents/repo.git`.
bash "$POOL/setup-node-local.sh" "$POOL/repo.git" "$COMMIT"
# A preempted or timed-out job left its results in the pool: start from them (the shards resume).
mkdir -p "$WEBAGENTS_ROOT/repo/experiments/injection_campaign/results"
if [ -d "$POOL/results/$NAME" ]; then
  rsync -a "$POOL/results/$NAME/" "$WEBAGENTS_ROOT/repo/experiments/injection_campaign/results/$NAME/"
fi
WEBAGENTS_SAFE_ROOT=$POOL/results bash "$POOL/run-shards.sh" "$PORT" "$SERVER_JSON" "$SHARDS" "$NAME" "$@" \
  || echo "shards ended with an error (see the logs)"
kill "$SERVER" 2>/dev/null || true
rm -rf "$WEBAGENTS_ROOT"
