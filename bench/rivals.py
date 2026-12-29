"""The same tasks for our loop and three open-source projects, one fresh private desktop per task, same model, same judge.
usage: rivals.py [--set main|new|new2|new3|weak|pilot] [--who ours,ours2,ours3,opensky,deskdive,osworld] [--out rivals.jsonl] [--first 60] [--gate 2]     needs RIVALS=<folder with opensky/ deskdive/ osworld/>, QWEN_TOKENIZER=<tokenizer.json of the model>, LLM_API_KEY
Each project runs behind bubblewrap: it can write only to the test desktop's own folder, does not see /home, and has no network except the meter below.
The meter passes requests to the local gateway, adds the key (the projects never see it), turns Qwen's thinking off for everyone and counts tokens, pictures and time."""
import argparse, base64, io, json, os, random, signal, shutil, socketserver, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import httpx
from PIL import Image
from tokenizers import Tokenizer
import apptask, newtasks, newtasks2, newtasks3
try: import newtasks4
except ImportError: newtasks4=None
from micro import api_key
HERE=Path(__file__).parent; R=Path(os.environ.get("RIVALS","rivals")).resolve(); PY=sys.prefix; NODE=str(Path(shutil.which("node") or "/usr/bin/node").resolve()); LOGLEN=1500; LIMIT=150; CALLS=40; FAIR=os.environ.get("FAIR","1")=="1"
TOK=Tokenizer.from_file(os.environ["QWEN_TOKENIZER"])          # tokenizer.json of the served model
UP=httpx.Client(base_url="http://127.0.0.1:8900",timeout=120,headers={"Authorization":"Bearer "+api_key()},trust_env=False)
class Load:
    """How many requests the shared model service holds (running + waiting), ours included; other people's work makes everything slower."""
    def __init__(s): s.v=[]; threading.Thread(target=s.poll,daemon=True).start()
    def poll(s):
        while True:
            try: s.v.append((time.time(),sum(float(l.rsplit(" ",1)[1]) for l in httpx.get("http://127.0.0.1:9000/metrics",timeout=2,trust_env=False).text.splitlines() if l.startswith(("vllm:num_requests_running{","vllm:num_requests_waiting{")))))
            except (httpx.HTTPError,ValueError): pass
            time.sleep(.5)
    def mean(s,a,b): v=[n for t,n in s.v if a<=t<=b]; return round(sum(v)/len(v),1) if v else None
class Meter(socketserver.ThreadingMixIn,socketserver.UnixStreamServer):
    daemon_threads=True
    def __init__(s,path): s.log=[]; super().__init__(path,Pass); threading.Thread(target=s.serve_forever,daemon=True).start()
def stack(b):
    """The shared service takes one picture per request. DeskDive's check sends two (before, after): put them on top of each other in one picture and say so."""
    for m in b.get("messages",[]):
        if not isinstance(m.get("content"),list): continue
        I=[p for p in m["content"] if p.get("type")=="image_url"]
        if len(I)<2: continue
        v=[Image.open(io.BytesIO(base64.b64decode(p["image_url"]["url"].split(",",1)[1]))).convert("RGB") for p in I]; o=Image.new("RGB",(max(i.width for i in v),sum(i.height+8 for i in v)-8),"red"); y=0
        for i in v: o.paste(i,(0,y)); y+=i.height+8
        f=io.BytesIO(); o.save(f,"JPEG",quality=90); m["content"]=[p for p in m["content"] if p.get("type")!="image_url"]+[{"type":"text","text":f"The {len(v)} pictures are stacked in one picture in order, from top to bottom, with a red line between them."},{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(f.getvalue()).decode()}}]
