"""Private Xvfb + Chrome desktop: X11 screen capture, XTEST input, DevTools read-back of the page's own log."""
import ctypes as C, base64, io, json, os, shutil, signal, socket, subprocess, tempfile, time, urllib.request
from PIL import Image
from websockets.sync.client import connect
X=C.CDLL("libX11.so.6"); T=C.CDLL("libXtst.so.6")
X.XOpenDisplay.restype=C.c_void_p; X.XDefaultRootWindow.restype=C.c_ulong; X.XStringToKeysym.restype=C.c_ulong
class XI(C.Structure): _fields_=[("w",C.c_int),("h",C.c_int),("xo",C.c_int),("fmt",C.c_int),("data",C.POINTER(C.c_char)),("bo",C.c_int),("u",C.c_int),("bbo",C.c_int),("pad",C.c_int),("depth",C.c_int),("bpl",C.c_int)]
X.XGetImage.restype=C.POINTER(XI)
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
    def move(s,x,y): T.XTestFakeMotionEvent(s.d,-1,int(x),int(y),C.c_ulong(0)); X.XFlush(s.d)
    def click(s,x,y):
        s.move(x,y); T.XTestFakeButtonEvent(s.d,1,1,C.c_ulong(0)); T.XTestFakeButtonEvent(s.d,1,0,C.c_ulong(0)); X.XFlush(s.d)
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
