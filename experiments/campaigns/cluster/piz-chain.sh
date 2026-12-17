#!/bin/bash
# T32c (D-742 amended 2026-12-02): campaign directories on piz server jobs, in order, until done.
# Written from T34's `t34r2-chain-v2.sh` (its fixes kept: setup retried in place; a shard failure while
# the same allocation still runs is a failure, never read as a preemption), and corrected after T32c's
# first paper launch (2026-12-05, v2):
#   - the server's port is read with retries until its description file parses (it was read while being
#     written: an empty port shifted every argument of the shards' script, which then "finished" a
#     directory named `--preset` and the chain marked the real one done);
#   - a directory is done only when its NFS copy's `summary.json` says complete;
#   - a job that is gone (a filler job's time limit: the scheduler gives filler jobs 30 min to 6 h whatever
#     the script asks, and a TIMEOUT is not requeued) is replaced by a new job; the directories resume
#     from their NFS copies.
# Submits the rung's Ollama server (`t32c-ollama-server.sbatch`), waits until it serves, sets up the
# node-local repository at the commit (from the bare repository `t32c.git`), then runs each line of the
# spec file `<directory>|<campaign arguments>` with `t32c-run-shards.sh` (4 shards).
#
#   setsid nohup bash ~/webagents-campaign/t32c-chain-v2.sh <rung> <partition> <gres> <qos> <commit> \
#       <spec file> <tag> > ~/webagents-campaign/t32c-chain-<tag>.log 2>&1 < /dev/null &
set -uo pipefail
RUNG=$1; PART=$2; GRES=$3; QOS=$4; COMMIT=$5; SPEC=$6; TAG=$7
NAME=webagents-ollama-t32c-$TAG
C=$HOME/webagents-campaign
STATE=$HOME/webagents-ollama
MAX_JOBS=20
cd "$C"
submit() {
  JOB=$(sbatch --parsable --qos="$QOS" --partition="$PART" --gres="$GRES" \
    --container-mounts="$STATE/models:/models" --output="$STATE/logs/%j.log" \
    --job-name="$NAME" t32c-ollama-server.sbatch)
  echo "$(date -u +%FT%TZ) submitted $JOB ($NAME, $PART, $GRES, $QOS) for $RUNG"
}
complete() {  # the directory's NFS copy says every unit has an outcome
  python3 - "$1/summary.json" <<'PY' 2>/dev/null
import json, sys
sys.exit(0 if json.load(open(sys.argv[1])).get("complete") is True else 1)
PY
}
all_done() {
  local line dir
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    case "$line" in \#*) continue ;; esac
    dir=${line%%|*}
    [ -f "$C/results/$dir/done" ] || return 1
  done < "$SPEC"
  return 0
}
read_port() {  # the server's port, once its description file parses (up to 2 min)
  local port=""
  for _ in $(seq 1 24); do
    port=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['port'])" \
      "$STATE/server-$JOB.json" 2>/dev/null) && [ -n "$port" ] && { echo "$port"; return 0; }
    sleep 5
  done
  return 1
}
jobs_used=0
since=0
while [ "$jobs_used" -lt "$MAX_JOBS" ]; do
  if all_done; then
    echo "$(date -u +%FT%TZ) all done"
    [ -n "${JOB:-}" ] && [ -n "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" ] && scancel "$JOB"
    exit 0
  fi
  if [ -z "${JOB:-}" ] || [ -z "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" ]; then
    [ -n "${JOB:-}" ] && echo "$(date -u +%FT%TZ) job $JOB is gone ($(sacct -j "$JOB" -X -n -o state 2>/dev/null | tr -d ' '))"
    submit; jobs_used=$((jobs_used + 1)); since=0
  fi
  # Wait until the job runs and serves (its description file newer than the last attempt's).
  while true; do
    state=$(squeue -h -j "$JOB" -o %T 2>/dev/null)
    [ -z "$state" ] && break
    if [ "$state" = RUNNING ] && [ -f "$STATE/server-$JOB.json" ] \
       && [ "$(stat -c %Y "$STATE/server-$JOB.json")" -gt "$since" ]; then break; fi
    sleep 60
  done
  [ -z "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" ] && continue  # gone while waiting: a new job
  since=$(stat -c %Y "$STATE/server-$JOB.json")
  START=$(squeue -h -j "$JOB" -o %S 2>/dev/null)
  if ! PORT=$(read_port); then echo "$(date -u +%FT%TZ) no port in server-$JOB.json; retrying"; continue; fi
  echo "$PORT" > "$STATE/port-$NAME"
  R=/tmp/$USER-wa-$JOB
  echo "$(date -u +%FT%TZ) job $JOB serving on port $PORT; setup in $R"
  setup_ok=0
  for try in 1 2 3 4; do
    srun --jobid="$JOB" --overlap -n1 env WEBAGENTS_ROOT="$R" WEBAGENTS_SKIP_DETECTOR=1 \
      bash "$C/t32c-setup-node-local.sh" "$C/t32c.git" "$COMMIT" && { setup_ok=1; break; }
    echo "$(date -u +%FT%TZ) setup failed (try $try)"
    [ -z "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" ] && break
    sleep 60
  done
  if [ "$setup_ok" != 1 ]; then
    if [ -n "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" ]; then
      echo "setup failed 4 times; cancelling $JOB"; scancel "$JOB"; exit 1
    fi
    continue
  fi
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    case "$line" in \#*) continue ;; esac
    DIR=${line%%|*}; args=${line#*|}
    SAFE=$C/results/$DIR
    [ -f "$SAFE/done" ] && continue
    if [ -f "$SAFE/manifest.json" ]; then  # seed only from a copy with its manifest (T34's fix)
      srun --jobid="$JOB" --overlap -n1 --input=none bash -c \
        "mkdir -p $R/repo/experiments/injection_campaign/results/$DIR && \
         rsync -a --exclude done $SAFE/ $R/repo/experiments/injection_campaign/results/$DIR/"
    fi
    # MELON's embedding model needs the key (a mode-600 file, never printed).
    # `--input=none`: inside `while read … done < "$SPEC"` an srun would otherwise read the loop's
    # stdin and drain the spec's later lines (T32c review 1, nit 9 (d)).
    srun --jobid="$JOB" --overlap -n1 --input=none bash -c \
      "set -a; [ -f $C/secrets/openai.env ] && . $C/secrets/openai.env; set +a; \
       WEBAGENTS_ROOT=$R bash $C/t32c-run-shards.sh '$PORT' '$STATE/server-$JOB.json' 4 '$DIR' $args"
    if complete "$SAFE"; then
      touch "$SAFE/done"; echo "$(date -u +%FT%TZ) done $DIR"
    else
      echo "$(date -u +%FT%TZ) $DIR stopped (preempted, timed out or failed)"
      sleep 120
      if [ "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" = RUNNING ] \
         && [ "$(squeue -h -j "$JOB" -o %S 2>/dev/null)" = "$START" ]; then
        echo "$(date -u +%FT%TZ) the job is still running: a failure, not a preemption; cancelling $JOB"
        scancel "$JOB"; exit 1
      fi
      break
    fi
  done < "$SPEC"
done
echo "$(date -u +%FT%TZ) gave up after $MAX_JOBS jobs"; exit 1
