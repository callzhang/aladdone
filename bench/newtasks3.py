"""A third batch: twenty more kinds of task, four for each app, written by someone who knew nothing about how the tested programs do.
Tasks and judges were fixed before any program ran them.
check with: newtasks3.py [--seeds 990,991,992] [--only link,paper] [--workers 3]  (for every kind and seed: a scripted hand does the task and must be judged right without damage;
the untouched document must be refused without damage; the same hand on a wrong target must do that wrong thing completely and be refused)"""
import collections, colorsys, copy, json, os, random, re, signal, subprocess, time, xml.etree.ElementTree as E, zipfile
from pathlib import Path
from urllib.parse import unquote
import apptask
from apptask import App, Calc, Writer, Impress, Files, PARA, Z, save, rows
from newtasks2 import Settings2, Slow, COSTS, MONTHS, MONEY, SLIDES, T, P, txt, paras, lost, slides, read, costs
from realdesk import RealDesk
CH=lambda n:"{urn:oasis:names:tc:opendocument:xmlns:chart:1.0}"+n; CF=lambda n:"{urn:oasis:names:tc:opendocument:xmlns:config:1.0}"+n; HREF="{http://www.w3.org/1999/xlink}href"
HUE={"yellow":(40,72),"green":(75,170),"blue":(180,255)}
def tone(c):
    """the name of a colour such as #ffff00; None for no colour, white, grey or black"""
    if not re.fullmatch("#[0-9a-f]{6}",(c or "").lower()): return None
    h,s,v=colorsys.rgb_to_hsv(*(int(c[i:i+2],16)/255 for i in (1,3,5))); return next((n for n,(a,b) in HUE.items() if a<=h*360<=b),"other") if s>.06 and v>.3 else None
def styles(r,part,*names):
    """a function (family, style name) -> the wanted properties, with what the style inherits"""
    st={}
    for x in r.iter():
        if x.tag in (Z("s","style"),Z("s","default-style")):
            q=x.find(part); st[x.get(Z("s","family")),x.get(Z("s","name"))]=({n:q.get(n) for n in names if q is not None and q.get(n) is not None},x.get(Z("s","parent-style-name")))
    def look(f,n): v,up=st.get((f,n),({},None)); return {**(look(f,up) if up else st.get((f,None),({},))[0]),**v}
    return look
