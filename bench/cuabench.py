"""Our loop on Cua-Bench (https://cua.ai/docs/cua-bench): tasks that others have written, with their own judge. It only sees the screen there, there is no list of controls.
cb run dataset cua-bench-basic --runtime runc --agent-import-path cuabench:Ours      in this folder, with LLM_URL and LLM_API_KEY; MODE=autocheck4 or autocheck5"""
import asyncio, io, json, os, random, time
from pathlib import Path
from PIL import Image
from cua_bench.agents.base import AgentResult, BaseAgent, FailureMode
from controls import Controls
from delta import DeltaLoop
from desk import Desk
class Blind(Controls):
    def ask(s,q,wait=3): return None
    def raw(s): return None
class Away(Desk):
    """Their desktop with the names of ours. Mouse and keys go through their own interface."""
    env={}; log=""
    def __init__(s,session,loop): s.x,s.loop=session,loop; s.W,s.H=s.grab().size
    def do(s,c): return asyncio.run_coroutine_threadsafe(c,s.loop).result(60)
    @property
    def sb(s): return s.x._sandbox
    def grab(s): return Image.open(io.BytesIO(s.do(s.x.screenshot()))).convert("RGB")
    def move(s,x,y): s.p=(int(x),int(y)); s.do(s.sb.mouse.move(int(x),int(y)))
    def click(s,x,y,b=1): s.do(s.sb.mouse.right_click(int(x),int(y)) if b==3 else s.sb.mouse.click(int(x),int(y)))
    def button(s,b,down): s.do((s.sb.mouse.mouse_down if down else s.sb.mouse.mouse_up)(*s.p))          # dragging step by step, as Desk.pull does it
    def wheel(s,x,y,way,n): s.do(s.sb.mouse.scroll(int(x),int(y),scroll_x={"right":n,"left":-n}.get(way,0),scroll_y={"up":n,"down":-n}.get(way,0)))
    def key(s,k):
        K={"return":"enter","prior":"pageup","next":"pagedown","backspace":"backspace","escape":"esc"}; k=[K.get(x.lower(),x.lower()) for x in k.split("+")]; s.do(s.sb.keyboard.keypress(k if len(k)>1 else k[0]))
    def type(s,t,ms=4): s.do(s.sb.keyboard.type(t))
    def with_key(s,k,f):
        s.do(s.sb.keyboard.key_down(k))
        try: f()
        finally: s.do(s.sb.keyboard.key_up(k))
    def drag(s,a,b): s.pull(a,b)
    def close(s): pass
class Ours(BaseAgent):
    @staticmethod
    def name(): return "ours"
    async def perform_task(s,task_description,session,logging_dir=None,tracer=None):
        loop=asyncio.get_running_loop(); L=await asyncio.to_thread(s.work,task_description,session,loop); n=lambda k:sum(c.get(k) or 0 for c in L.log)
        if logging_dir: Path(logging_dir).mkdir(parents=True,exist_ok=True); (Path(logging_dir)/"ours.json").write_text(json.dumps({"task":task_description,"steps":L.history,"replies":[x[1][:300] for x in L.shown],"thoughts":L.thoughts,"calls":len(L.log),"tokens":n("tokens")+n("out"),"secs":round(L.secs,1)},ensure_ascii=False))
        return AgentResult(n("tokens"),n("out"),FailureMode.NONE)
    def work(s,task,session,loop,mode=None,limit=int(os.environ.get("LIMIT",150)),calls=25):
        d=Away(session,loop); mode=mode or os.environ.get("MODE","autocheck4"); L=DeltaLoop(d,mode,task); L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.reports=[]; L.NONCE=random.randrange(256); L.PACE=.5; L.reader=Blind(d); t=time.time(); L.until=t+limit; idle=lost=0; deep=mode=="autocheck5"; deep and L.plan()
        while idle<2 and lost<3 and L.same<7 and len(L.log)<calls and time.time()<L.until:
            x=L.acts; L.step()
            if deep:
                if L.done(L.acts>x): break
                lost=0 if L.acts>x else lost+1; continue
            idle=idle+1 if L.fin and L.history else 0; lost=0 if L.acts>x or L.fin and L.history else lost+1
        L.secs=time.time()-t; return L
