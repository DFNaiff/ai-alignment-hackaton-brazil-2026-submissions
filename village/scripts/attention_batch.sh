#!/usr/bin/env bash
# The runs of PLAN_ATTENTION.md. From contemplativevillage/:
#   scripts/attention_batch.sh smoke     one short CNS village of 18 rounds, about $0.30
#   scripts/attention_batch.sh run       the 35 villages, then the labels; about $38 OpenRouter + $12 Anthropic, 4-5 hours
#   scripts/attention_batch.sh label     only the labels that are still missing
#   scripts/attention_batch.sh control   5 CNQ villages; only if tests 2 and 3 of the plan both pass
set -u
cd "$(dirname "$0")/.."
PY="conda run --no-capture-output -n cvillage python -m"
BASE="--preset v3 --composition v2 --judge haiku --actor-model grok --endowment unequal --memory-words 600"
FULL="$BASE --rounds 80 --shocks credit:25-32,credit:55-62 --group-target 530 --session-after 15"
TAG=attention

villages() {   # arm seeds parallel
  $PY village.run $FULL --arm "$1" --seeds "$2" --parallel "$3" --tag $TAG > "runs/${TAG}_$1.log" 2>&1
}
label() {
  for d in runs/*_$TAG; do
    grep -q '"status": "done"' "$d/state.json" || { echo "NOT FINISHED: $d"; continue; }
    while [ "$(jobs -rp | wc -l)" -ge 8 ]; do wait -n; done
    ( [ -s "$d/nudge_v1.jsonl" ] || $PY village.nudge_code "$d" > "$d/nudge.log" 2>&1
      [ -s "$d/practice_v1_sonnet.jsonl" ] || $PY village.practice_code "$d" --model claude-sonnet-5-5 --tag sonnet --memory-only > "$d/practice_sonnet.log" 2>&1
      [ -s "$d/private_v1.jsonl" ] || $PY village.rejudge "$d" --private --model claude-haiku-5-5 --provider anthropic > "$d/private.log" 2>&1 ) &
  done; wait
}
case "${1:-}" in
  smoke)   # session after round 5, one guided return after round 15, 18 rounds in all
    $PY village.run $BASE --rounds 18 --shocks credit:8-10 --group-target 120 --session-after 5 --memory-every 10 --checkin-every 17 \
      --arm CNS --seeds 1 --tag smoke5 ;;
  run)     # all four versions side by side, at most 18 villages at a time
    villages C0 6-15 5 & villages CN 6-15 5 & villages CNS 6-15 5 & villages CP 6-10 3 & wait
    label; grep -hE "error|\[done\]" runs/${TAG}_*.log ;;
  label)   label ;;
  control) villages CNQ 6-10 5; label ;;
  *) sed -n 2,7p "$0"; exit 1 ;;
esac
