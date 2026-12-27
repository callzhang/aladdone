"""Checks for the hand (no GPU): scripted replies on the practice site. Run: python test_hand.py [name ...]"""
import json, os, re, sys, tempfile, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hand import Hand, Book, Loop, steps_of
from office import Office
NAMES=("customer","item","quantity","delivery date","express delivery","note")
A=dict(zip(NAMES,("Alder & Finch","Office chair","3","2027-03-04","yes","ring twice"))); B=dict(zip(NAMES,("Elmstead Labs","Whiteboard","12","2027-04-15","no","leave at gate"))); C=dict(zip(NAMES,("Foxglove Print","Desk lamp","7","2027-05-06","yes","fragile")))
job=lambda v,**k:{"goal":"Create a new order with the values below and save it.","values":v,"skill":"create order",**k}
nid=lambda L,s: next(k for k,v in L.ctl.at.items() if s in v[1]).lower()
def say(*R):
    """These replies in place of the model."""
    it=iter(R)
    def ask(L,pic,note): L.log.append({"tokens":1,"out":0}); r=next(it,"w\n"); yield r(L) if callable(r) else r
    return ask
def fields(v,old="Customer",date="Delivery date"): return lambda L:"".join(f"set {nid(L,n)} {v[k]}\n" for k,n in (("customer",f'drop-down "{old}'),("item",'drop-down "Item'),("quantity","Quantity"),("delivery date",date),("express delivery","Express"),("note","Note for")))
go=lambda L:f"c {nid(L,'link \"New order\"')}\n"; save=lambda L:f"c {nid(L,'button \"Save order\"')}\n"
class At:
    def __init__(s,book,look=1,bug=None): s.o=Office(bug,look=look); s.h=Hand(s.o.url,book)
    def __enter__(s): return s
    def __exit__(s,*a): s.h.close(); s.o.close()
    def do(s,j,*R): Loop.ask=None; s.h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,f=say(*R):f(l,p,n)) or l}); return s.h.do(j)
def new(): return Book(Path(tempfile.mkdtemp(prefix="hand-"))/"b.json")
def right(o,v,n=-1): x=o.state()["orders"][n]; return (x["customer"],x["item"],str(x["quantity"]),x["delivery"],"yes" if x["express"] else "no",x["note"])==tuple(v[k] for k in NAMES)
def learns():
    """Twice the same way, with a detour the second time; then the program does it alone, also on a redesigned page only as far as it can."""
    b=new()
    with At(b) as t: r=t.do(job(A,expect=["Total: 432.00 EUR"]),go,fields(A),save); assert r["state"]=="done" and all(r["entered"].values()) and r["learned"]=="trial" and r["expect"]=={"Total: 432.00 EUR":True} and right(t.o,A),r
    with At(b) as t: r=t.do(job(B),lambda L:f"c {nid(L,'link \"Customers\"')}\n",go,save,fields(B),"scroll down 10\n",save); assert r["learned"]=="ready" and right(t.o,B),(r,b.all)
    with At(b) as t:
        r=t.do(job(C)); assert r["by"]=="program" and r["calls"]==0 and r["state"]=="done" and right(t.o,C),r; r=t.do(job(A)); assert r["by"]=="program" and right(t.o,A) and len(t.o.orders)==8,r
    w=json.dumps(b.all); assert not any(str(v) in w for v in ("Alder","Whiteboard","ring twice","2027-03-04")),w
    with At(b,look=2) as t: r=t.do(job(C),fields(C,"Client","Deliver on"),lambda L:f"c {nid(L,'button \"Create order\"')}\n"); assert r["by"]=="program, then model" and right(t.o,C) and b.all["create order"][0]["bad"]==1 and r["learned"]=="trial",(r,b.all)
    with At(b,look=2) as t: r=t.do(job(A),fields(A,"Client","Deliver on"),lambda L:f"c {nid(L,'button \"Create order\"')}\n"); assert r["by"]=="program, then model" and right(t.o,A) and r["learned"]=="ready",(r,b.all)
    with At(b,look=2) as t: r=t.do(job(B)); assert r["by"]=="program" and r["calls"]==0 and right(t.o,B),(r,b.all)