class Pass(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def send(s,code,ct,b): s.send_response(code); s.send_header("Content-Type",ct); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s): s.send(200,"application/json",b'{"object":"list","data":[{"id":"qwen3.8-27b","object":"model","max_model_len":131072}]}')
    def do_POST(s):
        b=json.loads(s.rfile.read(int(s.headers["Content-Length"]))); t=time.time(); c={"t":t,"images":sum(p.get("type")=="image_url" for m in b.get("messages",[]) if isinstance(m.get("content"),list) for p in m["content"]),"tokens":None,"out":None,"status":None}; s.server.log.append(c)
        if len(s.server.log)>CALLS: c["status"]="over the call limit"; return s.send(429,"application/json",b'{"error":{"message":"call limit"}}')
        b["chat_template_kwargs"]={**(b.get("chat_template_kwargs") or {}),"enable_thinking":False}; own=b.get("stream") and not (b.get("stream_options") or {}).get("include_usage")
        if b.get("stream"): b["stream_options"]={**(b.get("stream_options") or {}),"include_usage":True}
        if c["images"]>1: stack(b)
        if FAIR:            # in the projects' favour: without this the model writes broken tool calls in up to a quarter of their replies
            b.setdefault("temperature",0); [t["function"].update(strict=True) for t in b.get("tools") or []]
        if (b.get("response_format") or {}).get("type")=="json_object":      # the shared service spoils the first key in this mode (37 of 40 replies); with named fields it is right 40 of 40
            b["response_format"]={"type":"json_schema","json_schema":{"name":"verdict","schema":{"type":"object","properties":{"verdict":{"type":"string","enum":["confirmed","contradicted","uncertain"]},"reason":{"type":"string"}},"required":["verdict","reason"],"additionalProperties":False}}}
        plain=not b.get("tools") and not b.get("stream")
        if plain: b["return_token_ids"]=True            # the shared service cuts <tool_call> blocks out of plain text; put the model's own words back
        def note(j):
            u=j.get("usage")
            if u: c["tokens"],c["out"]=u["prompt_tokens"],u["completion_tokens"]
            for x in j.get("choices") or []: m=x.get("delta") or x.get("message") or {}; c["said"]=(c.get("said","")+(m.get("content") or "")+"".join((q.get("function") or {}).get("arguments") or "" for q in m.get("tool_calls") or []))[:600]
        try:
            with UP.stream("POST","/v1/chat/completions",json=b) as r:
                c["status"]=r.status_code; c["base"]=r.headers.get("x-litellm-model-api-base")
                if not b.get("stream") or r.status_code!=200:
                    x=r.read(); j=json.loads(x) if r.status_code==200 else None
                    if j and plain:
                        for q in j["choices"]:
                            i=(q.get("provider_specific_fields") or {}).get("token_ids") or q.get("token_ids")
                            if i: q["message"]["content"]=TOK.decode(i,skip_special_tokens=False).replace("<|im_end|>","")
                        x=json.dumps(j).encode()
                    note(j) if j else c.update(err=x[:300].decode(errors="ignore")); s.send(r.status_code,"application/json",x)
                else:
                    s.send_response(200); s.send_header("Content-Type","text/event-stream"); s.send_header("Connection","close"); s.end_headers(); s.close_connection=True; gone=False
                    for l in r.iter_lines():
                        j=json.loads(l[6:]) if l.startswith("data: {") else None
                        if j: note(j)
                        if gone or j and own and not j.get("choices"): continue       # the extra usage line is ours; a reader that left is still counted
                        try: s.wfile.write((l+"\n").encode()); s.wfile.flush()
                        except OSError: gone=True
        except (OSError,httpx.HTTPError) as e: c["err"]=repr(e)[:200]
        finally: c["total"]=(time.time()-t)*1e3
def box(d,sock,env,cmd,out):
    """Start cmd in the sandbox on desktop d."""
    e={k:v for k,v in d.env.items() if k in ("PATH","LANG","DISPLAY","HOME","XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","DBUS_SESSION_BUS_ADDRESS","GNOME_ACCESSIBILITY")}|{"OPENAI_API_KEY":"none","XDG_SESSION_TYPE":"x11"}|env; bus=d.env["DBUS_SESSION_BUS_ADDRESS"].split("path=")[-1].split(",")[0]
    a=["bwrap","--die-with-parent","--unshare-net","--ro-bind","/","/","--dev","/dev","--proc","/proc","--tmpfs","/home","--tmpfs","/tmp","--ro-bind","/tmp/.X11-unix","/tmp/.X11-unix","--ro-bind",str(R),str(R),"--ro-bind",PY,PY,"--ro-bind",str(HERE),str(HERE),"--ro-bind",str(Path(NODE).parent.parent),str(Path(NODE).parent.parent),"--bind",d.tmp,d.tmp]
    if os.path.exists(bus) and not bus.startswith(d.tmp): a+=["--ro-bind",bus,bus]
    return subprocess.Popen(a+["--chdir",d.tmp,"sh","-c",f'socat TCP-LISTEN:8900,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:{sock} & sleep .15; "$@"; r=$?; kill $!; exit $r',"x",*cmd],env=e,stdin=subprocess.DEVNULL,stdout=out,stderr=out,start_new_session=True)
DIVE='version = 1\n[providers.qwen]\nkind = "openai-compat"\nendpoint = "http://127.0.0.1:8900/v1"\nmodel = "qwen3.8-27b"\napi_key_env = "OPENAI_API_KEY"\nthinking = false\nvision_max_edge = 1280\n[routing]\nspeech = "disabled"\nbrain = { provider = "qwen", model = "qwen3.8-27b" }\ndecide = "local"\nmotor = "direct"\nverify = { provider = "qwen", model = "qwen3.8-27b" }\n'
def start(who,d,sock,task,out):
    (Path(d.tmp)/".Xauthority").touch()          # python-xlib insists on the file; the test display needs no key
    if who=="opensky": return box(d,sock,{"OPENSKY_CUSTOM_BASE_URL":"http://127.0.0.1:8900/v1","OPENSKY_CUSTOM_API_KEY":"none"},[NODE,str(HERE/"run_opensky.js"),str(R/"opensky/src"),task],out)
    if who.startswith("deskdive"): (Path(d.tmp)/"dive.toml").write_text(DIVE.replace('verify = { provider = "qwen", model = "qwen3.8-27b" }','verify = "os"') if who=="deskdive-os" else DIVE); return box(d,sock,{},[str(R/"deskdive/bin/deskdive"),"run","--config",d.tmp+"/dive.toml","--headless","--text-only","--session","x11","--review-policy","unattended","--prompt",task],out)
    return box(d,sock,{"PYTHONPATH":str(R/"osworld/src"),"PYTHONDONTWRITEBYTECODE":"1"},[PY+"/bin/python",str(HERE/"run_osworld.py"),task],out)
