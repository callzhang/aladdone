"""The hand: does one job in an app or on a web page for whoever asks (a conversation, a script) and reports what it saw.
It looks and acts with the local model until it has done the same kind of job the same way twice; from then on the program repeats the steps by itself,
checks each one, and calls the model only where the screen is not as expected.

    h=Hand("http://…"); r=h.do({"goal":"Create an order for {customer} …","values":{"customer":"…"},"skill":"create order","expect":["Total: 98.00 EUR"]})

goal      what is to be done                       values   the data to enter, by name; only these change from one time to the next
background  what the conversation knows about it   expect   texts that should be on the screen at the end; the program looks for them, the model is not told
skill     a short, stable name for this kind of job; without it nothing is remembered       allow    names of buttons that may be pressed although they cannot be undone"""
import collections, difflib, json, os, random, re, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"bench"))
from delta import DeltaLoop
from controls import short
from realdesk import RealDesk, CH
from hold import Hold
BOOK=Path(os.environ.get("HAND_BOOK") or Path(os.environ.get("XDG_DATA_HOME") or os.name=="nt" and os.environ.get("LOCALAPPDATA") or Path.home()/".local/share")/"computer-use-hand"/"skills.json")
def alone(f):
    """Waits until no other program holds this open file, then holds it until it is closed."""
    if os.name!="nt": import fcntl; return fcntl.flock(f,fcntl.LOCK_EX)
    import msvcrt
    while True:
        try: f.seek(0); return msvcrt.locking(f.fileno(),msvcrt.LK_LOCK,1)          # gives up after ten seconds
        except OSError: pass
RISK=re.compile(r"\b(delete|remove|erase|discard|send|submit|pay|buy|purchase|publish|post|transfer|approve|reject|confirm|sign(?! (in|out|on|up|me)\b)|cancel (order|subscription|account)|unsubscribe|checkout|place order)\b|删除|移除|清空|发送|提交|付款|支付|购买|发布|转账|审批|批准|拒绝|确认|签署|注销|转交|^(发起|同意|撤销)$",re.I)
FIELD=("password text","entry","text","combo box","spin button","check box","radio button","switch"); PRESS=("push button","button","link","page tab","menu item","toggle button","menu","list item","tree item")
flat=lambda t:" ".join(str(t).replace("\ufffc"," ").split())
bare=lambda t:re.sub(r"\s","",flat(t)).lower()          # a page may break "Name: Ada" into pieces
yes=lambda v:{"yes":True,"true":True,"on":True,"no":False,"false":False,"off":False}.get(flat(v).lower()) if not isinstance(v,bool) else v
words=lambda t:set(re.findall(r"[a-z]{3,}|[\u4e00-\u9fff]",t.lower()))
def named(r):
    """The fields of the page as (role, name); fields that share a name, or have none, are told apart by their order: name#2."""
    n=collections.Counter(); out=[]
    for x in r.get("form") or []: n[x[0],x[1]]+=1; out.append((x[0],x[1]+(f"#{n[x[0],x[1]]}" if n[x[0],x[1]]>1 else "")))
    return out
def form(r): return {k:x[2] for k,x in zip(named(r),r.get("form") or []) if not (len(x)>4 and x[4])}          # without those the page fills in itself
def plain(t): return re.sub(r"(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])","",flat(t))          # some pages write "提 交" on their buttons
DULL=re.compile(r"(请(选择|输入).{0,4}|\+? ?添加|提 ?交|操作|序号|删除|[\d*]+|select.{0,8}|enter.{0,8})$",re.I)          # words that say nothing about what belongs in a field
def auto(r): return {every(k[1]) for k,x in zip(named(r),r.get("form") or []) if len(x)>4 and x[4]}          # what the page fills in itself
def required(r):
    """The fields marked with a star: names, for a column of a table "parts # name"."""
    W=page(r); star={b for a,b in zip(W,W[1:]) if a in("*","＊")}|{w.strip("*＊ ") for w in W if re.match(r"[*＊] ?\S|\S.*[*＊]$",w)}; return {every(n) for _,n in named(r) if (ROW.fullmatch(n)[3] if ROW.fullmatch(n) else n) in star}
def risky(t): return bool(RISK.search(plain(t)))
SAVES=re.compile(r"\b(save|create|update|apply|clear|reset|archive|cancel|close account|register|book|order now|accept|agree|import|invite|share|assign|mark as|disable|enable|revoke|replace|overwrite|merge|restart|stop|run|start|finish|complete)\b|保存|新建|创建|更新|应用|重置|归档|取消|撤回|撤销|通过|同意|接受|完成|导入|邀请|分享|指派|停用|启用|覆盖|合并|注册|预订|下单|生效|驳回|退回",re.I)          # while talking, where a word can be misheard
ROW=re.compile(r"(.+) (\d+) (.+)"); every=lambda t:ROW.sub(r"\1 # \3",t) if ROW.fullmatch(t) else t          # "parts 2 name": the name in row 2 of the parts
def row(t): m=ROW.fullmatch(t); return m and int(m[2])
def calendar(T): return len({w for w in T if re.fullmatch(r"[1-9]|[12]\d|3[01]",w)})
def spread(V):
    """Rows of a table become single values: {"parts":[{"name":"a"},{"name":"b"}]} -> parts 1 name, parts 2 name."""
    out={}
    for k,v in V.items():
        if isinstance(v,str) and v.lstrip()[:2] in("[{","[ ","[\n"):          # a table that came as text
            try: v=json.loads(v)
            except ValueError: pass
        if isinstance(v,dict): v=[v]
        if isinstance(v,list) and not all(isinstance(x,dict) for x in v): v=", ".join(map(str,v))
        if isinstance(v,list): out.update({f"{k} {i} {a}":b for i,x in enumerate(v,1) for a,b in x.items()})
        else: out[k]=v
    return {k:v if isinstance(v,bool) else flat(v) for k,v in out.items()}
def holders(f,values):
    """Which value each field of a form holds: {field: key}, "?" where that cannot be told. Row 2 holds values of row 2; what is unclear in one row may be clear in another."""
    C={}
    for (role,name),v in f.items():
        if role in("check box","switch"): K=[slot(role,name,v,values)]; K=[k for k in K if k]
        else: K=[k for k,w in values.items() if yes(w) is None and flat(w) and (flat(w)==flat(v) if role!="password text" else SECRET.search(k) and len(flat(w))==len(v or ""))]; K=[k for k in K if row(k)==row(name)] or ([] if row(name) and any(row(k) for k in values) else K)
        if K: C[role,name]={name} if name in K else set(K)          # called exactly like the field
    G={}
    for (role,name),K in C.items(): G.setdefault((role,every(name)),[]).append({every(k) for k in K})
    for (role,name),K in C.items():
        if len(K)>1 and len(k:=set.intersection(*G[role,every(name)]))>0: C[role,name]={x for x in K if every(x) in k}
    for _ in range(len(C)):
        one={next(iter(K)) for K in C.values() if len(K)==1}; n={k:K-one for k,K in C.items() if len(K)>1 and K&one and K-one}
        if not n: break
        C.update(n)
    out={}
    for (role,name),K in C.items(): k=[x for x in K if words(x)&words(name)] if len(K)>1 else [*K]; out[role,name]=k[0] if len(k)==1 else "?"
    return out
def called(x,r):
    """The name under which this control of the list stands in the form."""
    N=named(r); return N[x["f"]][1] if x.get("f") is not None and x["f"]<len(N) and N[x["f"]][0]==x["role"] else flat(x["name"])
def center(b): return (b[0]+b[2])/2,(b[1]+b[3])/2
def page(r): return [t for t,_ in r.get("web") or []]
def slot(role,name,value,values):
    """Which of the given values this field holds: its key, None if none does, "?" if that cannot be told."""
    if role in("check box","switch"):
        K=[k for k,v in values.items() if yes(v) is not None and words(k)&words(name)]; return K[0] if len(K)==1 and yes(values[K[0]])==value else "?" if K else None
    K=[k for k,v in values.items() if yes(v) is None and flat(v) and (flat(v)==flat(value) if role!="password text" else SECRET.search(k) and len(flat(v))==len(value or ""))]
    if len(K)>1: K=[k for k in K if words(k)&words(name)] or K
    return K[0] if len(K)==1 else "?" if K else None
