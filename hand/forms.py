"""Fills in the practice approval form ten times in a row, with memory and without; every time other data and another number of rows. Never submits.
python forms.py --lib DIR --out FILE [--form definition.json --names names.json] [--chains 3] [--jobs 10]      then: python forms.py --show FILE        needs LLM_API_KEY
names.json says how a person would call each field in a conversation: {label: name}, for a table {label: [name, {label: name}]}. After the sixth time the form has its fields and columns in another order."""
import argparse, collections, json, os, random, statistics as st, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import approval
from approval import Approval, PEOPLE, SAMPLE, load
from hand import Hand, Book, spread
NAMES={"采购类型":"新买还是追加","原采购单号":"上次的单号","采购名称":"买什么","期望到货时间":"最晚哪天要","采购明细":["设备",{"设备名称":"名字","设备等级":"配置","数量":"几台","使用人":"给谁"}],"运输费用":"运费","采购理由":"为什么买","备注":"补充"}
A="智能 自动 统一 轻量 实时 离线 多语言 高精度".split(); B="标注 质检 调度 检索 报表 客服 巡检 排产".split(); C="平台 助手 引擎 看板 模块 服务".split(); D=["减少人工复核","缩短交付周期","提高抽检准确率","降低返工比例","支持更多客户同时使用","把结果写回业务系统"]
def value(g,c,long=False):
    p,k=c["props"],c["componentName"]
    if k=="DDSelectField": return g.choice(p["options"])["value"]
    if k=="DDDateField": return f"2027-{g.randrange(1,13):02}-{g.randrange(1,29):02}"
    if k=="InnerContactField": return g.choice(PEOPLE)["name"]
    if k in("NumberField","MoneyField"): return str(g.randrange(2,60) if long else g.randrange(100,90000))
    s=g.choice(A)+g.choice(B)+g.choice(C); return s if k=="TextField" else f"{s}：{g.choice(D)}，第一期在{g.randrange(2,9)}个团队试用，目标 {g.randrange(80,99)}%。"
def make(form,names,g,more):
    """(values as said in a conversation, what the form must hold in the end). more: the case in which the form shows further fields."""
    said={}; want={}; I=form["items"]; hide={t["fieldId"]:(c["props"]["label"],b["value"]) for c in I for b in c["props"].get("behaviorLinkage") or [] for t in b["targets"]}
    for c in I:
        p=c["props"]; n=names.get(p.get("label"))
        if p["id"] in hide and not more or not n or not p.get("required") and not isinstance(n,list) and g.random()<.5: continue
        if isinstance(n,list):
            R=[{x["props"]["label"]:value(g,x,True) for x in c["children"] if x["props"]["label"] in n[1]} for _ in range(g.randrange(1,5))]; want[p["label"]]=R; said[n[0]]=[{n[1][a]:b for a,b in r.items()} for r in R]; continue
        link=[b["value"] for b in p.get("behaviorLinkage") or []]; v=value(g,c)
        if link: v=next(o["value"] for o in p["options"] if (o["key"] in link)==more)
        said[n]=want[p["label"]]=v
    return said,want
def wrong(form,held,want):
    """Where the form differs from what it must hold; the fields it works out itself are left out."""
    own={x["props"]["label"] for c in form["items"] for x in [c,*c.get("children",[])] if x["componentName"]=="CalculateField" or (x["props"].get("rely") or {}).get("formula")}; out=[]
    for l in {*held,*want}-own:
        a,b=held.get(l) or "",want.get(l) or ""
        if isinstance(a or b,list):
            a=[r for r in a or [] if any(v for k,v in r.items() if k not in own)]; b=b or []
            if len(a)!=len(b): out.append(f"{l}: {len(a)} rows, not {len(b)}")
            out+=[f"{l} {i} {k}: {x.get(k)!r}, not {y.get(k,'')!r}" for i,(x,y) in enumerate(zip(a,b),1) for k in x if k not in own and x[k]!=y.get(k,"")]
        elif a!=b: out.append(f"{l}: {a!r}, not {b!r}")
    return out
