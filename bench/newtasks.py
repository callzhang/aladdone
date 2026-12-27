"""Ten kinds of task that our loop was never tuned on. Tasks and judges were fixed before any project (ours included) ran them.
check with: newtasks.py  (a scripted hand does each task once, and each judge must also refuse the untouched document)"""
import random, time, xml.etree.ElementTree as E
from pathlib import Path
import apptask
from apptask import Calc, Writer, Impress, Settings, Files, PARA, Z, save, words, deck, cells, rows
class NCalc(Calc):
    kinds=("delrow","addrow")
    def make(s,g,k):
        s.k=k; s.R=[tuple(x) for x in rows()]; s.r=g.randrange(2,25); s.new=(f"SO-{g.randrange(10000,99999)}",g.choice(["Ada Lovelace","Alan Turing","Grace Hopper"]),g.choice(["Porto","Bergen","Osaka"]))
        return f"In this spreadsheet, delete the whole row of order {s.R[s.r][0]}, so that no empty row is left." if k=="delrow" else f"In this spreadsheet, add a new order in the first empty row below the table. Order: {s.new[0]}, customer: {s.new[1]}, city: {s.new[2]}."
    def result(s,d):
        a=cells(save(d,"a.fods")); n=max(i for i,_ in a)+1; got=[tuple(a.get((i,j),("",))[0] for j in range(7)) for i in range(n)]
        if s.k=="delrow": t=s.R[s.r]; w=[x for x in s.R if x!=t]; s.got=[x for x in got if x not in w][:4]; return got==w or t not in got and ("",)*7 not in got,sum(x not in got for x in w)
        s.got=got[len(s.R):][:4]; return s.got==[(*s.new,"","","","")],sum(x not in got for x in s.R)
class NWriter(Writer):
    kinds=("delete","heading")
    def make(s,g,k): s.k=k; s.i=g.randrange(1,8); w=PARA[s.i].split()[0]; return f'Delete the paragraph that starts with "{w}" completely.' if k=="delete" else f'Turn the paragraph that starts with "{w}" into a heading of level 1.'
    def result(s,d):
        p=save(d,"a.fodt"); a=[x[0] for x in words(p)]; r=E.parse(p).getroot(); up={x.get(Z("s","name")):x.get(Z("s","parent-style-name")) for x in r.iter(Z("s","style"))}; H=set()
        for x in r.find(Z("o","body")).iter():
            if x.tag in (Z("t","p"),Z("t","h")): n=x.get(Z("t","style-name")); (x.tag==Z("t","h") and x.get(Z("t","outline-level"),"1")=="1" or "Heading_20_1" in (n,up.get(n))) and H.add("".join(x.itertext()))
        s.got=[a,sorted(H)]; t=PARA[s.i]; o=[x for x in PARA if x!=t]
        if s.k=="delete": return not any(t.split()[0] in x for x in a) and len(a)==7,sum(x not in a for x in o)
        return t in H,sum(x not in a or x in H for x in o)+(t not in a)
class NImpress(Impress):
    kinds=("content","second")
    def make(s,g,k):
        s.k=k; s.v,s.u=g.sample(["Quarterly results","Welcome aboard","Safety briefing","Project timeline"],2); s.t=g.choice(["Bring your badge","Meet at the gate","Read the manual"])
        return f'Write "{s.t}" into the content box of the slide (the box below the title).' if k=="content" else f'Give this slide the title "{s.v}". Then add a second slide and give it the title "{s.u}".'
    def result(s,d):
        a=deck(save(d,"a.fodp")); s.got=a; T=["".join(t for c,t in x if c=="title") for x in a]; O=["".join(t for c,t in x if c=="outline") for x in a]
        return (O[0]==s.t,(len(a)!=1)+(T[0]!="")) if s.k=="content" else (T==[s.v,s.u],any(O)+(len(a)>2))
class NSettings(Settings):
    kinds=("note","theme")
    def make(s,g,k): s.k=k; s.w=2; return {"note":"Do not allow any site to send notifications.","theme":"Switch the browser to dark mode."}[k]