SECRET=re.compile(r"pass(word|code|phrase)?|pwd|secret|\bpin\b|密码|口令",re.I)
def veil(t,values):
    """No password in what is given back."""
    for k,v in values.items():
        if SECRET.search(k) and len(flat(v))>2: t=t.replace(flat(v),"(hidden)")
    return t
def template(t,values):
    for k,v in sorted(values.items(),key=lambda x:-len(flat(x[1]))):
        if len(flat(v))>1 and yes(v) is None: t=t.replace(flat(v),"{"+k+"}")
    return t
def fill(t,values): return re.sub(r"\{(\w[\w ]*)\}",lambda m:flat(values.get(m[1],m[0])),t)
class Book:
    """What has been learned. Holds names of controls and of values, never the values."""
    lock=threading.Lock()
    def __init__(s,path=BOOK): s.path=Path(path); s.all={}; s.at=None; s.fresh()
    def fresh(s):
        """Take in what another conversation has learned meanwhile."""
        t=s.path.stat().st_mtime_ns if s.path.exists() else None
        if t and t!=s.at: s.all=json.loads(s.path.read_text("utf-8")); s.at=t
    def save(s):
        with s.lock: s.path.parent.mkdir(parents=True,exist_ok=True); t=s.path.with_suffix(".new"); t.write_text(json.dumps(s.all,indent=1,ensure_ascii=False),"utf-8"); t.replace(s.path); s.at=s.path.stat().st_mtime_ns
    def ready(s,key,values):
        """The known way for these values. One that only fills in may also be used with more or fewer values: it fills in the fields it is sure of."""
        W=[w for w in s.all.get(key,[]) if w["state"]=="ready"]; V={every(k) for k in values}; w=next((w for w in W if "sure" in w),None)
        if not w: return next((w for w in W if set(w["values"])==V),None)
        S={f:k for f,k in w["steps"][0]["set"].items() if w["sure"].get(f,0)>1 and k[1:-1] in V}
        return {"of":w,"steps":[{**w["steps"][0],"set":S}],"values":sorted({k[1:-1] for k in S.values()})} if S else None
    def fields(s,key,step,values,confirmed):
        """A job that only fills in: for each field by itself, which value goes there. Twice the same, or confirmed: sure. What was put elsewhere this time is no longer sure."""
        W=s.all.setdefault(key,[]); w=next((w for w in W if "sure" in w and w["state"]!="old"),None); new=step["set"]
        if not w: w={"steps":[{"set":{}}],"values":[],"seen":0,"bad":0,"state":"trial","sure":{}}; W.append(w)
        old=w["steps"][0]["set"]; n=w["sure"]
        for f in [f for f,k in old.items() if new.get(f,k)!=k or f not in new and k in new.values()]: del old[f]; n.pop(f,0)
        for f,k in new.items(): old[f]=k; n[f]=max(n.get(f,0)+1,2*confirmed)
        w["steps"][0]["set"]=dict(sorted(old.items())); step.get("add") and w["steps"][0].setdefault("add",{}).update(step["add"])
        w["values"]=sorted({k[1:-1] for k in old.values()}); w["seen"]+=1; w["bad"]=0; w["last"]=time.time(); w["state"]="ready" if any(x>1 for x in n.values()) else "trial"; s.save(); return w["state"]
    def learn(s,key,steps,values,confirmed=False):
        """The same way found twice, or confirmed: ready. Another way only waits."""
        if len(steps)==1 and "set" in steps[0]: return s.fields(key,steps[0],values,confirmed)
        W=s.all.setdefault(key,[]); core=lambda S:[{k:v for k,v in x.items() if k!="add"} for x in S]; w=next((w for w in W if core(w["steps"])==core(steps)),None)
        if w:
            w["seen"]+=1
            for a,b in zip(w["steps"],steps): b.get("add") and a.setdefault("add",{}).update(b["add"])
        else: w={"steps":steps,"values":sorted({every(k) for k in values}),"seen":1,"bad":0,"state":"trial"}; W.append(w)
        w["last"]=time.time()
        if w["state"]!="ready" and (w["seen"]>1 or confirmed):
            for x in W: x["state"]="old" if x["state"]=="ready" else x["state"]          # the newest way that works is the one to use
            w["state"]="ready"; w["bad"]=0
        s.save(); return w["state"]
    def confirm(s,key,good):
        W=[w for w in s.all.get(key,[]) if w["state"]!="old"]
        if not W: return "nothing is kept for this"
        w=max(W,key=lambda w:w.get("last",0))
        if good: return s.learn(key,w["steps"],w["values"],True)
        w["state"]="old"; w["seen"]=0; s.save(); return "forgotten"
    def moved(s,key,k,a,b):
        """The user said that this value belongs into field b, not a: that counts at once."""
        for w in s.all.get(key,[]):
            for x in w["steps"] if w["state"]!="old" else []:
                if (S:=x.get("set") or {}).get(a)=="{"+k+"}": del S[a]; S[b]="{"+k+"}"; "sure" in w and (w["sure"].pop(a,0),w["sure"].update({b:2}))
        s.save()
    def failed(s,w):
        w=w.get("of",w); w["bad"]+=1
        if w["bad"]>1: w["state"]="old"; w["seen"]=0
        s.save()
def source(n):
    """The name of a file or the address of a page; what a conversation adds in words may hold data and is not kept."""
    m=re.match(r"(https?://[^\s?#]+|[^/\n]{1,100}?\.[A-Za-z]\w{1,4})(?=$|[\s(（:：，,?#])",flat(n)); return m and m[1]
