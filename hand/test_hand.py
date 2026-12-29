"""Checks for the hand (no GPU): scripted replies on the practice site. Run: python test_hand.py [name ...]
TEST_BROWSER=FOLDER runs them in the browser that is open with this folder of user data, in place of private ones; see live.py."""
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
    open_=lambda L:f"c {nid(L,'Alder & Finch')}\n" if not Hand.live else (lambda n:f"set {n} Alder & Finch\n")(nid(L,'drop-down "Customer'))          # in the user's browser the list is not opened, the model is told to set it
    with At(new()) as t: r=t.do(job(A),go,lambda L:f"c {nid(L,'drop-down \"Customer')}\n",open_,lambda L:"".join(l+"\n" for l in fields(A)(L).splitlines()[1:]),save); assert r["state"]=="done" and right(t.o,A),r
def asks():
    """A step that cannot be undone waits for an OK, by mouse, by keyboard and from memory."""
    v={"what for":"Train to Turin","amount":"62.50","category":"Travel"}; j=lambda **k:{"goal":"Hand in this expense.","values":v,"skill":"expense",**k}; f=lambda L:"".join(f"set {nid(L,n)} {v[k]}\n" for k,n in (("what for","What for"),("amount","Amount"),("category","Category"))); x=lambda L:f"c {nid(L,'link \"Expenses\"')}\n"; b=new()
    with At(b) as t:
        r=t.do(j(),x,f,lambda L:f"c {nid(L,'Submit expense')}\n"); assert r["state"]=="needs your OK" and "Submit expense" in r["ask"] and not t.o.expenses,r
        r=t.do(j(),lambda L:f"c {nid(L,'Amount')}\nk Return\n"); assert r["state"]=="needs your OK" and not t.o.expenses,r
        for way in ("o {}","a {}"): r=t.do(j(),lambda L:way.format(nid(L,"Submit expense"))+"\n"); assert r["state"]=="needs your OK" and not t.o.expenses,(way,r)          # a double click, a click with ctrl
        r=t.do(j(),lambda L:f"c {nid(L,'Amount')}\nk ctrl+Return\n"); assert r["state"]=="needs your OK" and not t.o.expenses,r
        r=t.do(j(allow=["Submit expense"]),lambda L:f"c {nid(L,'Submit expense')}\n"); assert r["state"]=="done" and len(t.o.expenses)==1 and r["learned"]=="trial" and b.all["expense"][0]["steps"][0]=={"press":["link","Expenses"]},(r,b.all)
    b.learn("expense",[{"press":["link","Expenses"]},{"set":{"entry|What for":"{what for}","entry|Amount in EUR":"{amount}","combo box|Category":"{category}"}},{"press":["push button","Submit expense"]}],v,True)
    with At(b) as t:
        r=t.do(j()); assert r["state"]=="needs your OK" and not t.o.expenses and all(r["entered"].values()),r; r=t.do(j(allow=["Submit expense"])); assert r["state"]=="done" and r["by"]=="program" and r["calls"]==0 and len(t.o.expenses)==1,r
        r=t.do({"goal":"Delete order O-2103.","values":{"order":"O-2103"}},lambda L:f"c {nid(L,'link \"Orders\"')}\n",lambda L:f"c {nid(L,'Open O-2103')}\n",lambda L:f"c {nid(L,'Delete order')}\n"); assert r["state"]=="needs your OK" and len(t.o.orders)==6,r
    with At(new()) as t:
        r=t.do(j(),x,f,"w\n")
        for way in ("c {0} {1}","o {0} {1}","o {2}","c {2}"):          # the page does not say what is where: nothing is pressed
            def deaf(L): i=nid(L,"Submit expense"); q=L.ctl.at[i.upper()][0]; L.look=lambda:{}; return way.format(round(q[0]),round(q[1]),i)+"\n"
            r=t.do(j(),deaf,"w\n","w\n","w\n"); assert not t.o.expenses,(way,r)
