"""Run MiniSkydive + local Qwen on Skydive-Arena (official ladder, English, seed live-01) in a private Xvfb desktop.
usage: arena.py <MiniSkydive checkout> <task>[,<task>...]   env: LIMIT seconds, SILENT=1 no audio to the agent, TAG result folder suffix,
RESUME=1 tell the agent to go on when it stops before the results, AGENT=loop use arenaloop.py instead of MiniSkydive,
LIVE=1 feed changed frames to MiniSkydive as its desktop app does (liveserve.py), HARNESS_WAIT=1 the harness decides about waiting, STRIP=n show n earlier frames"""
import json, os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path
from websockets.sync.client import connect
from websockets.sync.server import serve
from desk import Desk, jpeg
from arenaloop import ArenaLoop
HERE=Path(__file__).parent; RES=HERE.parent/"results"/"arena"; RES.mkdir(parents=True,exist_ok=True)
REPO=Path(sys.argv[1]).resolve(); PORT,PROXY,PCM,WEB=8790,8791,8792,8793
# Loopback audio: everything the page plays is also sent out as 16 kHz PCM, in place of a virtual sound card.
TAP="""(()=>{const o=AudioNode.prototype.connect,taps=new WeakMap();let ws;const sock=()=>{if(!ws||ws.readyState>1){ws=new WebSocket('ws://127.0.0.1:%d');ws.binaryType='arraybuffer'}return ws};
AudioNode.prototype.connect=function(d,...a){if(d instanceof AudioDestinationNode){const c=this.context;let p=taps.get(c);if(!p){p=c.createScriptProcessor(2048,1,1);taps.set(c,p);sock();const k=c.sampleRate/16000;
p.onaudioprocess=e=>{const x=e.inputBuffer.getChannelData(0),n=Math.floor(x.length/k),y=new Int16Array(n);for(let i=0;i<n;i++)y[i]=Math.max(-1,Math.min(1,x[Math.floor(i*k)]))*32767;const s=sock();if(s.readyState==1)s.send(y.buffer)};o.call(p,d)}o.call(this,p)}return o.call(this,d,...a)}})()"""%PCM
def post(path,body): return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{path}",json.dumps(body).encode(),{"Content-Type":"application/json"}),timeout=20))
def run(task,limit):
    mine=os.environ.get("AGENT")=="loop"; out=RES/(task+os.environ.get("TAG","")); out.mkdir(exist_ok=True); home=Path(os.environ["ARENA_TMP"])/task; home.mkdir(parents=True,exist_ok=True)
    for f in out.iterdir(): f.unlink()          # one folder holds one run
    px=subprocess.Popen([sys.executable,str(HERE/"proxy.py"),str(PROXY),str(out/"calls.jsonl")],cwd=HERE)
    page=f"http://127.0.0.1:{WEB}/"+("cups.html?lang=en&role=agent" if task=="cups" else f"index.html?lang=en#{task}")
    web=subprocess.Popen([sys.executable,"-m","http.server",str(WEB),"--bind","127.0.0.1","-d",str(REPO/"skydive-arena")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)  # file:// pages may not open loopback sockets
    d=Desk("about:blank",("--enable-unsafe-swiftshader","--allow-file-access-from-files"),800); ag=None; srv=None; L=None
    try:
        cfg=(REPO/"config.toml").read_text()
        for a,b in [("max_steps_per_task = 36","max_steps_per_task = 600"),("allow_slow_bash = true","allow_slow_bash = false"),('backend = "silero"','backend = "energy"'),('language = ""','language = "en"'),('runs_dir = "runs"',f'runs_dir = "{home}/runs"')]:
            assert a in cfg,a; cfg=cfg.replace(a,b)
        (home/"config.toml").write_text(cfg)
        env={"PATH":os.environ["PATH"],"HOME":str(home),"DISPLAY":d.name,"PYTHONPATH":str(REPO/"src"),"XDG_SESSION_TYPE":"x11","SKYDIVE_API_BASE_URL":f"http://127.0.0.1:{PROXY}/v1","SKYDIVE_MODEL":"qwen3.8-27b","SKYDIVE_API_TOKEN":"none","SKYDIVE_ASR_MODE":"http","SKYDIVE_ASR_URL":f"http://127.0.0.1:{PROXY}/v1/audio/transcriptions","SKYDIVE_ASR_MODEL":"qwen3-asr","SKYDIVE_ASR_TOKEN":"none",**{k:os.environ[k] for k in ("HARNESS_WAIT",) if k in os.environ}}
        ag=None if mine else subprocess.Popen([sys.executable,*([str(HERE/"liveserve.py")] if os.environ.get("LIVE") else ["-m","skydive_agent.cli"]),"serve","--config",str(home/"config.toml"),"--live","--target","linux","--port",str(PORT),"--dialect","qwen4"],env=env,cwd=home,stdout=open(out/"agent.log","w"),stderr=subprocess.STDOUT)
        for _ in range(0 if mine else 60):
            try: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health",timeout=2); break
            except OSError: time.sleep(.5)
        ws=None if mine else connect(f"ws://127.0.0.1:{PORT}/v1/stream",max_size=None); stops=[]; ev=open(out/"events.jsonl","w",buffering=1); lock=threading.Lock()
        def rx():
            try:
                for m in ws:
                    j=json.loads(m); s=json.dumps(j,ensure_ascii=False)
                    if j.get("type")=="task.completed": stops.append(time.time())
                    ev.write((s if len(s)<4000 else s[:4000])+"\n")
            except Exception: pass
        mine or threading.Thread(target=rx,daemon=True).start()
        def pcm(c):
            for b in c:
                if isinstance(b,bytes):
                    with lock: ws.send(b)
        srv=serve(pcm,"127.0.0.1",PCM); threading.Thread(target=srv.serve_forever,daemon=True).start()
        d.cdp("Page.enable"); os.environ.get("SILENT") or d.cdp("Page.addScriptToEvaluateOnNewDocument",source=TAP); d.cdp("Page.navigate",url=page); time.sleep(2.5)
        # official flow: open the agent prompt, copy it (this also switches scoring to Agent)
        d.js("document.querySelector('#agentGuide').click()"); time.sleep(.3)
        prompt=d.js("document.querySelector('#prompt').value"); d.cdp("Browser.grantPermissions",permissions=["clipboardReadWrite","clipboardSanitizedWrite"]); d.cdp("Page.bringToFront"); d.cdp("Runtime.evaluate",expression="document.querySelector('#copy').click()",userGesture=True); time.sleep(.8)
        d.js("(document.querySelector('#settings[open] #close')||document.querySelector('#guideClose')||{click(){}}).click()"); time.sleep(.3)
        role="agent" if task=="cups" else d.js("document.body.classList.contains('agent')?'agent':'human'"); print(task,"role",role,flush=True)
        t0=time.time(); L=ArenaLoop(d,prompt,out/"calls.jsonl") if mine else None; mine or post("/v1/input/text",{"text":prompt,"wait":False}); resumed=0; res=None; shot=0
        hist="localStorage.getItem('livecua.arena.A1.runs.v1.1')" if task=="cups" else "localStorage.getItem('lca.2.history')"
        while time.time()-t0<limit:
            if mine: L.step()
            else: time.sleep(1)
            if os.environ.get("RESUME") and len(stops)>resumed: resumed=len(stops); post("/v1/input/text",{"text":"The test is still running: the final results page is not shown yet. Do not click Start again, keep playing until the results appear.\n\n"+prompt,"wait":False})
            h=json.loads(d.js(hist) or "[]")
            if time.time()-shot>15: shot=time.time(); d.grab().resize((640,400)).save(out/f"s{int(shot-t0):04d}.jpg",quality=60)
            if h: res=h[0]; break
            if d.js("document.body.innerText.includes('Test stopped')"): break        # the agent pressed Stop or Exit; nothing more can be scored
        text=d.js("document.body.innerText"); d.grab().save(out/"final.jpg",quality=80)
        rounds=d.js("[...document.querySelectorAll('.levels summary')].map(e=>e.innerText.replace(/\\s+/g,' '))")
        C=[json.loads(l) for l in open(out/"calls.jsonl")] if (out/"calls.jsonl").exists() else []; C=[c for c in C if "asr" not in c]; r={"task":task,"stopped_itself":len(stops),"resumed":resumed,"tag":os.environ.get("TAG",""),"calls":len(C),"in":sum(c["in"] or 0 for c in C),"out":sum(c["out"] or 0 for c in C),"unmetered":sum(not c["in"] for c in C),"backends":sorted({str(c["base"]) for c in C}),"secs":round(time.time()-t0),"finished":bool(res),"score":(res or {}).get("score"),"rounds":rounds,"raw":None if task!="cups" else res and {k:v for k,v in res.items() if not isinstance(v,(list,dict))},"tail":text[:500]}
        if task=="cups" and res: r["picks"]=[{k:x.get(k) for k in ("level","correct","outcome","rtMs","follow","points")} for x in res.get("rounds",[])]
        return r
    finally:
        if L and L.eye: L.eye.on=False; L.eye.join(2)      # before its X server goes away
        if srv: srv.shutdown()
        for p in (ag,px,web):
            if p: p.terminate(); p.wait(10)
        d.close()
if __name__=="__main__":
    for t in sys.argv[2].split(","):
        r=run(t,float(os.environ.get("LIMIT","600"))); open(RES/"scores.jsonl","a").write(json.dumps(r,ensure_ascii=False)+"\n"); print(json.dumps(r,ensure_ascii=False),flush=True)