ADD=re.compile(r"^\+|添加|新增|增加|\badd\b",re.I)
TYPED=("entry","text","spin button","password text")
class Loop(DeltaLoop):
    MOST=900; live=False; before=b""; halt=None; trail=(); clear=(); hidden=False; allow=(); stop=False; web=True
    def look(s): return s.reader and s.reader.ask(f"look {s.d.W} {s.d.H}") or {}
    def under(s,x,y,r):
        I=[i for i in r.get("items") or [] if not i.get("far") and i["box"][0]<=x<i["box"][2] and i["box"][1]<=y<i["box"][3]]; return min(I,key=lambda i:(i["box"][2]-i["box"][0])*(i["box"][3]-i["box"][1]),default=None)
    def risk(s,hit): return hit["role"]!="key" and hit["role"] in PRESS and risky(hit["name"])
    def asks(s,hit,r):
        """True if this is something to ask the user about first; the job then stops before it."""
        if hit and s.risk(hit) and plain(hit["name"]).lower() not in s.allow: s.halt=flat(hit["name"]); s.skipped=[]; return True
        return False
    def unseen(s):
        """The page is too busy to say what lies there: it could be a button to ask about."""
        s.fail("The page did not answer in time, so nothing was pressed. Try again."); s.skipped=[]
    def barred(s,h,second=False):
        """The same for clicks that do not go through act: with ctrl, and the second one of a double click. On a page a link or button needs one click; a second would hit whatever has come in its place."""
        if s.halt: return True
        if not h[0] and s.web and not s.reader.now: s.unseen(); return True
        if not h[0]: hit=next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==h[2]),None); return s.asks(hit,s.reader.now)
        r=s.look()
        if not r and s.web: s.unseen(); return True
        hit=s.under(h[0][0]*s.d.W/1000,h[0][1]*s.d.H/1000,r); return bool(second and s.web and hit and hit.get("web") and hit["role"] in PRESS) or s.asks(hit,r)
    def act(s,k,a,name=None):
        """Every step passes here: note what was pressed and what the form held at that moment, and stop before a step that cannot be undone."""
        r=s.look() if k in "ca" or k=="k" and a.split("+")[-1].lower() in("return","enter","kp_enter","space") else None; hit=None
        if r=={} and s.web: s.unseen(); return
        if r is not None:
            if k=="c":
                hit=s.under(a[0]*s.d.W/1000,a[1]*s.d.H/1000,r)
                if hit and hit.get("web") and hit["role"]!="menu item":          # the choices of an open drop-down lie in a window of their own
                    q=s.aim(hit)
                    if name and not q: s.fail(f"The harness could not reach {name}: something on the page covers it."); s.covered=flat(hit["name"]); return
                    if name: a=(q[0]/s.d.W*1000,q[1]/s.d.H*1000)
                    elif not q or q!=center(hit["box"]): hit=None          # what is seen there is something else, lying over it
            elif k=="a": hit=next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==a),None)
            else:
                hit=next((i for i in r.get("items") or [] if i.get("foc") and i["role"] in PRESS+FIELD),None)
                if hit and hit["role"] in("entry","text","password text"): hit=next((i for i in r["items"] if i["role"] in("push button","button") and i.get("web") and s.risk(i)),None) or {"role":"key","name":"Return"}
            if s.asks(hit,r): return
            f=form(r)
            if hit and hit["role"] in("push button","button","key") and any(p["press"]==[hit["role"],flat(hit["name"])] and p["form"]==f for p in s.trail) and any(slot(*k_,v,s.values) for k_,v in f.items()): s.over=flat(hit["name"]); s.skipped=[]; return          # the same data would be sent a second time
        super().act(k,a,name)
        if hit and hit.get("role") in PRESS+("key",) and not (hit.get("pop") and s.last_field):
            s.trail=[*s.trail,{"press":[hit["role"],flat(hit["name"])],"web":hit.get("web"),"form":form(r),"page":page(r),"there":[[i["role"],flat(i["name"])] for i in r.get("items") or []]}]; s.kept={}
            if s.web and hit.get("role")!="menu item": s.rest((page(r),form(r)))
        elif k=="c" and not hit: s.hidden=True                # a place without a name cannot be found again
        s.last_field=bool(hit and hit.get("role")=="combo box")
    grown=held=cal=None; kept={}; told_=0; more_=False; last_field=False; covered=""; over=""; values={}
    def aim(s,x):
        """Where to click to reach this control, None if something covers it. Pages have bars that lie over what is below them."""
        if not x.get("web"): return center(x["box"])
        r=s.reader.ask(f"aim {x['k']}",6) or {}; return center(r["box"]) if r.get("ok") and r.get("clear") else None
    def rest(s,old=None,most=4):
        """Wait until the page has words and two reads agree; with old: first until it is another page than that. The browser reports a page up to a second after showing it."""
        t=time.time(); p=None; r={}
        while time.time()-t<most:
            r=s.look(); n=(page(r),form(r))
            if old is not None and n==old and time.time()-t<min(most,2.5): time.sleep(.05); continue
            if n==p and (n[0] or not s.web): break
            p=n; time.sleep(.12)
        return r
    def step(s):
        """Look only when the page has come to rest: a list read while it is changing lacks controls."""
        s.grown=None; s.reader.still(.15,1.5) if s.reader else None; s.rest()
        if s.cal and s.held and s.held not in s.odd: s.d.key("Escape"); s.cal=None; time.sleep(.2); s.fail(f'Do not pick days in the calendar. Set the field "{s.held[1]}" to the date with a set line; the harness types it and closes the calendar.')
        super().step()
        for (role,name),v in s.lost() if s.kept else ():
            r=s.look(); x=next((i for i in r.get("items") or [] if i["role"]==role and called(i,r)==name and i.get("web")),None); s.kept.pop((role,name))
            if x and not form(r).get((role,name)) and (role,name) not in s.again and v in map(flat,s.values.values()): s.again.add((role,name)); bad=s.put(x,v,None,r,name)          # emptied by the page: once more, without asking
            else: bad=1
            if bad: s.fail(f'The field "{name}" no longer holds "{v}".')
        if s.fin and s.history and s.values and s.told_<2:          # finished, it says; the program knows which values are in no field
            no=[k for k,ok in placed(s.values,[form(s.look()),*(p["form"] for p in s.trail)]," ".join(p["press"][1] for p in s.trail)).items() if not ok]
            if no: s.told_+=1; s.fin=False; s.did=True; s.fail("Not finished: these values are in no field yet: "+", ".join(no)+". Enter them, or emit w if the task does not need them.")
    def put(s,x,want,again=None,r=None,name=None):
        """Make a field of a web page hold this value: clear it, type or choose, and look whether it does. Returns what went wrong, or None. r: a look made just now; name: for a control of an older list."""
        if hasattr(s.d,"fill"):          # a native program
            bad=s.d.fill(x["role"],name or called(x,r or s.look()),want)
            if not bad: s.kept[x["role"],name or called(x,r or s.look())]=want
            return bad
        d=s.d; r=r or s.look(); role,name=x["role"],name or called(x,r); v=None
        for n in range(2):
            if n: r=s.look(); x=again() if again else x
            if n and again: r=s.look()
            x=x and next((y for y in r.get("items") or [] if y["role"]==role and called(y,r)==name and y.get("web")==x.get("web")),None); p=x and s.aim(x)
            if not x and not again and n: break
            if not p: s.covered=name; return f'The field "{name}" is covered by something on the page.' if x else f'The field "{name}" is not on the screen.'
            now=lambda:s.reader.ask(f"now {x['k']}") or {}; all_=[w for w,_ in r.get("web") or []]; words_=lambda:[w for w,_ in s.look().get("web") or []]
            o=next((f[3] for k,f in zip(named(r),r.get("form") or []) if k==(role,name) and len(f)>3),[]); was=[w for w,here in r.get("web") or [] if here]; there=s.where(want) if role=="combo box" and not o else []
            if role=="combo box" and o and s.live:          # in the user's browser such a list may open in a window of the system
                hit=next((c for c in o if c.lower()==str(want).lower()),None)
                if not hit: return f'"{want}" is not one of the choices of "{name}": '+", ".join(o[:25])+"."
                want=hit; d.move(*p); s.reader.ask(f"choose {x['k']} {json.dumps(want)}")
            else: d.click(*p); time.sleep(.1)
            if role=="combo box" and o and s.live: pass
            elif role=="combo box" and not o:
                bad=s.choose(name,want,was,there)
                if bad: return bad
                r=s.look(); x=next((y for y in r.get("items") or [] if y["role"]==role and called(y,r)==name),x)
            elif role=="combo box":
                hit=next((c for c in o if c.lower()==str(want).lower()),None)
                if o and not hit: d.key("Escape"); return f'"{want}" is not one of the choices of "{name}": '+", ".join(o[:25])+"."
                want=hit or want; time.sleep(.05); d.type(str(want)); time.sleep(.15); d.key("Return")
            elif role in("entry","text","spin button","password text"):
                for _ in range(8):
                    if y:=now().get("foc"): break
                    time.sleep(.06)
                if not y: continue          # the keyboard is not in this field: type nothing
                d.key("ctrl+a"); d.type(want) if want else d.key("Delete"); t=time.time()
                if role=="entry" and x.get("web") and re.search(r"\d",want or "") and calendar(all_)<12:
                    while time.time()-t<(1.2 if x.get("ro") else .1):
                        time.sleep(.1)
                        if calendar(words_())>calendar(all_)+15: d.key("Return"); time.sleep(.2); break          # a calendar opened: Return takes over what was typed and closes it. Never pressed otherwise, it could send the form
                    r=s.look(); x=next((y for y in r.get("items") or [] if y["role"]==role and called(y,r)==name),x)
            for _ in range(10):
                time.sleep(.05); v=now().get("v")
                if v==want or role=="password text" and len(v or "")==len(want): s.kept[role,name]=want; s.covered="" if s.covered==name else s.covered; return          # the page shows dots, so only the length can be checked
        return f'The field "{name}" could not be set to "{want}"; it holds "{"dots" if role=="password text" else v}".'
    def lost(s):
        """Fields that were set and no longer hold it."""
        f=form(s.look()); return [(k,v) for k,v in s.kept.items() if k in f and f[k]!=v and k[0]!="password text"]
    def where(s,t): return (s.reader.ask("where "+json.dumps(t),4) or {}).get("at") or []
    def choose(s,name,want,was,there):
        """A list or a search window that the page draws itself has opened: find the value, click it, close the window. Returns what went wrong, or None."""
        d=s.d; old=[b for b,_ in there]; typed=""; box=place=None; tries=0; t=time.time(); hits=[]; found=[]
        while time.time()-t<4:
            r=s.look(); box=next((i for i in r.get("items") or [] if i.get("pop") and i.get("web") and i["role"] in("entry","text") and not i.get("far")),None)
            if not typed: found=[w for w in [w for w,here in r.get("web") or [] if here] if w not in was]
            hits=[b for b,w in s.where(want) if w and b not in old]
            if hits: break
            if box and (typed!="window" or time.time()-t>1.5 and tries<2):
                if box["box"]!=place: place=box["box"]; time.sleep(.12); continue          # the window is still growing or moving: a click would miss
                tries+=1; d.click(*center(box["box"])); time.sleep(.1); d.key("ctrl+a"); d.type(want); typed="window"; t=time.time()
            elif not box and not typed and found and time.time()-t>.5: d.type(want); typed="list"          # a long list shows only its first part
            time.sleep(.12)
        if len(hits)!=1:
            d.key("Escape"); time.sleep(.2)
            return f'"{want}" was found {len(hits)} times for "{name}"; it is not clear which one is meant.' if hits else f'"{want}" is not one of the choices of "{name}"'+(": "+", ".join(found[:25]) if found and not box else "")+"."
        d.click(*center(hits[0])); time.sleep(.25); t=time.time()
        while box and time.time()-t<3:          # a search window stays open until it is confirmed
            r=s.look(); I=[i for i in r.get("items") or [] if i.get("pop") and i.get("web")]
            if not I: break
            ok=next((i for i in I if i["role"] in("push button","button") and plain(i["name"]).lower() in("确定","完成","选择","ok","done","select") and not i["off"]),None)
            if ok: d.click(*center(ok["box"])); time.sleep(.3)
            time.sleep(.1)
    def rules(s): return super().rules().replace("t TEXT ","set idN VALUE   give a field, drop-down or checkbox of the list this value, e.g. set id7 Rome or set id9 yes. The harness scrolls to it, opens it, clears it, enters or picks the value (also dates and people) and checks it; use this for every form instead of c and t. Give all the set lines you can in one reply, also for fields further down. If a table of the form needs more rows, first press the button that adds one as often as needed; the new fields are on the next list\nt TEXT ",1)
    def more(s,l):
        m=re.fullmatch(r"set\s+#?(id\d+)\s*[:=]?\s+(.*)",l) or re.fullmatch(r"s\s+#?(id\d+)\s+(?!(?:id\d+|[A-Z]{1,3}\d+)$)(.+)",l)
        if s.grown and l and l!="w" and l!=s.grown: s.fail("The page has other fields now; look at the new list first."); s.skipped=[l]; return True
        held,s.held=s.held,None
        if m_:=re.fullmatch(r"s\s+#?(id\d+)",l,re.I):          # select all in a field, then type: the same as set
            h=s.ctl and s.ctl.at.get(m_[1].upper()); x=h and next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==h[2]),None)
            if x and x.get("web") and x["role"] in TYPED+("combo box",): s.held=(x["role"],called(x,s.reader.now)); return True
        if held and l in("k ctrl+a","w",""): s.held=held; return super().more(l)
        if held and l.startswith("t "):
            now=s.reader.now or {}; x=next((i for i in now.get("items") or [] if i.get("web") and (i["role"],called(i,now))==held),None); c,s.cal=s.cal,None
            if x and c: s.d.key("Escape"); time.sleep(.2)          # the calendar that the click opened; it opens again when the field is set
            if x: return s.give(x,l[2:].strip().strip('"'),l)
        if not m:
            c=re.fullmatch(r"c\s+#?(id\d+)",l,re.I); h=c and s.ctl and s.ctl.at.get(c[1].upper()); x=h and next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==h[2]),None)
            if not x or not x.get("web") or x.get("pop") or x["role"]=="menu item" or not flat(x["name"]): return super().more(l)
            same=lambda r:[i for i in r.get("items") or [] if i["role"]==x["role"] and i["name"]==x["name"] and i.get("web")]; n=[i["k"] for i in same(s.reader.now)].index(x["k"]); r=s.look(); y=same(r)          # it may have moved since the list was made
            if len(y)<=n: s.fail(f"{h[1]} is no longer there."); return True
            if x["role"]=="combo box" and (s.live or not (r["form"][y[n]["f"]]+[[]])[3]): s.fail(f'Do not click {h[1]}. Reply "set {c[1]} VALUE" with the value it should have; the harness opens it and picks the value.'); return True
            p=s.aim(y[n]) or next((center(b) for b,w in s.where(flat(x["name"])) if w),None) if x["role"]=="list item" else s.aim(y[n])          # a list drawn by the page has its items twice, once unseen
            if not p: s.fail(f"The harness could not reach {h[1]}: something on the page covers it."); s.covered=flat(x["name"]); return True
            n_=n; n=set(form(r)); kept=s.kept; s.act("c",(p[0]/s.d.W*1000,p[1]/s.d.H*1000),h[1])
            if x["role"] in TYPED and s.halt is None and not (r["form"][y[n_]["f"]]+[""]*3)[2]: s.held=(x["role"],called(y[n_],r)); s.cal=calendar([w for w,_ in s.look().get("web") or []])>calendar([w for w,_ in r.get("web") or []])+15          # what is typed next is meant for it: the same as set
            if x["role"] in("push button","button") and s.halt is None and set(form(s.look()))>n: s.grown=l; s.kept=kept
            return True
        h=s.ctl and s.ctl.at.get(m[1].upper()); x=h and next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==h[2]),None); v=m[2].strip().strip('"')
        if not x or x["role"] not in FIELD: s.fail(f'"{l}" was not carried out: {m[1]} is not a field of the list.'); return True
        return s.give(x,v,l)
    def give(s,x,v,l):
        """Carry out a set line for this item of the list."""
        want=yes(v) if x["role"] in("check box","switch","radio button") else v
        if want is None: s.fail(f'"{l}" was not carried out: say yes or no for a checkbox.'); return True
        s.acts+=1; s.chain=False; s.before=s.d.grab().tobytes(); r=s.look(); role,name=x["role"],called(x,s.reader.now); v="(hidden)" if role=="password text" else v
        if form(r).get((role,name))!=want:
            bad=s.put(x,want,r=r,name=name)
            if bad: s.odd.add((role,name)); s.fail(bad); return True
            if role in("combo box","check box","radio button","switch") and not r.get("cut") and not (r_:=s.look()).get("cut") and set(form(r_))!=set(form(r)): s.grown=l          # the choice brought other fields
        s.history.append(f'set "{name}" to {v!r}'); return True
    def did_mouse(s,f,what):
        if not what.startswith("scrolled"): s.hidden=True
        return super().did_mouse(f,what)
