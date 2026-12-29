"""A native program in place of a web page, read and operated through Cua Driver (https://github.com/trycua/cua, MIT), which the user installs and allows. Aladdone keeps what it does on
pages: it finds the fields, enters the values, reads every one back, remembers and learns. Here is only the translation: the controls Cua Driver reports become the list that page.js gives of a page.
CUA_DRIVER: the program, if it is not where its installer puts it."""
import json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from live import Live
MAC=Path("/Applications/CuaDriver.app/Contents/MacOS/cua-driver"); flat=lambda t:" ".join(str(t or "").split())
class NoApp(RuntimeError): pass
MISSING="Programs outside the browser need Cua Driver, which is not on this computer. "+("With the user's consent, install it with this command (63 MB, free and open source, macOS 14 or newer), then try again: curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh -s -- --desktop" if sys.platform=="darwin" else "Aladdone was tried with it on macOS only.")
def allow():
    """macOS: the system's own question whether Cua Driver may operate other programs; it leads to the switch, which only the user can turn on."""
    done=False; run=lambda *a,**k:subprocess.run(a,capture_output=True,text=True,timeout=20,**k)
    try:
        d=run("getconf","DARWIN_USER_TEMP_DIR").stdout.strip() or tempfile.gettempdir(); h,f=tempfile.mkstemp(".json","cua-driver-permissions-",d); os.close(h)
        try:
            run("open","-n","-g",str(MAC.parents[2]),"--args","__permissions-host-request","--result-file",f); end=time.time()+6          # puts Cua Driver on the list; of its two wishes only this one is needed
            while not(done:=os.path.getsize(f)>0) and time.time()<end: time.sleep(.2)
        finally: os.unlink(f)
        if not done: run("open","x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")
    except (OSError,subprocess.SubprocessError): pass
