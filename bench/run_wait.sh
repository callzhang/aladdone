#!/usr/bin/env bash
# Who decides about waiting? Cups in four setups, one run at a time (shared GPU). usage: run_wait.sh <MiniSkydive checkout> <tmp dir> "<setups>" "<repeats>" [task]
# mini-live: MiniSkydive with its live feed | mini-gate: + harness decides waiting + 3 earlier frames | loop-gate: lean loop, harness decides | loop-gate3: + 3 earlier frames
cd "$(dirname "$0")"; P=${PYTHON:-$HOME/miniforge3/bin/python}; export ARENA_TMP=$2 SILENT=1 LIMIT=${LIMIT:-420}; T=${5:-cups}
for i in $4; do for s in $3; do
  case $s in mini-live) V="LIVE=1";; mini-gate) V="LIVE=1 HARNESS_WAIT=1 STRIP=3";; loop-gate) V="AGENT=loop GATE=1";; loop-gate3) V="AGENT=loop GATE=1 STRIP=3";; esac
  echo "== $T $s-$i $(date +%T)"; env $V TAG=-$s-$i timeout $((LIMIT+80)) $P arena.py "$1" $T 2>&1 | grep -E '^\{|Error|assert' | cut -c1-330
done; done
