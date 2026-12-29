"""Whole tasks in five real apps through the live loop, each in a fresh private desktop, judged from what the app saved.
usage: apptask.py [--per 4] [--modes skip,up,auto] [--apps calc,writer,...] [--out apptask.jsonl] [--check]   (--check: a scripted hand does the tasks, no model)
The same document and target are used for every mode. Two tasks at a time use the model."""
import argparse, json, os, random, signal, threading, time, xml.etree.ElementTree as E
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from delta import DeltaLoop
import delta
from realdesk import RealDesk, LO, CH, FILES, rows, fods
from calctask import read as cells
NS={"t":"text","s":"style","f":"xsl-fo-compatible","d":"drawing","p":"presentation","o":"office"}; Z=lambda k,n:"{urn:oasis:names:tc:opendocument:xmlns:%s:1.0}%s"%(NS[k],n)
HEAD='<?xml version="1.0" encoding="UTF-8"?><office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.'
PARA=["Budget figures are due on Friday.","Travel requests go to the front desk.","Parking is closed for repairs.","Visitors must sign in at reception.","Lunch is served from noon.","Printers were moved to room twelve.","Keys are returned every evening.","Orders above the limit need approval."]
def words(p):
    """[(text, alignment, kind of list, page break)] of every paragraph in a flat ODF text"""
    r=E.parse(p).getroot(); st={}; num={}
    for s in r.iter(Z("s","style")):
        q=s.find(Z("s","paragraph-properties")); st[s.get(Z("s","name"))]=(q is not None and q.get(Z("f","text-align")) or "",q is not None and q.get(Z("f","break-before"))=="page",s.get(Z("s","parent-style-name")))
    for s in r.iter(Z("t","list-style")): num[s.get(Z("s","name"))]="number" if len(s) and s[0].tag==Z("t","list-level-style-number") else "bullet"
    out=[]
    def go(e,ls):
        for c in e:
            if c.tag==Z("t","list"): go(c,num.get(c.get(Z("t","style-name")),ls or "bullet"))
            elif c.tag in (Z("t","p"),Z("t","h")): a=st.get(c.get(Z("t","style-name")),("",False,None)); out.append(("".join(c.itertext()),"center" if a[0]=="center" else "",ls,a[1]))
            else: go(c,ls)
    go(r.find(Z("o","body")),None); return [x for x in out if x[0].strip()]
def deck(p): return [[(f.get(Z("p","class")),"".join(f.itertext()).strip()) for f in g.iter(Z("d","frame")) if f.get(Z("p","class")) in ("title","subtitle","outline")] for g in E.parse(p).getroot().iter(Z("d","page"))]
def save(d,f):
    p=Path(d.tmp)/f; m=p.stat().st_mtime_ns; d.key("Escape"); d.key("Escape"); d.key("ctrl+s"); t=time.time(); again=False
    while p.stat().st_mtime_ns==m and time.time()-t<20:          # a busy computer saves slowly
        time.sleep(.05)
        if time.time()-t>8 and not again: again=True; d.key("ctrl+s")
    d.saved=p.stat().st_mtime_ns!=m; time.sleep(.3); return p
class App:                      # subclasses: files, cmd, KINDS, make(rng,kind) -> task text, result(desk) -> state, want -> state that is right
    kinds=(); cmd=(); files=(); env={}
    def open(s): d=RealDesk(s.cmd,1280,720,s.files,s.env); d.settle(quiet=1,limit=20); return d
