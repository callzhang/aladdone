import json,sys
from pathlib import Path
R=[json.loads(l) for l in open(Path(__file__).parent.parent/"results"/(sys.argv[1] if len(sys.argv)>1 else "real.jsonl"))]
for w in (1920,1280):
    print(f"screen {w}:  correct / asked"); K=("icon","text","cell","read")
    for m in dict.fromkeys(["1920","1280","960","640","zoom960","zoom640","crop480"]+[r["mode"] for r in R]):
        v=[r for r in R if r["screen"]==w and r["mode"]==m]
        if v: ok=sum(r["ok"] for r in v); print(f"  {m:8}"," ".join(f"{k} {sum(r['ok'] for r in v if r['kind']==k):2}/{sum(r['kind']==k for r in v):<3}" for k in K),f"all {ok/len(v):4.0%}  input tokens {sum(r['in'] for r in v)/len(v):5.0f}/question {sum(r['in'] for r in v)/max(1,ok):6.0f}/correct  calls {sum(r['calls'] for r in v)/len(v):.1f}")
