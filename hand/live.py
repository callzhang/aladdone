"""The browser the user works in, with their logins, in place of a private one. Aladdone opens one window of its own there and touches no other.

The browser has to allow it: chrome://inspect/#remote-debugging, "Allow remote debugging" (Chrome 144 or later, or another browser built on it). It then asks the user each time
a program connects. Nothing is copied out of the browser: no cookies, no passwords, no list of the other tabs.
ALADDONE_BROWSER: default (the default browser), private (a fresh one without logins, Linux only), or the folder with the user data of a browser."""
import base64, io, json, os, plistlib, queue, re, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import urlparse
from PIL import Image
from websockets.sync.client import connect
from hold import may
JS=(Path(__file__).parent/"page.js").read_text("utf-8")
HOW="open chrome://inspect/#remote-debugging in it, switch on \"Allow remote debugging for this browser instance\" and try again"
# the name the system gives a browser -> the folder of its user data on macOS, Linux, Windows
KNOWN={"com.google.chrome":("Google/Chrome","google-chrome","Google/Chrome"),"com.microsoft.edgemac":("Microsoft Edge","microsoft-edge","Microsoft/Edge"),"com.brave.browser":("BraveSoftware/Brave-Browser","BraveSoftware/Brave-Browser","BraveSoftware/Brave-Browser"),"org.chromium.chromium":("Chromium","chromium","Chromium")}
LINUX={"chrome":"com.google.chrome","edge":"com.microsoft.edgemac","brave":"com.brave.browser","chromium":"org.chromium.chromium"}
class NoBrowser(RuntimeError): pass
SHOWN=[]
def show():
    """macOS: opens the page with the switch in the default browser, once; the user turns it on. Elsewhere browsers do not take this address from outside."""
    if sys.platform!="darwin" or SHOWN: return bool(SHOWN)
    try: ok=subprocess.run(["open","-b",default(),"chrome://inspect/#remote-debugging"],capture_output=True,timeout=10).returncode==0
    except (OSError,subprocess.TimeoutExpired): ok=False
    if ok: SHOWN.append(1)
    return ok
def default():
    """What the system opens links with, as a name of KNOWN if it is one of them."""
    if sys.platform=="darwin":
        try: H=plistlib.loads((Path.home()/"Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure.plist").read_bytes())["LSHandlers"]
        except (OSError,KeyError,plistlib.InvalidFileException): H=[]
        return next((h["LSHandlerRoleAll"].lower() for h in H if h.get("LSHandlerURLScheme")=="https" and h.get("LSHandlerRoleAll")),"com.apple.safari")
    if sys.platform=="win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k: n=winreg.QueryValueEx(k,"ProgId")[0].lower()
    else: n=subprocess.run(["xdg-settings","get","default-web-browser"],capture_output=True,text=True).stdout.strip().lower()
    return next((v for k,v in LINUX.items() if k in n),n)