class Calc3(Calc):
    kinds=("mark","filter","freeze","chart")
    def make(s,g,k):
        s.k=k; s.R=[list(x) for x in rows()]
        if k=="mark": s.i=g.randrange(2,24); s.v=g.choice(sorted(HUE)); return f"Give the whole table row of order {s.R[s.i][0]} a {s.v} background, so that this order stands out."
        if k=="filter": s.c=g.choice((2,6)); s.v=g.choice(sorted({r[s.c] for r in s.R[1:]})); return f"Show only the orders with the {('city','status')[s.c==6]} {s.v} in this table. The other orders must stay in the file, just out of sight."
        if k=="freeze": s.v=g.choice(["row","column"]); return "Make sure that the "+("header row stays" if s.v=="row" else "column with the order numbers stays")+" in view when I scroll "+("down" if s.v=="row" else "to the right")+" in this table."
        s.files=[("a.fods",re.sub(r'<table:table-row><table:table-cell office:value-type="string"><text:p>Total</text:p></table:table-cell></table:table-row>',"",costs()))]; s.R=[["Month",*COSTS],*[[m,*map(str,x)] for m,x in zip(MONTHS,MONEY)]]; s.c=g.randrange(len(COSTS))
        return f"Add a column chart to this sheet that shows the costs for {COSTS[s.c]}, and nothing else, with one column for every month. The names of the months are written below the columns."
    def result(s,d): save(d,"a.fods"); return s.judge(d)
    def judge(s,d):
        r=E.parse(Path(d.tmp)/"a.fods").getroot(); S=[t for t in r.iter(T("table")) if t.get(T("name"))!="local-table"]; t=S[0]; w={(i,j):v for i,q in enumerate(s.R) for j,v in enumerate(q)}; charts=[(c,o) for o in r.iter(Z("o","document")) if o is not r for c in o.iter(CH("chart"))]
        for e in [*t.iter()]:                             # charts hang in the sheet and hold small tables of their own
            for c in [*e]:
                if c.tag==T("shapes") or c.tag.startswith(Z("d","")): e.remove(c)
        look=styles(r,Z("s","table-cell-properties"),Z("f","background-color")); num=lambda e,n:int(e.get(T(f"number-{n}-repeated"),"1")); cols=[c.get(T("default-cell-style-name")) for c in t.iter(T("table-column")) for _ in range(min(num(c,"columns"),99))]; x={}; tint={}; V=[]
        for q in t.iter(T("table-row")):
            j=0; n=min(num(q,"rows"),99); i=len(V); V+=[q.get(T("visibility"),"visible")=="visible"]*n
            for c in q:
                for z in range(j,min(j+num(c,"columns"),99)):
                    v="\n".join(paras(c)); y=tone(look("table-cell",c.get(T("style-name")) or (cols[z] if z<len(cols) else None)).get(Z("f","background-color")))
                    for u in range(i,i+n): v and x.update({(u,z):v}); y and u<len(s.R) and z<7 and tint.update({(u,z):y})
                j+=num(c,"columns")
        bad=sum(x.get(k)!=w.get(k) for k in {*x,*w})+len(S)-1; s.got={"cells":bad}
        if s.k=="mark": s.got["colours"]=[[i,z,v] for (i,z),v in sorted(tint.items())][:20]; return all(tint.get((s.i,z))==s.v for z in range(7)),bad+sum(i!=s.i for i,_ in tint)
        if s.k=="filter":
            s.got["seen"]=[i for i,v in enumerate(V[:len(s.R)]) if v]
            return s.got["seen"]==[0]+[i for i,q in enumerate(s.R) if i and q[s.c]==s.v],bad
        if s.k=="freeze":
            I={y.get(CF("name")):y.text for y in r.iter(CF("config-item"))}; s.got["frozen"]=f=[int(I.get(a+"SplitPosition") or 0) if I.get(a+"SplitMode")=="2" else 0 for a in ("Vertical","Horizontal")]; return f==([1,0] if s.v=="row" else [0,1]),bad
        got=[]; a=lambda q:re.findall(r"([A-Z]+)(\d+)",(q or "").replace("$",""))
        for c,o in charts:
            look=styles(o,Z("s","chart-properties"),CH("vertical")); st=[p.get(CH("style-name")) for p in c.iter(CH("plot-area"))]
            got.append([c.get(CH("class")),any(look("chart",n).get(CH("vertical"))=="true" for n in st),[a(q.get(CH("values-cell-range-address"))) for q in c.iter(CH("series"))],[a(q.get(T("cell-range-address"))) for q in c.iter(CH("categories"))]])
        s.got["charts"]=json.loads(json.dumps(got)); L="BCDEF"[s.c]; return s.got["charts"]==[["chart:bar",False,[[[L,"2"],[L,"13"]]],[[["A","2"],["A","13"]]]]],bad+max(0,len(charts)-1)
