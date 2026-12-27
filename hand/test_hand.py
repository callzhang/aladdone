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
    f=lambda v:lambda L:f"set {nid(L,'User')} {v['user']}\nset {nid(L,'Password')} {v['password']}\nset {nid(L,'Street')} {v['street']}\nset {nid(L,'City')} {v['city']}\nc {nid(L,'Sign me up')}\n"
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
def approval():
    """A form whose labels are only text next to the fields, with tables, a calendar, a search window for people and fields that come later. Rows are learned as one row; nothing is submitted."""
    import time
    from approval import Approval, LIB
    from forms import wrong
    if not (LIB/"antd.min.css").exists(): return "SKIPPED: set APPROVAL_LIB, see approval.py"
    u=lambda n,g,k,w:{"名字":n,"配置":g,"数量":k,"给谁":w}; L_=("设备名称","设备等级","数量","使用人"); T="采购明细"
    def fits(o,kind,name,day,rows,ship,why,old=""): time.sleep(.3); assert not o.log and not (x:=wrong(o.form,o.held(),{"采购类型":kind,"采购名称":name,"期望到货时间":day,T:[dict(zip(L_,r.values())) for r in rows],"运输费用":ship,"采购理由":why,**({"原采购单号":old} if old else {})})),(x,o.log)
    X=lambda kind,name,day,rows,ship,why,**k:{"goal":"填写这张申请，不要提交。","skill":"buy","values":{"类型":kind,"买什么":name,"哪天要":day,"设备":rows,"运费":ship,"原因":why,**k}}
    first=lambda j:lambda L:(lambda n,v:"".join(f"set {n[a]} {b}\n" for a,b in (("采购名称",v["买什么"]),("期望到货时间",v["哪天要"]),(T+" 1 设备名称",v["设备"][0]["名字"]),(T+" 1 设备等级",v["设备"][0]["配置"]),(T+" 1 数量",v["设备"][0]["数量"]),(T+" 1 使用人",v["设备"][0]["给谁"]),("运输费用",v["运费"]),("采购理由",v["原因"]),("采购类型",v["类型"])))+f"c {n['+ 添加']}\nset id3 no\n")(ids(L),j["values"])
    ids=lambda L:{x[1].split('"')[1]:k.lower() for k,x in L.ctl.at.items() if '"' in x[1]}
    second=lambda j:lambda L:(lambda n,r:T+" 2 数量" in n or exec("raise AssertionError(x)",{"x":(L.shown[-1][1],L.reports[-1],[*n])}) or "")(ids(L),0) and (lambda n,r:f"set {n[T+' 2 设备名称']} {r['名字']}\nset {n[T+' 2 设备等级']} {r['配置']}\ns {n[T+' 2 数量']}\nt {r['数量']}\nset {n[T+' 2 使用人']} {r['给谁']}\n")(ids(L),j["values"]["设备"][1])
    a=X("首次采购","测试手机","2027-03-28",[u("屏幕","标准","3","陆一鸣"),u("键盘","标准","5","林若溪")],"120","旧的坏了"); b=X("首次采购","显示器","2027-11-02",[u("支架","高配","3","唐思齐"),u("线缆","标准","8","陆一鸣然")],"77","新人入职")
    c=X("首次采购","服务器","2027-06-30",[u("机箱","高配","2","周明远"),u("硬盘","标准","2","周明远"),u("内存","高配","9","许安澜")],"900","扩容"); e=X("追加采购","交换机","2027-01-09",[u("光模块","高配","4","顾清和")],"15","第二批",旧单号="5521"); B_=new()
    def on(look,f):
        t=At.__new__(At); t.o=Approval(look=look); t.h=None
        try: t.h=Hand(t.o.url,B_); return f(t)
        finally: t.h and t.h.close(); t.o.close()
    def one(t):
        r=t.do(a,first(a),second(a)); assert r["state"]=="done" and all(r["entered"].values()) and r["learned"]=="trial",(r,t.h.L.reports); fits(t.o,*a["values"].values()); assert r["fields"]["设备 2 给谁"]==T+" 2 使用人",r
    def wrongs(t):
        r=t.do({"goal":"提交","values":{}},lambda L:f"c {nid(L,'提 交')}\n"); assert r["state"]=="needs your OK" and not t.o.log,r
        r=t.do({"goal":"改使用人","values":{"谁":"陆一"}},lambda L:f"set {nid(L,T+' 1 使用人')} 陆一\n"); assert "not one of the choices" in str(t.h.L.reports) and not r["entered"]["谁"] and t.o.held()[T][0]["使用人"] in("",None),(r,t.h.L.reports)
    ex=ThreadPoolExecutor(3); w=ex.submit(on,1,wrongs); on(1,one)
    def two(t): r=t.do(b,first(b),second(b)); assert r["learned"]=="ready",(r,B_.all); fits(t.o,*b["values"].values()); w=json.dumps(B_.all,ensure_ascii=False); assert "设备 # 给谁" in w and "唐思齐" not in w,w
    on(1,two)
    def three(t): r=t.do(c); assert r["by"]=="program" and r["calls"]==0 and r["state"]=="done",r; fits(t.o,*c["values"].values())
    def four(t): r=t.do(e,lambda L:f"set {nid(L,'原采购单号')} 5521\n"); assert r["by"]=="program, then model" and r["calls"]<4 and r["state"]=="done" and B_.all["buy"][0]["bad"]==0,(r,t.h.L.reports); fits(t.o,*[*e["values"].values()][:6],"5521")
    [x.result() for x in (ex.submit(on,2,three),ex.submit(on,2,four),w)]
ALL=[approval,held,learns,once,faults,asks,lent,covered,left]
def run(f):
    try: return f.__name__,"ok",f()
    except Exception: return f.__name__,"FAILED",traceback.format_exc()[-2600:]
if __name__=="__main__":
    with ThreadPoolExecutor(4) as ex: R=list(ex.map(run,[f for f in ALL if not sys.argv[1:] or f.__name__ in sys.argv[1:]]))
    for n,s,x in R: print("==",n,s,x or "")
    bad=any(s!="ok" for _,s,_ in R); print("SOME FAILED" if bad else "all checks passed"); sys.exit(bad)