def lent():
    """The connector, as a conversation would use it: known jobs, a job from memory, the same page afresh, forgetting."""
    import anyio; from mcp import ClientSession, StdioServerParameters; from mcp.client.stdio import stdio_client
    b=new(); b.learn("create order",[{"press":["link","New order"]},{"set":{"combo box|Customer":"{customer}","combo box|Item":"{item}","entry|Quantity":"{quantity}","entry|Delivery date (YYYY-MM-DD)":"{delivery date}","check box|Express delivery (15.00 EUR)":"{express delivery}","entry|Note for the warehouse":"{note}"}},{"press":["push button","Save order"]}],A,True); o=Office()
    async def talk():
        async with stdio_client(StdioServerParameters(command=sys.executable,args=["-B",str(Path(__file__).parent/"server.py")],env={**os.environ,"HAND_BOOK":str(b.path),"ALADDONE_BROWSER":Hand.live or "private"})) as (r,w):
            async with ClientSession(r,w) as c:
                await c.initialize(); q=lambda n,**a:c.call_tool(n,a); text=lambda x:x.content[0].text
                assert "create order" in text(await q("skills")); assert "Only http" in text(await q("do",goal="x",url="file:///etc/passwd")); assert "Nothing was done" in text(await q("do",goal="fill it in",url=o.url,fill_only=True))
                await q("look",url=o.url+"#new"); assert "Nothing was done" in text(await q("do",goal="fill it in")); assert "must be an object" in text(await q("do",goal="fill",values='{"a":"b"} and more')); x=json.loads(text(await q("do",goal="fill",values='{"Note for the warehouse":"n"}\n}'))); assert x["by"]=="program" and x["entered"]=="1 of 1",x
                x=json.loads(text(await q("do",goal="fill",values={"Quantity":"7"},url=o.url+"#new"))); assert [v for k,v in x.items() if k.startswith("the page was loaded afresh")]==[["Note for the warehouse"]],x
                for v in (A,C):
                    x=json.loads(text(await q("do",goal="Create this order.",values=v,url=o.url,skill="create order",expect=["was saved."]))); assert x["by"]=="program" and x["expect"]=={"was saved.":True},x
                assert text(await q("confirm",skill="create order",good=False))=="forgotten" and text(await q("skills"))=="[]"; await q("close")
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
def reads():
    """What a form asks for is read without the model; values called like its fields are entered without it too, also in rows and in fields that only come after a choice; what stays empty is named."""
    import time
    from approval import Approval, LIB
    from forms import wrong
    if not (LIB/"antd.min.css").exists(): return "SKIPPED: set APPROVAL_LIB, see approval.py"
    def no(L,pic,note): raise AssertionError("the model was asked"); yield
    def on(look,b,f):
        o=Approval(look=look); h=None
        try: h=Hand(o.url,b); h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n:no(l,p,n)) or l}); f(h,o)
        finally: h and h.close(); o.close()
    V={"采购类型":"追加采购","原采购单号":"5521","采购名称":"交换机","期望到货时间":"2027-01-09","采购明细":[{"设备名称":"光模块","设备等级":"高配","数量":"4","使用人":"陆一鸣"},{"设备名称":"网线","设备等级":"标准","数量":"15","使用人":"陆一鸣然"}],"采购理由":"第二批"}; B_=new()
    def one(h,o):
        v=h.view(); F={f["name"]:f for f in v["fields"]}; T={f["name"]:f for f in v["tables"]["采购明细"]}
        assert F["采购类型"]["choices"]==["首次采购","追加采购"] and F["期望到货时间"]["kind"]=="date" and F["采购名称"]["required"] and "required" not in F["备注"] and "采购总金额" not in F,v
        assert T["设备等级"]["choices"]==["标准","高配"] and T["使用人"]["kind"]=="search" and T["数量"]["required"] and "小计（元）" not in T and "only in some cases" not in v,v; time.sleep(.3); assert not any(x for x in o.held().values() if isinstance(x,str) and x!="0"),o.held()
        r=h.do({"goal":"填好，不要提交。","values":V,"fill_only":True,"sources":["采购规定.md","纪要-甲.md"]}); time.sleep(.3); assert r["by"]=="program" and r["state"]=="done" and all(r["entered"].values()) and r["empty"]==["运输费用 (required)","备注"],r; assert not o.log and not wrong(o.form,o.held(),V),(wrong(o.form,o.held(),V),o.log)
        r=h.do({"goal":"补填","values":{"运输费用":"70"},"fill_only":True}); time.sleep(.3); assert r["by"]=="program" and r["empty"]==["备注"] and not wrong(o.form,o.held(),{**V,"运输费用":"70"}),r
        r=h.do({"goal":"补填","values":{"名字":"甲","备注":"急"},"fill_only":True}); assert r["state"]=="stuck" and "called: 名字." in r["why"] and "采购明细 # 数量" in r["why"] and r["entered"]=={"名字":False,"备注":True},r
        r=h.do({"goal":"补填","values":{"采购总金额":"9"},"fill_only":True}); assert r["state"]=="stuck" and "leave out: 采购总金额" in r["why"] and "No field" not in r["why"],r
        for a,b in (("首次采购","高配"),("追加采购","标准")):          # what was chosen can be chosen anew: the value a list shows lies over the list
            r=h.do({"goal":"改","values":{"采购类型":a,"采购明细":[{"设备等级":b}]},"fill_only":True}); time.sleep(.3); g=o.held(); assert r["state"]=="done" and r["by"]=="program" and (g["采购类型"],g["采购明细"][0]["设备等级"])==(a,b),(r,g)
        assert {"采购名称","采购明细 2 数量"}<={*h.holds()} and not {"运输费","采购总金额"}&{*h.holds()},h.holds()
        v=h.view(); assert next(f for f in v["fields"] if f["name"]=="采购名称")["holds now"]=="交换机" and o.held()["采购名称"]=="交换机",v
        h.go(o.url); h.do({"goal":"填","values":{"采购名称":"乙"},"fill_only":True,"sources":["采购规定.md","纪要-乙.md"]}); C=json.loads(b.read_text()) if (b:=h.book.path.with_name("forms.json")).exists() else 0
        for c in C: c.pop("last")
        b.write_text(json.dumps(C)); h.do({"goal":"填","values":{"采购理由":"丙"},"fill_only":True,"sources":["纪要-乙.md","纪要-丙.md"]}); assert json.loads(b.read_text())[0]["last"]==["纪要-丙.md"]; b.write_text(json.dumps([{**c,"last":["纪要-乙.md"]} for c in json.loads(b.read_text())]))
    def two(h,o):
        h.opened=lambda *a:1/0; v=h.view(); assert [*[x for k,x in v.items() if k.startswith("filled in from")][0].values()]==[["采购规定.md"],["纪要-乙.md"]],v; assert v["only in some cases"]==["原采购单号"] and next(f for f in v["fields"] if f["name"]=="采购类型")["choices"]==["首次采购","追加采购"],v
    on(1,B_,one); on(2,B_,two)
