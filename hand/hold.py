"""Fill in, but never send: lets the browser of the hand only read. For trying things on a system that is in real use.

Every request of the browser waits here until it is let through (Chrome's own debugging pipe, which only this program holds). What may change something on the server
is refused, whatever button caused it; that includes drafts a page saves by itself. If this program goes, the browser goes with it."""
import json, os, re, select, signal, threading
from urllib.parse import urlparse
READ=re.compile(r"(get|mget|batchget|list|query|search|find|check|forecast|calc|compute|is|has|can|load|fetch|count|preview|validate|describe)(?![a-z])",re.I)
WRITE=re.compile(r"(start|submit|resubmit|save|create|add|insert|update|delete|remove|set|send|post|put|commit|revoke|approve|agree|refuse|reject|redirect|upload|clear|edit|modify|publish|execute|terminate)(?![a-z])",re.I)
SHIM="for(const n of ['WebSocket','WebTransport','RTCPeerConnection'])try{Object.defineProperty(self,n,{value:function(){throw new DOMException('held','SecurityError')},writable:false,configurable:false})}catch(e){}"
def last(url): p=urlparse(url).path; return re.sub(r"\.\w+$","",p.rsplit("/",1)[-1])
def may(method,url):
    """Only reading. A request that is not a plain GET must carry a name that says it reads."""
    if urlparse(url).scheme in("data","blob","about","chrome","chrome-extension","devtools","chrome-untrusted"): return True
    n=last(url); words=lambda R:R.match(n) or R.match(re.sub(r"(?<=[a-z])(?=[A-Z])","_",n))
    return not words(WRITE) if method in("GET","HEAD","OPTIONS") else method=="POST" and n.lower()!="query" and bool(words(READ))          # "query" alone may carry anything, as with GraphQL
class Hold:
    def __init__(s,home):
        s.on=False; s.held=[]; s.passed=set(); s.n=0; s.lock=threading.Lock(); s.sessions={}; s.wait={}; s.pid=None; s.over=False; s.home=home; s.dead=None
        s.inp,s.out=home+"/to",home+"/from"; [os.mkfifo(p,0o600) for p in(s.inp,s.out)]
    def command(s,cmd): return ["bash","-c",'i=$1; o=$2; shift 2; exec "$@" 3<"$i" 4>"$o"',"hold",s.inp,s.out,*cmd,"--remote-debugging-pipe"]
    def begin(s,process):
        s.pid=process.pid; s.w=os.open(s.inp,os.O_WRONLY); s.r=os.open(s.out,os.O_RDONLY); s.t=threading.Thread(target=s.run,daemon=True); s.t.start()
        r=s.ask("Target.setAutoAttach",autoAttach=True,waitForDebuggerOnStart=True,flatten=True)
        if "error" in r: s.kill(str(r["error"])); raise RuntimeError(s.dead)
    def send(s,m,sid=None,then=None,**p):
        with s.lock:
            s.n+=1; s.wait.update({s.n:then} if then else {}); b=json.dumps({"id":s.n,"method":m,"params":p,**({"sessionId":sid} if sid else {})}).encode()+b"\0"
            while b: b=b[os.write(s.w,b):]
            return s.n
    def ask(s,m,sid=None,**p):
        e=threading.Event(); box=[]
        s.send(m,sid,lambda r:(box.append(r),e.set()),**p)
        if not e.wait(15): raise RuntimeError(f"the browser did not answer {m}")
        return box[0]
    def run(s):
        buf=b""
        try:
            while not s.over:
                if not select.select([s.r],[],[],.5)[0]: continue
                x=os.read(s.r,1<<20)
                if not x: break
                *M,buf=(buf+x).split(b"\0")
                for m in M: s.got(json.loads(m))
        except Exception as e: s.dead=repr(e)
        if not s.over: s.kill(s.dead or "the browser closed the connection")
    def kill(s,why):
        s.dead=why
        try: os.killpg(s.pid,signal.SIGKILL)
        except (ProcessLookupError,TypeError): pass
    def got(s,m):
        if "id" in m:
            b=s.wait.pop(m["id"],None)
            if b: b(m)
            return
        p=m.get("params",{}); sid=m.get("sessionId")
        if m["method"]=="Target.attachedToTarget": s.attach(p["sessionId"],p["targetInfo"])
        elif m["method"]=="Target.detachedFromTarget": s.sessions.pop(p["sessionId"],None)
        elif m["method"]=="Fetch.requestPaused":
            q=p["request"]; ok=not s.on or may(q["method"],q["url"]); u=urlparse(q["url"]); name=f"{q['method']} {u.netloc}{u.path}"          # never what was sent, nor the part after the question mark
            if ok: s.passed.add(name); s.send("Fetch.continueRequest",sid,requestId=p["requestId"])
            else: s.held.append(name); s.send("Fetch.failRequest",sid,requestId=p["requestId"],errorReason="BlockedByClient")
    def attach(s,sid,info):
        """A page, frame or worker starts only once its requests come through here."""
        s.sessions[sid]=info["type"]; s.send("Fetch.enable",sid,lambda m:s.ready(sid,m,info),patterns=[{"urlPattern":"*"}])
    def ready(s,sid,m,info):
        if "error" in m and info["type"] in("page","iframe","worker","shared_worker","service_worker"): s.held.append(f'{info["type"]} not started'); return          # cannot be watched: it stays stopped
        s.send("Target.setAutoAttach",sid,autoAttach=True,waitForDebuggerOnStart=True,flatten=True)
        if info["type"] in("page","iframe"): s.send("Page.enable",sid); s.on and s.shim(sid)
        elif s.on: s.send("Runtime.evaluate",sid,expression=SHIM)
        s.send("Runtime.runIfWaitingForDebugger",sid)
    def shim(s,sid): s.send("Page.addScriptToEvaluateOnNewDocument",sid,source=SHIM,runImmediately=True)
    def shut(s):
        """From now on only reading. Load the page again afterwards: connections that are already open are not cut."""
        s.on=True; s.held=[]; s.passed=set()
        for sid,t in list(s.sessions.items()):
            if t in("page","iframe"): s.shim(sid)
    def close(s):
        s.over=True
        for f in("w","r"):
            try: os.close(getattr(s,f))
            except (OSError,AttributeError): pass
