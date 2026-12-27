import json,statistics as st
from collections import defaultdict
from pathlib import Path
g=defaultdict(list)
for l in open(Path(__file__).parent.parent/"results/micro.jsonl"):
    r=json.loads(l); g[r["test"]+("@%d"%r["v"] if r.get("v",120)!=120 else ""),r["mode"]].append(r)
for (t,m),rs in sorted(g.items()):
    o=f"{t:11}{m:11} runs={len(rs)} bad={sum(r.get('bad_replies',0) for r in rs)} call_ms={st.median(r['total_med'] for r in rs if r['total_med']):.0f} "
    if t=="aim": ms=[x for r in rs for x in r["ms"]]; o+=f"hits={len(ms)} miss={sum(r['miss'] for r in rs)} median={st.median(ms):.0f}ms mean={st.mean(ms):.0f}ms max={max(ms):.0f}ms" if ms else "hits=0"
    if t.startswith("moving"): o+=f"hits={sum(r['hits'] for r in rs)}/{12*len(rs)} miss={sum(r['miss'] for r in rs)}"
    if t=="form": o+=f"ok={sum(bool(r['ok']) for r in rs)}/{len(rs)} secs={[round(r['secs'],2) for r in rs]} first={[r['first_action_s'] and round(r['first_action_s'],2) for r in rs]}"
    if t=="stop": o+=f"stopped={sum(r['stop_ms'] is not None for r in rs)}/{len(rs)} ms={[r['stop_ms'] and round(r['stop_ms']) for r in rs]} extra={[r['extra_prints'] for r in rs]}"
    print(o)