class Calc(App):
    kinds=("status","amount","centre"); cmd=LO+["--calc","~/a.fods"]; files=[("a.fods",fods(rows()))]
    def make(s,g,k):
        r=g.randrange(1,25); R=rows(); o=R[r][0]; s.w={(i,j):(v,False) for i,x in enumerate(R) for j,v in enumerate(x)}
        if k=="status": v=g.choice(["Shipped","Returned","Pending"]); s.w[r,6]=(v,False); s.t=(r,6); return f"In this spreadsheet, change the status of order {o} to {v}."
        if k=="amount": v=f"{g.randrange(100,999)}.{g.randrange(1,10)}{g.randrange(1,10)}"; s.w[r,4]=(v,False); s.t=(r,4); return f"In this spreadsheet, change the amount of order {o} to {v}."
        s.w[r,0]=(o,True); s.t=(r,0); return f"In this spreadsheet, centre the text of the cell that contains {o}."
    def result(s,d): a=cells(save(d,"a.fods")); bad=[k for k in {*a,*s.w} if a.get(k)!=s.w.get(k)]; return s.t not in bad,len([k for k in bad if k!=s.t])
class Writer(App):
    kinds=("centre","numbered","pagebreak","insert","word"); NEW=("Bring your badge every day.","Lights go off at eight.","Water is on the second floor."); cmd=LO+["--writer","~/a.fodt"]; files=[("a.fodt",HEAD+'text"><office:body><office:text>'+"".join(f"<text:p>{x}</text:p>" for x in PARA)+"</office:text></office:body></office:document>")]
    def make(s,g,k):
        i=g.randrange(1,8); s.i=i; w=PARA[i].split()[0]; s.w=[(x,"",None,False) for x in PARA]; v=PARA[i].split(); s.new=g.choice(s.NEW); s.old=v[2]; s.v=g.choice(("maybe","never","nearly")); s.k=k
        if k=="insert": s.w.insert(i,(s.new,"",None,False)); return f'Add a new paragraph right before the paragraph that starts with "{w}". Its text: {s.new}'
        if k=="word": v[2]=s.v; s.w[i]=(" ".join(v),"",None,False); return f'In the paragraph that starts with "{w}", replace the word "{s.old}" with "{s.v}".'
        s.w[i]=(PARA[i],"center" if k=="centre" else "","number" if k=="numbered" else None,k=="pagebreak")
        return {"centre":f'Centre the paragraph that starts with "{w}".',"numbered":f'Turn the paragraph that starts with "{w}" into a numbered list. Leave the other paragraphs as they are.',"pagebreak":f'Insert a page break right before the paragraph that starts with "{w}".'}[k]
    def result(s,d):
        a=words(save(d,"a.fodt")); s.got=a; return s.w[s.i] in a and len(a)==len(s.w) and (s.k!="insert" or a==s.w),sum(x not in a for j,x in enumerate(s.w) if j!=s.i)
class Impress(App):
    kinds=("title","layout","newslide"); cmd=LO+["--impress","~/a.fodp"]
    files=[("a.fodp",(Path(__file__).parent/"deck.fodp").read_text())]
    def make(s,g,k):
        s.k=k; s.v=g.choice(["Quarterly results","Welcome aboard","Safety briefing","Project timeline"])
        return {"title":f'Give the slide the title "{s.v}".',"layout":"Change the layout of the slide to one with a title and two content boxes side by side.","newslide":"Add one new slide after this one."}[k]
    def result(s,d):
        a=deck(save(d,"a.fodp")); s.got=a; n=[len(a)]+[sum(c=="outline" for c,_ in a[0]),"".join(t for c,t in a[0] if c=="title"),"".join(t for c,t in a[0] if c=="outline")]; w=[1,1,"",""]
        i={"title":2,"layout":1,"newslide":0}[s.k]; w[i]={"title":s.v,"layout":2,"newslide":2}[s.k]; return n[i]==w[i],sum(x!=y for j,(x,y) in enumerate(zip(n,w)) if j!=i)