def judge():
    """The judge of talk.py: rows in any order, facts in free text, nothing that was not asked for; and a table that came as text."""
    from approval import SAMPLE
    from hand import spread
    from talk import wrong, find
    W={"采购名称":"甲","采购理由":{"has":["减少人工复核"]},"备注":{"any":1},"采购明细":[{"设备名称":{"has":["平板"]},"数量":"3"},{"设备名称":{"has":["屏幕"]},"数量":"5"}]}
    H={"采购名称":"甲","采购理由":"为了减少人工复核。","备注":"x","采购明细":[{"设备名称":"屏幕","数量":"5","小计（元）":"9"},{"设备名称":"平板电脑","数量":"3"}],"采购总金额":"9"}
    assert wrong(SAMPLE,H,W)==[]; assert len(wrong(SAMPLE,{**H,"运输费用":"20"},W))==1 and len(wrong(SAMPLE,{**H,"采购理由":"省事"},W))==1 and len(wrong(SAMPLE,{**H,"采购明细":H["采购明细"][:1]},W))==1 and len(wrong(SAMPLE,{**H,"采购明细":[{**H["采购明细"][0],"数量":"6"},H["采购明细"][1]]},W))==1
    assert spread({"a":'[{"b":1},{"b":2}]',"c":["x","y"]})=={"a 1 b":"1","a 2 b":"2","c":"x, y"}; assert find({"甲.md":"运费 20 元","乙.md":"无"},"运费").startswith("甲.md"); x=find({f"纪要-{i}.md":"运费" for i in range(12)},"运费"); assert all(f"纪要-{i}.md" in x for i in range(12)) and "另外 4 个" in x,x