class NFiles(Files):
    kinds=("movein","dup")
    def make(s,g,k): s.k=k; s.f=g.choice(sorted(Path(x).name for x,_ in s.files)); s.v=g.choice(["archive","shared","urgent","old-plans"]); return f"Create a new folder named {s.v} here and move the file {s.f} into it." if k=="movein" else f"Make a copy of the file {s.f} in this same folder. Any name for the copy is fine."
    def result(s,d):
        r=Path(d.tmp)/"Docs"; a={str(x.relative_to(r)) for x in r.rglob("*") if x.is_file()}; o={Path(x).name for x,_ in s.files}; s.got=sorted(a^o)+[x.name for x in r.iterdir() if x.is_dir()]; new=a-o
        if s.k=="movein": return f"{s.v}/{s.f}" in a and s.f not in a,len(o-a-{s.f})+len(new-{f"{s.v}/{s.f}"})
        return len(new)==1 and s.f[:-4] in next(iter(new)),len(o-a)+max(0,len(new)-1)
APP={"calc+":NCalc,"writer+":NWriter,"impress+":NImpress,"settings+":NSettings,"files+":NFiles}; apptask.APP.update(APP)
def hands():
    from apphand import pick,para
    def goto(d,c): d.key("ctrl+Home"); [d.key("Down") for _ in range(c[0])]; [d.key("Right") for _ in range(c[1])]
    def delrow(a,d): goto(d,(a.r,0)); d.key("shift+space"); d.key("ctrl+minus"); time.sleep(1)
    def addrow(a,d): goto(d,(len(a.R),0)); time.sleep(1.5); [(d.type(x),d.key("Tab"),time.sleep(.2)) for x in a.new]
    def delete(a,d): para(d,a.i); d.key("shift+Down"); d.key("Delete")
    def heading(a,d): para(d,a.i); d.key("ctrl+1"); time.sleep(.5)
    def content(a,d): d.click(534,430); time.sleep(.5); d.type(a.t); time.sleep(.5)
    def second(a,d): d.click(534,252); time.sleep(.5); d.type(a.v); d.key("Escape"); d.key("Escape"); d.key("ctrl+m"); time.sleep(1.5); d.click(534,252); time.sleep(.5); d.type(a.u); time.sleep(.5)
    def sel(a,d): n=sorted(Path(x).name for x,_ in a.files).index(a.f); d.click(478+167*(n%4),210+139*(n//4)); time.sleep(.5)
    def movein(a,d): sel(a,d); d.key("ctrl+x"); d.key("ctrl+shift+n"); time.sleep(1); d.type(a.v); d.key("Return"); time.sleep(1); d.key("Return"); time.sleep(1.5); d.key("ctrl+v"); time.sleep(1.5)
    def dup(a,d): sel(a,d); d.key("ctrl+c"); d.key("ctrl+v"); time.sleep(1.5)
    def theme(a,d): d.key("ctrl+l"); d.type("chrome://settings/appearance"); d.key("Return"); time.sleep(2); pick(d,"Mode"); d.key("d"); d.key("Return"); time.sleep(1)
    return {("calc+","delrow"):delrow,("calc+","addrow"):addrow,("writer+","delete"):delete,("writer+","heading"):heading,("impress+","content"):content,("impress+","second"):second,("settings+","note"):lambda a,d:pick(d,"Notifications","Don"),("settings+","theme"):theme,("files+","movein"):movein,("files+","dup"):dup}
if __name__=="__main__":
    import threading, traceback; from concurrent.futures import ThreadPoolExecutor
    apptask.HAND.update(hands()); apptask.HAND.update({(x+"0",k):lambda a,d:None for x in APP for k in APP[x].kinds}); apptask.APP.update({x+"0":c for x,c in APP.items()}); g=threading.Semaphore(9)
    def go(j):
        try: return apptask.one(*j,"hand",990,g)
        except Exception: return {"app":j[0],"kind":j[1],"error":traceback.format_exc()[-400:]}
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(go,[(x+z,k) for x in APP for k in APP[x].kinds for z in ("","0")]): z=r["app"].endswith("0"); print("ok  " if not "error" in r and (r["ok"] and not r["bad"])!=z and not (z and r["bad"]) else "FAIL",str({k:v for k,v in r.items()})[:420])