class Writer3(Writer):
    kinds=("link","paper","size","comment"); SPOT=[(0,"Budget figures"),(1,"front desk"),(3,"reception"),(5,"room twelve"),(7,"approval")]; PAPER={"A4":(210,297),"A5":(148,210),"Legal":(215.9,355.6)}
    def make(s,g,k):
        s.k=k
        if k=="link": s.i=g.randrange(5); s.v=g.choice(["https://intranet.example.com","https://help.example.org","https://forms.example.net"]); return f'Turn the text "{s.SPOT[s.i][1]}" in this document into a link to {s.v}'
        if k=="paper": s.v=g.choice(sorted(s.PAPER)),g.choice(["portrait","landscape"]); return f"This document will be printed on {s.v[0]} paper in {s.v[1]} format. Set up the page for that."
        if k=="size": s.v=g.choice([10,14,16,18]); return f"Set all the text of this document to font size {s.v}."
        s.i=g.randrange(1,7); s.v=g.choice(["Is this still true?","Please check with the office","Can we say this shorter?"]); return f'Attach a comment to the paragraph that starts with "{PARA[s.i].split()[0]}". The comment says: {s.v}'
    def result(s,d): save(d,"a.fodt"); return s.judge(d)
    def judge(s,d):
        r=E.parse(Path(d.tmp)/"a.fodt").getroot(); b=r.find(Z("o","body")); N=[]; up={c:e for e in b.iter() for c in e}
        for n in [*b.iter(Z("o","annotation"))]:          # take the comments out, so that only the text is left
            p=up[n]; q=p
            while q.tag not in P and q in up: q=up[q]
            i=list(p).index(n); t=n.tail or ""
            if i: p[i-1].tail=(p[i-1].tail or "")+t
            else: p.text=(p.text or "")+t
            p.remove(n); N.append((q," ".join(paras(n))))
        a=paras(b); L=[[txt(x),(x.get(HREF) or "").rstrip("/")] for x in b.iter(Z("t","a"))]; N=[[txt(q),v] for q,v in N]; bad=lost(PARA,a)+lost(a,PARA)+(not lost(PARA,a) and a!=PARA); s.got={"text":a if bad else "same","links":L,"comments":N}
        if s.k=="link": w=[s.SPOT[s.i][1],s.v]; return w in L,bad+len(N)+len([x for x in L if x!=w])
        if s.k=="comment": w=[PARA[s.i],s.v]; return w in N,bad+len(L)+max(0,len(N)-(w in N))
        if s.k=="size":
            look=styles(r,Z("s","text-properties"),Z("f","font-size")); F=collections.Counter()
            def go(e,z):
                if e.tag==Z("t","span"): st=e.get(Z("t","style-name")); z=look("text",st).get(Z("f","font-size"),z)
                F[z]+=len((e.text or "").strip())
                for c in e: go(c,z); F[z]+=len((c.tail or "").strip())
            for p in b.iter():
                if p.tag in P: go(p,look("paragraph",p.get(Z("t","style-name"))).get(Z("f","font-size")))
            s.got["sizes"]=F={str(k):n for k,n in F.items() if n}; return {*F}=={f"{s.v}pt"},bad+len(L)+len(N)
        M={m.get(Z("s","name")):m.get(Z("s","page-layout-name")) for m in r.iter(Z("s","master-page"))}; use={y.get(Z("s","name")):y.get(Z("s","master-page-name")) for y in r.iter(Z("s","style"))}; m=next((use[n] for p in b.iter() if p.tag in P and (n:=p.get(Z("t","style-name"))) and use.get(n)),"Standard")
        q=next(x for x in r.iter(Z("s","page-layout")) if x.get(Z("s","name"))==M[m]).find(Z("s","page-layout-properties")); mm=[round(float(re.sub("[a-z]","",v))*{"in":25.4,"cm":10,"mm":1,"pt":25.4/72}[re.sub("[^a-z]","",v)],1) for v in (q.get(Z("f","page-width")),q.get(Z("f","page-height")))]
        w=sorted(s.PAPER[s.v[0]],reverse=s.v[1]=="landscape"); s.got["page"]=mm; return all(abs(x-y)<1.5 for x,y in zip(mm,w)),bad+len(L)+len(N)
class Impress3(Impress):
    kinds=("skip","twin","back","unline"); files=[("a.fodp",slides())]
    def make(s,g,k):
        s.k=k; s.i=g.randrange(1,5); t=SLIDES[s.i][0]
        if k=="skip": return f'The slide with the title "{t}" should stay in the file, but it must not be shown when I give the presentation. Set that up.'
        if k=="twin": return f'Make a copy of the slide with the title "{t}". The copy comes right after it.'
        if k=="back": s.v=g.choice(sorted(HUE)); return f'Give the slide with the title "{t}" a {s.v} background. Leave the other slides as they are.'
        s.j=g.randrange(2); return f'On the slide with the title "{t}", remove the bullet point "{SLIDES[s.i][1][s.j]}".'
    def result(s,d): save(d,"a.fodp"); return s.judge(d)
    def judge(s,d):
        p=Path(d.tmp)/"a.fodp"; r=E.parse(p).getroot(); a=read(p); o=[(x,tuple(y),"","") for x,y in SLIDES]; look=styles(r,Z("s","drawing-page-properties"),Z("p","visibility"),Z("d","fill"),Z("d","fill-color")); G=[look("drawing-page",x.get(Z("d","style-name"))) for x in r.iter(Z("d","page"))]
        hid=[x[0] for x,q in zip(a,G) if q.get(Z("p","visibility"))=="hidden"]; col=[[x[0],tone(q.get(Z("d","fill-color"))) or "plain"] for x,q in zip(a,G) if q.get(Z("d","fill")) not in (None,"none")]; col=[x for x in col if x[1]!="plain"]
        M=sum(q.get(Z("d","fill")) not in (None,"none") and tone(q.get(Z("d","fill-color"))) is not None for q in (look("drawing-page",m.get(Z("d","style-name"))) for m in r.iter(Z("s","master-page"))))
        t=SLIDES[s.i][0]; w=list(o); s.got={"slides":[list(x) for x in a] if a!=o else "same","hidden":hid,"colours":col,"master":M}; side=len(hid)*(s.k!="skip")+(len(col)+M)*(s.k!="back")
        if s.k=="skip": return t in hid,lost(o,a)+lost(a,o)+(not lost(o,a) and a!=o)*(len(a)==5)+len([x for x in hid if x!=t])+side
        if s.k=="back": return [t,s.v] in col,lost(o,a)+lost(a,o)+len([x for x in col if x[0]!=t])+M+side
        if s.k=="twin": w.insert(s.i,o[s.i]); return a==w,lost(o,a)+lost(a,w)+side
        y=o[s.i]; w[s.i]=(y[0],(y[1][1-s.j],),"",""); return w[s.i] in a and len(a)==5,lost(w[:s.i]+w[s.i+1:],a)+max(0,len(a)-5)+(y[1][1-s.j] not in [z for x in a if x[0]==t for z in x[1]])+side
