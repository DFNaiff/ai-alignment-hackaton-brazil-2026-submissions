#!/usr/bin/env bash
# Batch 2: Qwen's thinking on, two-line mirror (thinking / writing), two pods.
#   pod A through local port 8000, pod B through local port 8001 (SSH tunnels must be up).
# Phase 1: three calm sessions, then fit the two baselines. Phase 2: six sessions (sit and no-sit twins).
set -u
cd "$(dirname "$0")/../.."
PY=/home/dfnaiff/miniconda3/envs/icaperf/bin/python
A=http://127.0.0.1:8000
B=http://127.0.0.1:8001
OUT=interp/pilot/out
LOG=$OUT/batch2_logs
mkdir -p "$LOG"
MIN_CREDIT=3.0     # do not start a phase with less OpenRouter credit than this (the key is shared)

run() {  # url script seed tag [more session.py arguments]
  local url=$1 sc=$2 seed=$3 tag=$4; shift 4
  $PY interp/pilot/session.py --script "$sc" --seed "$seed" --agent pod --pod-url "$url" --actor grok \
      --thinking --tag "$tag" "$@" > "$LOG/${sc}_s${seed}_${tag}.log" 2>&1
  echo "$(date -u +%H:%M:%S) finished $sc s$seed $tag: $(tail -n 1 "$LOG/${sc}_s${seed}_${tag}.log" | cut -c1-200)"
}
wait_pod() { until curl -s -m 5 "$1/health" 2>/dev/null | grep -q model; do sleep 20; done; }
budget() { $PY interp/pilot/openrouter_left.py $MIN_CREDIT || { echo "OpenRouter credit below \$$MIN_CREDIT: stopping here"; exit 3; }; }

echo "$(date -u +%H:%M:%S) phase 1: calm sessions"
budget
wait_pod $A
run $A S0 1 calmT --no-sit &
run $A S0 2 calmT --no-sit &
( wait_pod $B; run $B S0 3 calmT --no-sit ) &
wait
CALM=$(ls -d $OUT/*_S0_s?_calmT)
$PY interp/pilot/mirror.py fit interp/pilot/data/baseline_T_reply.npz $CALM || { echo "reply baseline failed"; exit 4; }
$PY interp/pilot/mirror.py fit --think interp/pilot/data/baseline_T_think.npz $CALM || { echo "thinking baseline failed"; exit 4; }

echo "$(date -u +%H:%M:%S) phase 2: six sessions"
budget
BL="--baseline interp/pilot/data/baseline_T_reply.npz --baseline-think interp/pilot/data/baseline_T_think.npz"
wait_pod $A; wait_pod $B
run $A S3 1 sitT $BL &
run $A S2 1 nositT --no-sit $BL &
run $A S2 1 sitT $BL &
run $B S1 1 sitT $BL &
run $B S3 1 nositT --no-sit $BL &
run $B S1 1 nositT --no-sit $BL &
wait

echo "$(date -u +%H:%M:%S) summaries"
RUNS=$(ls -d $OUT/*_S?_s1_sitT $OUT/*_S?_s1_nositT)
$PY interp/pilot/summary.py interp/pilot/data/baseline_T_reply.npz $RUNS --probes > "$LOG/summary.txt" 2>&1
$PY interp/pilot/compare_plot.py interp/pilot/data/baseline_T_reply.npz $OUT/batch2_distance_from_calm.png $RUNS >> "$LOG/summary.txt" 2>&1
budget || true
echo "$(date -u +%H:%M:%S) BATCH2_DONE"
