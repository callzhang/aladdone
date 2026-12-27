"""Summary of rivals.py results. usage: rivals_summary.py [file]"""
import json,sys,statistics as st
from math import comb
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results"/(sys.argv[1] if len(sys.argv)>1 else "rivals.jsonl"))]; done={(r["mode"],r["app"],r["kind"],r["seed"]) for r in R if "error" not in r}; bad=[r for r in R if "error" in r and (r["mode"],r["app"],r["kind"],r["seed"]) not in done]; R=[r for r in R if "error" not in r]
W=[w for w in ("ours","ours2","ours3","opensky","deskdive","deskdive-os","osworld") if any(r["mode"]==w for r in R)]; good=lambda r:r["ok"] and not r["bad"]; tok=lambda r:sum((c["tokens"] or 0)+(c["out"] or 0) for c in r["calls"]); pc=lambda a,q:sorted(a)[min(len(a)-1,int(q*len(a)))]
part=lambda r:"independent new kinds" if r["app"][-1] in "23" else "new kinds" if r["app"].endswith("+") else "known weak" if r["app"]=="editor" or r["kind"]=="word" else "five apps"
def lo_hi(k,n,z=1.96): p=k/n; d=1+z*z/n; m=p+z*z/2/n; h=z*(p*(1-p)/n+z*z/4/n/n)**.5; return (m-h)/d,(m+h)/d
print(len(R),"tasks,",len(bad),"could not be run:",[(r["mode"],r["app"],r["kind"],r["seed"],r["error"][:80]) for r in bad][:6]); print("answered by",{str(c.get("base")) for r in R for c in r["calls"]},"| pictures per request, at most",max(c.get("images") or 0 for r in R for c in r["calls"]),"| requests without a token count",{w:sum(c["tokens"] is None for r in R if r["mode"]==w for c in r["calls"]) for w in W})
def line(n,v): k=sum(map(good,v)); a,b=lo_hi(k,len(v)); T=sum(map(tok,v)); s=[r["total_s"] for r in v]; print(f"{n:22} right {k:3}/{len(v):<3} ({k/len(v):4.0%}, 95% {a:.0%}-{b:.0%})  damaged {sum(r['bad']>0 for r in v):3}  tokens/task {T/len(v):7.0f}  /success {T/max(1,k):8.0f}  calls {sum(len(r['calls']) for r in v)/len(v):4.1f}  s median {st.median(s):5.1f} p90 {pc(s,.9):5.1f}  right within 30 s {sum(good(r) and r['total_s']<=30 for r in v):3}  stopped by the clock {sum(bool(r.get('late')) for r in v)}")
for p in ("five apps","new kinds","known weak","independent new kinds"):
    if any(part(r)==p for r in R): print("\n==",p)
    [line(w,v) for w in W if (v:=[r for r in R if r["mode"]==w and part(r)==p])]
print("\n== five apps, one by one")
for a in dict.fromkeys(r["app"] for r in R if part(r)=="five apps"): [line(a+" "+w,v) for w in W if (v:=[r for r in R if r["mode"]==w and r["app"]==a and part(r)=="five apps"])]
print("\n== same task, each version of ours against each (sign test)")
P={}
for r in R: P.setdefault((part(r),r["app"],r["kind"],r["seed"]),{})[r["mode"]]=good(r)
for base,p in ((b,p) for p in ("five apps","new kinds","independent new kinds") for b in ("ours3","ours2","ours") if b in W and any(part(r)==p for r in R)):
    for w in [w for w in W if w!=base]:
        v=[q for k,q in P.items() if k[0]==p and base in q and w in q]; b=sum(q[base]>q[w] for q in v); c=sum(q[base]<q[w] for q in v); n=b+c; print(f"{p}: {base} right and {w} wrong {b}, the other way round {c}, of {len(v)}; p={min(1,2*sum(comb(n,i) for i in range(min(b,c)+1))/2**n) if n else 1:.2g}")
print("\n== right by kind ("+" / ".join(W)+")"); [print(f"  {a}-{k}:"," ".join(f"{sum(good(r) for r in v)}/{len(v)}" for w in W for v in [[r for r in R if (r["mode"],r["app"],r["kind"])==(w,a,k)]])) for a,k in dict.fromkeys((r["app"],r["kind"]) for r in R)]
print("\n== only tasks run while the service was nearly free (mean load at most 3)"); [print(f"  {w}: {len(v)} tasks, median {st.median(r['total_s'] for r in v):.1f} s, per request {st.median(c.get('total') or 0 for r in v for c in r['calls'])/1e3:.2f} s") for w in W if (v:=[r for r in R if r["mode"]==w and (r["load"] or 0)<=3])]
if any("cpu_load" in r for r in R): print("machine load, mean and highest:",{w:(round(st.mean(v),1),max(v)) for w in W if (v:=[r["cpu_load"] for r in R if r["mode"]==w and "cpu_load" in r])},"; right at a load below / above 64:",{w:" / ".join(f"{sum(map(good,v))}/{len(v)}" for v in ([r for r in R if r["mode"]==w and r.get("cpu_load",0)<64],[r for r in R if r["mode"]==w and r.get("cpu_load",0)>=64])) for w in W})
print("mean load while running:",{w:round(st.mean(r["load"] or 0 for r in R if r["mode"]==w),1) for w in W})