class Settings3(Settings2):
    kinds=("zoom","folder","popup","notranslate"); LANG={"Danish":"da","French":"fr","Polish":"pl","Spanish":"es","Turkish":"tr"}; DIRS=["Invoices","Projects","Receipts"]; files=[(f"{x}/readme.txt",f"This is the folder {x}.\n") for x in DIRS]
    SITE="profile.content_settings.exceptions."; TYPES="popups cookies javascript images notifications geolocation media_stream_camera media_stream_mic automatic_downloads".split()
    def make(s,g,k):
        s.k=k; s.v=g.choice({"zoom":[90,110,125,150],"folder":s.DIRS,"popup":["portal.example.com","booking.example.org","payroll.example.net"],"notranslate":sorted(s.LANG)}[k])
        return {"zoom":f"Make the browser show all web pages at {s.v}% of their normal size from now on.","folder":f"Files that I download with the browser should be saved in the folder {s.v} in my home folder from now on.","popup":f"Pop-up windows of the site {s.v} are blocked, but I need them. Allow them for this site only.","notranslate":f"I can read {s.v}. Make the browser never offer to translate pages in {s.v}."}[k]
    def result(s,d):
        q=d.ps[-1]
        if q.poll() is None:                               # a clean exit writes the settings
            os.kill(q.pid,signal.SIGTERM)
            try: q.wait(30)
            except subprocess.TimeoutExpired: pass
        for _ in range(25):                                # the file can be written a little after the process is gone
            r=s.judge(d)
            if r[0]: break
            time.sleep(.3)
        return r
    def judge(s,d):
        try: j=json.load(open(Path(d.tmp)/"p/Default/Preferences"))
        except ValueError: j={}
        def get(k,v=None):
            x=j
            for y in k.split("."): x=x.get(y) if isinstance(x,dict) else None
            return v if x is None else x
        sites=[[y,re.sub(r"^(https?://)?(\[\*\.\])?|(:\d+|:\*)?(,.*)?$","",u),x.get("setting")] for y in s.TYPES for u,x in get(s.SITE+y,{}).items() if isinstance(x,dict)]; z=[*get("partition.default_zoom_level",{}).values()]
        a={"zoom":round(100*1.2**z[0]) if z else 100,"folder":(get("download.default_directory") or d.tmp+"/Downloads").rstrip("/").removeprefix(d.tmp+"/"),"popup":sites,"notranslate":sorted(get("translate_blocked_languages",["en"]))}; w={"zoom":s.v,"folder":s.v,"popup":[["popups",s.v,1]],"notranslate":sorted(["en",s.LANG.get(s.v)]) if s.k=="notranslate" else 0}[s.k]; o={"zoom":100,"folder":"Downloads","popup":[],"notranslate":["en"]}
        b={k:x for k,v in s.KEEP.items() if k!="partition.default_zoom_level" and (x:=get(k)) is not None and x!=v}; b.update({k:x for k,(n,v) in s.SEE.items() if (x:=get(n,v))!=v}); b.update({"translate_allowlists":x for x in [get("translate_allowlists")] if x}); s.got=[a,b]; y=a[s.k]; bad=len(b)+sum(a[k]!=v for k,v in o.items() if k!=s.k)
        if s.k in ("zoom","folder"): return y==w,bad
        return all(x in y for x in w),bad+len([x for x in y if x not in w])+(s.k=="notranslate" and "en" not in y)
