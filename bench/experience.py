"""Does the record of ONE earlier success help on new variants of the same kind of task? Same program, same model; only a note is added to the task. The record is raw, detours included."""
# usage (in bench): python experience.py ../results     needs results/new3.jsonl, LLM_API_KEY
import sys,json,random,threading,time,os; sys.path.insert(0,"."); import apptask,newtasks,newtasks2,newtasks3,delta; from concurrent.futures import ThreadPoolExecutor
def plain(o):
    """The same with every dictionary key as text; a judge may use pairs as keys."""
    return {k if isinstance(k,str) else str(k):plain(v) for k,v in o.items()} if isinstance(o,dict) else [plain(v) for v in o] if isinstance(o,(list,tuple)) else o
LIMIT,CALLS=150,40
S=sys.argv[1]; g=lambda r:bool(r["ok"] and not r["bad"]); B={}; here=threading.local()
for r in map(json.loads,open("../results/new3.jsonl")):
    k=(r["app"],r["kind"])
    if r["mode"]=="ours3" and g(r) and (k not in B or len(r["acts"])<len(B[k]["acts"])): B[k]=r
def note(r): 
    a=[x for i,x in enumerate(r["acts"]) if not i or x!=r["acts"][i-1]]; return f"\n\nA similar task was done successfully before. That task was: {r['task']}\nThe steps then, oldest first: "+"; ".join(a)+".\nUse it as a guide, but take names, words and numbers from the task of today, and look at the screen: ids and places may differ. Skip detours."
old=delta.DeltaLoop.rules; delta.DeltaLoop.rules=lambda s:old(s)+(note(B[here.k]) if getattr(here,"k",None) else "")
gate=threading.Semaphore(3); J=[(*k,s,e) for s in (63,64,65)[:int(os.environ.get('NS','3'))] for k in B for e in random.Random(f"{k}{s}").sample([0,1],2)]
def go(j):
    a,k,s,e=j; here.k=(a,k) if e else None
    try: r=apptask.one(a,k,"autocheck3",s,gate,limit=LIMIT,calls=CALLS); r["exp"]=e
    except Exception as x: r={"app":a,"kind":k,"seed":s,"exp":e,"error":repr(x)[:200]}
    r["cpu_load"]=os.getloadavg()[0]; return r
J=J[:int(os.environ.get('NJ','999'))]
t=time.time()
with open(S+"/experience.jsonl","w",buffering=1) as f, ThreadPoolExecutor(5) as ex:
    for r in ex.map(go,J): f.write(json.dumps(plain(r),default=str)+"\n")
R=[json.loads(l) for l in open(S+"/experience.jsonl")]; print("errors",[r for r in R if "error" in r]); R=[r for r in R if "error" not in r]; import statistics as st
for e in (0,1):
    v=[r for r in R if r["exp"]==e]; tok=[sum(c["tokens"] or 0 for c in r["calls"]) for r in v]; print("with experience" if e else "without",len(v),"right",sum(map(g,v)),"damaged",sum(r["bad"]>0 for r in v),"calls",round(st.mean(len(r["calls"]) for r in v),1),"tokens per task",round(st.mean(tok)),"per right",round(sum(tok)/max(1,sum(map(g,v)))),"median s",round(st.median(r["secs"] for r in v),1),"load",round(st.mean(r["cpu_load"] for r in v)))
P={}
for r in R: P.setdefault((r["app"],r["kind"],r["seed"]),{})[r["exp"]]=g(r)
print("only with",sum(p.get(1,0) and not p.get(0,1) for p in P.values()),"only without",sum(p.get(0,0) and not p.get(1,1) for p in P.values()))
for k in B if len(R)>60 else []: print(k,"without",sum(P[(*k,s)].get(0,0) for s in(63,64,65)),"with",sum(P[(*k,s)].get(1,0) for s in(63,64,65)))
print(round(time.time()-t),"s")
