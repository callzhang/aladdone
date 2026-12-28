"""Private Xvfb + Chrome desktop: X11 screen capture, XTEST input, DevTools read-back of the page's own log."""
import ctypes as C, base64, io, json, os, shutil, signal, socket, subprocess, tempfile, time, urllib.request
from PIL import Image
from websockets.sync.client import connect
try: X=C.CDLL("libX11.so.6"); T=C.CDLL("libXtst.so.6")
except OSError: X=T=None          # another system: only the user's own browser can be used there (hand/live.py)
if X: X.XOpenDisplay.restype=C.c_void_p; X.XDefaultRootWindow.restype=C.c_ulong; X.XStringToKeysym.restype=C.c_ulong
class XI(C.Structure): _fields_=[("w",C.c_int),("h",C.c_int),("xo",C.c_int),("fmt",C.c_int),("data",C.POINTER(C.c_char)),("bo",C.c_int),("u",C.c_int),("bbo",C.c_int),("pad",C.c_int),("depth",C.c_int),("bpl",C.c_int)]
if X: X.XGetImage.restype=C.POINTER(XI)
class Desk:
    W,H=1280,720
    def __init__(s,url,flags=(),h=720):
        with socket.socket() as k: k.bind(("127.0.0.1",0)); port=k.getsockname()[1]
        s.H=h; s.tmp=tempfile.mkdtemp(prefix="bench-"); s.ch=s.ws=None
        r,w=os.pipe()        # Xvfb picks a free display itself and reports the number
        s.xv=subprocess.Popen(["Xvfb","-displayfd",str(w),"-screen","0",f"1280x{h}x24"],pass_fds=(w,),stderr=subprocess.DEVNULL); os.close(w)
        with os.fdopen(r) as f: s.name=":"+f.readline().strip()
        try: s.start(url,port,flags)
        except BaseException: s.close(); raise
    def start(s,url,port,flags):
        env={**os.environ,"DISPLAY":s.name,"HOME":s.tmp}; env.pop("WAYLAND_DISPLAY",None)
        s.ch=subprocess.Popen(["google-chrome",f"--user-data-dir={s.tmp}/p",f"--remote-debugging-port={port}","--remote-allow-origins=*","--no-first-run","--no-default-browser-check","--kiosk",f"--window-size=1280,{s.H}","--window-position=0,0","--disable-gpu","--ozone-platform=x11","--autoplay-policy=no-user-gesture-required",*flags,url],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        tabs=[]; end=time.time()+45
        while not tabs:
            if time.time()>end: raise RuntimeError("Chrome did not open its DevTools port")
            time.sleep(.2)
            try: tabs=[t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if t["type"]=="page"]
            except OSError: pass
        s.ws=connect(tabs[0]["webSocketDebuggerUrl"],max_size=None); s.n=0
        s.d=C.c_void_p(X.XOpenDisplay(s.name.encode())); s.root=C.c_ulong(X.XDefaultRootWindow(s.d))
        for _ in range(40):
            if s.js("document.readyState")=="complete": break
            time.sleep(.1)
        time.sleep(.5)
    def cdp(s,m,**p):
        s.n+=1; s.ws.send(json.dumps({"id":s.n,"method":m,"params":p}))
        while True:
            r=json.loads(s.ws.recv())
            if r.get("id")==s.n: return r
    def js(s,e):
        r=s.cdp("Runtime.evaluate",expression=e,returnByValue=True,awaitPromise=True)
        return r.get("result",{}).get("result",{}).get("value")
    def grab(s):
        p=X.XGetImage(s.d,s.root,0,0,s.W,s.H,C.c_ulong(0xFFFFFFFF),2); im=p.contents
        b=C.string_at(im.data,im.bpl*im.h); X.XDestroyImage(p)
        return Image.frombuffer("RGB",(s.W,s.H),b,"raw","BGRX",0,1)
    def mark(s): return s.grab().tobytes()          # to see whether something has changed
    def move(s,x,y): T.XTestFakeMotionEvent(s.d,-1,int(x),int(y),C.c_ulong(0)); X.XFlush(s.d)
    HOLD=0           # seconds a mouse button stays down; with 0 some LibreOffice buttons do not notice the click
    def button(s,b,down): T.XTestFakeButtonEvent(s.d,b,down,C.c_ulong(0)); X.XFlush(s.d)
    def click(s,x,y,b=1):
        s.move(x,y); s.button(b,1); s.HOLD and time.sleep(s.HOLD); s.button(b,0)
    def with_key(s,k,f):
        """Do f while key k is held down."""
        e={**os.environ,"DISPLAY":s.name}; subprocess.run(["xdotool","keydown",k],env=e)
        try: f(); time.sleep(.05)
        finally: subprocess.run(["xdotool","keyup",k],env=e)
    def answers(s,last,most,quiet=.08):
        """Wait until the screen has changed from last and then rested for a moment, at most so long. Returns the new screen."""
        t=q=time.time(); n0=last; moved=False
        while time.time()-t<most:
            n=s.grab().tobytes()
            if n!=n0: n0,q,moved=n,time.time(),True
            elif moved and time.time()-q>quiet: break
            time.sleep(.02)
        return n0
    def pull(s,a,b,steps=12):
        """Drag with the button held down from a to b. A busy app is given time: first until it shows that something is being dragged, then until it has followed."""
        s.move(*a); time.sleep(.05); n=s.grab().tobytes(); s.button(1,1); time.sleep(.12); r=((b[0]-a[0])**2+(b[1]-a[1])**2)**.5 or 1; f=min(1,16/r); at=lambda k:s.move(a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k)
        at(f/2); time.sleep(.03); at(f); n=s.answers(n,1.2)
        for i in range(1,steps+1): at(f+(1-f)*i/steps); time.sleep(.025)
        n=s.answers(n,.8,.12)
        for k in (2,1,0): s.move(b[0]+k,b[1]); time.sleep(.04)          # a drop is taken only where the pointer has just moved
        time.sleep(.06); s.button(1,0)
    def wheel(s,x,y,way,n):
        s.move(x,y); time.sleep(.03); b={"up":4,"down":5,"left":6,"right":7}[way]
        for _ in range(n): s.button(b,1); s.button(b,0); time.sleep(.02)
    def drag(s,a,b):
        """Click at a, then shift+click at b: everything between is selected."""
        s.click(*a); time.sleep(.15); e={**os.environ,"DISPLAY":s.name}; subprocess.run(["xdotool","keydown","shift"],env=e); s.click(*b); time.sleep(.05); subprocess.run(["xdotool","keyup","shift"],env=e)
    def key(s,k):
        subprocess.run(["xdotool","key","--clearmodifiers",k],env={**os.environ,"DISPLAY":s.name})
    def type(s,t,ms=4): subprocess.run(["xdotool","type","--delay",str(ms),t],env={**os.environ,"DISPLAY":s.name})
    def close(s):
        if s.ws: s.ws.close()
        if s.ch:             # own process group: helpers go too
            for sig in (signal.SIGTERM,signal.SIGKILL):
                try: os.killpg(s.ch.pid,sig); s.ch.wait(5); 
                except (ProcessLookupError,subprocess.TimeoutExpired): pass
        s.xv.terminate(); s.xv.wait(); shutil.rmtree(s.tmp,ignore_errors=True)
def jpeg(im,w=None,q=75):
    if w and w!=im.width: im=im.resize((w,im.height*w//im.width),Image.BILINEAR)
    b=io.BytesIO(); im.save(b,"JPEG",quality=q); return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
