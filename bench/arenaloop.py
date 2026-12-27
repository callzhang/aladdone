"""Lean live loop for Skydive-Arena: the newest frame plus a short text log goes to the model.
GATE=1: the program, not the model, decides when to look again: as soon as the screen changes, otherwise a rare re-check (1 s, doubling to 5 s).
STRIP=n: the n changed frames before the newest go under it as small pictures, so movement is visible."""
import base64, collections, ctypes as C, io, json, os, re, threading, time
import numpy as np
from PIL import Image
from micro import H, URL
from desk import T, X
SYS="""You control a live game through screenshots, several per second. Reply ONLY with commands, one per line, no prose:
c X Y            left click (all coordinates are 0-1000 normalized to the image)
k KEY            press a key, e.g. 1 or Return
d X Y X Y ...    press at the first point, drag through the others, release at the last
n TEXT           note to yourself, shown to you on later frames; you do not see older frames
w                nothing to do on this frame
Act only on what this frame shows. Never repeat an action that already took effect."""
GATE,STRIP=bool(os.environ.get("GATE")),int(os.environ.get("STRIP","0"))
if GATE: SYS=SYS.replace("w                nothing to do on this frame","-                no action is needed now")+" You never decide about waiting: the program calls you again the moment the screen changes."
if STRIP: SYS+=" The large picture is the screen now; the small pictures under it are the screen shortly before, oldest on the left, with their age given below. Use them to follow movement. Coordinates refer to the whole image; click only in the large picture. If you must follow something that moves, write a note with its present position each time it changes."
class Watch(threading.Thread):
    """keeps the frames in which the screen changed; own X connection, so model calls do not hide frames"""
    def __init__(s,d): super().__init__(daemon=True); s.d=d; s.q=collections.deque(maxlen=40); s.ver=0; s.on=True; s.ev=threading.Event(); s.start()
    def run(s):
        import copy; d=copy.copy(s.d); d.d=C.c_void_p(X.XOpenDisplay(d.name.encode())); d.root=C.c_ulong(X.XDefaultRootWindow(d.d)); last=None
        while s.on:
            im=d.grab(); g=np.asarray(im.convert("L").resize((160,100),Image.BILINEAR),dtype=np.int16)
            if last is None or (np.abs(g-last)>=12).sum()>=4: last=g; s.q.append((time.time(),im)); s.ver+=1; s.ev.set()
            time.sleep(.05)
        X.XCloseDisplay(d.d)
KEYS={"enter":"Return","space":"space","esc":"Escape"}
def drag(d,p):
    d.move(*p[0]); time.sleep(.02); T.XTestFakeButtonEvent(d.d,1,1,C.c_ulong(0)); X.XFlush(d.d)
    for (a,b),(x,y) in zip(p,p[1:]):
        n=max(2,int(max(abs(x-a),abs(y-b))/12))
        for i in range(1,n+1): d.move(a+(x-a)*i/n,b+(y-b)*i/n); time.sleep(.004)
    T.XTestFakeButtonEvent(d.d,1,0,C.c_ulong(0)); X.XFlush(d.d)
class ArenaLoop:
    def __init__(s,d,task,log,width=960): s.d,s.task,s.w=d,task,width; s.t0=time.time(); s.did=[]; s.notes=[]; s.log=open(log,"a",buffering=1); s.eye=Watch(d) if GATE else None; s.seen=0; s.rest=1
    def do(s,l):
        now=time.time()-s.t0; f=lambda q:[(int(q[i])*s.d.W/1000,int(q[i+1])*s.k*s.d.H/1000) for i in range(0,len(q)-1,2)]; q=re.findall(r"\d+",l)
        if l.startswith("c ") and len(q)>1: s.d.click(*f(q)[0])
        elif l.startswith("d ") and len(q)>3: drag(s.d,f(q))
        elif l.startswith("k "): s.d.key(KEYS.get(l[2:].strip().lower(),l[2:].strip()))
        elif l.startswith("n "): s.notes=(s.notes+[f"[{now:.1f}s] {l[2:].strip()[:120]}"])[-6:]; return
        else: return
        s.did=(s.did+[f"[{now:.1f}s] {l[:70]}"])[-6:]
    def step(s):
        small=lambda i,w:i.resize((w,w*s.d.H//s.d.W),Image.BILINEAR); old=[]; why="always"; s.k=1
        if GATE:
            e=s.eye; end=time.time()+s.rest; why="recheck"
            while e.ver==s.seen and time.time()<end: e.ev.clear(); e.ver==s.seen and e.ev.wait(min(.1,max(0,end-time.time())))
            if e.ver!=s.seen: why="change"; s.rest=1
            elif time.time()-s.t0>1: s.rest=min(5,s.rest*2)
            f=list(e.q); s.seen=e.ver; im=f[-1][1]; old=f[:-1][-8:][::-2][:STRIP][::-1] if STRIP else []
        else: im=s.d.grab()
        now=time.time(); im=small(im,s.w)
        if STRIP:
            w=s.w//max(3,STRIP); h=w*s.d.H//s.d.W; o=Image.new("RGB",(s.w,im.height+h+4)); o.paste(im,(0,0)); [o.paste(small(x,w-4),(i*w,im.height+4)) for i,(_,x) in enumerate(old)]; s.k=o.height/im.height; im=o
        b=io.BytesIO(); im.save(b,"JPEG",quality=75); t=time.perf_counter(); first=use=base=None; buf=txt=""
        text=f"Time now {time.time()-s.t0:.1f}s. Your last actions: {'; '.join(s.did) or 'none'}. Your notes: {'; '.join(s.notes) or 'none'}."+(f" Small pictures, seconds ago: {', '.join(f'{now-t:.1f}' for t,_ in old)}." if old else "")
        body={"model":"qwen3.8-27b","stream":True,"stream_options":{"include_usage":True},"temperature":0,"max_tokens":120,"chat_template_kwargs":{"enable_thinking":False},"messages":[{"role":"system","content":SYS+"\n\nTask:\n"+s.task},{"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}},{"type":"text","text":text}]}]}
        with H.stream("POST",URL,json=body) as r:
            r.status_code==200 or (_ for _ in ()).throw(RuntimeError(r.read()[:200])); base=r.headers.get("x-litellm-model-api-base")
            for l in r.iter_lines():
                if not l.startswith("data: {"): continue
                j=json.loads(l[6:]); use=j.get("usage") or use; x=j["choices"] and j["choices"][0]["delta"].get("content")
                if x:
                    first=first or time.perf_counter(); buf+=x; txt+=x
                    while "\n" in buf: a,buf=buf.split("\n",1); s.do(a.strip())
        s.do(buf.strip()); s.log.write(json.dumps({"t":time.time(),"think":False,"in":use and use["prompt_tokens"],"out":use and use["completion_tokens"],"ttft":first and (first-t)*1e3,"total":(time.perf_counter()-t)*1e3,"base":base,"why":why,"reply":txt[:200]})+"\n")
