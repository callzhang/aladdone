"""The hand: does one job in an app or on a web page for whoever asks (a conversation, a script) and reports what it saw.
It looks and acts with the local model until it has done the same kind of job the same way twice; from then on the program repeats the steps by itself,
checks each one, and calls the model only where the screen is not as expected.

    h=Hand("http://…"); r=h.do({"goal":"Create an order for {customer} …","values":{"customer":"…"},"skill":"create order","expect":["Total: 98.00 EUR"]})

goal      what is to be done                       values   the data to enter, by name; only these change from one time to the next
background  what the conversation knows about it   expect   texts that should be on the screen at the end; the program looks for them, the model is not told
skill     a short, stable name for this kind of job; without it nothing is remembered       allow    names of buttons that may be pressed although they cannot be undone"""
import collections, json, os, random, re, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"bench"))
from delta import DeltaLoop
from controls import short
from realdesk import RealDesk, CH
from hold import Hold
BOOK=Path(os.environ.get("HAND_BOOK") or Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"computer-use-hand"/"skills.json")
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
def form(r): return {k:x[2] for k,x in zip(named(r),r.get("form") or [])}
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
    def __init__(s,path=BOOK): s.path=Path(path); s.all=json.loads(s.path.read_text()) if s.path.exists() else {}
    def save(s):
        with s.lock: s.path.parent.mkdir(parents=True,exist_ok=True); t=s.path.with_suffix(".new"); t.write_text(json.dumps(s.all,indent=1,ensure_ascii=False)); t.replace(s.path)
    def ready(s,key,values): return next((w for w in s.all.get(key,[]) if w["state"]=="ready" and sorted(w["values"])==sorted(values)),None)
    def learn(s,key,steps,values,confirmed=False):
        """The same way found twice, or confirmed: ready. Another way only waits."""
        W=s.all.setdefault(key,[]); w=next((w for w in W if w["steps"]==steps),None)
        if w: w["seen"]+=1
        else: w={"steps":steps,"values":sorted(values),"seen":1,"bad":0,"state":"trial"}; W.append(w)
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
    def failed(s,w):
        w["bad"]+=1
        if w["bad"]>1: w["state"]="old"; w["seen"]=0
        s.save()