def notes():
    """What the user said is kept with the form: found again by another conversation and after the form was redesigned, changed and taken back only by its number, not mixed up with another form. Names of files are kept, words with data are not."""
    from hand import source
    f=new().path; o=Office(); q=Office(); X=[]
    assert [source(x) for x in ("采购规定.md","补充-甲-2027-01-11.md（供应商定青石数码）","用户电话确认：远桥商贸运费 380 元","笔记","https://wiki.example.org/a?x=1","报价 v1.2 版","台账.csv, 第 3 行")]==["采购规定.md","补充-甲-2027-01-11.md",None,None,"https://wiki.example.org/a",None,"台账.csv"]
    def on(url,g):
        h=Hand(url,Book(f)); X.append(h)
        try: return g(h)
        finally: h.close()
    T=lambda r:[x["text"] for x in r["notes"]]; get=lambda h:[x["text"] for k,v in h.view().items() if k.startswith("what the user said") for x in v]
    def one(h):
        assert not h.note("a rule")["kept"] and not h.noted(),"no form is open"; h.go(o.url+"#new"); assert not get(h); assert T(h.note("Put the name of the supplier into the note."))==["Put the name of the supplier into the note."]; assert h.note("put the name of the  supplier into the note.")["why"]=="It was noted already."
        r=h.note("Put the date of the talk into the note instead."); assert not r["kept"] and len(r["notes"])==1 and "replaces" in r["why"],r; i=r["notes"][0]["id"]; assert not h.note("x",[i+7])["kept"]
        r=h.note("Put the date of the talk into the note.",[i]); assert r["kept"] and T(r)==["Put the date of the talk into the note."],r; assert json.loads(f.with_name("notes.json").read_text())[0]["before"]==["Put the name of the supplier into the note."]
        assert len(T(h.note("Never tick express.",[])))==2; assert len(T(h.note("Write amounts without a comma.",[],True)))==3
    def two(h):
        assert get(h)==["Write amounts without a comma."],h.view(); h.go(o.url+"#new"); assert len(get(h))==3; i=next(x["id"] for x in h.noted() if "express" in x["text"]); assert len(T(h.note("",[i])))==2 and not h.note("",[i])["kept"]
    on(o.url+"#customers",one); on(q.url+"#expenses",two)
    b,c=Book(f),Book(f); s=[{"press":["link","A"]}]; b.learn("a",s,{}); assert not c.all; c.fresh(); c.learn("b",s,{}); b.fresh(); assert {*b.all}=={"a","b"}
    o.close(); q.close()
def corrects():
    """The user says it was wrong. A value that belongs into another field: the old way is dropped and the new one holds at once. A wrong value or an empty field: the next look warns. Data are not kept."""
    import time
    from approval import Approval, LIB
    if not (LIB/"antd.min.css").exists(): return "SKIPPED: set APPROVAL_LIB, see approval.py"
    b=new()
    def on(g):
        o=Approval(); h=None
        try: h=Hand(o.url,b); return g(h,o)
        finally: h and h.close(); o.close()
    def job(h,v,*R):
        h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,g=say(*R):g(l,p,n)) or l}); return h.do({"goal":"填好，不要提交。","skill":"buy","values":{"说明":v,"买什么":"屏幕"}})
    bad=lambda v:lambda L:f"set {nid(L,'采购理由')} {v}\nset {nid(L,'采购名称')} 屏幕\n"
    for v in ("先到先用","分两次送"):
        r=on(lambda h,o:job(h,v,bad(v))); assert r["state"]=="done",r
    assert r["learned"]=="ready" and b.all["buy"][0]["sure"]["entry|采购理由"]==2,b.all          # twice into the wrong field: the program takes it for right
    def three(h,o):
        r=job(h,"周五前送"); time.sleep(.3); assert r["by"]=="program" and o.held()["采购理由"]=="周五前送",r
        r=h.do({"goal":"改正","skill":"buy","values":{"采购理由":"","备注":"周五前送"},"corrects":True}); time.sleep(.3); assert r["by"]=="program" and r["state"]=="done" and all(r["entered"].values()) and (o.held()["采购理由"],o.held()["备注"])==("","周五前送"),(r,o.held())
        assert r["learned from the correction"]==[{"value":"说明","belongs into":"备注","not into":"采购理由"}],r
        r=h.do({"goal":"改正","values":{"采购名称":"大屏幕","运输费用":"0"},"corrects":"the full name is needed"}); assert r["learned from the correction"]==[{"wrong value in":"采购名称"},{"left empty":"运输费用"}],r
        h.do({"goal":"填","values":{"备注":"送到后先放前台，别送上楼","采购理由":"旧的坏了"},"fill_only":True}); r=h.do({"goal":"改正","values":{"备注":"青石数码","采购理由":"旧的坏了。东西送到后先放前台"},"corrects":"delivery"}); assert r["learned from the correction"]==[{"part of it belongs into":"采购理由","not into":"备注"}],r
        r=h.do({"goal":"改","values":{"采购名称":"小屏幕"},"fill_only":True}); assert "learned from the correction" not in r,r
    on(three)
    def four(h,o):
        r=job(h,"放前台"); time.sleep(.3); assert r["by"]=="program" and r["state"]=="done" and (o.held().get("采购理由") or "",o.held()["备注"])==("","放前台"),(r,o.held()); C=next(v for k,v in h.view().items() if k.startswith("the user corrected")); assert len(C)==4 and C[0]["belongs into"]=="备注" and C[1]["what"]==["the full name is needed"],C
    on(four); t=b.path.read_text()+b.path.with_name("forms.json").read_text(); assert not any(x in t for x in ("周五前送","大屏幕","放前台","青石")),t