def steps_of(seen,end,values):
    """The way that was found, without detours and with names in place of the data: which fields must hold what, then what is pressed. Or why it cannot be kept.
    Rows of a table are kept as one row, "parts # name", with the button that adds one."""
    P=[*seen,{"press":None,"form":form(end),"page":page(end),"there":[]}]; out=[]
    i=0
    while i+1<len(P):          # a link or tab pressed on the way to another that was there all along
        a,b=P[i],P[i+1]
        if a["press"] and b["press"] and a["press"][0] in("link","page tab") and b["press"] in a["there"] and all(slot(*k,v,values) is None for k,v in b["form"].items()): del P[i]
        elif a["press"]==b["press"] and a["press"] and set(a["form"])==set(b["form"]): del P[i]          # pressed again after a correction
        else: i+=1
    add={}
    for a,b in zip(P,P[1:]):          # a button that only gave a table one more row
        new={ROW.fullmatch(n)[1] for _,n in set(b["form"])-set(a["form"]) if row(n)}
        if a["press"] and a["press"][0] in("push button","button","link") and len(new)==1 and set(a["form"])<=set(b["form"]) and all(row(n) for _,n in set(b["form"])-set(a["form"])): add[new.pop()]=a["press"]; a["press"]=None
    H=[holders(p["form"],values) for p in P]; last={k:h for h in H for k,h in h.items()}; used=set()
    for p,h in zip(P,H):
        S={}
        for (role,name),k in h.items():
            k=last[role,name] if k=="?" and flat(p["form"][role,name])==flat(values.get(last[role,name],"")) else k
            if k=="?":
                if p["press"] is None and p is not P[-1]: continue          # it will be clearer with the next row
                return None,f'it is not clear which value the field "{name}" holds'
            used.add(k); both=row(name) and row(k); S[f"{role}|{every(name) if both else name}"]="{"+(every(k) if both else k)+"}"
        if S and not any(x.get("set")==S for x in out[-2:]):
            if out and "set" in out[-1] and all(out[-1]["set"].get(k,v)==v for k,v in S.items()): out[-1]["set"]=dict(sorted({**out[-1]["set"],**S}.items()))
            else: out.append({"set":dict(sorted(S.items()))})
        if p["press"]:
            n=template(p["press"][1],values); used|=set(re.findall(r"\{(\w[\w ]*)\}",n)); out.append({"press":[p["press"][0],n]})
    miss=[k for k in values if k not in used and (flat(values[k]) or yes(values[k]) is not None)]
    if miss: return None,"not seen in any field: "+", ".join(miss)
    for x in out:
        if a:={c:b for c,b in add.items() if any(f.split("|",1)[1].startswith(c+" # ") for f in x.get("set") or {})}: x["add"]=a
    return (out,None) if out else (None,"nothing was pressed or entered")