def rival(who,app,kind,seed,gate):
    a=apptask.APP[app](); task=a.make(random.Random(f"{app}{kind}{seed}"),kind); d=a.open(); m=None
    try:
        with gate:
            m=Meter(d.tmp+"/m.sock"); f=open(d.tmp+"/out.log","w+"); s=time.time(); p=start(who,d,d.tmp+"/m.sock",task,f); late=False
            try: p.wait(LIMIT)
            except subprocess.TimeoutExpired: late=True
            e=time.time()
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()
        f.seek(0); log=f.read(); ok,bad=a.result(d); C=list(m.log)
        return {"app":app,"kind":kind,"mode":who,"seed":seed,"task":task,"ok":ok,"bad":bad,"saved":getattr(d,"saved",None),"total_s":e-s,"end":e,"late":late,"code":p.returncode,"log":log[-LOGLEN:],"got":getattr(a,"got",None),"calls":C}
    finally:
        if m: m.shutdown(); m.server_close()
        d.close()
def ours(app,kind,seed,gate,who="ours"): return {**apptask.one(app,kind,{"ours2":"autocheck2","ours3":"autocheck3","ours4":"autocheck4","ours5":"autocheck5"}.get(who,"autocheck"),seed,gate,limit=LIMIT,calls=CALLS),"mode":who}        # ours2: with the general improvements; ours3: also with the rest of the mouse; ours4: faults put right; ours5: thinks where it matters
def plain(o):
    """The same with every dictionary key as text; a judge may use pairs as keys."""
    return {k if isinstance(k,str) else str(k):plain(v) for k,v in o.items()} if isinstance(o,dict) else [plain(v) for v in o] if isinstance(o,(list,tuple)) else o
def jobs(name,f,per=3):
    K=lambda x:[k for k in apptask.APP[x].kinds if k!="word"]; five=("calc","writer","impress","settings","files"); new=[(x,k) for x in newtasks.APP for k in newtasks.APP[x].kinds]
    if name=="main": return [(x,k,s) for x in five for k in K(x) for s in range(f,f+24//len(K(x)))]
    if name=="new": return [(x,k,s) for s in range(f,f+3) for x,k in new]
    if name in("new2","new3","new4"): N={"new2":newtasks2,"new3":newtasks3,"new4":newtasks4}[name].APP; return [(x,k,s) for s in range(f,f+per) for x in N for k in N[x].kinds]      # written by someone who did not see our program
    if name=="weak": return [("writer","word",s) for s in range(f,f+3)]+[("editor",k,f) for k in apptask.Editor.kinds]      # known weak points of our loop
    if name=="dev": return [(x,k,s) for s in (f-9,f-8) for x in five for k in K(x)]
    return [(x,k,f-10) for x in five for k in K(x)[:2]]
def main():
    p=argparse.ArgumentParser(); p.add_argument("--set",default="pilot"); p.add_argument("--who",default="ours,opensky,deskdive,osworld"); p.add_argument("--out",default="rivals.jsonl"); p.add_argument("--first",type=int,default=60); p.add_argument("--per",type=int,default=3); p.add_argument("--gate",type=int,default=2); a=p.parse_args(); g=threading.Semaphore(a.gate); t=time.time(); load=Load(); W=a.who.split(",")
    J=[(w,*j) for n in a.set.split(",") for j in jobs(n,a.first,a.per) for w in random.sample(W,len(W))]; path=HERE.parent/"results"/a.out; done={(r["mode"],r["app"],r["kind"],r["seed"]) for r in map(json.loads,open(path)) if "error" not in r} if path.exists() else set(); J=[j for j in J if j not in done]
    def go(j):
        for i in range(2):
            try: r=ours(*j[1:],g,j[0]) if j[0].startswith("ours") else rival(*j,g); e=r.get("end",time.time()); return {**r,"load":load.mean(e-r["total_s"],e),"cpu_load":round(os.getloadavg()[0],1)}
            except Exception as e: r={"mode":j[0],"app":j[1],"kind":j[2],"seed":j[3],"error":repr(e)[:300]}
        return r
    with open(path,"a",buffering=1) as out, ThreadPoolExecutor(a.gate+2) as ex:
        for r in ex.map(go,J): out.write(json.dumps(plain(r),default=str)+"\n"); print(r["mode"],r["app"],r["kind"],r["seed"],r.get("error") or ("RIGHT" if r["ok"] and not r["bad"] else f"wrong bad={r['bad']}"),f"{r.get('total_s',0):.1f}s calls={len(r.get('calls',()))} tokens={sum(c['tokens'] or 0 for c in r.get('calls',()))}",f"load={r.get('load')}","LATE" if r.get("late") else "",flush=True)
    print(len(J),"tasks in",round(time.time()-t),"s")
if __name__=="__main__": main()