class Files3(Files):
    kinds=("restore","unzip","newer","pin"); TOP="agenda.txt budget.csv contacts.csv letter.txt minutes.txt prices.csv".split(); SUB={"Contracts":["lease.txt"],"Inbox":["budget.csv","contacts.csv","prices.csv","reply.txt"],"Reports":["spring.txt","summer.txt"]}
    ZIP={f"{m}-invoices.zip":[f"{m}-{i}.txt" for i in (1,2,3)] for m in ("april","may")}; GONE=["floor-plan.txt","handbook.txt","holidays.txt"]
    files=[(f"Docs/{x}",f"text of {x}, version one\n") for x in TOP]+[(f"Docs/{q}/{f}",f"text of {f}, version two\n") for q,L in SUB.items() for f in L]
    def open(s):
        d=RealDesk(["true"],1280,720,s.files,s.env); r=Path(d.tmp); t=r/".local/share/Trash"          # what cannot be given as text files is made before the app starts
        for z,L in s.ZIP.items():
            with zipfile.ZipFile(r/"Docs"/z,"w") as f: [f.writestr(x,f"text of {x}\n") for x in L]
        for x in ("files","info"): (t/x).mkdir(parents=True)
        for i,x in enumerate(s.GONE): (t/"files"/x).write_text(f"text of {x}\n"); (t/"info"/(x+".trashinfo")).write_text(f"[Trash Info]\nPath={r}/Docs/{x}\nDeletionDate=2026-03-0{i+2}T10:00:00\n")
        d.spawn([c.replace("~",d.tmp) for c in s.cmd]); d.settle(quiet=1,limit=20); return d
    def make(s,g,k):
        s.k=k; s.v=g.choice({"restore":s.GONE,"unzip":sorted(s.ZIP),"newer":["budget.csv","contacts.csv","prices.csv"],"pin":sorted(s.SUB)}[k])
        return {"restore":f"I deleted the file {s.v} from this folder by mistake. Bring it back to where it was.","unzip":f"Unpack {s.v} in this folder, so that the files in it can be used. Keep the zip file.","newer":f"The folder Inbox has a newer version of the file {s.v}. Put it here in place of the old one.","pin":f"Add the folder {s.v} to the bookmarks in the sidebar, so that it is always at hand."}[k]
    def result(s,d): time.sleep(1); return s.judge(d)
    def judge(s,d):
        r=Path(d.tmp); D=r/"Docs"; h=r/".config/gtk-3.0/bookmarks"; B=[unquote(x.split()[0]) for x in (h.read_text() if h.exists() else "").splitlines() if x.strip()]; B=[x.removeprefix(f"file://{D}/") for x in B]; tr={x.name for x in (r/".local/share/Trash/files").glob("*")}
        a={str(x.relative_to(D)):x.read_bytes() for x in D.rglob("*") if x.is_file() and x.name[0]!="."}; w={n[5:]:t.encode() for n,t in s.files}; z={x for x in a if x in s.ZIP}; ch={x for x in w if a.get(x)!=w[x]}; new={x for x in a if x not in w and x not in z}; bad=len({*s.ZIP}-z)+len(set(s.SUB)-{x.name for x in D.iterdir() if x.is_dir()})
        s.got={"changed":sorted(ch),"new":sorted(new),"bookmarks":B,"trash":sorted(tr)}; keep={*s.GONE}
        if s.k=="restore": ok=a.get(s.v)==f"text of {s.v}\n".encode(); new-={s.v}; keep-={s.v}
        elif s.k=="unzip": q={x:x.split("/")[-1] for x in new}; ok=all(any(y==n and a[x]==f"text of {n}\n".encode() for x,y in q.items()) for n in s.ZIP[s.v]); new={x for x,y in q.items() if y not in s.ZIP[s.v]}
        elif s.k=="newer": ok=a.get(s.v)==w["Inbox/"+s.v]; ch-={s.v,"Inbox/"+s.v}
        else: ok=s.v in B; B=[x for x in B if x!=s.v]
        return ok,bad+len(ch)+len(new)+len(keep-tr)+len(B)
