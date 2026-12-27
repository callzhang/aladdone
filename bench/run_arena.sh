#!/usr/bin/env bash
# The three Skydive-Arena tasks that need no sound, one after another (one shared GPU). usage: run_arena.sh <MiniSkydive checkout> <tmp dir>
cd "$(dirname "$0")"; P=${PYTHON:-$HOME/miniforge3/bin/python}; export ARENA_TMP=$2 SILENT=1 LIMIT=${LIMIT:-420}
r(){ echo "== $2$1 $(date +%T)"; TAG=$1 timeout $((LIMIT+80)) $P arena.py "$REPO" $2 2>&1 | grep -E '^\{|Error|assert' | cut -c1-420; }
REPO=$1
r -1 penguin; r -1 cups
export RESUME=1; r -resume foley; r -resume penguin; r -resume cups
unset RESUME; export AGENT=loop; r -loop1 penguin; r -loop1 cups