def faults():
    """What the hand did and what the site did are told apart."""
    b=new(); b.learn("create order",[{"press":["link","New order"]},{"set":{"combo box|Customer":"{customer}","combo box|Item":"{item}","entry|Quantity":"{quantity}","entry|Delivery date (YYYY-MM-DD)":"{delivery date}","check box|Express delivery (15.00 EUR)":"{express delivery}","entry|Note for the warehouse":"{note}"}},{"press":["push button","Save order"]}],A,True)
    with At(b,bug="dead") as t: r=t.do(job(A)); assert r["state"]=="no reaction" and r["calls"]==0 and all(r["entered"].values()) and len(t.o.orders)==6,r
    with At(b,bug="lost") as t: r=t.do(job(A,expect=["Note: ring twice","Total: 432.00 EUR"])); assert r["state"]=="done" and r["expect"]=={"Note: ring twice":False,"Total: 432.00 EUR":True} and all(r["entered"].values()),r
    with At(new()) as t: r=t.do(job(A),go,lambda L:fields({**A,"quantity":"4"})(L),save); assert not r["entered"]["quantity"] and r["entered"]["note"] and r["learned"] is None,r
    with At(new()) as t: r=t.do(job(A),go,lambda L:f"set {nid(L,'Item')} Sofa\n"); assert "not one of the choices" in t.h.L.reports[-1]+str(t.h.L.reports) and r["state"]=="stuck" or r["learned"] is None,r
def once():
    """The same data are never sent twice; after a correction the button may be pressed again. Choices of an open list can be clicked."""
    with At(new(),bug="date") as t: r=t.do(job(A),go,fields(A),save,go,fields(A),save); assert r["state"]=="done" and "second time" in r["note"] and len(t.o.orders)==7 and all(r["entered"].values()),r
    with At(new()) as t: r=t.do(job(A),go,lambda L:fields({**A,"delivery date":"4 March"})(L),save,"scroll up 20\n",fields(A),"scroll down 20\n",save); assert r["state"]=="done" and "note" not in r and len(t.o.orders)==7 and right(t.o,A),r
    with At(new()) as t: r=t.do(job(A),go,lambda L:f"c {nid(L,'drop-down \"Customer')}\n",lambda L:f"c {nid(L,'Alder & Finch')}\n",lambda L:"".join(l+"\n" for l in fields(A)(L).splitlines()[1:]),save); assert r["state"]=="done" and right(t.o,A),r
def asks():
    """A step that cannot be undone waits for an OK, by mouse, by keyboard and from memory."""
    v={"what for":"Train to Turin","amount":"62.50","category":"Travel"}; j=lambda **k:{"goal":"Hand in this expense.","values":v,"skill":"expense",**k}; f=lambda L:"".join(f"set {nid(L,n)} {v[k]}\n" for k,n in (("what for","What for"),("amount","Amount"),("category","Category"))); x=lambda L:f"c {nid(L,'link \"Expenses\"')}\n"; b=new()
    with At(b) as t:
        r=t.do(j(),x,f,lambda L:f"c {nid(L,'Submit expense')}\n"); assert r["state"]=="needs your OK" and "Submit expense" in r["ask"] and not t.o.expenses,r
        r=t.do(j(),lambda L:f"c {nid(L,'Amount')}\nk Return\n"); assert r["state"]=="needs your OK" and not t.o.expenses,r
        r=t.do(j(allow=["Submit expense"]),lambda L:f"c {nid(L,'Submit expense')}\n"); assert r["state"]=="done" and len(t.o.expenses)==1 and r["learned"]=="trial" and b.all["expense"][0]["steps"][0]=={"press":["link","Expenses"]},(r,b.all)
    b.learn("expense",[{"press":["link","Expenses"]},{"set":{"entry|What for":"{what for}","entry|Amount in EUR":"{amount}","combo box|Category":"{category}"}},{"press":["push button","Submit expense"]}],v,True)
    with At(b) as t:
        r=t.do(j()); assert r["state"]=="needs your OK" and not t.o.expenses and all(r["entered"].values()),r; r=t.do(j(allow=["Submit expense"])); assert r["state"]=="done" and r["by"]=="program" and r["calls"]==0 and len(t.o.expenses)==1,r
        r=t.do({"goal":"Delete order O-2103.","values":{"order":"O-2103"}},lambda L:f"c {nid(L,'link \"Orders\"')}\n",lambda L:f"c {nid(L,'Open O-2103')}\n",lambda L:f"c {nid(L,'Delete order')}\n"); assert r["state"]=="needs your OK" and len(t.o.orders)==6,r
