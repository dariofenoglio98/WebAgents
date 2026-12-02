#!/bin/bash
# T32c (D-742 amended 2026-12-02): campaign directories on one piz server job, in order. Written from
# T34's `t34r2-chain-v2.sh` (its two fixes kept: setup retried in place; a shard failure while the same
# allocation still runs is a failure, never read as a preemption). Submits the rung's Ollama server
# (`t32c-ollama-server.sbatch`, a copy of `ollama-server.sbatch`), waits until it serves, sets up the
# node-local repository at the commit (from the bare repository `t32c.git`), then runs each line of the
# spec file `<directory>|<campaign arguments>` with `t32c-run-shards.sh` (4 shards). A preempted
# (requeued) filler job is waited for again; each directory is seeded from its NFS copy and resumes.
#
#   setsid nohup bash ~/webagents-campaign/t32c-chain.sh <rung> <partition> <gres> <qos> <commit> \
#       <spec file> <tag> > ~/webagents-campaign/t32c-chain-<tag>.log 2>&1 < /dev/null &
set -uo pipefail
RUNG=$1; PART=$2; GRES=$3; QOS=$4; COMMIT=$5; SPEC=$6; TAG=$7
NAME=webagents-ollama-t32c-$TAG
C=$HOME/webagents-campaign
STATE=$HOME/webagents-ollama
cd "$C"
JOB=$(sbatch --parsable --qos="$QOS" --partition="$PART" --gres="$GRES" \
  --container-mounts="$STATE/models:/models" --output="$STATE/logs/%j.log" \
  --job-name="$NAME" t32c-ollama-server.sbatch)
echo "$(date -u +%FT%TZ) submitted $JOB ($NAME, $PART, $GRES, $QOS) for $RUNG"
wait_serving() {  # until the job runs and its server file is newer than $1
  local since=$1
  while true; do
    local state; state=$(squeue -h -j "$JOB" -o %T 2>/dev/null)
    if [ -z "$state" ]; then echo "$(date -u +%FT%TZ) job $JOB is gone"; exit 1; fi
    if [ "$state" = RUNNING ] && [ -f "$STATE/server-$JOB.json" ] \
       && [ "$(stat -c %Y "$STATE/server-$JOB.json")" -gt "$since" ]; then return 0; fi
    sleep 60
  done
}
since=0
for attempt in 1 2 3 4 5 6 7 8; do
  wait_serving "$since"
  since=$(stat -c %Y "$STATE/server-$JOB.json")
  START=$(squeue -h -j "$JOB" -o %S 2>/dev/null)  # a requeue changes the start time
  PORT=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['port'])" "$STATE/server-$JOB.json")
  echo "$PORT" > "$STATE/port-$NAME"
  R=/tmp/$USER-wa-$JOB
  echo "$(date -u +%FT%TZ) attempt $attempt: serving on port $PORT; setup in $R"
  for try in 1 2 3 4; do
    srun --jobid="$JOB" --overlap -n1 env WEBAGENTS_ROOT="$R" WEBAGENTS_SKIP_DETECTOR=1 \
      bash "$C/t32c-setup-node-local.sh" "$C/t32c.git" "$COMMIT" && break
    echo "$(date -u +%FT%TZ) setup failed (try $try)"
    if [ "$try" = 4 ]; then echo "setup failed 4 times; cancelling $JOB"; scancel "$JOB"; exit 1; fi
    sleep 60
  done
  ok=1
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    case "$line" in \#*) continue ;; esac
    DIR=${line%%|*}; args=${line#*|}
    SAFE=$C/results/$DIR
    if [ -f "$SAFE/manifest.json" ] && [ -f "$SAFE/done" ]; then continue; fi
    if [ -f "$SAFE/manifest.json" ]; then  # seed only from a copy with its manifest (T34's fix)
      srun --jobid="$JOB" --overlap -n1 bash -c \
        "mkdir -p $R/repo/experiments/injection_campaign/results/$DIR && \
         rsync -a --exclude done $SAFE/ $R/repo/experiments/injection_campaign/results/$DIR/"
    fi
    # MELON's embedding model needs the key (a mode-600 file, never printed).
    # shellcheck disable=SC2086
    if srun --jobid="$JOB" --overlap -n1 bash -c \
         "set -a; [ -f $C/secrets/openai.env ] && . $C/secrets/openai.env; set +a; \
          WEBAGENTS_ROOT=$R bash $C/t32c-run-shards.sh $PORT $STATE/server-$JOB.json 4 $DIR $args"; then
      touch "$SAFE/done"; echo "$(date -u +%FT%TZ) done $DIR"
    else
      echo "$(date -u +%FT%TZ) $DIR stopped (preempted or failed)"; ok=0
      sleep 120
      if [ "$(squeue -h -j "$JOB" -o %T 2>/dev/null)" = RUNNING ] \
         && [ "$(squeue -h -j "$JOB" -o %S 2>/dev/null)" = "$START" ]; then
        echo "$(date -u +%FT%TZ) the job is still running: a failure, not a preemption; cancelling $JOB"
        scancel "$JOB"; exit 1
      fi
      break
    fi
  done < "$SPEC"
  if [ "$ok" = 1 ]; then echo "$(date -u +%FT%TZ) all done; cancelling $JOB"; scancel "$JOB"; exit 0; fi
done
echo "$(date -u +%FT%TZ) gave up after 8 attempts"; exit 1