def chain(form,names,seed,arm,jobs,out,lib):
    g=random.Random(f"form{seed}"); M=[True]*max(1,round(jobs*.3))+[False]*jobs; M=M[:jobs]; g.shuffle(M); book=Book(Path(tempfile.mkdtemp(prefix="hand-"))/"b.json")
    for n,more in enumerate(M,1):
        said,want=make(form,names,g,more); o=Approval(form,look=1 if n<=6 else 2,lib=lib); h=None; r={"seed":seed,"arm":arm,"n":n,"more":more,"values":len(spread(said))}
        try:
            h=Hand(o.url,book if arm=="memory" else Book(book.path.parent/f"{n}.json")); t=time.time(); x=h.do({"goal":f"填写“{form['title']}”，把下面的内容填到对应的位置。填好就停，不要提交。","values":said,"skill":"form"},limit=420,calls=40); time.sleep(.3)
            bad=wrong(form,o.held(),want); r.update(ok=not bad and not o.log and x["state"]=="done",bad=bad[:9],sent=len(o.log),state=x["state"],entered=sum(x["entered"].values()),missing=[k for k,v in x["entered"].items() if not v],tokens=x["tokens"],calls=x["calls"],secs=round(time.time()-t,1),by=x["by"],learned=x["learned"],stopped=x.get("program stopped"),why=x.get("why"),steps=len(x["steps"]))
            if os.environ.get("SEE"): h.d.grab().save(f"{os.environ['SEE']}/{seed}{arm}{n}.png"); r["replies"]=[s[1] for s in h.L.shown]; r["reports"]=list(h.L.reports)
        except Exception as e: r["error"]=repr(e)[:300]
        finally: h and h.close(); o.close()
        with LOCK: out.write(json.dumps(r,ensure_ascii=False)+"\n"); out.flush()
LOCK=threading.Lock()
def show(p):
    R=[json.loads(l) for l in open(p)]; print(len(R),"forms, errors:",sum("error" in r for r in R)); R=[r for r in R if "error" not in r]
    def row(name,X): return f"{name:<10}"+"".join(f" | {a}: right {sum(r['ok'] for r in Y)}/{len(Y)}, tokens {st.mean(r['tokens'] for r in Y):.0f}, calls {st.mean(r['calls'] for r in Y):.1f}, {st.median(r['secs'] for r in Y):.0f} s" for a in("fresh","memory") if (Y:=[r for r in X if r["arm"]==a]))
    print(row("all",R)); [print(row(f"time {n}",[r for r in R if r["n"]==n])) for n in range(1,11)]; print("values per form:",min(r["values"] for r in R),"-",max(r["values"] for r in R),"; submitted:",sum(r["sent"] for r in R),"; by:",dict(collections.Counter((r["arm"],r["by"]) for r in R)))
    for r in R:
        if not r["ok"]: print("NOT RIGHT",{k:r[k] for k in("seed","arm","n","by","state","bad","stopped","why")})
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out"); p.add_argument("--show"); p.add_argument("--lib"); p.add_argument("--form"); p.add_argument("--names"); p.add_argument("--chains",type=int,default=3); p.add_argument("--first",type=int,default=1); p.add_argument("--jobs",type=int,default=10); p.add_argument("--workers",type=int,default=4); p.add_argument("--arms",default="fresh,memory"); a=p.parse_args()
    if a.out:
        t=time.time(); F=load(a.form) if a.form else SAMPLE; N=json.loads(Path(a.names).read_text()) if a.names else NAMES; J=[(s,m) for s in range(a.first,a.first+a.chains) for m in a.arms.split(",")]
        with open(a.out,"a") as f, ThreadPoolExecutor(a.workers) as ex: list(ex.map(lambda j:chain(F,N,*j,a.jobs,f,a.lib),J))
        print("took",round(time.time()-t),"s")
    show(a.show or a.out)