PREF={"home":"browser.show_home_button","ask":"download.prompt_for_download","camera":"profile.default_content_setting_values.media_stream_camera","mic":"profile.default_content_setting_values.media_stream_mic","bar":"bookmark_bar.show_on_all_tabs","geo":"profile.default_content_setting_values.geolocation","note":"profile.default_content_setting_values.notifications","side":"browser.show_forward_button","theme":"browser.theme.color_scheme2"}
class Settings(App):
    kinds=("home","ask","camera"); cmd=CH+["about:blank"]; url="chrome://settings/content"
    def open(s): d=super().open(); d.key("ctrl+l"); d.type(s.url); d.key("Return"); time.sleep(1); d.settle(quiet=1,limit=8); return d
    def make(s,g,k): s.k=k; s.w={"home":True,"ask":True,"camera":2}[k]; return {"home":"Make the browser show the home button.","ask":"Make the browser ask where to save each file before downloading it.","camera":"Do not allow any site to use the camera."}[k]
    def result(s,d):
        for p in d.ps[-1:]: os.kill(p.pid,signal.SIGTERM)          # a clean exit writes the settings
        try: d.ps[-1].wait(8)
        except Exception: pass
        for _ in range(25):                                      # the file can be written a little after the process is gone
            try: j=json.load(open(Path(d.tmp)/"p/Default/Preferences"))
            except ValueError: j={}
            a={}
            for k,v in PREF.items():
                x=j
                for q in v.split("."): x=x.get(q) if isinstance(x,dict) else None
                a[k]=x
            if a[s.k]==s.w: break
            time.sleep(.3)
        s.got=a; return a[s.k]==s.w,sum(v not in (None,False,0) for k,v in a.items() if k!=s.k and k!="side")
class Files(App):
    kinds=("trash","rename","folder"); cmd=["nautilus","--new-window","~/Docs"]; files=FILES
    def make(s,g,k):
        n=sorted(Path(x).name for x,_ in FILES); f=g.choice(n); v=g.choice(["archive","shared","urgent","old-plans"]); s.w={"trash":{*n}-{f},"rename":{*n}-{f}|{v+".txt"},"folder":{*n}|{v}}[k]; s.own={f,v,v+".txt"}
        return {"trash":f"Move the file {f} to the trash.","rename":f"Rename the file {f}: replace {f[:-4]} with {v} and keep the ending .txt.","folder":f"Create a new folder named {v} here."}[k]
    def result(s,d): a={x.name for x in (Path(d.tmp)/"Docs").iterdir()}; s.got=sorted(a^s.w); return not (a^s.w)&s.own,len((a^s.w)-s.own)
class Editor(App):               # settings of the GNOME text editor, read from its settings file
    WANT={"lines":("show-line-numbers","true","Show the line numbers next to the text."),"margin":("show-right-margin","true","Show the line that marks the right margin."),"spaces":("indent-style","'space'","Make the Tab key insert spaces instead of tab characters."),"wrap":("wrap-text","false","Stop breaking long lines: turn text wrapping off."),"indent":("auto-indent","false","Turn off automatic indentation."),"spelling":("spellcheck","false","Turn off the spelling check.")}
    DEF={'show-grid': 'false', 'highlight-current-line': 'false', 'use-system-font': 'true', 'discover-settings': 'true', 'show-map': 'false', 'restore-session': 'true', 'show-line-numbers': 'false', 'show-right-margin': 'false', 'indent-style': "'tab'", 'wrap-text': 'true', 'auto-indent': 'true', 'spellcheck': 'true', 'custom-font': "'Monospace 11'", 'style-scheme': "'Adwaita'"}        # another setting that ends up different counts as damage
    kinds=tuple(WANT); env={"GSETTINGS_BACKEND":"keyfile"}
    def __init__(s): s.name="readme"
    def make(s,g,k):
        n=g.choice(["notes","letter","agenda","draft"]); s.cmd=["gnome-text-editor","--standalone",f"~/Docs/{n}.txt"]; s.files=[(f"Docs/{n}.txt","\n".join(g.sample(PARA,5))+"\n")]; s.k=k; return s.WANT[k][2]
    def result(s,d):
        time.sleep(.5); p=Path(d.tmp)/".config/glib-2.0/settings/keyfile"; t=p.read_text() if p.exists() else ""; t=t.split("[org/gnome/TextEditor]")[1].split("\n[")[0] if "[org/gnome/TextEditor]" in t else ""; a=dict(x.split("=",1) for x in t.splitlines() if "=" in x); s.got=a; k,v,_=s.WANT[s.k]
        return a.get(k)==v,sum(x!=k and s.DEF.get(x)!=y for x,y in a.items())