class Loop(DeltaLoop):
    halt=None; trail=(); hidden=False; allow=(); stop=False; web=True
    def look(s): return s.reader and s.reader.ask(f"look {s.d.W} {s.d.H}") or {}
    def under(s,x,y,r):
        I=[i for i in r.get("items") or [] if i["box"][0]<=x<i["box"][2] and i["box"][1]<=y<i["box"][3]]; return min(I,key=lambda i:(i["box"][2]-i["box"][0])*(i["box"][3]-i["box"][1]),default=None)
    def act(s,k,a,name=None):
        """Every step passes here: note what was pressed and what the form held at that moment, and stop before a step that cannot be undone."""
        r=s.look() if k in "ca" or k=="k" and a in("Return","enter","Enter","space") else None; hit=None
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
                if hit and hit["role"] in("entry","text","password text"): hit=next((i for i in r["items"] if i["role"] in("push button","button") and i.get("web") and RISK.search(i["name"])),None) or {"role":"key","name":"Return"}
            if hit and hit["role"]!="key" and hit["role"] in PRESS and RISK.search(hit["name"]) and flat(hit["name"]).lower() not in s.allow: s.halt=flat(hit["name"]); s.skipped=[]; return
            f=form(r)
            if hit and hit["role"] in("push button","button","key") and any(p["press"]==[hit["role"],flat(hit["name"])] and p["form"]==f for p in s.trail) and any(slot(*k_,v,s.values) for k_,v in f.items()): s.over=flat(hit["name"]); s.skipped=[]; return          # the same data would be sent a second time
        super().act(k,a,name)
        if hit and hit.get("role") in PRESS+("key",) and not (hit.get("pop") and s.last_field):
            s.trail=[*s.trail,{"press":[hit["role"],flat(hit["name"])],"web":hit.get("web"),"form":form(r),"page":page(r),"there":[[i["role"],flat(i["name"])] for i in r.get("items") or []]}]
            if s.web and hit.get("role")!="menu item": s.rest((page(r),form(r)))
        elif k=="c" and not hit: s.hidden=True                # a place without a name cannot be found again
        s.last_field=bool(hit and hit.get("role")=="combo box")
    last_field=False; covered=""; over=""; values={}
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
        s.reader.still(.15,1.5) if s.reader else None; s.rest()
        super().step()
    def put(s,x,want,again=None):
        """Make a field of a web page hold this value: clear it, type or choose, and look whether it does. Returns what went wrong, or None."""
        d=s.d; role,name=x["role"],called(x,s.look()); now=lambda r:form(r).get((role,name)); r={}
        for n in range(2):
            if n and again: x=again()
            if not x: break
            r=s.look(); x=next((y for y in r.get("items") or [] if y["role"]==role and called(y,r)==name and y.get("web")==x.get("web")),None); p=x and s.aim(x)
            if not p: s.covered=name; return f'The field "{name}" is covered by something on the page.' if x else f'The field "{name}" is not on the screen.'
            d.click(*p); time.sleep(.15)
            if role=="combo box":
                o=next((f[3] for f in s.look().get("form") or [] if (f[0],f[1])==(role,name) and len(f)>3),[]); hit=next((v for v in o if v.lower()==str(want).lower()),None)
                if o and not hit: d.key("Escape"); return f'"{want}" is not one of the choices of "{name}": '+", ".join(o[:25])+"."
                want=hit or want; d.type(str(want)); time.sleep(.15); d.key("Return")
            elif role in("entry","text","spin button","password text"):
                for _ in range(6):
                    z=s.look(); y=next((q for q in z.get("items") or [] if q.get("foc") and q["role"]==role and called(q,z)==name),None)
                    if y: break
                    time.sleep(.08)
                if not y: continue          # the keyboard is not in this field: type nothing
                d.key("ctrl+a"); d.type(want) if want else d.key("Delete")
            for _ in range(10):
                time.sleep(.06); r=s.look()
                if now(r)==want or role=="password text" and len(now(r) or "")==len(want): return          # the page shows dots, so only the length can be checked
        return f'The field "{name}" could not be set to "{want}"; it holds "{"dots" if role=="password text" else now(r)}".'
    def rules(s): return super().rules().replace("t TEXT ","set idN VALUE   give a field, drop-down or checkbox of the list this value, e.g. set id7 Rome or set id9 yes. The harness opens it, clears it, enters the value and checks it; use this for every form instead of c and t\nt TEXT ",1)
    def more(s,l):
        m=re.fullmatch(r"set\s+#?(id\d+)\s*[:=]?\s+(.*)",l) or re.fullmatch(r"s\s+#?(id\d+)\s+(?!(?:id\d+|[A-Z]{1,3}\d+)$)(.+)",l)
        if not m: return super().more(l)
        h=s.ctl and s.ctl.at.get(m[1].upper()); x=h and next((i for i in (s.reader.now or {}).get("items",[]) if i.get("k")==h[2]),None); v=m[2].strip().strip('"')
        if not x or x["role"] not in FIELD: s.fail(f'"{l}" was not carried out: {m[1]} is not a field of the list.'); return True
        want=yes(v) if x["role"] in("check box","switch","radio button") else v
        if want is None: s.fail(f'"{l}" was not carried out: say yes or no for a checkbox.'); return True
        s.acts+=1; s.chain=False; s.before=s.d.grab().tobytes(); r=s.look(); role,name=x["role"],called(x,s.reader.now); v="(hidden)" if role=="password text" else v
        if form(r).get((role,name))!=want:
            bad=s.put(x,want)
            if bad: s.fail(bad); return True
        s.history.append(f'set "{name}" to {v!r}'); return True
    def did_mouse(s,f,what):
        if not what.startswith("scrolled"): s.hidden=True
        return super().did_mouse(f,what)