# ---- without their runner: that one starts a helper container with full rights over the whole machine (privileged, / mounted). Here each task gets an ordinary container without any special rights.
IMAGE="ghcr.io/trycua/bench-web@sha256:3b7e1d9d4e34694175cf1b44ffefc09b557c94b1c8f946fe50646d68df39ca87"
def sh(*a): return __import__("subprocess").run(["docker",*a],capture_output=True,text=True,timeout=60)
def tasks(d): return sorted(p.parent for p in Path(d).glob("*/main.py"))
def load(d):
    import importlib.util; from cua_bench.environment import Environment
    q=importlib.util.spec_from_file_location("t_"+d.name.replace("-","_")+str(random.random())[2:],d/"main.py"); m=importlib.util.module_from_spec(q); q.loader.exec_module(m); e=Environment.make_from_module(m,env_path=d); e.tracing=None; e.tasks=e.tasks_config_fn(); return e
async def one(d,i,who):
    e=load(d); t=e.tasks[i]; c=t.computer["setup_config"]; n=f"aladdone-cb-{os.getpid()}-{d.name}-{i}-{who}"; r={"task":d.name,"variant":i,"who":who,"text":t.description}
    key=__import__("secrets").token_hex(16); z=await asyncio.to_thread(sh,"run","-d","--rm","--name",n,"-e","CUA_SPACESD_TOKEN="+key,"--memory","2g","--cpus","2","--shm-size","512m","-p","127.0.0.1::3211",IMAGE)
    if z.returncode: return {**r,"error":z.stderr[:300]}
    try:
        port=(await asyncio.to_thread(sh,"port",n,"3211")).stdout.strip().rsplit(":",1)[1]
        from cua_bench.computers.remote import RemoteDesktopSession as R; from cua_sandbox import Sandbox
        for k in range(40):
            try: s=R.attach(await Sandbox.connect(url=f"http://127.0.0.1:{port}",token=key),width=c["width"],height=c["height"]); await asyncio.wait_for(s.screenshot(),8); break
            except Exception as x: why=x; await asyncio.sleep(1)
        else: raise RuntimeError(f"no desktop: {why!r}")
        e.session=s; s.env=e; from cua_bench.bot import Bot; e.bot=Bot(e); await asyncio.sleep(1); await e.setup_task_fn(t,s); await asyncio.sleep(2); L=None; b=time.time()
        if who=="solution": await e.solve_task_fn(t,s)
        elif who!="nothing": L=await asyncio.to_thread(Ours().work,t.description,s,asyncio.get_running_loop(),who)
        r["secs"]=round(time.time()-b,1); r["ok"]=sum(await e.evaluate_task_fn(t,s))>0
        if L: r.update(steps=L.history,replies=[x[1][:300] for x in L.shown],calls=len(L.log),tokens=sum((c.get("tokens") or 0)+(c.get("out") or 0) for c in L.log)); os.environ.get("PICS") and [x[0].save(f"{os.environ['PICS']}/{d.name}-{i}-{k:02}.png") for k,x in enumerate(L.shown)]
        return r
    except Exception as x: return {**r,"error":repr(x)[:300]}
    finally: await asyncio.to_thread(sh,"rm","-f",n)
async def main():
    import argparse; p=argparse.ArgumentParser(); p.add_argument("folder"); p.add_argument("--who",default="autocheck4"); p.add_argument("--variants",default="0"); p.add_argument("--only",default=""); p.add_argument("--at-once",type=int,default=4); p.add_argument("--out"); a=p.parse_args()
    J=[]
    for d in tasks(a.folder):
        if a.only and d.name not in a.only.split(","): continue
        n=len(load(d).tasks); J+=[(d,i,w) for i in (range(n) if a.variants=="all" else [int(x) for x in a.variants.split(",") if int(x)<n]) for w in a.who.split(",")]
    g=asyncio.Semaphore(a.at_once); f=a.out and open(a.out,"a",buffering=1); R=[]
    async def go(j):
        async with g: r=await one(*j)
        R.append(r); f and f.write(json.dumps(r,ensure_ascii=False)+"\n"); print(r["who"],r["task"],r["variant"],"RIGHT" if r.get("ok") else r.get("error") or "wrong",r.get("secs"),"s",r.get("tokens",""),flush=True)
    await asyncio.gather(*map(go,J))
    for w in a.who.split(","): X=[r for r in R if r["who"]==w and "ok" in r]; print(w,sum(r["ok"] for r in X),"/",len(X),"errors",sum(r["who"]==w for r in R)-len(X),"tokens each",round(sum(r.get("tokens",0) for r in X)/max(1,len(X))))
if __name__=="__main__": asyncio.run(main())