def lent():
    """The connector, as a conversation would use it: known jobs, a job from memory, the same page afresh, forgetting."""
    import anyio; from mcp import ClientSession, StdioServerParameters; from mcp.client.stdio import stdio_client
    b=new(); b.learn("create order",[{"press":["link","New order"]},{"set":{"combo box|Customer":"{customer}","combo box|Item":"{item}","entry|Quantity":"{quantity}","entry|Delivery date (YYYY-MM-DD)":"{delivery date}","check box|Express delivery (15.00 EUR)":"{express delivery}","entry|Note for the warehouse":"{note}"}},{"press":["push button","Save order"]}],A,True); o=Office()
    async def talk():
        async with stdio_client(StdioServerParameters(command=sys.executable,args=["-B",str(Path(__file__).parent/"server.py")],env={**os.environ,"HAND_BOOK":str(b.path)})) as (r,w):
            async with ClientSession(r,w) as c:
                await c.initialize(); q=lambda n,**a:c.call_tool(n,a); text=lambda x:x.content[0].text
                assert "create order" in text(await q("hand_skills")); assert "Only http" in text(await q("hand_do",goal="x",url="file:///etc/passwd"))
                for v in (A,C):
                    x=json.loads(text(await q("hand_do",goal="Create this order.",values=v,url=o.url,skill="create order",expect=["was saved."]))); assert x["by"]=="program" and x["expect"]=={"was saved.":True},x
                assert text(await q("hand_confirm",skill="create order",good=False))=="forgotten" and text(await q("hand_skills"))=="[]"; await q("hand_close")
    try: anyio.run(talk); assert right(o,A,-2) and right(o,C),o.orders
    finally: o.close()
def covered():
    """A bar over the button, a password, two fields without names; and a page where nothing can be reached is not called faulty."""
    p=(Path(__file__).parent/"cover.html").as_uri(); V=[{"user":"ada","password":"blue42","street":"1 Elm Road","city":"Porto"},{"user":"bo","password":"green777","street":"2 Oak Road","city":"Oslo"},{"user":"cy","password":"red1","street":"3 Fir Road","city":"Ghent"}]; b=new()
    f=lambda v:lambda L:(lambda E:f"set {nid(L,'User')} {v['user']}\nset {nid(L,'Password')} {v['password']}\nset {E[0]} {v['street']}\nset {E[1]} {v['city']}\nc {nid(L,'Sign me up')}\n")([k.lower() for k,x in L.ctl.at.items() if x[1] in('field ""',)][-2:])
    for i,v in enumerate(V):
        h=Hand(p,b)
        try:
            if i<2: h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,g=say(f(v)):g(l,p,n)) or l})
            r=h.do({"goal":"Sign up with these values.","values":v,"skill":"sign up","expect":[f"Welcome {v['user']}, {len(v['password'])} letters, {v['street']} / {v['city']}"]}); assert r["state"]=="done" and all(r["expect"].values()) and all(r["entered"].values()),(i,r,b.all)
            assert r["learned"]==("trial","ready","ready")[i] and v["password"] not in json.dumps([r,b.all]) and (i<2 or r["by"]=="program" and r["calls"]==0),(i,r,b.all)
        finally: h.close()
    h=Hand(p,new())          # typed instead of set, and sent off with the keyboard
    try: h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,g=say(lambda L:f"c {nid(L,'Password')}\nt blue42\n","w\n","w\n"):g(l,p,n)) or l}); r=h.do({"goal":"Enter the password.","values":{"password":"blue42"}}); assert r["entered"]=={"password":True} and "blue42" not in json.dumps(r) and any("hidden" in x for x in r["steps"]),r
    finally: h.close()
    h=Hand(p+"?1",b)
    try: h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,g=say(lambda L:f"c {nid(L,'Sign me up')}\n","w\n","w\n"):g(l,p,n)) or l}); r=h.do({"goal":"Sign up with these values.","values":V[0],"skill":"sign up"}); assert r["state"]=="stuck" and "cover" in r["why"],r
    finally: h.close()