def steps_of(seen,end,values):
    """The way that was found, without detours and with names in place of the data: which fields must hold what, then what is pressed. Or why it cannot be kept."""
    P=[*seen,{"press":None,"form":form(end),"page":page(end),"there":[]}]; out=[]; first=P[0]["form"] if P else {}
    i=0
    while i+1<len(P):          # a link or tab pressed on the way to another that was there all along
        a,b=P[i],P[i+1]
        if a["press"] and b["press"] and a["press"][0] in("link","page tab") and b["press"] in a["there"] and all(slot(*k,v,values) is None for k,v in b["form"].items()): del P[i]
        elif a["press"]==b["press"] and a["press"] and set(a["form"])==set(b["form"]): del P[i]          # pressed again after a correction
        else: i+=1
    used=set()
    for p in P:
        S={}
        for (role,name),v in p["form"].items():
            k=slot(role,name,v,values)
            if k=="?": return None,f'it is not clear which value the field "{name}" holds'
            if k: S[f"{role}|{name}"]="{"+k+"}"; used.add(k)
        if S and not any(x.get("set")==S for x in out[-2:]): out.append({"set":dict(sorted(S.items()))})
        if p["press"]:
            n=template(p["press"][1],values); used|=set(re.findall(r"\{(\w[\w ]*)\}",n)); out.append({"press":[p["press"][0],n]})
    miss=[k for k in values if k not in used]
    if miss: return None,"not seen in any field: "+", ".join(miss)
    return (out,None) if out else (None,"nothing was pressed or entered")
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
    """A private desktop with one app or web page. It stays open between jobs."""
    hold=None
    def __init__(s,start,book=None,w=1280,h=720,files=(),hold=False):
        """hold: the browser may only read; nothing is sent, saved or changed on the server (see hold.py). It begins open, so that the user can sign in; no job is done before shut()."""
        s.web=isinstance(start,str); cmd=[sys.executable,"-I","-c",STEADY,*CH,"--disable-features=PasswordLeakDetection"]+["about:blank" if hold else start] if s.web else start
        s.d=RealDesk([] if hold else cmd,w,h,[*files,*([("p/Default/Preferences",json.dumps({"credentials_enable_service":False,"profile":{"password_manager_enabled":False,"password_manager_leak_detection":False}}))] if s.web else [])]); s.d.HOLD=.03; s.guard=subprocess.Popen([sys.executable,"-I","-c",GUARD,s.d.tmp,str(s.d.ps[0].pid)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True); s.book=book or Book(); s.L=None; s.busy=threading.Lock(); s.start=start
        try:
            if hold: s.hold=Hold(s.d.tmp); s.d.spawn([c.replace("~",s.d.tmp) for c in s.hold.command(cmd)]); s.hold.begin(s.d.ps[-1])
            s.d.settle(quiet=.8,limit=20); s.loop("").rest(); hold and s.go(start)
        except BaseException: s.close(); raise
    def loop(s,task):
        from controls import Controls
        old=s.L; L=s.L=Loop(s.d,"autocheck4",task); L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.reports=[]; L.trail=[]; L.PACE=.5; L.web=s.web; L.NONCE=random.randrange(256); L.reader=old.reader if old else Controls(s.d); R=L.reader; R.NEW=R.MOUSE=R.HAND=True; R.first=R.last=None; R.pages=R.cells=R.grid=None; R.was={}; R.seen=None; return L
    waiting=None
    def go(s,url):
        """Another page in the same window, or the same one afresh."""
        s.d.key("ctrl+l"); time.sleep(.1); s.d.type("about:blank"); s.d.key("Return"); time.sleep(.4); s.d.key("ctrl+l"); time.sleep(.1); s.d.type(url); s.d.key("Return"); time.sleep(.4); s.waiting=None; s.loop("").rest(None,8)
    def shut(s,url=None):
        """The user has signed in: from here on the browser only reads."""
        s.hold.shut(); s.go(url or s.start)
    def do(s,job,limit=120,calls=25):
        if s.hold and (not s.hold.on or s.hold.dead): raise RuntimeError(s.hold.dead or "The browser can still send. Call shut() first.")
        if s.hold: job={**job,"allow":[]}; s.hold.held=[]
        with s.busy: return s.work(job,limit,calls)
    def work(s,job,limit,calls):
        t=time.time(); V={k:v if isinstance(v,bool) else flat(v) for k,v in (job.get("values") or {}).items()}; key=job.get("skill"); L=s.loop(s.task(job,V)); L.allow={flat(x).lower() for x in job.get("allow") or []}; L.until=t+limit; L.values=V; how="model"; note=""; way=key and s.book.ready(key,V); done=False
        why=None; dead=False; i=0; me=[job["goal"],key,V]; p=s.waiting; s.waiting=None; s.told=[]
        if p and p["job"]==me: L.trail,L.history,L.hidden,i=p["trail"],p["history"],p["hidden"],p["at"]; s.told=[*L.history]; way=way if p["how"]=="program" else None; how=p["how"]          # the same job goes on after the OK
        if way:
            i,why=s.play(way["steps"],V,L,i); how="program"; L.history=[*s.told]; done=why is None; dead=i==-1
            if not done and not L.halt and not dead: how="program, then model"; L.extra=f"\n\nThe program has already carried out the first steps from memory and then stopped: {why} Look at the screen and finish the task from here."
        if not done and not L.halt and not dead: done=s.think(L,calls)
        end=L.rest(); W=page(end); on=[w for w,here in end.get("web") or [] if here]; all_=flat(" ".join(W)); last=next((p["form"] for p in reversed(L.trail) if any(slot(*k,v,V) for k,v in p["form"].items())),form(end)); names=" ".join(p["press"][1] for p in L.trail)
        entered={k:any(slot(r,n,v,{k:V[k]})==k for f in [last,form(end)] for (r,n),v in f.items()) or yes(V[k]) is None and flat(V[k]) in names for k in V}
        p=L.trail[-1] if L.trail else None; dead=dead or bool(s.web and p and p["web"] and p["press"][0] in("push button","button") and p["page"]==W and p["form"]==form(end))
        state="needs your OK" if L.halt else "stuck" if L.covered and not (L.trail and done and p["page"]!=W) else "no reaction" if dead else "stopped" if L.stop else "done" if done else "stuck"; learned=None
        if key and state=="done" and all(entered.values()):
            if way and how!="program": s.book.failed(way)          # the old way no longer leads there, the model found one
            if how=="program": way["bad"]=0; way["last"]=time.time(); s.book.save(); learned="ready"
            elif L.hidden: learned="not kept: a place without a name was clicked"
            else: st,no=steps_of(L.trail,end,V); learned=s.book.learn(key,st,V) if st else "not kept: "+no
        r={"state":state,"by":how,"entered":entered,"steps":[veil(x,V) for x in L.history[-30:]],"title":(end.get("more") or {}).get("title",""),"screen":veil(short(" / ".join(on),1500),V),"expect":{x:bare(x) in bare(all_) for x in job.get("expect") or []},"learned":learned,"calls":len(L.log),"tokens":sum((c["tokens"] or 0)+(c["out"] or 0) for c in L.log),"secs":round(time.time()-t,1)}
        if L.halt: s.waiting={"job":me,"trail":L.trail,"history":L.history,"hidden":L.hidden,"at":i,"how":how}
        if L.halt: r["ask"]=f'The next step is "{L.halt}", which may not be undone. Everything before it is filled in and still open. Ask the user; if they agree, give the same job again with allow=["{L.halt}"].'
        if why and not L.halt: r["program stopped"]=why
        if s.hold: r["held back"]=sorted(set(s.hold.held))          # what the page wanted to change and was not allowed to
        if L.over: r["note"]=f'The hand wanted to press "{L.over}" a second time with the same data; the program did not allow it.'
        if dead: r["why"]=f'"{(p or {"press":["","the last button"]})["press"][1]}" was pressed and the page did not change at all.'
        if state=="stuck": r["why"]=veil((f'"{L.covered}" could not be reached: something on the page covers it. ' if L.covered else "")+short(L.report or note or "no progress",600),V)
        return r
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
            for f,v in (st.get("set") or {}).items():
                role,name=f.split("|",1); k=v[1:-1]; hide=role=="password text"; want=yes(V[k]) if role in("check box","switch") else flat(V[k]); x,r=s.find(role,name,L)
                if not x: return i,f'There is no single field "{name}" on this page.'
                if form(r).get((role,name))==want: continue
                bad=L.put(x,want,lambda:s.find(role,name,L)[0])
                if bad: return i,bad
                s.told.append(f'set "{name}" to {"(hidden)" if hide else repr(want)}')
            if st.get("press"):
                role,name=st["press"][0],fill(st["press"][1],V)
                if role=="key": x=None; r=L.look()
                else:
                    x,r=s.find(role,name,L)
                    if not x: return i,f'There is no single {role} "{name}" on this page.'
                if RISK.search(name) and flat(name).lower() not in L.allow: L.halt=name; return i,"needs an OK"
                L.trail=[*L.trail,{"press":[role,name],"web":s.web,"form":form(r),"page":page(r),"there":[]}]; b=d.grab().tobytes(); w=page(r); p=x and L.aim(x)
                if x and not p: L.trail=L.trail[:-1]; L.covered=name; return i,f'"{name}" is covered by something on the page.'
                d.click(*p) if x else d.key("Return"); s.told.append(f'pressed {role} "{name}"')
                r=L.rest((w,form(r)),4) if s.web else s.d.answers(b,2.5) and L.look()
                if page(r)==w and (s.web or d.grab().tobytes()==b):
                    if role in("push button","button"): return -1,f'"{name}" was pressed and the page did not change.'          # that is the result; pressing again could do it twice
        return len(steps),None
    def stop(s):
        if s.L: s.L.stop=True; s.L.until=0
    def close(s):
        try: s.L and s.L.reader and s.L.reader.close()
        finally: s.hold and s.hold.close(); s.d.close(); s.guard.stdin.close(); s.guard.wait()

