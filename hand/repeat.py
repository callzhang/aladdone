"""The same kind of job ten times in a row, with memory and without: testing a page that is sometimes faulty and is redesigned after the sixth time.
python repeat.py --out ../results/repeat.jsonl [--chains 3] [--jobs 10]      then: python repeat.py --show ../results/repeat.jsonl        needs LLM_API_KEY
Both arms get the same jobs, data and faults. The script stands in for the conversation: it works out what should be on the page and gives the OK when the hand asks for one."""
import argparse, collections, json, random, statistics as st, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hand import Hand, Book
from office import Office, CUSTOMERS, ITEMS
def order(g,bug):
    i=g.choice(list(ITEMS)); q=g.randrange(2,40); x=bug=="total" or g.random()<.5; d=f"2027-{g.randrange(2,13):02}-{g.randrange(2,28):02}"; n=g.choice(["ring twice","leave at the gate","call before noon","fragile","second floor","ask for Ines"])
    v={"customer":g.choice(CUSTOMERS)[0],"item":i,"quantity":str(q),"delivery date":d,"express delivery":"yes" if x else "no","note":n}
    return "Create a new order with the values below and save it.",v,[f"Total: {ITEMS[i]*q+15*x:.2f} EUR","Note: "+n,"Delivery: "+d,"was saved."]
def expense(g,bug):
    a=g.randrange(501,3000) if bug=="limit" or g.random()<.5 else g.randrange(11,499); v={"what for":g.choice(["Train to Turin","Team lunch","Printer paper","First aid course","Hotel in Ghent"]),"amount":f"{a}.{g.randrange(10,99)}","category":g.choice(["Travel","Meals","Office","Training"])}
    return "Hand in an expense with the values below.",v,[v["amount"]+" EUR","Needs approval" if a>=500 else "Accepted"]
KINDS={"order":(order,["total","dead","lost","date"]),"expense":(expense,["limit"]*4)}
def same(kind,o,v):
    """Did the page receive exactly this, once? The judge looks at what was sent, which the hand cannot see."""
    P=[b for w,b in o.log if w==kind]
    if o.bug=="dead": return not o.log
    if len(P)!=1 or len(o.log)!=1: return False
    b=P[0]; return (b["customer"],b["item"],b["quantity"],b["delivery"],b["note"],b["express"])==(v["customer"],v["item"],v["quantity"],v["delivery date"],v["note"],v["express delivery"]=="yes") if kind=="order" else (b["what"],b["amount"],b["category"])==tuple(v.values())
def chain(kind,seed,arm,jobs,out):
    g=random.Random(f"{kind}{seed}"); make,bugs=KINDS[kind]; B=bugs+[None]*(jobs-len(bugs)); B=B[:jobs]; g.shuffle(B); book=Book(Path(tempfile.mkdtemp(prefix="hand-"))/"b.json")
    for n,bug in enumerate(B,1):
        goal,v,want=make(g,bug); o=Office(bug,look=1 if n<=6 else 2); h=None; r={"kind":kind,"seed":seed,"arm":arm,"n":n,"bug":bug}
        try:
            h=Hand(o.url,book if arm=="memory" else Book(book.path.parent/f"{n}.json")); a=[]; tokens=calls=0; t=time.time()
            while True:
                x=h.do({"goal":goal,"values":v,"skill":kind,"expect":want,"allow":a}); tokens+=x["tokens"]; calls+=x["calls"]
                if x["state"]!="needs your OK" or len(a)>2: break
                a.append(h.L.halt)
            clean=all(x["entered"].values()) and x["state"] in("done","no reaction"); said="fault" if clean and (x["state"]=="no reaction" or not all(x["expect"].values())) else "fine" if clean else "hand failed"
            r.update(sent=same(kind,o,v),said=said,ok=said==("fault" if bug else "fine"),asked=len(a),tokens=tokens,calls=calls,secs=round(time.time()-t,2),by=x["by"],state=x["state"],learned=x["learned"],entered=x["entered"],expect=x["expect"],stopped=x.get("program stopped"),why=x.get("why"),steps=x["steps"])
        except Exception as e: r["error"]=repr(e)[:300]
        finally: h and h.close(); o.close()
        with LOCK: out.write(json.dumps(r)+"\n"); out.flush()
LOCK=threading.Lock()
def show(p):
    R=[json.loads(l) for l in open(p)]; print(len(R),"jobs, errors:",sum("error" in r for r in R)); R=[r for r in R if "error" not in r]
    def row(name,X): return f"{name:<22}"+"".join(f" | {a}: right {sum(r['ok'] for r in Y)}/{len(Y)}, sent right {sum(r['sent'] for r in Y)}, tokens {st.mean(r['tokens'] for r in Y):.0f}, calls {st.mean(r['calls'] for r in Y):.1f}, {st.median(r['secs'] for r in Y):.1f} s" for a in("fresh","memory") if (Y:=[r for r in X if r["arm"]==a]))
    print(row("all",R)); [print(row(k,[r for r in R if r["kind"]==k])) for k in KINDS]; [print(row(f"time {n}",[r for r in R if r["n"]==n])) for n in range(1,11)]
    print("faults found:",{a:f"{sum(r['said']=='fault' for r in R if r['arm']==a and r['bug'])}/{sum(r['arm']==a and bool(r['bug']) for r in R)}, false alarms {sum(r['said']=='fault' for r in R if r['arm']==a and not r['bug'])}/{sum(r['arm']==a and not r['bug'] for r in R)}" for a in("fresh","memory")}); print("by:",collections.Counter((r["arm"],r["by"]) for r in R))
    for r in R:
        if not r["ok"] or not r["sent"]: print("NOT RIGHT",{k:r[k] for k in("kind","seed","arm","n","bug","said","sent","by","state","stopped","why")})
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out"); p.add_argument("--show"); p.add_argument("--chains",type=int,default=3); p.add_argument("--first",type=int,default=1); p.add_argument("--jobs",type=int,default=10); p.add_argument("--workers",type=int,default=4); a=p.parse_args()
    if a.out:
        t=time.time(); J=[(k,s,m,a.jobs) for s in range(a.first,a.first+a.chains) for k in KINDS for m in("fresh","memory")]; random.shuffle(J)
        with open(a.out,"a") as f, ThreadPoolExecutor(a.workers) as ex: list(ex.map(lambda j:chain(*j,f),J))
        print("took",round(time.time()-t),"s")
    show(a.show or a.out)
