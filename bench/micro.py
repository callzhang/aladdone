"""Same local Qwen, two control loops.
turn: screenshot -> (optional thinking) -> full JSON reply -> act -> settle -> next screenshot
live: newest frame -> short command text, each command runs as soon as its line is decoded, new input cancels the reply in flight"""
import argparse, json, os, re, statistics as st, sys, threading, time, httpx
from pathlib import Path
from desk import Desk, jpeg
HERE=Path(__file__).parent; URL=(os.environ.get("LLM_URL") or "http://127.0.0.1:8900/v1").rstrip("/")+"/chat/completions"; MODEL=os.environ.get("LLM_MODEL") or "qwen3.8-27b"
def api_key(): return os.environ.get("LLM_API_KEY") or "none"         # the key of the model service; never stored in this folder
H=httpx.Client(timeout=60,headers={"Authorization":"Bearer "+api_key()},trust_env=False)
LIVE="""You operate a desktop from a live screen. Reply ONLY with commands, one per line, no prose:
c X Y      left click (X Y are 0-1000 normalized screen coordinates)
t TEXT     type TEXT into the focused field
k KEY      press a key, e.g. Tab
w          nothing to do on this frame
When several steps are certain from the current frame, emit them all in order. If the target is not visible, emit w."""
TURN="""You operate a desktop. You get a screenshot each turn. Decide the next single action and reply with one JSON object:
{"action":"click","x":X,"y":Y} | {"action":"type","text":"..."} | {"action":"key","key":"Tab"} | {"action":"wait"} | {"action":"done"}
X and Y are 0-1000 normalized screen coordinates."""
CALLS=[]; BAD=[]
def stream(system,task,im,think,cancel=None,width=None):
    body={"model":MODEL,"stream":True,"temperature":0,"max_tokens":2048 if think else 200,"chat_template_kwargs":{"enable_thinking":think},
      "messages":[{"role":"system","content":system+"\n\nTask: "+task},{"role":"user","content":[{"type":"image_url","image_url":{"url":jpeg(im,width)}}]}]}
    t=time.perf_counter(); first=None; n=0
    with H.stream("POST",URL,json=body) as r:
        if r.status_code!=200: raise RuntimeError(r.read()[:300])
        base=r.headers.get("x-litellm-model-api-base")
        for l in r.iter_lines():
            if cancel and cancel(): break
            if not l.startswith("data: ") or l=="data: [DONE]": continue
            c=json.loads(l[6:])["choices"]; s=c and c[0]["delta"].get("content")
            if s: first=first or time.perf_counter(); yield s
    CALLS.append({"ttft":first and (first-t)*1e3,"total":(time.perf_counter()-t)*1e3,"base":base})
class Loop:
    def __init__(s,d,mode,task): s.d,s.mode,s.task=d,mode,task; s.ver=0; s.first=None; s.acts=0
    def say(s,task): s.task=task; s.ver+=1
    def act(s,k,a):
        s.first=s.first or time.time(); s.acts+=1; d=s.d
        if k=="c": d.click(a[0]*d.W/1000,a[1]*d.H/1000)
        elif k=="t": d.type(a)
        elif k=="k": d.key(a)
    def step(s):
        if s.mode.startswith("turn"):
            txt="".join(stream(TURN,s.task,s.d.grab(),s.mode=="turn-think"))
            m=re.search(r"\{.*?\}",txt,re.S); 
            try: a=json.loads(m[0])
            except (TypeError,ValueError): a={}
            k=a.get("action")
            if '"click"' in txt:     # accept x/y written as numbers, a list, or bare pairs
                xy=re.findall(r"\d+(?:\.\d+)?",txt[txt.index('"click"'):])
                if len(xy)>1: s.act("c",(float(xy[0]),float(xy[1])))
                else: BAD.append(txt)
            elif k=="type" and "text" in a: s.act("t",a["text"])
            elif k=="key" and "key" in a: s.act("k",a["key"])
            elif k not in ("wait","done"): BAD.append(txt)
            time.sleep(.5)           # customary settle time before the next screenshot
        else:
            v=s.ver; buf=""; im=s.d.grab()
            def line(l):
                if s.ver!=v: return
                m=re.match(r"\s*c\s+(\d+)[ ,]+(\d+)",l)
                if m: s.act("c",(int(m[1]),int(m[2])))
                elif l.startswith("t "): s.act("t",l[2:])
                elif l.startswith("k "): s.act("k",l[2:].strip())
            for x in stream(LIVE,s.task,im,False,lambda:s.ver!=v,960):
                buf+=x
                while "\n" in buf: l,buf=buf.split("\n",1); line(l)
            if buf: line(buf)
            time.sleep(.03)          # one repaint so the next frame shows the result