Hand.live=os.environ.get("TEST_BROWSER"); PRIVATE=() if not Hand.live else (held,left)          # these two are about the private browser itself
def own():
    """The user's browser: their login is there, nothing is saved while a form is filled in, a question of the page is answered with no, other tabs are left alone, the window stays for the user."""
    import live, subprocess, signal, time, threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    got=[]
    class Site(BaseHTTPRequestHandler):
        def log_message(s,*a): pass
        def do_POST(s): s.rfile.read(int(s.headers.get("content-length",0))); got.append(s.path); s.send_response(200); s.end_headers()
        def do_GET(s):
            who="ada" if "who=ada" in s.headers.get("cookie","") else ""; s.send_response(200); s.send_header("content-type","text/html; charset=utf-8"); s.path=="/login" and s.send_header("set-cookie","who=ada; max-age=9999"); s.end_headers()
            s.wfile.write(({"/form":f"<title>Form</title><h1>Hello {who or 'stranger'}</h1><label>Name <input id=n onchange=\"fetch('/save',{{method:'POST',body:this.value}})\"></label><p><label>City <select id=c><option>Choose<option>Oslo<option>Porto</select></label><p><iframe srcdoc='<label>Inside <input></label>' height=60></iframe><p><button onclick=\"document.title=confirm('Really clear it?')?'cleared':'kept'\">Clear</button> <a href=/more target=_blank>More</a>","/more":"<title>More</title><h1>Second page</h1><label>Remark <input></label>"}.get(s.path,"<title>Mine</title>private words")).encode())
    w=ThreadingHTTPServer(("127.0.0.1",0),Site); threading.Thread(target=w.serve_forever,daemon=True).start(); u=f"http://127.0.0.1:{w.server_port}"; d=tempfile.mkdtemp(prefix="hand-")
    try: live.Live("about:blank",d); raise AssertionError("connected to nothing")
    except live.NoBrowser as e: assert "chrome://inspect" in str(e)
    p=subprocess.Popen([*(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","--use-mock-keychain"] if sys.platform=="darwin" else [os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe")] if os.name=="nt" else ["xvfb-run","-a","google-chrome"]),f"--user-data-dir={d}","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--password-store=basic",u+"/login"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True); h=None
    def play(h,*R): h.__class__=type("H",(Hand,),{"loop":lambda h,t:setattr(l:=Hand.loop(h,t),"ask",lambda p,n,f=say(*R):f(l,p,n)) or l})
    tabs=lambda h:sorted((t["title"],t["url"]) for t in h.d.ask("Target.getTargets",None)["targetInfos"] if t["type"]=="page")
    try:
        for _ in range(150):
            if (Path(d)/"DevToolsActivePort").exists(): break
            time.sleep(.2)
        time.sleep(1); h=Hand(u+"/form",new(),live=d); v=h.view(); assert "Hello ada" in v["text"] and [f["name"] for f in v["fields"]]==["Name","City","Inside"] and v["fields"][1]["choices"]==["Choose","Oslo","Porto"],v
        r=h.do({"goal":"Fill it in.","values":{"Name":"张三","City":"Oslo","Inside":"x"},"fill_only":True}); assert r["by"]=="program" and r["state"]=="done" and all(r["entered"].values()) and not got and r["held back"]==[f"POST {u[7:]}/save"],(r,got)
        play(h,lambda L:f"c {nid(L,'Clear')}\n"); r=h.do({"goal":"Press Clear.","values":{}}); assert "Really clear it?" in r["the page said"][0] and r["title"]=="kept",r
        play(h,lambda L:f"c {nid(L,'More')}\n",lambda L:f"set {nid(L,'Remark')} seen\n"); r=h.do({"goal":"Open More and write a remark.","values":{"remark":"seen"}}); assert r["title"]=="More" and r["entered"]=={"remark":True},r
        h.go(u+"/form"); h.do({"goal":"Fill it in.","values":{"Name":"Bo"},"fill_only":True}); T=tabs(h); assert ("Mine",u+"/login") in T,T; h.close(False)
        h=Hand(u+"/form",new(),live=d); assert ("Mine",u+"/login") in tabs(h) and len(tabs(h))==len(T)+1,(T,tabs(h))          # what was filled in before is still open
        t=next(t["targetId"] for t in h.d.ask("Target.getTargets",None)["targetInfos"] if t["targetId"]==h.d.tab); h.d.send("Target.closeTarget",None,targetId=t); time.sleep(.6); assert h.d.dead,"closing the window went unnoticed"
    finally: h and h.close(); p.terminate() if os.name=="nt" else os.killpg(p.pid,signal.SIGTERM); p.wait(); w.shutdown(); import shutil; shutil.rmtree(d,ignore_errors=True)
