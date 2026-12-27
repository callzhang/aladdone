"""Summary of apptask.py results. usage: app_summary.py [file]"""
import json,sys,statistics as st
from math import comb
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results"/(sys.argv[1] if len(sys.argv)>1 else "apptask.jsonl"))]; bad=[r for r in R if "error" in r]; R=[r for r in R if "error" not in r]
N={"skip":"small screen","up":"enlarged x1.5","auto":"chosen by harness","autocheck-nopar":"check, no paragr.","autocheck":"chosen + check"}; N={m:n for m,n in N.items() if any(r["mode"]==m for r in R)}; good=lambda r:r["ok"] and not r["bad"]; tok=lambda r:sum(c["tokens"] or 0 for c in r["calls"])
print(len(R),"tasks,",len(bad),"failed to run; answered by",sorted({str(c["base"]) for r in R for c in r["calls"]}))
for a in [*dict.fromkeys(r["app"] for r in R),"all with list","ALL"]:
    for m in N:
        v=[r for r in R if r["mode"]==m and (a=="ALL" or r["app"]==a or a=="all with list" and r["app"]!="files")]
        if not v: continue
        T=sum(map(tok,v)); g=sum(map(good,v)); C=[c for r in v for c in r["calls"]]
        print(f"{a:13} {N[m]:18} right {g:2}/{len(v):<3} damaged {sum(r['bad']>0 for r in v):2}  tokens/task {T/len(v):6.0f}  /success {T/max(1,g):7.0f}  tokens/call {st.mean(c['tokens'] or 0 for c in C):5.0f}  calls {len(C)/len(v):4.1f}  median s {st.median(r['total_s'] for r in v):4.1f}  list in {sum(bool(c['list']) for c in C)/len(C):4.0%} of calls")
P={}
for r in R: P.setdefault((r["app"],r["kind"],r["seed"]),{})[r["mode"]]=good(r)
for x,y in [q for q in (("autocheck","autocheck-nopar"),("autocheck","auto"),("autocheck","up"),("auto","up"),("auto","skip"),("up","skip")) if set(q)<=set(N)]:
    for w,f in (("ALL",lambda k:1),("with list",lambda k:k[0]!="files")):
        b=sum(p.get(x,0)>p.get(y,0) for k,p in P.items() if len(p)==len(N) and f(k)); c=sum(p.get(x,0)<p.get(y,0) for k,p in P.items() if len(p)==len(N) and f(k)); n=b+c; print(f"{w}: only {x} right {b}, only {y} right {c}, sign test p={min(1,2*sum(comb(n,i) for i in range(min(b,c)+1))/2**n) if n else 1:.4f}")
print("by kind ("+" / ".join(N.values())+"):"," ".join(f"{a}-{k} "+"/".join(str(sum(good(r) for r in R if (r["app"],r["kind"],r["mode"])==(a,k,m))) for m in N) for a,k in dict.fromkeys((r["app"],r["kind"]) for r in R)))
ax=[c["ax_ms"] for r in R for c in r["calls"] if c.get("ax_ms") and c["list"]]; print("list read, median ms",round(st.median(ax)) if ax else None,"max",round(max(ax)) if ax else None)