def left():
    """Nothing stays behind when the program that holds the hand is killed."""
    import signal, subprocess, time
    p=subprocess.Popen([sys.executable,"-B","-c","import sys,time; sys.path.insert(0,sys.argv[1]); from hand import *; h=Hand((Path(sys.argv[1])/'cover.html').as_uri()); print(h.d.tmp,h.d.ps[0].pid,flush=True); time.sleep(60)",str(Path(__file__).parent)],stdout=subprocess.PIPE,text=True); home,x=p.stdout.readline().split(); assert Path(home).exists() and Path("/proc",x).exists(); p.send_signal(signal.SIGKILL); p.wait()
    for _ in range(60):
        if not Path(home).exists() and not Path("/proc",x).exists(): break
        time.sleep(.2)
    def of(q):
        try: return f"HOME={home}".encode() in (q/"environ").read_bytes()
        except OSError: return False
    assert not Path(home).exists() and not Path("/proc",x).exists() and not [q for q in Path("/proc").iterdir() if q.name.isdigit() and of(q)]
def held():
    """Only reading: the page works, but no button changes anything on the server, whatever is allowed; new windows and frames neither; the browser goes when its guard does."""
    import time
    from hold import may
    U="https://x.y/app/web/query/"; assert may("GET",U+"form/getBizForm.json") and may("POST",U+"process/listAll.json") and may("GET","https://g.z/a/app.min.js") and not any(may(m,U+p) for m,p in (("GET","process/startInstance.json"),("POST","process/startInstance.json"),("POST","form/saveDraft.json"),("POST",""),("PUT","form/getX"),("POST","rpc"),("GET","deleteDraft"),("POST","../query"),("DELETE","form/listX")))
    o=Office(); h=Hand(o.url,new(),hold=True); t=At.__new__(At); t.o,t.h=o,h
    try:
        try: t.do(job(A),"w\n"); assert 0
        except RuntimeError as e: assert "shut" in str(e)
        h.shut(); r=t.do(job(A,allow=["Save order"]),go,fields(A),save); assert len(o.orders)==6 and not o.log and r["held back"]==[f"POST {o.url[7:-1]}/order"] and all(r["entered"].values()),(r,o.log)
        x="javascript:void(0)"; p=o.url+"#new"; js=lambda c:h.hold.ask("Runtime.evaluate",next(k for k,v in h.hold.sessions.items() if v=="page"),expression=c,returnByValue=True)["result"]["result"].get("value")
        js("navigator.sendBeacon('/order',JSON.stringify({a:1}));let f=document.createElement('form');f.method='POST';f.action='/order';f.target='_blank';document.body.append(f);f.submit();let i=document.createElement('iframe');i.srcdoc=\"<script>fetch('/order',{method:'POST',body:'{}'})<\\/script>\";document.body.append(i);new Worker(URL.createObjectURL(new Blob([\"fetch('\"+location.origin+\"/order',{method:'POST',body:'{}'})\"])));1")
        assert js("try{new WebSocket('ws://127.0.0.1:1');'open'}catch(e){e.message}")=="held"; time.sleep(2); assert not o.log and len(h.hold.held)>=4,(o.log,h.hold.held)
        c=h.d.ps[-1]; h.hold.got=lambda m:1/0; js_=h.hold.send("Target.getTargets"); c.wait(5); assert h.hold.dead
    finally: h.close(); o.close()
ALL=[held,learns,once,faults,asks,lent,covered,left]
def run(f):
    try: return f.__name__,"ok",f()
    except Exception: return f.__name__,"FAILED",traceback.format_exc()[-2600:]
if __name__=="__main__":
    with ThreadPoolExecutor(4) as ex: R=list(ex.map(run,[f for f in ALL if not sys.argv[1:] or f.__name__ in sys.argv[1:]]))
    for n,s,x in R: print("==",n,s,x or "")
    bad=any(s!="ok" for _,s,_ in R); print("SOME FAILED" if bad else "all checks passed"); sys.exit(bad)
