"""A real desktop app in its own Xvfb, HOME, D-Bus and settings. Nothing of the user's session is visible to it."""
import json, os, random, re, shutil, signal, subprocess, tempfile, time
from pathlib import Path
import ctypes as C
from desk import Desk, X
HERE=Path(__file__).parent
RC='<?xml version="1.0"?><openbox_config xmlns="http://openbox.org/3.4/rc"><applications><application type="normal"><decor>no</decor><maximized>yes</maximized><focus>yes</focus></application></applications></openbox_config>'
class RealDesk(Desk):
    def __init__(s,cmd,w=1920,h=1080,files=(),env={}):
        s.W,s.H=w,h; s.tmp=tempfile.mkdtemp(prefix="bench-"); s.ps=[]; t=Path(s.tmp); (t/"run").mkdir(mode=0o700); (t/"rc.xml").write_text(RC)
        for n,b in files: p=t/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(b)
        r,wr=os.pipe(); s.ps.append(subprocess.Popen(["Xvfb","-displayfd",str(wr),"-screen","0",f"{w}x{h}x24"],pass_fds=(wr,),stderr=subprocess.DEVNULL,start_new_session=True)); os.close(wr)
        with os.fdopen(r) as f: s.name=":"+f.readline().strip()
        e={k:os.environ[k] for k in ("PATH","LANG") if k in os.environ}
        s.env={**e,"LANG":"en_US.UTF-8","DISPLAY":s.name,"HOME":s.tmp,"XDG_RUNTIME_DIR":s.tmp+"/run","XDG_CONFIG_HOME":s.tmp+"/.config","XDG_DATA_HOME":s.tmp+"/.local/share","XDG_CACHE_HOME":s.tmp+"/.cache","GSETTINGS_BACKEND":"memory","GDK_BACKEND":"x11","GTK_A11Y":"atspi","SAL_USE_VCLPLUGIN":"gtk3","GNOME_ACCESSIBILITY":"1","GTK_USE_PORTAL":"0","GDK_DEBUG":"no-portals","LIBGL_ALWAYS_SOFTWARE":"1","GSK_RENDERER":"cairo",**env}
        try:
            b=subprocess.Popen(["dbus-daemon","--session","--nofork","--print-address=1"],env=s.env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,start_new_session=True); s.ps.append(b); s.env["DBUS_SESSION_BUS_ADDRESS"]=b.stdout.readline().strip()
            subprocess.run(["gdbus","call","--session","--dest","org.a11y.Bus","--object-path","/org/a11y/bus","--method","org.freedesktop.DBus.Properties.Set","org.a11y.Status","IsEnabled","<true>"],env=s.env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            s.spawn(["openbox","--config-file",s.tmp+"/rc.xml"]); s.d=C.c_void_p(X.XOpenDisplay(s.name.encode())); s.root=C.c_ulong(X.XDefaultRootWindow(s.d)); cmd and s.spawn([c.replace("~",s.tmp) for c in cmd])
        except BaseException: s.close(); raise
    def spawn(s,c): s.ps.append(subprocess.Popen(c,env=s.env,cwd=s.tmp,stdout=subprocess.DEVNULL,stderr=open(s.tmp+"/err.log","a"),start_new_session=True))
    def key(s,k):
        names={"enter":"Return","esc":"Escape","escape":"Escape","tab":"Tab","backspace":"BackSpace","delete":"Delete","del":"Delete","up":"Up","down":"Down","left":"Left","right":"Right","pageup":"Prior","page_up":"Prior","pgup":"Prior","pagedown":"Next","page_down":"Next","pgdn":"Next","home":"Home","end":"End","space":"space","ctrl":"ctrl","control":"ctrl","shift":"shift","alt":"alt"}      # common spellings xdotool rejects
        Desk.key(s,"+".join(names.get(x.strip().lower(),x.strip().lower() if re.search(r"[+\s]",k.strip()) and len(x.strip())==1 else x.strip()) for x in re.split(r"[+\s]+",k.strip())))
    def type(s,t,ms=4):
        """Letters beyond ASCII are pasted: as keys some of them get lost."""
        if t.isascii(): return Desk.type(s,t,ms)
        subprocess.run(["xclip","-selection","clipboard","-i"],input=t.encode(),env=s.env,cwd=s.tmp,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); s.key("ctrl+v")
    def settle(s,quiet=1.5,limit=40):
        t=q=time.time(); last=s.grab().tobytes(); start=last
        while time.time()-t<limit:
            time.sleep(.25); n=s.grab().tobytes()
            if n!=last: last,q=n,time.time()
            elif time.time()-q>quiet and n!=start: return True
        return False
    def tree(s):
        r=subprocess.run(["/usr/bin/python3",str(HERE/"a11y.py"),str(s.W),str(s.H)],env=s.env,capture_output=True,text=True,timeout=90); s.log=r.stderr; return json.loads(r.stdout or "[]")
    def close(s):
        for sig in (signal.SIGTERM,signal.SIGKILL):
            for p in reversed(s.ps):
                try: os.killpg(p.pid,sig)
                except ProcessLookupError: pass
            time.sleep(.4)
        for p in Path("/proc").iterdir():        # helpers that D-Bus started on their own
            try:
                if p.name.isdigit() and f"HOME={s.tmp}".encode() in (p/"environ").read_bytes().split(b"\0"): os.kill(int(p.name),signal.SIGKILL)
            except (OSError,PermissionError): pass
        for p in s.ps: p.wait()
        shutil.rmtree(s.tmp,ignore_errors=True)
def rows(seed=5,n=44):
    g=random.Random(seed); F="Amelia Boris Carmen Dmitri Elena Farid Greta Hugo Irina Jonas Keiko Liam Marta Nadia Oscar Priya Quentin Rosa Stefan Tara Umar Vera Wendy Xavier Yusuf Zoe".split(); S="Alden Brandt Castillo Dufour Eriksen Fontaine Gallo Hansen Ivanov Jansen Kovac Lindgren Moreau Novak Okafor Petrov Quist Rossi Schmidt Tanaka Ueda Vargas Weber Xu Yilmaz Zeller".split(); C_="Lisbon Oslo Kyoto Quito Dakar Perth Turin Leeds Izmir Cusco Malmo Ghent".split(); names=[f"{a} {b}" for a in F for b in S]; g.shuffle(names)
    return [["Order","Customer","City","Phone","Amount","Ship date","Status"]]+[[f"SO-{g.randrange(10000,99999)}",names[i],g.choice(C_),f"{g.randrange(200,999)}-{g.randrange(200,999)}-{g.randrange(1000,9999)}",f"{g.randrange(100,9999)}.{g.randrange(10,99)}",f"2026-{g.randrange(1,13):02}-{g.randrange(1,29):02}",g.choice(["Paid","Open","Held","Void"])] for i in range(n)]
def fods(R):
    b="".join("<table:table-row>"+"".join(f'<table:table-cell office:value-type="string"><text:p>{v}</text:p></table:table-cell>' for v in r)+"</table:table-row>" for r in R)
    return f'<?xml version="1.0" encoding="UTF-8"?><office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet"><office:body><office:spreadsheet><table:table table:name="Orders">{b}</table:table></office:spreadsheet></office:body></office:document>'
LO=["soffice","--norestore","--nologo","--nofirststartwizard"]
FILES=[(f"Docs/{n}","sample\n") for n in "budget-2026.txt budget-2025.txt invoice-0417.txt invoice-0471.txt notes-draft.txt notes-final.txt readme.txt roadmap-q1.txt roadmap-q2.txt roadmap-q3.txt team-list.txt travel-plan.txt".split()]
APPS={"calc":(LO+["--calc","~/orders.fods"],[("orders.fods",fods(rows()))]),"writer":(LO+["--writer"],[]),"impress":(LO+["--impress"],[]),"files":(["nautilus","--new-window","~/Docs"],FILES),"editor":(["gnome-text-editor","--standalone","~/Docs/readme.txt"],FILES)}
CH=["google-chrome","--user-data-dir=~/p","--no-first-run","--no-default-browser-check","--disable-gpu","--ozone-platform=x11","--force-renderer-accessibility","--password-store=basic"]
URLS={"settings":"chrome://settings/content","flags":"chrome://flags"}; APPS.update({k:(CH+["about:blank"],[]) for k in URLS})
def targets(app,T,w,h):
    """Fix LibreOffice's offset (toolbars and cells are reported without the menu bar's height); keep names that occur once."""
    mb=next((x["box"][3] for x in T if x["role"]=="menu" and x["name"]=="File"),0) if app in ("calc","writer","impress") else 0; out=[]
    for x in T:
        l,t,r,b=x["box"]
        if mb and x["role"]!="menu" and (x["role"]=="table cell" or (t<90 and x["role"]!="label")): t+=mb; b+=mb
        if (l,t)==(0,0) and x["name"]!="File" or b>h-(60 if mb else 0) or "\n" in x["name"] or not 1<len(x["name"])<50: continue
        out.append({**x,"box":[l,t,r,b]})
    seen=set(); out=[x for x in out if x["role"]!="menu" or not (x["name"] in seen or seen.add(x["name"]))]
    n=[x["name"].lower() for x in out]; return [x for x in out if n.count(x["name"].lower())==1]
def capture(app,w,h,out):
    from PIL import ImageDraw
    d=RealDesk(APPS[app][0],w,h,APPS[app][1])
    try:
        d.settle(limit=15)
        if app in URLS: d.key("ctrl+l"); d.type(URLS[app]); d.key("Return"); time.sleep(1); d.settle(limit=12)
        if app=="impress": d.key("Escape"); time.sleep(1.5)      # close the template chooser
        T=targets(app,d.tree(),w,h); im=d.grab(); im.save(f"{out}/{app}_{w}.png"); json.dump(T,open(f"{out}/{app}_{w}.json","w")); g=ImageDraw.Draw(im); [g.rectangle(x["box"],outline="red") for x in T]; im.save(f"{out}/{app}_{w}_box.png"); print(app,w,len(T),[x["name"][:22] for x in T if x["role"]!="table cell"][:7])
    finally: d.close()
if __name__=="__main__":
    import sys; capture(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
