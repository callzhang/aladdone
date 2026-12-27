import json,statistics as st
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results/delta.jsonl")]
for t in ("aim","stop","moving"):
    for name,f in (("clean",lambda r:r["ms"] and r["warm"] and not r["others"]),("all",lambda r:r["ms"])):
        for m in ("full","skip","delta"):
            v=[r for r in R if r["test"]==t and r["mode"]==m and f(r)]
            if not v: continue
            c=[x for r in v for x in r["calls"]]; n=len(v); o=f"{t:7}{name:6}{m:6} n={n:4}"
            if t=="moving": o+=f" hit={sum(r['hit'] for r in v)}/{n} ({sum(r['hit'] for r in v)/n:.0%}) misclicks={sum(r['miss'] for r in v)/n:.1f}/target"
            else:
                k=sorted(r["ms"] for r in v if r["ms"]); o+=f" median={st.median(k):4.0f} mean={st.mean(k):4.0f} p90={k[int(.9*(n-1))]:4.0f} ms  misclicks={sum(r['miss'] for r in v)} failed={sum(not r['ok'] for r in v)}"
            print(o,f" calls={len(c)/n:.2f} tokens={sum(x['tokens'] or 0 for x in c)/n:.0f} KB={sum(x['kb'] for x in c)/n:.0f} per target | call ms: crop",*[round(st.median(x["total"] for x in c if x["crop"]==b)) if any(x["crop"]==b for x in c) else "-" for b in (True,)],"full",*[round(st.median(x["total"] for x in c if x["crop"]==b)) if any(x["crop"]==b for x in c) else "-" for b in (False,)])
print("backends",{x["base"] for r in R for x in r["calls"]})
