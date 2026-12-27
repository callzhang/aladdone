#!/usr/bin/env bash
# One model, one GPU: runs are serial on purpose so they do not slow each other down.
set -e; cd "$(dirname "$0")"; P=${PYTHON:-$HOME/miniforge3/bin/python}; [ -n "$MODES" ] || rm -f ../results/micro.jsonl
for m in ${MODES:-live turn-fast turn-think}; do
  n=30; [ $m = turn-think ] && n=12
  $P micro.py aim $m --seeds 1,2,3 --n $n --limit 75
  $P micro.py form $m --seeds 1,2,3 --limit 60
  $P micro.py stop $m --seeds 1,2,3,4,5 --limit 40
  [ -n "$SKIP_SLOW" ] || $P micro.py moving $m --seeds 1,2,3 --limit 34
  $P micro.py moving $m --seeds 1,2 --v 400 --limit 34
done