def folder(which="default"):
    """The folder with the user data of the browser to connect to."""
    if which!="default": return Path(which).expanduser()
    n=default()
    if n not in KNOWN: raise NoBrowser(f'The default browser is "{n or "unknown"}". Only Chrome and browsers built on it can be used. Set ALADDONE_BROWSER to the folder of its user data (chrome://version shows it as part of the profile path) if it is one.')
    i={"darwin":0,"win32":2}.get(sys.platform,1); return (Path.home()/"Library/Application Support",Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config"),Path(os.environ.get("LOCALAPPDATA","")))[i]/KNOWN[n][i]/("User Data" if i==2 else "")
def wanted():
    """Which browser the connector uses: the user's own where there is a desktop, else a private one."""
    w=os.environ.get("ALADDONE_BROWSER","").strip()
    return w or ("default" if sys.platform in("darwin","win32") or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") else "private")
# key -> name for the page, code, number, text
KEY={"Return":("Enter","Enter",13,"\r"),"Tab":("Tab","Tab",9,""),"Escape":("Escape","Escape",27,""),"Delete":("Delete","Delete",46,""),"BackSpace":("Backspace","Backspace",8,""),"space":(" ","Space",32," "),"Home":("Home","Home",36,""),"End":("End","End",35,""),"Page_Up":("PageUp","PageUp",33,""),"Page_Down":("PageDown","PageDown",34,""),"Prior":("PageUp","PageUp",33,""),"Next":("PageDown","PageDown",34,""),"Up":("ArrowUp","ArrowUp",38,""),"Down":("ArrowDown","ArrowDown",40,""),"Left":("ArrowLeft","ArrowLeft",37,""),"Right":("ArrowRight","ArrowRight",39,"")}
NAMES={"enter":"Return","return":"Return","esc":"Escape","escape":"Escape","del":"Delete","delete":"Delete","backspace":"BackSpace","tab":"Tab","space":"space","home":"Home","end":"End","pageup":"Page_Up","page_up":"Page_Up","pagedown":"Page_Down","page_down":"Page_Down","up":"Up","down":"Down","left":"Left","right":"Right"}
MOD={"alt":1,"ctrl":2,"control":2,"meta":4,"cmd":4,"super":4,"shift":8}; EDIT={"a":"selectAll","c":"copy","x":"cut","v":"paste","z":"undo","y":"redo"}
class Live:
    """One window in the user's browser, used like the private desktop of realdesk.py."""
    HOLD=.03; name=None; env={}
    def __init__(s,url,which="default",w=1280,h=720):
        s.W,s.H=w,h; s.n=0; s.wait={}; s.lock=threading.Lock(); s.sid=None; s.tab=None; s.mine=[]; s.world=None; s.dead=None; s.said=[]; s.reading=False; s.held=[]; s.opened=queue.Queue(); s.at=(0,0); s.over=False
        d=folder(which); f=d/"DevToolsActivePort"
        try: port,path=f.read_text().split()[:2]; port=int(port)
        except (OSError,ValueError): raise NoBrowser("The browser does not allow programs to connect yet. "+("The page with the switch has just been opened in it: ask the user to turn on \"Allow remote debugging for this browser instance\" there, then try again. Chrome will then ask once more, the user clicks Allow." if which=="default" and show() else f"To change that: {HOW}.")+f" (No connection was found in {d}.)") from None
        try: s.ws=connect(f"ws://127.0.0.1:{port}{path}",max_size=None,open_timeout=90,ping_interval=None,compression=None,proxy=None)          # the user is asked in the browser and needs time to answer
        except Exception as e: raise NoBrowser(f"The browser did not let Aladdone connect ({type(e).__name__}). It has to be running; if it asks whether to allow remote debugging, the user has to agree. Otherwise {HOW}.") from None
        threading.Thread(target=s.listen,daemon=True).start()
        try: s.take(s.ask("Target.createTarget",None,url="about:blank",newWindow=True,background=True)["targetId"]); s.open(url)          # not a tab among those of the user: one that is not in front often gives no picture
        except BaseException: s.close(True); raise
    # ---- the connection
    def send(s,m,sid=None,then=None,**p):
        with s.lock:
            s.n+=1; n=s.n
            if then: s.wait[n]=then
            s.ws.send(json.dumps({"id":n,"method":m,"params":p,**({"sessionId":sid} if sid else {})}))
    def ask(s,m,sid=0,wait=20,**p):
        if s.dead: raise RuntimeError(s.dead)
        q=queue.Queue(); s.send(m,s.sid if sid==0 else sid,q.put,**p)
        try: r=q.get(timeout=wait)
        except queue.Empty: raise TimeoutError(f"The browser did not answer {m}.") from None
        if "error" in r: raise RuntimeError(f'{m}: {r["error"].get("message")}')
        return r["result"]
    def listen(s):
        try:
            for m in s.ws: s.got(json.loads(m))
        except Exception: pass
        s.dead="The connection to the browser has ended: it was closed, or the user stopped it."; [f({"error":{"message":s.dead}}) for f in list(s.wait.values())]
    def got(s,m):
        """What the browser reports. Runs beside the work, so nothing here may wait for an answer."""
        if "id" in m:
            if f:=s.wait.pop(m["id"],None): f(m)
            return
        p=m.get("params",{}); sid=m.get("sessionId"); n=m["method"]
        if n=="Fetch.requestPaused":
            q=p["request"]; u=urlparse(q["url"])
            if not s.reading or may(q["method"],q["url"]) or q["method"]=="GET" and p.get("resourceType") in("Script","Stylesheet","Image","Font","Media"): s.send("Fetch.continueRequest",sid,requestId=p["requestId"])
            else: s.held.append(f"{q['method']} {u.netloc}{u.path}"); s.send("Fetch.failRequest",sid,requestId=p["requestId"],errorReason="BlockedByClient")          # never what was sent, nor the part after the question mark
        elif n=="Page.javascriptDialogOpening":          # a message is closed; a question such as "Really delete?" is answered with no, that is for the user to decide
            s.said.append(f'{p["type"]}: {p["message"][:200]}'); s.send("Page.handleJavaScriptDialog",sid,accept=p["type"] in("alert","beforeunload"))
        elif n in("Runtime.executionContextsCleared","Page.frameNavigated") and sid==s.sid and not p.get("frame",{}).get("parentId"): s.world=None
        elif n=="Page.windowOpen" and sid==s.sid: s.opened.put(1)
        elif n=="Target.detachedFromTarget" and p.get("sessionId")==s.sid and not s.over: s.dead="The tab that Aladdone works in was closed."
    def take(s,tab):
        """Work in this tab from now on."""
        s.tab=tab; s.mine.append(tab); s.sid=s.ask("Target.attachToTarget",None,targetId=tab,flatten=True)["sessionId"]; s.world=None
        s.ask("Page.enable"); s.ask("Runtime.enable"); s.ask("Emulation.setFocusEmulationEnabled",enabled=True); s.ask("Emulation.setDeviceMetricsOverride",width=s.W,height=s.H,deviceScaleFactor=1,mobile=False); s.reading and s.read_only(True)
    def follow(s):
        """The page opened another tab: go on there. Only then the browser is asked for its tabs, and only one that came from ours is looked at."""
        if s.opened.empty(): return
        while not s.opened.empty(): s.opened.get()
        time.sleep(.3); T=[t["targetId"] for t in s.ask("Target.getTargets",None)["targetInfos"] if t["type"]=="page" and t.get("openerId")==s.tab and t["targetId"] not in s.mine]
        if T: s.take(T[-1])
    def js(s,q):
        """Ask the reader in the page."""
        s.follow()
        for i in range(3):
            try:
                if s.world is None: w=s.ask("Page.createIsolatedWorld",frameId=s.ask("Page.getFrameTree")["frameTree"]["frame"]["id"],worldName="aladdone")["executionContextId"]; s.ask("Runtime.evaluate",expression=JS,contextId=w); s.world=w
                r=s.ask("Runtime.evaluate",wait=8,expression=f"aladdone({json.dumps(q)})",contextId=s.world,returnByValue=True)
                if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception",{}).get("description","")[:300])
                return r["result"].get("value")
            except RuntimeError:          # another page has come meanwhile
                if s.dead or i==2: raise
                s.world=None; time.sleep(.1)
    def beside(s,url):
        t=s.ask("Target.createTarget",None,url=url,newWindow=True,width=420,height=620)["targetId"]; s.mine.append(t)
    # ---- the desktop
    def open(s,url):
        s.said=[]; s.ask("Page.navigate",wait=60,url="about:blank"); r=s.ask("Page.navigate",wait=60,url=url); s.world=None
        if r.get("errorText"): raise RuntimeError(f'The page could not be opened: {r["errorText"]}')
        t=time.time()
        while time.time()-t<30 and s.ask("Runtime.evaluate",expression="document.readyState",returnByValue=True)["result"].get("value")!="complete": time.sleep(.1)
    def read_only(s,on):
        """What may change something on the server is refused, whatever caused it. Switched off again after the job: the page then is the user's."""
        s.reading=on; s.ask("Fetch.enable" if on else "Fetch.disable",**({"patterns":[{"urlPattern":"*"}]} if on else {}))
    def grab(s):
        """A picture, for the model. A window that lies under others may give none; then it is brought to the front."""
        for i in range(3):
            try: return Image.open(io.BytesIO(base64.b64decode(s.ask("Page.captureScreenshot",wait=3+3*i,format="png",optimizeForSpeed=True)["data"]))).convert("RGB")
            except TimeoutError: s.ask("Page.bringToFront")
        raise TimeoutError("The browser gives no picture of the page. Is its window minimised?")
    def mark(s):
        """Something that is different once the page is; without a picture."""
        try: return str(s.js("print")).encode()
        except TimeoutError: return str(time.time()).encode()          # busy: not at rest
    def mouse(s,t,x,y,**k): s.ask("Input.dispatchMouseEvent",type=t,x=int(x),y=int(y),**k)
    def move(s,x,y): s.at=(x,y); s.mouse("mouseMoved",x,y)
    def click(s,x,y,b=1,n=1,mod=0):
        k={"button":{1:"left",2:"middle",3:"right"}[b],"clickCount":n,"modifiers":mod}; s.move(x,y); s.mouse("mousePressed",x,y,buttons={1:1,2:4,3:2}[b],**k); time.sleep(s.HOLD); s.mouse("mouseReleased",x,y,**k)
    def with_key(s,k,f):
        old=s.click; s.click=lambda x,y,b=1,n=1:old(x,y,b,n,MOD.get(k,0))
        try: f()
        finally: del s.click
    def pull(s,a,b,steps=12):
        s.move(*a); s.mouse("mousePressed",*a,button="left",buttons=1,clickCount=1); time.sleep(.1)
        for i in range(1,steps+1): s.mouse("mouseMoved",a[0]+(b[0]-a[0])*i/steps,a[1]+(b[1]-a[1])*i/steps,button="left",buttons=1); time.sleep(.025)
        time.sleep(.1); s.mouse("mouseReleased",*b,button="left",clickCount=1)
    def drag(s,a,b): s.click(*a); time.sleep(.1); s.click(*b,1,1,MOD["shift"])
    def wheel(s,x,y,way,n): s.move(x,y); s.mouse("mouseWheel",x,y,deltaX={"left":-100*n,"right":100*n}.get(way,0),deltaY={"up":-100*n,"down":100*n}.get(way,0)); time.sleep(.1)
    def key(s,k):
        P=[p for p in re.split(r"[+\s]+",k.strip()) if p] or ["space"]; mod=0
        for p in P[:-1]: mod|=MOD.get(p.lower(),0)
        c=P[-1]; c=NAMES.get(c.lower(),c)
        if c in KEY: name,code,num,text=KEY[c]
        elif len(c)==1: name,code,num,text=c,("Key"+c.upper() if c.isalpha() else "Digit"+c if c.isdigit() else ""),ord(c.upper()),c
        else: return
        x={"key":name,"code":code,"windowsVirtualKeyCode":num,"modifiers":mod}; ed=[EDIT[c.lower()]] if mod in(2,4) and c.lower() in EDIT else []
        s.ask("Input.dispatchKeyEvent",type="keyDown" if text and not mod&7 else "rawKeyDown",**x,**({"text":text} if text and not mod&7 else {}),**({"commands":ed} if ed else {})); s.ask("Input.dispatchKeyEvent",type="keyUp",**x)
    def type(s,t,ms=4): s.ask("Input.insertText",text=t)          # not through the clipboard: that is the user's
    def answers(s,last,most,quiet=.08):
        t=q=time.time(); n0=last; moved=False
        while time.time()-t<most:
            n=s.mark()
            if n!=n0: n0,q,moved=n,time.time(),True
            elif moved and time.time()-q>quiet: break
            time.sleep(.02)
        return n0
    def settle(s,quiet=.5,limit=20):
        t=q=time.time(); last=s.mark()
        while time.time()-t<limit:
            time.sleep(.1); n=s.mark()
            if n!=last: last,q=n,time.time()
            elif time.time()-q>quiet: return True
        return False
    def close(s,tabs=False):
        """Let go. The tab stays open with what is in it, for the user to check and send; tabs: close it too."""
        s.over=True
        try:
            if s.sid and not s.dead: s.reading and s.read_only(False); s.ask("Emulation.clearDeviceMetricsOverride",wait=3); s.ask("Emulation.setFocusEmulationEnabled",wait=3,enabled=False)
            for t in s.mine if tabs and not s.dead else (): s.ask("Target.closeTarget",None,3,targetId=t)
        except (RuntimeError,TimeoutError): pass
        try: s.ws.close()
        except Exception: pass
def reader(d):
    """The reader of controls.py with the page itself as its source."""
    from controls import Controls
    class Reader(Controls):
        DIRECT=False; FEW=1          # a page may well have two fields and a button
        def ask(s,q,wait=3):
            if q.startswith(("do ","also ","cell ","pick ","put ","seen ")): return {"ok":False,"focus":False}
            try: return d.js(q)
            except TimeoutError: return None          # the page is busy
        def close(s): pass
    return Reader(d)