BLIND="(cannot be read)"          # Cua Driver 0.87 does not say what a date field of macOS holds
# what macOS, Windows and Linux call a control -> what the page reader calls it
ROLE={"textfield":"entry","textarea":"entry","searchfield":"entry","edit":"entry","entry":"entry","text":"entry","document":"entry","securetextfield":"password text","passwordtext":"password text","popupbutton":"combo box","combobox":"combo box","checkbox":"check box","switch":"switch","radiobutton":"radio button","button":"push button","pushbutton":"push button","link":"link","datetimearea":"entry","datefield":"entry","spinbutton":"spin button","spinner":"spin button","tab":"page tab","tabitem":"page tab","pagetab":"page tab"}
# what is pressed without asking, by its exact name; every other button may save, send or discard something, and a program has nothing that could hold that back
SAFE={"next","back","previous","search","find","more","edit","new","show details","hide details","下一步","上一步","返回","搜索","查找","更多","展开","收起","编辑","新建","新增"}
PRESS=("push button","link","page tab"); word=lambda t:flat(t).rstrip(".… ›»>").lower()
def safe(role,name): return role=="page tab" or word(name) in SAFE
LABEL={"statictext","label","heading"}; FIELDS=("entry","password text","combo box","check box","switch","radio button","spin button"); TICK=("check box","switch","radio button")
def role(e): return re.sub(r"^AX|[ _-]","",e["role"]).lower()
class Driver:
    """The connection to Cua Driver: MCP over stdin/stdout, one question at a time."""
    def __init__(s):
        cmd=os.environ.get("CUA_DRIVER") or (str(MAC) if MAC.exists() else shutil.which("cua-driver")); s.sock=None; s.cmd=cmd
        if not cmd: raise NoApp(MISSING)
        if cmd==str(MAC): s.serve()
        s.p=subprocess.Popen([cmd,"mcp","--legacy-mcp",*(["--socket",s.sock] if s.sock else [])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf-8",bufsize=1); s.n=0; s.q=queue.Queue(); s.lock=threading.Lock(); threading.Thread(target=s.listen,daemon=True).start()
        s.ask("initialize",60,protocolVersion="2025-06-18",capabilities={},clientInfo={"name":"aladdone","version":"0"}); s.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    def serve(s):
        """macOS: a Cua Driver of our own beside any other, which does without the permission to record the screen: Aladdone reads the controls, never a picture."""
        d=Path.home()/".local/share/aladdone-app"; d.mkdir(parents=True,exist_ok=True); s.sock=str(d/f"cua-{os.getpid()}-{time.time_ns()%10**6}.sock")
        if len(s.sock.encode())>100: s.sock=tempfile.mkdtemp(prefix="cua-",dir="/tmp")+"/s.sock"
        for f in d.glob("cua-*-*.sock"):          # left behind by a conversation that was cut off
            try: os.kill(int(f.name.split("-")[1]),0)
            except ProcessLookupError: s.end(str(f))
            except (OSError,ValueError): pass
        subprocess.run(["open","-n","-g",str(MAC.parents[2]),"--args","serve","--socket",s.sock,"--no-permissions-gate"],capture_output=True); end=time.time()+30
        while time.time()<end:
            try: a=json.loads(subprocess.run([s.cmd,"permissions","status","--json","--socket",s.sock],capture_output=True,text=True,timeout=20).stdout).get("accessibility")
            except (ValueError,subprocess.TimeoutExpired): a=None
            if a: return
            if a is False: s.end(); allow(); raise NoApp('Cua Driver may not operate other programs yet. macOS now asks the user about it: they click "Open System Settings", turn on "CuaDriver" (Privacy & Security, Accessibility) and tell you to go on. Nothing else is needed, no permission to record the screen.')
            time.sleep(.3)
        s.end(); raise NoApp("Cua Driver did not start. Nothing was done. Try again; if it stays so, the user restarts the computer or installs it anew.")
    def end(s,sock=None):
        if not(sock:=sock or s.sock): return
        try: subprocess.run([s.cmd,"stop","--socket",sock],capture_output=True,timeout=10)
        except (OSError,subprocess.TimeoutExpired): pass
        Path(sock).unlink(missing_ok=True)
    def listen(s):
        for l in s.p.stdout:
            try: m=json.loads(l)
            except ValueError: continue
            if "id" in m and "method" not in m: s.q.put(m)
        s.q.put(None)
    def ask(s,m,wait=30,**p):
        with s.lock:
            s.n+=1; s.p.stdin.write(json.dumps({"jsonrpc":"2.0","id":s.n,"method":m,"params":p})+"\n"); t=time.time()+wait
            while True:
                try: r=s.q.get(timeout=max(.01,t-time.time()))
                except queue.Empty: raise TimeoutError(f"Cua Driver did not answer {m}.") from None
                if r is None: raise NoApp("Cua Driver has ended. Is it allowed to use the accessibility features? See System Settings, Privacy & Security, Accessibility (CuaDriver).")
                if r["id"]==s.n: break
        if "error" in r: raise RuntimeError(r["error"].get("message"))
        return r["result"]
    def call(s,tool,**a):
        """What the tool says: its data, or an error with its reason."""
        for i in range(20):          # just after its start it may still be finding out what it is allowed to do; nothing was done then
            r=s.ask("tools/call",name=tool,arguments=a); t="\n".join(c.get("text","") for c in r.get("content") or []); d=r.get("structuredContent") or {}
            if not r.get("isError") or "permissions_pending" not in t+json.dumps(d): break
            time.sleep(.5)
        else: raise NoApp("Cua Driver is not allowed to operate other programs yet. The user allows it in System Settings, Privacy & Security, Accessibility (CuaDriver).")
        return {**d,"ok":not r.get("isError"),"says":t}
    def close(s):
        try: s.p.stdin.close()
        except OSError: pass
        s.p.terminate(); s.end()
class App(Live):
    """The window of one program, used like the window in the browser (Live)."""
    def __init__(s,name):
        s.W,s.H=1280,720; s.dead=None; s.over=False; s.said=[]; s.held=[]; s.at=(0,0); s.last={}; s.c=Driver(); s.open(name)
    def open(s,name):
        """The window of a program that runs, else the program is started. NAME or NAME/WINDOW TITLE."""
        name,_,title=name.partition("/"); same=lambda x:flat(x.get("name")).lower()==name.lower() or (x.get("bundle_id") or "").lower()==name.lower()
        a=next((w for w in s.c.call("list_windows").get("windows") or [] if flat(w["app_name"]).lower()==name.lower()),None)          # also programs that are not installed as an app
        a=a or next((x for x in s.c.call("list_apps").get("apps") or [] if x.get("running") and x.get("pid") and same(x)),None)
        if not a: a=s.c.call("launch_app",name=name)
        if not a.get("pid"): raise NoApp(f'The program "{name}" was not found. {flat(a.get("says"))[:300]}')
        s.pid=a["pid"]; s.name=name
        end=time.time()+10; late=time.time()+2; name_=lambda w:flat(w["title"]) or s.titled(s.c.call("get_window_state",pid=s.pid,window_id=w["window_id"],include_screenshot=False,tree_format="elements",max_elements=5))
        while True:
            all_=[w for w in s.c.call("list_windows",pid=s.pid).get("windows") or [] if not w.get("layer")]; T=[name_(w) for w in all_] if title else []; W=[w for w,t in zip(all_,T) if title.lower() in t.lower()] if title else all_
            if W: break
            if time.time()>(late if all_ else end): raise NoApp(f'"{name}" has no window'+(f' called "{title}".'+(f" It has: {', '.join(t for t in T if t)[:300]}." if any(T) else "") if title else "."))
            time.sleep(.25)
        w=max(W,key=lambda w:(w["is_on_screen"],w["bounds"]["width"]*w["bounds"]["height"])); s.turn(w)
    def titled(s,g):
        """The title of a window; without the permission to record the screen Cua Driver has it only among the controls."""
        return flat(g.get("window_title")) or next((flat(e.get("label")) for e in g.get("elements") or [] if role(e)=="window"),"")
    def read(s):
        """The window as the list that page.js gives of a page."""
        end=time.time()+40
        for wait in(4000,8000,*[15000]*20):          # a busy program gives a part of its window, or nothing at all
            if time.time()>end: wait=0; break
            g=s.c.call("get_window_state",pid=s.pid,window_id=s.win,include_screenshot=False,tree_format="elements",max_elements=1500,timeout_ms=wait); E=g.get("elements")
            if not g["ok"] or E and not(g.get("truncated") and len(E)<1500): break
            time.sleep(.5)
        if not wait: raise NoApp(f'"{s.name}" does not answer: its window could only be read in part ({len(E or [])} controls). What was entered or pressed before stays as it is; look at it again when it is less busy.')
        if not g["ok"] and not any(w["window_id"]==s.win for w in s.c.call("list_windows",pid=s.pid).get("windows") or []): s.dead=f'The window of "{s.name}" was closed.'; raise NoApp(s.dead)
        if not g["ok"] or E is None: raise RuntimeError(f'The window of "{s.name}" could not be read: {flat(g["says"])[:300]}')
        f=lambda e:e.get("frame") or {"x":0,"y":0,"w":0,"h":0}; lab=[]; out=[]; form=[]; web=[]; s.tok={}; s.prev={}; s.own={}; seen={}; before=""; s.idle=[flat(e.get("label")) for e in g.get("observations") or [] if ROLE.get(role(e)) in PRESS and flat(e.get("label"))]          # buttons that Cua Driver shows but cannot press
        for e in [*(g.get("observations") or []),*E]:          # words that cannot be operated are listed apart
            if role(e) in LABEL and (t:=flat(e.get("value") or e.get("label"))) and not re.fullmatch(r"_NS:\d+",t): lab.append((t,f(e))); web.append([t,True])
        def beside(b):
            """The words that stand to the left of a field, else right above it."""
            L=[(b["x"]-l["x"]-l["w"],t) for t,l in lab if -4<=b["x"]-l["x"]-l["w"]<260 and l["y"]<b["y"]+min(b["h"],26) and l["y"]+l["h"]>b["y"]] or [(b["y"]-l["y"]-l["h"]+300,t) for t,l in lab if -4<=b["y"]-l["y"]-l["h"]<24 and abs(l["x"]-b["x"])<40]
            return min(L)[1] if L else ""
        for e in E:
            r=ROLE.get(role(e)); b=f(e)
            if r=="entry" and e.get("is_password"): r="password text"
            if not r or not b["w"] or not b["h"] or (r=="push button" and not flat(e.get("label"))): continue
            name=flat(e.get("label")); v=e.get("value"); x0,y0=b["x"]-s.box["x"],b["y"]-s.box["y"]
            if r in FIELDS and r not in TICK:
                own=flat(e.get("placeholder")); name=beside(b) or (own if own and name==flat(v) else name)          # a filled field without a label is called by what it holds
            name=name.rstrip(":： *＊") or name; n=len(out); x={"role":r,"name":name,"box":[int(x0),int(y0),int(x0+b["w"]),int(y0+b["h"])],"web":True,"k":n,"off":e.get("enabled") is False,"foc":False,"sel":bool(e.get("selected")),"on":False}
            if r in FIELDS:
                if r in TICK: v=e["checked"] if isinstance(e.get("checked"),bool) else flat(v).lower() in("1","true","on","yes")
                else: v=BLIND if v is None and role(e)=="datetimearea" else flat(v); x["text"]=v
                c=seen[r,name]=seen.get((r,name),0)+1; x["f"]=len(form); form.append([r,name,v,[],False,""]); key=name+(f"#{c}" if c>1 else ""); s.tok[r,key]=e["element_token"]; s.prev[r,key]=before; before=key; s.own[r,key]=bool(v) and name==v
            else: web.append([name,True])
            x["t"]=e["element_token"]; out.append(x)
        s.last={"apps":[[s.name,"app"]],"items":out,"doc":[],"page":{},"more":{"title":s.titled(g)},"say":[],"boxes":[],"web":web,"low":[],"form":form,"nodes":len(E),"cut":bool(g.get("truncated")),"ms":0}; return s.last
    def fill(s,r,name,want):
        """Give this field this value, and look whether it holds it. What went wrong, or None."""
        from hand import form
        says=""; lost=f'"{want}" was entered in "{name}", but the window changed and this field cannot be found any more. It may hold only a part of it: the user looks.'
        f=form(s.read()); was={k for k in s.own if s.own[k]}
        def mine(f):
            """This field; also when the program rebuilt it while it was filled and it is now called by what it holds."""
            if (r,name) in f and (f[r,name]==want or s.prev[r,name]==prev and f[r,name]!=start): return r,name
            K=[k for k in f if s.own.get(k) and k not in was and k[0]==r and isinstance(want,str) and want.startswith(f[k])]
            return K[0] if len(K)==1 else (r,name) if (r,name) in f and s.prev[r,name]==prev and not K else None
        prev=s.prev.get((r,name)); start=f.get((r,name)); k=(r,name) if (r,name) in f else None
        for i in range(2):
            if not k: return lost if i else f'The field "{name}" is not in this window.'
            if f[k]==want: return
            if f[k]==BLIND: return f'"{name}" was left as it is: what this field holds cannot be read, so a wrong date would not be noticed. The user enters it.'
            a=s.c.call("click",pid=s.pid,window_id=s.win,element_token=s.tok[k]) if r in TICK else s.c.call("set_value",pid=s.pid,window_id=s.win,element_token=s.tok[k],value=str(want)); says=flat(a["says"])[:200]
            for _ in range(6):
                f=form(s.read()); k=mine(f); v=f[k] if k else None
                if k and (v==want or r=="password text" and len(v or "")==len(want)): return
                time.sleep(.1)
        if not k: return lost
        return f'The field "{name}" could not be set to "{want}"; it holds "{"dots" if r=="password text" else v}".'+(f" ({says})" if says and not a["ok"] else "")
    def js(s,q):
        """What the reader of a page is asked, answered for this window."""
        w,_,a=q.partition(" ")
        if w=="look": return s.read()
        if w=="print": return json.dumps([(x["role"],x["name"],x.get("text"),x["box"]) for x in s.read()["items"]])
        x=next((x for x in s.last.get("items") or [] if w in("aim","now") and x["k"]==int(a.split()[0])),None)
        if not x: return {"ok":False}
        if w=="aim": return {"ok":True,"box":x["box"],"clear":True}
        return {"ok":True,"foc":False,"v":s.last["form"][x["f"]][2] if x.get("f") is not None else None}
    def click(s,x,y,b=1,n=1,mod=0):
        """The control at this place is pressed by itself, without the pointer."""
        I=[i for i in s.last["items"] if i["box"][0]<=x<=i["box"][2] and i["box"][1]<=y<=i["box"][3]]
        if I: s.c.call("click",pid=s.pid,window_id=s.win,element_token=min(I,key=lambda i:(i["box"][2]-i["box"][0])*(i["box"][3]-i["box"][1]))["t"],**({"button":"right"} if b==3 else {}),**({"count":n} if n>1 else {}))
    def harmless(s,name): return word(name) in SAFE
    def windows(s): return {w["window_id"]:w for w in s.c.call("list_windows",pid=s.pid).get("windows") or [] if not w.get("layer")}
    def turn(s,w): s.win=w["window_id"]; s.box=w["bounds"]; s.W,s.H=int(s.box["width"]),int(s.box["height"])
    def state(s): r=s.read(); return r,(s.win,[w for w,_ in r["web"]],r["form"],[(x["role"],x["name"],x["off"]) for x in r["items"]])
    def buttons(s,r): return list(dict.fromkeys(x["name"] for x in r["items"] if x["role"] in PRESS and not x["off"]))
    def press(s,name,allow=()):
        """Press this button once and say what came of it. state: done, needs your OK, no reaction, stuck."""
        r,was=s.state(); X=[x for x in r["items"] if x["role"] in PRESS and flat(x["name"])==flat(name)]
        if r["cut"]: return {"state":"stuck","why":"The window holds too much to be read whole, so it is not certain which button this is. The user presses it."}
        if not X and flat(name) in s.idle: return {"state":"stuck","why":f'The button "{name}" is there, but this program does not let it be pressed from outside. The user presses it.',"buttons":s.buttons(r)}
        if len(X)!=1 or X[0]["off"]: return {"state":"stuck","why":f'"{name}" cannot be pressed now.' if len(X)==1 else f'There are {len(X)} buttons called "{name}".' if X else f'There is no button "{name}".',"buttons":s.buttons(r)}
        if not safe(X[0]["role"],name) and word(name) not in {word(a) for a in allow}: return {"state":"needs your OK","button":flat(name)}
        W=s.windows(); a=s.c.call("click",pid=s.pid,window_id=s.win,element_token=X[0]["t"]); t=time.time(); last=None; now=was; title=""
        while time.time()-t<5:
            N=s.windows(); new=[w for i,w in N.items() if i not in W and w["is_on_screen"]]
            if new: s.turn(max(new,key=lambda w:w["bounds"]["width"]*w["bounds"]["height"])); W=N; last=None
            elif s.win not in N:          # it closed its window
                if not N: s.dead=f'"{s.name}" closed its last window.'; return {"state":"done","after":{"window":"closed"}}
                s.turn(max(N.values(),key=lambda w:(w["is_on_screen"],w["bounds"]["width"]*w["bounds"]["height"]))); last=None
            try: r,now=s.state()
            except NoApp:
                if s.dead: s.dead=None; continue          # closed in this moment
                raise
            if now!=was and now==last: break          # it has changed and come to rest
            last=now; time.sleep(.2)
        if now==was: return {"state":"no reaction","why":f'"{name}" was pressed and nothing visible changed. It may have worked all the same: do not press it again, let the user look.' if a["ok"] else f'"{name}" could not be pressed: {flat(a["says"])[:200]}'}
        words=[w for w in now[1] if w not in was[1]]; gone=[w for w in was[1] if w not in now[1]]
        return {"state":"done","after":{**({"window":r["more"]["title"] or "without a title"} if now[0]!=was[0] else {}),"new words":words[:40],**({"gone":gone[:20]} if gone and now[0]==was[0] else {}),"buttons":s.buttons(r)}}
    def key(s,k): s.c.call("press_key",pid=s.pid,window_id=s.win,key=k)
    def type(s,t,ms=4): s.c.call("type_text",pid=s.pid,window_id=s.win,text=t)
    def read_only(s,on): pass          # a program on this computer has no requests that could be held back: some keep what is typed at once
    def move(s,x,y): pass
    def close(s,tabs=False): s.over=True; s.c.close()          # the program stays as it is