def rebuilt():
    """As Contacts of macOS does it: the value into City rebuilds the address, only a part of it stays, the field is missing for a moment and is then called by what it holds, and a second address with the same names appears."""
    from app import App; from hand import form
    def e(r,l,v,y,**k): return {"role":"AX"+r,"label":l,"value":v,"frame":{"x":110,"y":y,"w":60,"h":18},"element_token":f"{l}{y}",**k}
    class Cua:
        def __init__(s,kept): s.kept=kept; s.gone=0; s.now=[e("TextField","Street",None,20),e("TextField","City",None,40),e("TextField","State",None,50),e("TextField","ZIP",None,60),e("CheckBox","Company","0",70)]; s.idle=[e("Button","Done",None,200)]
        def call(s,t,**a):
            if t=="list_windows": return {"ok":True,"says":"","windows":[{"window_id":1,"title":"","is_on_screen":True,"bounds":{"x":0,"y":0,"width":400,"height":300}}]}
            if t=="get_window_state": s.gone-=1; return {"ok":True,"says":"","elements":[x for x in s.now if s.gone<0 or x["frame"]["y"]!=40],"observations":s.idle}
            x=next(x for x in s.now if x["element_token"]==a["element_token"])
            if t=="click": x["value"]="1"; s.now.insert(0,s.now.pop(2))          # ticking it puts the fields in another order
            elif len(s.now)==5: v=a["value"][:s.kept]; s.gone=2; s.now[1:2]=[e("TextField",v,v,40)] if v else []; s.now+=[e("TextField","Street",None,80),e("TextField","City",None,100)]
            else: x["label"]=x["value"]=a["value"]
            return {"ok":True,"says":""}
    for kept in(1,5,0):
        a=App.__new__(App); a.c=Cua(kept); a.pid=a.win=1; a.name="Contacts"; a.dead=None; a.turn(a.c.call("list_windows")["windows"][0]); r=a.fill("entry","City","Leeds"); held=[x["value"] for x in a.c.now if x["role"]=="AXTextField"]
        assert held==[None,*["Leeds"][:kept],None,None,None,None] and (r is None if kept else "only a part" in r),(kept,r,held)          # never into the other address
        assert "from outside" in a.press("Done")["why"] and a.fill("check box","Company",True) is None
        assert not [x for x in a.read()["form"] if x[1]=="State" and x[2]]
if os.environ.get("TEST_BROWSER"):          # the practice form shows its judge what it holds by saving a draft, which is refused in the user's browser
    import live; may_=live.may; live.may=lambda m,u:u.endswith("/draft") or may_(m,u)
ALL=[reads,judge,notes,corrects,approval,held,learns,once,faults,asks,lent,covered,left,own,rebuilt]
def run(f):
    try: return f.__name__,"ok",f()
    except Exception: return f.__name__,"FAILED",traceback.format_exc()[-2600:]
if __name__=="__main__":
    with ThreadPoolExecutor(4) as ex: R=list(ex.map(run,[f for f in ALL if f not in PRIVATE and (not sys.argv[1:] or f.__name__ in sys.argv[1:])]))
    for n,s,x in R: print("==",n,s,x or "")
    bad=any(s!="ok" for _,s,_ in R); print("SOME FAILED" if bad else "all checks passed"); sys.exit(bad)