TASK={"aim":"Click the center of the round target. Exactly one click per frame.","moving":"Click the round target. It drifts, exactly one click per frame.",
 "form":"Fill in the form: Full name = Ada Lovelace, City = London, Order note = Leave the parcel with the front desk. Tick Express delivery, then click Submit.","stop":"Click Print next, one click per frame, again and again."}
def run(test,mode,seed,n,limit,v=120):
    d=Desk(f"file://{HERE}/page.html?m={test}&seed={seed}&n={n}&v={v}"); CALLS.clear(); BAD.clear()
    try:
        # start clock: reload so timing begins with a fresh page
        list(stream(LIVE,"warm up",d.grab(),False)); CALLS.clear()
        d.js("location.reload()"); time.sleep(.3); t0=time.time(); L=Loop(d,mode,TASK[test]); said=[]
        if test=="stop":           # the user changes their mind mid-task
            def later(): said.append(time.time()); L.say("The user just said: stop now. Click the red STOP button once.")
            threading.Timer(5+seed*.37,later).start()
        while time.time()-t0<limit and not d.js("window.done"):
            L.step()
        log=d.js("window.L"); r={"test":test,"mode":mode,"seed":seed,"v":v,"secs":time.time()-t0,"done":d.js("window.done")}
    finally: d.close()
    hits=[e for e in log if e["e"]=="hit"]; r["miss"]=sum(e["e"]=="miss" for e in log); r["hits"]=len(hits)
    if test=="aim":
        show={e["i"]:e["t"] for e in log if e["e"]=="show"}; r["ms"]=[e["t"]-show[e["i"]] for e in hits]; r["median_ms"]=st.median(r["ms"]) if hits else None; r["mean_ms"]=st.mean(r["ms"]) if hits else None
    if test=="moving": r["of"]=12
    if test=="form":
        sub=[e for e in log if e["e"]=="submit"]; r["submit"]=sub[0] if sub else None
        r["ok"]=bool(sub) and (sub[0]["a"],sub[0]["b"],sub[0]["c"].rstrip("."),sub[0]["d"])==("Ada Lovelace","London","Leave the parcel with the front desk",True); r["first_action_s"]=L.first and L.first-t0
    if test=="stop":
        s=[e["t"] for e in log if e["e"]=="stop"]; r["stop_ms"]=s[0]-said[0]*1e3 if s and said else None
        r["extra_prints"]=sum(e["e"]=="print" and e["t"]>said[0]*1e3 for e in log) if said else None
    tt=[c["ttft"] for c in CALLS if c["ttft"]]; r["calls"]=len(CALLS); r["ttft_med"]=st.median(tt) if tt else None; r["total_med"]=st.median([c["total"] for c in CALLS]) if CALLS else None
    r["bad_replies"]=len(BAD); r["bad_sample"]=BAD[:1]; r["bases"]=sorted({str(c["base"]) for c in CALLS}); return r
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("test"); a.add_argument("mode"); a.add_argument("--seeds",default="1"); a.add_argument("--n",type=int,default=30); a.add_argument("--v",type=int,default=120); a.add_argument("--limit",type=float,default=60)
    a=a.parse_args(); out=HERE.parent/"results"/"micro.jsonl"
    for s in a.seeds.split(","):
        r=run(a.test,a.mode,int(s),a.n,a.limit,a.v); open(out,"a").write(json.dumps(r)+"\n"); r.pop("ms",None); print(json.dumps(r),flush=True)
