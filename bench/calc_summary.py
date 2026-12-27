import json,statistics as st
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results/calctask.jsonl")]
for m in dict.fromkeys(["full","native","up","delta2","delta2up"]):
    v=[r for r in R if r["mode"]==m]
    if not v: continue
    good=[r for r in v if r["ok"] and not r["collateral"]]; c=[x for r in v for x in r["calls"]]; T=sum(x["tokens"] or 0 for x in c)
    print(f"{m:9} clean success {len(good):2}/{len(v)}",*[f"{k} {sum(r in good for r in v if r['kind']==k)}/{sum(r['kind']==k for r in v)}" for k in ("status","amount","centre")],f"| damaged another cell {sum(r['collateral']>0 for r in v)} | calls {len(c)/len(v):.1f} (crops {sum(x['crop'] for x in c)/len(v):.1f}) | input tokens {T/len(v):.0f}/task {T/max(1,len(good)):.0f}/success | output {sum(x['out'] or 0 for x in c)/len(v):.0f} | last action median {st.median(r['secs'] for r in v):.2f}s")
print("backends",{x["base"] for r in R for x in r["calls"]})