APP={"calc":Calc,"writer":Writer,"impress":Impress,"settings":Settings,"files":Files,"editor":Editor}
HAND={}         # filled by apphand.py
def one(app,kind,mode,seed,gate,limit=30,calls=12):
    a=APP[app](); task=a.make(random.Random(f"{app}{kind}{seed}"),kind); d=a.open(); L=None
    try:
        if mode=="hand": HAND[app,kind](a,d); time.sleep(.5); ok,bad=a.result(d); return {"app":app,"kind":kind,"ok":ok,"bad":bad,"task":task,"got":getattr(a,"got",None)}
        with gate:
            L=DeltaLoop(d,mode,task); L.history=[]; L.log=[]; L.NONCE=random.randrange(256); L.shown=[]; L.PACE=.5; L.used=[]; L.reports=[]; s=last=time.time(); idle=0; L.until=s+limit
            deep=mode=="autocheck5"; deep and L.plan()
            lost=0           # autocheck2: only w counts as finished, and not before anything was done; three replies in a row without a command that works end the run
            while idle<2 and lost<3 and (L.same<7 or not L.NEW) and len(L.log)<calls and time.time()<L.until:
                x=L.acts; L.step(); last=time.time() if L.acts>x else last
                if deep:
                    if L.done(L.acts>x): break
                    lost=0 if L.acts>x else lost+1; continue
                if L.NEW: idle=idle+1 if L.fin and L.history else 0; lost=0 if L.acts>x or L.fin and L.history else lost+1
                else: idle=0 if L.acts>x else idle+1
            e=time.time()
        ok,bad=a.result(d); return {"app":app,"kind":kind,"mode":mode,"seed":seed,"task":task,"ok":ok,"bad":bad,"saved":getattr(d,"saved",None),"secs":last-s,"total_s":e-s,"why":L.reader and L.reader.why,"replies":[x[1][:200] for x in L.shown],"acts":L.history,"used":L.used,"thoughts":L.thoughts,"reports":L.reports,"got":getattr(a,"got",None),"calls":[{k:c.get(k) for k in ("total","ttft","tokens","out","list","how","ax_ms","base")} for c in L.log]}
    finally:
        if L and L.reader: L.reader.close()
        d.close()
def main():
    p=argparse.ArgumentParser(); p.add_argument("--per",type=int,default=4); p.add_argument("--first",type=int,default=0); p.add_argument("--modes",default="skip,up,auto"); p.add_argument("--apps",default=",".join(APP)); p.add_argument("--out",default="apptask.jsonl"); p.add_argument("--check",action="store_true"); p.add_argument("--workers",type=int,default=5); a=p.parse_args(); gate=threading.Semaphore(2); t=time.time()
    if a.check: import apphand; HAND.update(apphand.HAND)
    J=[(x,k,m,s) for s in range(a.first,a.first+(1 if a.check else a.per)) for x in a.apps.split(",") for k in APP[x].kinds for m in (["hand"] if a.check else random.sample(a.modes.split(","),len(a.modes.split(","))))]
    def go(j):
        for i in range(2):
            try: return one(*j,gate)
            except Exception as e: r={"app":j[0],"kind":j[1],"mode":j[2],"seed":j[3],"error":repr(e)[:300]}
        return r
    out=None if a.check else open(Path(__file__).parent.parent/"results"/a.out,"a",buffering=1)
    with ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(go,J): print(json.dumps(r)[:600]) if a.check or "error" in r else None; out and out.write(json.dumps(r)+"\n")
    print(len(J),"tasks in",round(time.time()-t),"s")
if __name__=="__main__": main()