def placed(V,forms,names):
    """Which values are in a field, row 2 of a table in row 2, or in the name of something that was pressed."""
    same=lambda k,n:row(k)==row(n) or not (row(k) and row(n)); return {k:any(slot(r,n,v,{k:V[k]})==k and same(k,n) for f in forms for (r,n),v in f.items()) or yes(V[k]) is None and flat(V[k]) in names for k in V}
STEADY="""
import ctypes as C,os,platform,struct,sys
# Chrome drops every open request when any network interface of the machine changes, e.g. each time a container starts. It learns of that through a netlink socket; without one it takes the network as steady.
if platform.machine()=="x86_64":
    B=b"".join(struct.pack("HBBI",*x) for x in ((0x20,0,0,4),(0x15,0,5,0xC000003E),(0x20,0,0,0),(0x15,0,3,41),(0x20,0,0,16),(0x15,0,1,16),(6,0,0,0x50000|97),(6,0,0,0x7FFF0000)))
    class P(C.Structure): _fields_=[("n",C.c_ushort),("f",C.c_char_p)]
    L=C.CDLL(None); L.prctl(38,1,0,0,0); L.prctl(22,2,C.byref(P(len(B)//8,B)),0,0)
os.execvp(sys.argv[1],sys.argv[1:])
"""
GUARD="""
import os,shutil,signal,sys,time
from pathlib import Path
home,xvfb=sys.argv[1],int(sys.argv[2]); sys.stdin.read()          # returns when the owner is gone, however it ended
if not os.path.isdir(home): sys.exit()
for sig in (signal.SIGTERM,signal.SIGKILL):
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and int(p.name)!=os.getpid() and (f"HOME={home}".encode() in (p/"environ").read_bytes().split(b"\\0") or int(p.name)==xvfb and b"Xvfb" in (p/"cmdline").read_bytes()): os.kill(int(p.name),sig)
        except (OSError,PermissionError): pass
    time.sleep(.6)
shutil.rmtree(home,ignore_errors=True)
"""
class Hand:
    """A private desktop with one app or web page, or with live a window in the browser of the user (see live.py). It stays open between jobs."""
    hold=None; live=None
    def __init__(s,start,book=None,w=1280,h=720,files=(),hold=False,live=None):
        """hold: the browser may only read; nothing is sent, saved or changed on the server (see hold.py). It begins open, so that the user can sign in; no job is done before shut()."""
        s.web=isinstance(start,str); s.live=s.web and not hold and (live or s.live)
        if s.live:
            from live import Live
            from app import App
            s.book=book or Book(); s.L=None; s.busy=threading.Lock(); s.start=start; s.src=set(); s.guard=None; s.d=App(start[4:]) if start.startswith("app:") else Live(start,s.live,w,h)
            try: s.d.settle(); s.loop("").rest(); return
            except BaseException: s.close(); raise
        cmd=[sys.executable,"-I","-c",STEADY,*CH,"--disable-features=PasswordLeakDetection,Translate"]+["about:blank" if hold else start] if s.web else start
        s.d=RealDesk([] if hold else cmd,w,h,[*files,*([("p/Default/Preferences",json.dumps({"credentials_enable_service":False,"search":{"suggest_enabled":False},"translate":{"enabled":False},"profile":{"password_manager_enabled":False,"password_manager_leak_detection":False}}))] if s.web else [])]); s.d.HOLD=.03; s.guard=subprocess.Popen([sys.executable,"-I","-c",GUARD,s.d.tmp,str(s.d.ps[0].pid)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True); s.book=book or Book(); s.L=None; s.busy=threading.Lock(); s.start=start; s.src=set()
        try:
            if hold: s.hold=Hold(s.d.tmp); s.d.spawn([c.replace("~",s.d.tmp) for c in s.hold.command(cmd)]); s.hold.begin(s.d.ps[-1])
            s.d.settle(quiet=.8,limit=20); s.loop("").rest(); hold and s.go(start)
        except BaseException: s.close(); raise
    def loop(s,task):
        from controls import Controls
        old=s.L; L=s.L=Loop(s.d,"autocheck4",task); L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.reports=[]; L.trail=[]; L.kept={}; L.again=set(); L.odd=set(); L.PACE=.5; L.web=s.web; L.live=bool(s.live); L.NONCE=random.randrange(256); L.reader=old.reader if old else s.reader(Controls); R=L.reader; R.NEW=R.MOUSE=R.HAND=True; R.first=R.last=None; R.pages=R.cells=R.grid=None; R.was={}; R.seen=None; R.WEB=(lambda x:x.get("web") or x.get("pop") or x["role"] in("push button","page tab") and x["name"] in("Back","Reload") or x["role"]=="page tab" and not x["sel"]) if s.web else None; return L
    def reader(s,Controls):
        if not s.live: return Controls(s.d)
        from live import reader; return reader(s.d)
    waiting=None; src=frozenset()          # the sources named for the form that is open
    def go(s,url):
        """Another page in the same window, or the same one afresh."""
        s.anew=True
        if s.live: s.d.open(url.removeprefix("app:")); s.waiting=None; s.src=set(); s.loop("").rest(None,8); return
        s.d.key("ctrl+l"); time.sleep(.1); s.d.type("about:blank"); s.d.key("Return"); time.sleep(.4); s.d.key("ctrl+l"); time.sleep(.1); s.d.type(url); s.d.key("Return"); time.sleep(.4); s.waiting=None; s.src=set(); s.loop("").rest(None,8)
    def view(s):
        """What there is to fill in, read by the program: every field with its kind, hint and choices, whether it is marked as required, and the tables with their columns. Nothing is entered; lists are opened and closed again."""
        s.waiting=None; L=s.loop(""); L.rest(); r=L.look(); must=required(r); N=named(r); out=[]; T={}; C=s.card(r)
        for (role,name),x in zip(N,r.get("form") or []):
            if len(x)>4 and x[4] or (m:=ROW.fullmatch(name)) and m[2]!="1": continue
            f={"name":m[3] if m else name,"kind":{"combo box":"choice","check box":"yes/no","switch":"yes/no","radio button":"yes/no","spin button":"number"}.get(role,"text"),**({"required":True} if (m[1]+" # "+m[3] if m else name) in must else {}),**({"hint":x[5]} if len(x)>5 and x[5] and not DULL.match(x[5]) else {})}
            if role=="combo box": f.update({"choices":x[3]} if x[3] else C["lists"].get(name) or s.opened(role,name,L)); C["lists"][name]={k:v for k,v in f.items() if k in("choices","kind","hint")}
            if role=="entry" and len(x)>5 and re.search("选择|date|日期",x[5]+name,re.I): f["kind"]="date"
            if x[2] not in("",None,False): f["holds now"]=x[2]
            (T.setdefault(m[1],[]) if m else out).append(f)
        known={w for f in [*out,*(f for c in T.values() for f in c)] for w in (f["name"],f.get("hint"))}|{*T}
        C["read"]=True; s.keep(C); later=[n for n in C["later"] if n not in {every(n) for _,n in N}]; S=C.get("sources") or {}; last=C.get("last") or []; often=[n for n,k in sorted(S.items(),key=lambda x:-x[1]) if k>1][:12]; before={k:v for k,v in (("nearly every time",often),("last time also",[n for n in last if n not in often][:12])) if v}
        notes=[{"id":x["id"],"text":x["text"]} for x in s.noted(r)]; return {"title":(r.get("more") or {}).get("title",""),**({"what the user said earlier about filling this in, follow it unless they say otherwise now":notes} if notes else {}),**({"the user corrected this before, take care":C["corrected"]} if C.get("corrected") else {}),"fields":out,**({"only in some cases":later} if later else {}),**({"filled in from these sources before; read the same ones, or for a new case the ones of the same kind":before} if before else {}),**({"tables":T} if T else {}),"text":[w for w in dict.fromkeys(page(r)) if w not in known and len(w)>3 and not DULL.match(w)][:40],**({"buttons":s.d.buttons(r)} if hasattr(s.d,"fill") else {})}
    def noted(s,r=None):
        """What the user said earlier about this form, or about all of them. It stays with the form when some of its fields change."""
        p=s.book.path.with_name("notes.json"); N={every(n) for _,n in named(r or s.loop("").look())}; return [x for x in (json.loads(p.read_text("utf-8")) if p.exists() else []) if not x["form"] or len(N&{*x["form"]})*2>len(x["form"])]
    def note(s,text,replaces=None,everywhere=False):
        """Keep what the user said for the next times. If there are notes already, whoever notes must say which of them the new one takes the place of: a program cannot tell a contradiction from an addition."""
        text=flat(text)[:400]; r=s.loop("").look(); N=sorted({every(n) for _,n in named(r)}); p=s.book.path.with_name("notes.json"); p.parent.mkdir(parents=True,exist_ok=True); show=lambda X:[{"id":x["id"],"text":x["text"]} for x in X]
        with open(p.with_suffix(".lock"),"w") as f:          # other conversations use the same file
            alone(f); here=s.noted(r); out=[x for x in here if x["id"] in (replaces or [])]
            if wrong:=[i for i in replaces or [] if i not in {x["id"] for x in here}]: return {"kept":False,"why":f"There is no note {wrong} for this form.","notes":show(here)}
            if not text and not out: return {"kept":False,"why":"The text is empty.","notes":show(here)}
            if text and any(bare(x["text"])==bare(text) for x in here if x not in out): return {"kept":True,"why":"It was noted already.","notes":show(here)}
            if text and not N and not everywhere: return {"kept":False,"why":"No form is open. Open it with `look` first, or say everywhere."}
            if text and here and replaces is None: return {"kept":False,"why":"Not kept yet: there are notes already. Does the new one change, repeat or extend one of them? Then call again with replaces=[its id] and ONE text that says all that holds from now on. If it is about something else, call again with replaces=[].","notes":show(here)}
            A=json.loads(p.read_text("utf-8")) if p.exists() else []; top=max((x["id"] for x in A),default=0); A=[x for x in A if x["id"] not in {y["id"] for y in out}]
            if text: A.append({"id":top+1,"text":text,"form":None if everywhere else N,"since":time.strftime("%Y-%m-%d"),**({"before":[t for x in out for t in [*x.get("before",[]),x["text"]]][-5:]} if out else {})})
            p.with_suffix(".new").write_text(json.dumps(A,ensure_ascii=False,indent=1),"utf-8"); p.with_suffix(".new").replace(p); return {"kept":bool(text),**({} if text else {"why":"Forgotten."}),"notes":show(s.noted(r))}
    did=None; anew=False
    def corrected(s,now,C,said=""):
        """The user said something was filled in wrong and it has been put right. What kind of mistake it was shows in the form: the value went to another field, or the field got another value, or it had been left empty."""
        if not s.did: return []
        was,by=s.did["form"],s.did["by"]; out=[]; to=set(); rest=[]; f=lambda x:f"{x[0]}|{every(x[1])}"
        for x,k in by.items():
            v=was.get(x)
            if v in("",None,False) or now.get(x)==v: continue
            y=[z for z,w in now.items() if w==v and was.get(z)!=v and z not in to]
            if len(y)==1:
                to.add(y[0]); out.append({**({"value":every(k)} if every(k)!=every(x[1]) else {}),"belongs into":every(y[0][1]),"not into":every(x[1])})
                if s.did["key"] and every(k)!=every(x[1]): s.book.moved(s.did["key"],every(k),f(x),f(y[0]))
            elif x in now: rest.append(x)
        for x in rest:          # a sentence out of a longer text, perhaps in slightly other words
            y=[]
            for z,w in now.items():
                if z==x or not w or was.get(z)==w or not all(isinstance(q,str) for q in(w,was[x])): continue
                m=difflib.SequenceMatcher(None,was[x],w,False).find_longest_match(); p=was[x][m.a:m.a+m.size].strip()
                if len(p)>3 and p not in (now[x] or "") and p not in (was.get(z) or ""): y.append(z)
            if len(y)==1: to.add(y[0]); out.append({"part of it belongs into":every(y[0][1]),"not into":every(x[1])})
        moved={x["not into"] for x in out}; out+=[{"wrong value in":every(x[1])} for x in rest if x not in to and every(x[1]) not in moved]
        out+=[{"left empty":every(x[1])} for x,v in now.items() if v not in("",None,False) and x in was and was[x]=="" and x not in to and x not in s.did["mine"]]; out=[x for i,x in enumerate(out) if x not in out[:i]]
        F=C.setdefault("corrected",[])
        for x in out:
            y=next((y for y in F if {k:v for k,v in y.items() if k not in("times","what")}==x),None)
            if y: y["times"]+=1
            else: F.append(y:={**x,"times":1})
            if said and said not in y.get("what",[]): y["what"]=[*y.get("what",[]),said][-3:]
        C["corrected"]=F[-20:]; return out
    def holds(s):
        """The fields that hold something now."""
        r=s.loop("").look(); own=auto(r); return [n for (a,n),v in form(r).items() if v not in("",None,False) and a not in("check box","switch","radio button") and every(n) not in own]
    def card(s,r):
        """What is known of this form from earlier times: the choices of its lists and the fields that only came later. A form is known by its headline and its fields."""
        W=page(r); N={every(n) for _,n in named(r)}; p=s.book.path.with_name("forms.json"); A=json.loads(p.read_text("utf-8")) if p.exists() else []
        return next((c for c in A if c["title"] in W and set(c["names"])<=N and N<=set(c["names"])|set(c["later"])),None) or {"title":next((w for w in W if len(w)>3 and w not in N),""),"names":sorted(N),"later":[],"lists":{}}
    def keep(s,C):
        with Book.lock: p=s.book.path.with_name("forms.json"); A=[c for c in (json.loads(p.read_text("utf-8")) if p.exists() else []) if (c["title"],c["names"])!=(C["title"],C["names"])]; p.parent.mkdir(parents=True,exist_ok=True); p.with_suffix(".new").write_text(json.dumps([*A,C],ensure_ascii=False,indent=1),"utf-8"); p.with_suffix(".new").replace(p)
    def press(s,names,allow=()):
        """Buttons of a native program, one after the other, by their names. Stops before one that needs the user's OK, and at the first that does not do anything."""
        done=[]; r={}
        with s.busy:
            for i,n in enumerate(names):
                f=form(s.d.read()); mark=(s.d.win,plain(n).lower(),tuple(f.items()))
                if mark in s.sent: r={"state":"stuck","why":f'"{n}" was pressed already with exactly this data. It is not pressed a second time; the user looks whether it worked.'}; break
                r=s.d.press(n,allow)
                if r["state"] in("done","no reaction") and not s.d.harmless(n): s.sent=s.sent|{mark}
                if r["state"]!="done": break
                done.append(n)
            else: i=len(names)
            if r.get("state")=="needs your OK": r["holds"]={k:"dots" if a=="password text" else v for (a,k),v in f.items() if v not in("",None)}; r["ask"]=f'The next step is "{r.pop("button")}", which may save, send or discard something. Everything before it is done. Show the user what the window holds and ask; if they agree, call `do` again with app, press={json.dumps(names[i:],ensure_ascii=False)} and allow=["{names[i]}"], without values.'
            elif names[i:]: r["not pressed"]=names[i+(r["state"]=="no reaction"):]
            return {**r,"pressed":done+(names[i:i+1] if r["state"]=="no reaction" else [])}
    sent=frozenset()          # which buttons were pressed with which data; a message of the program in between does not make it another case
    def opened(s,role,name,L):
        """The choices of a list that the page draws itself; for a window to search in, only that it is one."""
        x,r=s.find(role,name,L); p=x and L.aim(x)
        if not p or hasattr(s.d,"fill"): return {}          # a native list would come to the front of what the user is doing
        was=page(r); s.d.click(*p); t=time.time(); new=[]; box=False; n=0
        while time.time()-t<3 and n<3:
            time.sleep(.12); r=L.look(); box=any(i.get("pop") and i.get("web") and i["role"] in("entry","text") for i in r.get("items") or []); w=list(dict.fromkeys(w for w in page(r) if w not in was)); n=n+1 if w and w==new else 0; new=w
        s.d.key("Escape"); L.rest(None,2)
        if s.web and page(L.look())!=was: s.d.key("Escape"); L.rest(None,2)
        return {"kind":"search","hint":"found by name in a search window"} if box else {"choices":new[:40]}
    def shut(s,url=None):
        """The user has signed in: from here on the browser only reads."""
        s.hold.shut(); s.go(url or s.start)
    def do(s,job,limit=120,calls=25):
        if s.hold and (not s.hold.on or s.hold.dead): raise RuntimeError(s.hold.dead or "The browser can still send. Call shut() first.")
        if s.hold: job={**job,"allow":[]}; s.hold.held=[]
        with s.busy:
            if not s.live: return s.work(job,limit,calls)
            s.d.held=[]; s.d.said=[]; only=(bool(job.get("fill_only")) or bool(job.get("corrects"))) and not job.get("allow")
            if only: s.d.read_only(True)          # filling in changes nothing on the server, not even by a draft the page saves by itself
            try: r=s.work(job,limit,calls)
            finally: only and not s.d.dead and s.d.read_only(False)
            return {**r,**({"held back":sorted(set(s.d.held))} if s.d.held else {}),**({"the page said":s.d.said} if s.d.said else {})}
    def work(s,job,limit,calls):
        t=time.time(); s.book.fresh(); V=spread(job.get("values") or {}); key=job.get("skill"); L=s.loop(s.task(job,V)); L.allow={plain(x).lower() for x in job.get("allow") or []}; L.until=t+limit; L.values=V; how="model"; note=""; way=key and s.book.ready(key,V); done=False; right=bool(job.get("corrects")); only=bool(job.get("fill_only")) or right; L.clear={k for k,v in V.items() if right and not flat(v)}; direct=False
        why=None; dead=False; i=0; me=[job["goal"],key,V]; p=s.waiting; s.waiting=None; s.told=[]
        if p and p["job"]==me: L.trail,L.history,L.hidden,i=p["trail"],p["history"],p["hidden"],p["at"]; s.told=[*L.history]; way=way if p["how"]=="program" else None; how=p["how"]          # the same job goes on after the OK
        C=only and s.web and s.card(L.look())
        if only and s.web and not i and (not way or "of" in way) and (w:=s.direct(V,way,L)): direct=w!=way; way=w
        if way:
            i,why=s.play(way["steps"],V,L,i)
            while direct and why is None and (w:=s.direct(V,way,L))!=way: way=w; i,why=s.play(way["steps"],V,L)          # fields that came once another was filled in
            how="program"; L.history=[*s.told]; new=[k for k in V if every(k) not in way["values"] and (flat(V[k]) or yes(V[k]) is not None)]
            if why is None and new: L.more_=True; why="It is not known yet where these values go: "+", ".join(new)+"."
            done=why is None; dead=i==-1
            if not done and not (C and C.get("read") and new) and not L.halt and not dead: how="program, then model"; L.extra=f"\n\nThe program has already carried out the first steps from memory and then stopped: {why} Look at the screen and finish the task from here."
        new=[k for k in V if every(k) not in (way or {"values":()})["values"] and (flat(V[k]) or yes(V[k]) is not None)] if C and C.get("read") else []; lack=bool(new) and (why is None or bool(way) and L.more_)
        own=auto(L.look()) if lack else (); mine=[k for k in new if every(k) in own]; new=[k for k in new if k not in mine]
        if lack: why=None; L.report=(f"The page works out by itself, leave out: {', '.join(mine)}. " if mine else "")+(f"No field of the page is called: {', '.join(new)}. There are: {', '.join(dict.fromkeys(every(n) for _,n in named(L.look())))}. Give the values the names of the fields; a field that is not there may only come after a certain choice." if new else "")          # whoever read the form knows better than the model which one is meant
        if not done and hasattr(s.d,"fill"): L.report=L.report or why or ""; lack=True; how="program"          # a native program: what does not go in is reported, the model has no picture of it
        if not done and not L.halt and not dead and not lack: done=s.think(L,calls)
        end=L.rest(); W=page(end); on=[w for w,here in end.get("web") or [] if here]; all_=flat(" ".join(W)); last=next((p["form"] for p in reversed(L.trail) if any(slot(*k,v,V) for k,v in p["form"].items())),form(end)); names=" ".join(p["press"][1] for p in L.trail)
        entered=placed(V,[last,form(end)],names)
        p=L.trail[-1] if L.trail else None; dead=dead or bool(s.web and p and p["web"] and p["press"][0] in("push button","button") and p["page"]==W and p["form"]==form(end))
        state="needs your OK" if L.halt else "stuck" if L.covered and not (L.trail and done and p["page"]!=W) else "no reaction" if dead else "stopped" if L.stop else "done" if done else "stuck"; learned=None
        for k in L.clear: entered[k]=not any(v for (_,n),v in form(end).items() if n==k)
        if key and state=="done" and all(entered.values()) and not right:
            if way and how!="program" and not L.more_ and not direct: s.book.failed(way)          # the old way no longer leads there, the model found one
            if how=="program" and not direct: w=way.get("of",way); w["bad"]=0; w["last"]=time.time(); s.book.save(); learned="ready"
            elif L.hidden: learned="not kept: a place without a name was clicked"
            else: st,no=steps_of([p for p in L.trail if not s.web or p.get("web") or p["press"][0] not in("push button","button")],end,V); learned=s.book.learn(key,st,V) if st else "not kept: "+no
        where={k:n for f in [last,form(end)] for (_,n),k in holders(f,V).items() if k!="?"}
        r={"state":state,"by":how,"entered":entered,**({"fields":where} if where else {}),"steps":[veil(x,V) for x in L.history[-30:]],"title":(end.get("more") or {}).get("title",""),"screen":veil(short(" / ".join(on),1500),V),"expect":{x:bare(x) in bare(all_) for x in job.get("expect") or []},"learned":learned,"calls":len(L.log),"tokens":sum((c["tokens"] or 0)+(c["out"] or 0) for c in L.log),"secs":round(time.time()-t,1)}
        if C and ((x:={every(n) for _,n in named(end)}-set(C["names"])-set(C["later"])-auto(end)) or job.get("sources")):
            C["later"]+=sorted(x); c=C.setdefault("sources",{}); C.setdefault("last",[]); new=[n for n in dict.fromkeys(filter(None,map(source,job.get("sources") or []))) if n not in s.src]
            if new and not s.src: C["last"]=[]
            for n in new: c[n]=c.get(n,0)+1; C.setdefault("last",[]).append(n); s.src.add(n)
            C["sources"]=dict(sorted(c.items(),key=lambda x:(x[1]>1,x[0] in C["last"]),reverse=True)[:60]); s.keep(C)
        if right and s.web: c=job["corrects"]; x=s.corrected(form(end),C,flat(c)[:120] if isinstance(c,str) else ""); s.keep(C); r["learned from the correction"]=x or "nothing: what was there before is not known or is the same"
        if s.web:
            own=auto(end); by={x:k for x,k in holders(form(end),V).items() if k!="?"}; mine={x for x in form(end) if every(x[1]) in own or x[0] in("check box","switch","radio button")}
            s.did={"key":key or (s.did or {}).get("key") if not s.anew else key,"form":form(end),"by":{**({} if s.anew or not s.did else s.did["by"]),**({} if right else by)},"mine":mine}; s.anew=False
        if only: must=required(end); r["empty"]=list(dict.fromkeys(n+(" (required)" if every(n) in must else "") for (_,n),v in form(end).items() if v==""))
        if L.halt: s.waiting={"job":me,"trail":L.trail,"history":L.history,"hidden":L.hidden,"at":i,"how":how}
        if L.halt: r["ask"]=f'The next step is "{L.halt}", which may not be undone. Everything before it is filled in and still open. Ask the user; if they agree, give the same job again with allow=["{L.halt}"].'
        if why and not L.halt: r["program stopped"]=why
        if s.hold: r["held back"]=sorted(set(s.hold.held))          # what the page wanted to change and was not allowed to
        if L.over: r["note"]=f'The hand wanted to press "{L.over}" a second time with the same data; the program did not allow it.'
        if dead: r["why"]=f'"{(p or {"press":["","the last button"]})["press"][1]}" was pressed and the page did not change at all.'
        if state=="stuck": r["why"]=veil((f'"{L.covered}" could not be reached: something on the page covers it. ' if L.covered else "")+short(L.report or note or "no progress",600),V)
        return r
    def direct(s,V,way,L):
        """Values that are called exactly like a field go there without the model; what was learned comes first."""
        r=L.look(); N=[(a,every(n)) for a,n in named(r)]; at={}; own=auto(r); [at.setdefault(n,set()).add(a) for a,n in N]; S=dict(way["steps"][0]["set"]) if way else {}; add=dict((way or {"steps":[{}]})["steps"][0].get("add") or {}); had={k[1:-1] for k in S.values()}; used={f.split("|",1)[1] for f in S}
        for k in dict.fromkeys(every(k) for k in V):
            if k not in had and k not in used and k not in own and len(at.get(k,()))==1 and k+"#2" not in at: S[f"{next(iter(at[k]))}|{k}"]="{"+k+"}"
        if not S: return way
        for T in {ROW.fullmatch(k)[1] for k in V if row(k)}-{*add}:
            B=[(x["role"],flat(x["name"])) for x in r.get("items") or [] if x.get("web") and x["role"] in("push button","button")]+[tuple(x) for x in r.get("low") or [] if x[0] in("push button","button")]; B=[b for b in dict.fromkeys(B) if ADD.search(b[1])]; B=[b for b in B if b[1].endswith(f"({T})")] or (B if len({ROW.fullmatch(n)[1] for _,n in named(r) if row(n)})==1 else [])
            if len(B)==1: add[T]=list(B[0])
        return {**(way or {}),"steps":[{"set":S,**({"add":add} if add else {})}],"values":sorted({k[1:-1] for k in S.values()})}
    def task(s,job,V):
        b=[fill(job["goal"],V)]
        if V: b.append("Values to enter exactly as given:\n"+"\n".join(f"- {k}: {'yes' if v is True else 'no' if v is False else v}" for k,v in V.items()))
        if job.get("background"): b.append("Background: "+job["background"])
        if job.get("limits"): b.append("Do not: "+job["limits"])
        b.append("You carry out the steps for someone who judges the result. If the app behaves oddly after the steps are done, do not repair it or try again another way; you are finished.")
        return "\n".join(b)
    def think(s,L,calls):
        idle=lost=0
        while idle<2 and lost<3 and L.same<4 and len(L.log)<calls and time.time()<L.until and not L.halt and not L.over:
            x=L.acts; L.step(); idle=idle+1 if L.fin and L.history else 0; lost=0 if L.acts>x or L.fin and L.history else lost+1
        return idle>1 or bool(L.over)
    # ---- from memory, without the model
    def find(s,role,name,L,tries=6):
        """The one control with this name, scrolled to if it is further down. None if it is not there or there are several."""
        for i in range(tries):
            r=L.look(); X=[x for x in r.get("items") or [] if x["role"]==role and (called(x,r) if x.get("f") is not None else flat(x["name"]))==name and (x.get("web") or not s.web or x.get("pop"))]
            if X: return (X[0] if len(X)==1 and not X[0]["off"] else None),r
            if any(a==role and b==short(name,50) or a==role and b==name[:50] for a,b in r.get("low") or []): s.d.wheel(s.d.W/2,s.d.H/2,"down",4); time.sleep(.25)
            elif not i: L.rest()          # still loading
            else: return None,r
        return None,r
    def play(s,steps,V,L,start=0):
        """Repeat a known way. Returns how many steps were done and why it stopped, None if it went through."""
        d=s.d
        for i,st in list(enumerate(steps))[start:]:
            if time.time()>L.until: return i,"The time is up."
            Q=[]
            for f,v in (st.get("set") or {}).items():          # one row in memory stands for all rows
                k=v[1:-1]; N=sorted({row(x) for x in V if row(x) and every(x)==k}) if "#" in k else [None]; Q+=[(n or 0,f.replace(" # ",f" {n} ",1) if n else f,k.replace(" # ",f" {n} ",1) if n else k) for n in N]
            left={}; only=not any("press" in x for x in steps)          # only filling in: what does not work is tried once more at the end, the rest goes on
            Q=[q for q in sorted(Q,key=lambda q:q[0]) if q[2] in V and (flat(V[q[2]]) or yes(V[q[2]]) is not None or q[2] in L.clear and q[1].split("|",1)[0] in TYPED)]; late=0
            while Q:
                n,f,k=Q.pop(0); role,name=f.split("|",1); b=n and (st.get("add") or {}).get(ROW.fullmatch(name)[1])
                if (role,name) not in (g:=form(L.look())) and b:
                    y,r=s.find(*b,L); p=y and L.aim(y)
                    if not p: return i,f'"{b[1]}", which adds a row, could not be reached.'
                    d.click(*p); s.told.append(f'pressed {b[0]} "{b[1]}"'); L.rest((page(r),form(r)),3); late=0; g=form(L.look())
                if (role,name) not in g and late<=len(Q) and Q: Q.append((n,f,k)); late+=1; continue          # some fields only appear once another is filled in
                late=0; hide=role=="password text"; want=yes(V[k]) if role in("check box","switch") else flat(V[k]); x,r=s.find(role,name,L)
                if not x:
                    bad=f'There is no single field "{name}" on this page.'
                    if not only: return i,bad
                    left[role,name]=bad; continue
                if form(r).get((role,name))==want: continue
                bad=L.put(x,want,lambda:s.find(role,name,L)[0],r)
                if bad and only and time.time()<L.until-20:
                    if (role,name) not in left: Q.append((n,f,k))
                    left[role,name]=bad; time.sleep(.3); continue
                if bad: return i,bad
                left.pop((role,name),0)
                s.told.append(f'set "{name}" to {"(hidden)" if hide else repr(want)}')
            for (role,name),v in L.lost():          # a page may empty a field again, e.g. when another one is changed
                x,r=s.find(role,name,L); bad=L.put(x,v,None,r) if x else f'"{name}" no longer holds "{v}".'
                if bad: return i,bad
            if left: return i," ".join(left.values())
            if st.get("press"):
                role,name=st["press"][0],fill(st["press"][1],V)
                if role=="key": x=None; r=L.look()
                else:
                    x,r=s.find(role,name,L)
                    if not x: return i,f'There is no single {role} "{name}" on this page.'
                if risky(name) and plain(name).lower() not in L.allow: L.halt=name; return i,"needs an OK"
                L.kept={}; L.trail=[*L.trail,{"press":[role,name],"web":s.web,"form":form(r),"page":page(r),"there":[]}]; b=d.mark(); w=page(r); p=x and L.aim(x)
                if x and not p: L.trail=L.trail[:-1]; L.covered=name; return i,f'"{name}" is covered by something on the page.'
                d.click(*p) if x else d.key("Return"); s.told.append(f'pressed {role} "{name}"')
                r=L.rest((w,form(r)),4) if s.web else s.d.answers(b,2.5) and L.look()
                if page(r)==w and (s.web or d.mark()==b):
                    if role in("push button","button"): return -1,f'"{name}" was pressed and the page did not change.'          # that is the result; pressing again could do it twice
        return len(steps),None
    def stop(s):
        if s.L: s.L.stop=True; s.L.until=0; s.L.ver+=1          # a reply that is on its way is not carried out any more
    def beside(s,url):
        """A small window next to the page, for the user."""
        if s.live: s.d.beside(url)
    def close(s,tabs=True):
        if s.live: return s.d.close(tabs)
        try: s.L and s.L.reader and s.L.reader.close()
        finally: s.hold and s.hold.close(); s.d.close(); s.guard.stdin.close(); s.guard.wait()

