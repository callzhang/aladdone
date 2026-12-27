"""Tokens first: cost per successful result, then reliability, then time. usage: token_summary.py [file]"""
import json,sys,statistics as st
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results"/(sys.argv[1] if len(sys.argv)>1 else "tokens.jsonl"))]
for t in dict.fromkeys(r["test"] for r in R):
    for m in ("full","skip","low","tiny","delta"):
        v=[r for r in R if r["test"]==t and r["mode"]==m]
        if not v: continue
        c=[x for r in v for x in r["calls"]]; i=sum(x["tokens"] or 0 for x in c); o=sum(x.get("out") or 0 for x in c); ok=sum(r["hit"] if t=="moving" else r["ok"] for r in v); lost=sum(not x["tokens"] for x in c)
        if t=="idle": print(f"{t:7}{m:6} runs={len(v)} calls/min={len(c)/sum(r['secs'] for r in v)*60:.0f} input tokens/min={i/sum(r['secs'] for r in v)*60:.0f} output/min={o/sum(r['secs'] for r in v)*60:.0f} wrong actions={sum(r['miss'] for r in v)}"); continue
        ms=[r["ms"] for r in v if r.get("ms")]; print(f"{t:7}{m:6} n={len(v):3} success={ok:3} input/success={i/max(ok,1):6.0f} output/success={o/max(ok,1):4.0f} calls={len(c):4} tokens/call={i/max(1,len(c)-lost):4.0f} with_misclick={sum(r['miss']>0 for r in v):3} median={st.median(ms) if ms else 0:5.0f}ms unmetered={lost}")