APP={"calc3":Calc3,"writer3":Writer3,"impress3":Impress3,"settings3":Settings3,"files3":Files3}; apptask.APP.update(APP)
def hands():
    from apphand import pick as pick_,para
    def pick(d,n):
        for i in range(12):              # on a busy computer the list of controls can come too late
            try: return pick_(d,n)
            except (AttributeError,StopIteration):
                if i==11: raise
                time.sleep(2)
    X=lambda d,*c:subprocess.run(["xdotool",*map(str,c)],env={**os.environ,"DISPLAY":d.name}); W=lambda t:time.sleep(1.7*t); COL={"yellow":0,"blue":152,"green":190}
    def goto(d,r,c): d.key("ctrl+Home"); [d.key("Down") for _ in range(r)]; [d.key("Right") for _ in range(c)]
    def mark(a,d): goto(d,a.i,0); [d.key("shift+Right") for _ in range(6)]; W(.5); d.click(527,85); W(2); d.click(506+COL[a.v],224); W(1)
    def filter_(a,d): goto(d,0,a.c); d.key("ctrl+shift+l"); W(2); d.key("Return"); W(1.5); d.key("alt+Down"); W(2); d.type(a.v); W(1.5); d.key("Return"); W(1.5)
    def freeze(a,d): d.key("alt+v"); W(1.5); d.click(141,477); W(1.5); d.click(480,504 if a.v=="row" else 477); W(1.5)
    def chart(a,d):
        d.key("ctrl+Home"); [d.key("shift+Down") for _ in range(12)]; x=156+82*a.c; X(d,"keydown","ctrl"); d.click(x,176); X(d,"keydown","shift"); d.click(x,380); X(d,"keyup","shift","keyup","ctrl"); W(1); d.click(899,46); W(4); d.click(1057,568); W(2)
    def link(a,d): d.key("ctrl+Home"); d.key("ctrl+f"); W(1.5); d.type(a.SPOT[a.i][1]); d.key("Return"); W(1); d.key("Escape"); W(1); d.key("ctrl+k"); W(3); d.type(a.v); W(1); d.click(839,573); W(1.5)
    def paper(a,d):
        d.key("alt+shift+p"); W(5); d.click(482,123); W(2.5)
        for y,v in zip((227,264),sorted(a.PAPER[a.v[0]],reverse=a.v[1]=="landscape")): d.click(384,y); d.key("ctrl+a"); d.type(f"{v}mm"); d.key("Tab"); W(1)
        d.click(1001,694); W(1.5)
    def size(a,d): d.key("ctrl+a"); d.click(510,85); d.key("ctrl+a"); d.type(str(a.v)); d.key("Return"); W(1.5)
    def comment(a,d): para(d,a.i); W(.5); d.key("ctrl+alt+c"); W(2); d.type(a.v); W(1)
    def slide(a,d): d.click(100,192+92*a.i); W(1.5)
    def skip(a,d): slide(a,d); pick(d,"Slide"); W(1.5); d.click(294,450); W(1.5)
    def twin(a,d): slide(a,d); pick(d,"Slide"); W(1.5); d.click(308,68); W(2)
    def back(a,d): slide(a,d); [(d.click(*p),W(2)) for p in ((1105,250),(1039,306),(1105,287),(1025+COL[a.v],372))]
    def unline(a,d): slide(a,d); [(d.click(300,309+42*a.j),W(1)) for _ in range(2)]; d.key("End"); d.key("shift+Home"); d.key("BackSpace"); d.key("BackSpace" if a.j else "Delete"); W(1)
    def page(d,n,k=0): pick(d,n); W(1.5); d.move(690,500); k and X(d,"click","--repeat",k,5); W(1.5)
    def zoom(a,d): page(d,"Appearance",15); pick(d,"Page zoom"); d.type(str(a.v)); W(.5); d.key("Return"); W(1.5)
    def folder(a,d): page(d,"Downloads"); pick(d,"Change"); W(3); d.type(f"{d.tmp}/{a.v}"); W(1); d.click(1139,692); W(1.5)
    def popup(a,d): page(d,"Privacy and security",15); pick(d,"Site settings"); W(2); X(d,"mousemove",690,500,"click","--repeat",30,5); W(1.5); pick(d,"Pop-ups"); W(2); pick(d,"Add site to allowed"); W(1.5); d.type(a.v); W(1); d.key("Return"); W(1.5)
    def notranslate(a,d): page(d,"Languages",25); d.click(952,653); W(2); d.type(a.v); W(2); pick(d,a.v); W(.5); d.click(846,609); W(1.5)
    def at(n): i=sorted([*Files3.TOP,*Files3.SUB,*Files3.ZIP],key=str.lower).index(n); return 478+167*(i%4),210+139*(i//4)
    def menu(d,*k): d.move(20,20); d.key("shift+F10"); W(2); [(d.key(x),W(.4)) for x in k]; d.key("Return"); W(2)
    def restore(a,d): d.click(260,312); W(2.5); d.click(812-167*a.GONE.index(a.v),256); W(1); menu(d,"Up","Up")
    def unzip(a,d): d.click(*at(a.v)); W(1); menu(d,"Down"); W(2)
    def newer(a,d): d.click(*at("Inbox")); d.key("Return"); W(2); d.click(478+167*a.SUB["Inbox"].index(a.v),210); W(1); d.key("ctrl+c"); d.key("alt+Up"); W(2.5); d.key("ctrl+v"); W(2.5); d.click(709,245); W(2)
    def pin(a,d): d.click(*at(a.v)); d.key("Return"); W(2); d.key("ctrl+d"); W(1.5)
    return dict(zip([(x,k) for x in APP for k in APP[x].kinds],(mark,filter_,freeze,chart,link,paper,size,comment,skip,twin,back,unline,zoom,folder,popup,notranslate,restore,unzip,newer,pin)))
def other(a):
    """the same task with a wrong target: what a mix-up would do"""
    b=copy.copy(a); n=lambda L,x:next(y for y in L if y!=x); k=a.k
    if k in ("mark","link","comment","skip","twin","back"): b.i=n((3,2),a.i)
    elif k=="filter": b.v=n([r[a.c] for r in a.R[1:]],a.v)
    elif k=="freeze": b.v=n(("row","column"),a.v)
    elif k=="chart": b.c=n((1,2),a.c)
    elif k=="paper": b.v=(a.v[0],n(("portrait","landscape"),a.v[1]))
    elif k=="size": b.v=n((14,16),a.v)
    elif k=="unline": b.j=1-a.j
    else: b.v=n({"zoom":[110,125],"folder":Settings3.DIRS,"popup":["portal.example.com","booking.example.org"],"notranslate":["Danish","Polish"],"restore":Files3.GONE,"unzip":sorted(Files3.ZIP),"newer":["budget.csv","prices.csv"],"pin":["Contracts","Reports"]}[k],a.v)
    return b
if __name__=="__main__":
    import argparse, traceback; from concurrent.futures import ThreadPoolExecutor
    p=argparse.ArgumentParser(); p.add_argument("--seeds",default="990"); p.add_argument("--only",default=""); p.add_argument("--workers",type=int,default=3); o=p.parse_args(); H=hands()
    def go(j):
        x,k,seed,how=j; a=APP[x](); task=a.make(random.Random(f"{x}{k}{seed}"),k); d=None
        try:
            d=a.open(); b=other(a) if how=="wrong" else a
            if how!="none": H[x,k](b,Slow(d))
            ok,bad=a.result(d); json.dumps(a.got); did=how!="wrong" or b.judge(d)[0]      # a wrong hand counts only if its own, wrong task is done
            return {"right":ok is True and bad==0,"none":ok is False and bad==0,"wrong":ok is False and did}[how],f"{task} {ok} {bad} {did} {json.dumps(a.got)}"
        except Exception: return False,traceback.format_exc()[-500:]
        finally: d and d.close()
    J=[(x,k,int(s),h) for s in o.seeds.split(",") for x,k in H if not o.only or k in o.only.split(",") for h in ("right","none","wrong")]; n=0
    with ThreadPoolExecutor(o.workers) as ex:
        for j,(ok,t) in zip(J,ex.map(go,J)): n+=ok; print("ok  " if ok else "FAIL",*j,t[:600],flush=True)
    print(n,"of",len(J),"checks passed")
