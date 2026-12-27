"""Twenty more kinds of task, four for each app, written by someone who knew nothing about how the tested programs do.
Tasks and judges were fixed before any program ran them.
check with: newtasks2.py [--seeds 990,991,992] [--only sum,sort]  (a scripted hand does each task; each judge must also refuse the untouched document and a plausible wrong result)"""
import collections, copy, json, os, random, re, signal, subprocess, time, xml.etree.ElementTree as E, zipfile
from pathlib import Path
import apptask
from apptask import Calc, Writer, Impress, Settings, Files, PARA, Z, save, rows
from realdesk import fods
T=lambda n:"{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"+n; txt=lambda e:"".join(e.itertext()).strip(); P=(Z("t","p"),Z("t","h"))
paras=lambda e:[t for t in (txt(x) for x in e.iter() if x.tag in P) if t]
lost=lambda want,got:sum((collections.Counter(want)-collections.Counter(got)).values())
def sheets(p):
    """[(name, {(row, column): (text, number, formula)})] of every sheet in a flat ODF file; empty cells are left out"""
    out=[]
    for t in E.parse(p).getroot().iter(T("table")):
        D={}; i=0; out.append((t.get(T("name")),D))
        for r in t.iter(T("table-row")):
            n=int(r.get(T("number-rows-repeated"),"1")); j=0
            for c in r:
                m=int(c.get(T("number-columns-repeated"),"1")); x="\n".join(paras(c)); f=c.get(T("formula"),"")
                if x or f:
                    for y in range(min(n,200)):
                        for z in range(min(m,200)): D[i+y,j+z]=(x,float(c.get(Z("o","value"),"nan")),f)
                j+=m
            i+=n
    return out
MONTHS="January February March April May June July August September October November December".split(); COSTS=["Rent","Travel","Food","Printing","Phones"]; g_=random.Random(8); MONEY=[[g_.randrange(20,900) for _ in COSTS] for _ in MONTHS]
YEAR=[["Month",*COSTS],*[[m,*x] for m,x in zip(MONTHS,MONEY)],["Total"]]
def costs():
    c=lambda v:f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>' if isinstance(v,int) else f'<table:table-cell office:value-type="string"><text:p>{v}</text:p></table:table-cell>'
    return fods([]).replace('"Orders">','"Costs">'+"".join("<table:table-row>"+"".join(map(c,r))+"</table:table-row>" for r in YEAR))
class Calc2(Calc):
    kinds=("sum","sort","city","sheet")
    def make(s,g,k):
        s.k=k; s.R=[tuple(x) for x in rows()]
        if k=="sum":
            s.files=[("a.fods",costs())]; s.c=g.randrange(len(COSTS)); s.w={(i,j):str(v) for i,r in enumerate(YEAR) for j,v in enumerate(r)}
            return f"In the row Total, fill in the total of the column {COSTS[s.c]} for the whole year. Use a formula, so that the total follows when one of the numbers changes. Leave the other columns without a total."
        s.w={(i,j):v for i,r in enumerate(s.R) for j,v in enumerate(r)}
        if k=="sort": s.c=g.choice((1,2,5,6)); return f"Sort the orders in this table by {('','customer','city','','','ship date','status')[s.c]}, "+("earliest first" if s.c==5 else "from A to Z")+". Every order keeps its own data, and the header row stays on top."
        if k=="city":
            n=collections.Counter(r[2] for r in s.R[1:]); s.old=g.choice(sorted(c for c in n if n[c]>1)); s.new=g.choice(["Bergen","Osaka","Porto","Tallinn"]); s.t={x for x,v in s.w.items() if v==s.old}
            return f"All orders from {s.old} have moved to our office in {s.new}. Change the city {s.old} to {s.new} everywhere in this table."
        s.name=g.choice(["Returns","Summary","Contacts","Archive"]); s.v=g.choice(["Work in progress","Checked by Nadia","Draft for March"]); return f'Add a second sheet named {s.name} to this file and write "{s.v}" into its cell A1. Leave the sheet Orders as it is.'
    def result(s,d):
        S=sheets(save(d,"a.fods")); a=next((D for n,D in S if n==("Costs" if s.k=="sum" else "Orders")),S[0][1]); x={k:v[0] for k,v in a.items()}; bad={k for k in {*x,*s.w} if x.get(k)!=s.w.get(k)}; more=len(S)-1
        if s.k=="sum": t=(13,s.c+1); v=a.get(t,("",0,"")); s.got=[v,sorted(bad)[:5]]; return bool(v[2]) and abs(v[1]-sum(r[s.c] for r in MONEY))<.01,len(bad-{t})+more
        if s.k=="city": s.got=[(k,x.get(k)) for k in sorted(bad)][:20]; return all(x.get(k)==s.new for k in s.t),len(bad-s.t)+more
        if s.k=="sort":
            n=max(i for i,_ in x)+1; R=[tuple(x.get((i,j),"") for j in range(7)) for i in range(n)]; R=[r for r in R if any(r)]; s.got=[r[s.c] for r in R][:12]; c=[r[s.c].casefold() for r in R[1:]]
            return R[0]==s.R[0] and c==sorted(c) and len(R)==len(s.R),lost(s.R,R)+max(0,len(R)-len(s.R))+more
        o=[(n,{k:v[0] for k,v in D.items()}) for n,D in S if D is not a]; s.got=[o,sorted(bad)[:5]]; m=next((D for n,D in o if n==s.name),{})
        return m.get((0,0))==s.v,len(bad)+max(0,more-1)+len(m.keys()-{(0,0)})
class Writer2(Writer):
    kinds=("look","move","table","header"); LOOK={"bold":Z("f","font-weight"),"italic":Z("f","font-style"),"underlined":Z("s","text-underline-style")}
    def make(s,g,k):
        s.k=k; s.i=g.randrange(1,7); w=PARA[s.i].split()[0]
        if k=="look": s.v=g.choice(sorted(s.LOOK)); return f'Make the whole paragraph that starts with "{w}" {s.v}.'
        if k=="move": s.v=g.choice(["beginning","end"]); return f'Move the paragraph that starts with "{w}" to the very {s.v} of the document.'
        if k=="table": s.n=g.randrange(3,8),g.randrange(3,6); return f"Put an empty table with {s.n[0]} rows and {s.n[1]} columns at the end of the document, below the last paragraph."
        s.v=g.choice(["Office handbook","House rules 2026","For internal use only","Notes for new staff"]); return f'Give the page a header with the text "{s.v}".'
    def looks(s,r):
        """[(text, looks that every letter has, looks that some letter has)] of every paragraph"""
        st={}; out=[]
        for x in r.iter(Z("s","style")):
            q=x.find(Z("s","text-properties")); q={} if q is None else q
            st[x.get(Z("s","family")),x.get(Z("s","name"))]=({n:a not in ("normal","none","400") for n,k in s.LOOK.items() if (a:=q.get(k)) is not None},x.get(Z("s","parent-style-name")))
        def look(f,n): v,up=st.get((f,n),({},None)); return {**(look(f,up) if up else {}),**v}
        for p in r.find(Z("o","body")).iter():
            if p.tag not in P or not txt(p): continue
            L=[]
            def go(e,v):
                if e.tag==Z("t","span"): v={**v,**look("text",e.get(Z("t","style-name")))}
                w={n for n in v if v[n]}; (e.text or "").strip() and L.append(w)
                for c in e: go(c,v); (c.tail or "").strip() and L.append(w)
            go(p,look("paragraph",p.get(Z("t","style-name")))); out.append((txt(p),set.intersection(*L),set().union(*L)))
        return out
    def result(s,d):
        r=E.parse(save(d,"a.fodt")).getroot(); b=r.find(Z("o","body")); a=paras(b); t=PARA[s.i]; o=[x for x in PARA if x!=t]; tab=list(b.iter(T("table"))); s.got=a; bad=lost(PARA,a)+lost(a,PARA)
        if s.k=="look": L=s.looks(r); s.got=[(x[:12],sorted(v),sorted(m)) for x,v,m in L]; return any(x==t and s.v in v for x,v,_ in L),bad+sum(bool(m-({s.v} if x==t else set())) for x,_,m in L)+len(tab)
        if s.k=="move": return a==([t,*o] if s.v=="beginning" else [*o,t]),bad+(not bad and [x for x in a if x!=t]!=o)+len(tab)
        if s.k=="table":
            n=[]
            for x in tab: R=list(x.iter(T("table-row"))); n.append((len(R),sum(int(c.get(T("number-columns-repeated"),"1")) for c in R[0] if c.tag==T("table-cell"))))
            q=[x for x in b.iter() if x.tag==T("table") or x.tag in P and txt(x)]; s.got=[n,a]; return n==[s.n] and q[-1] is tab[0],bad+max(0,len(tab)-1)
        M=[x for m in r.iter(Z("s","master-page")) for x in m if x.get(Z("s","display"))!="false"]; h,f=([y for x in M if n in x.tag.split("}")[1] for y in paras(x)] for n in ("header","footer")); s.got=[h,f,a]; return bool(h) and {*h}=={s.v},bad+len(f)+len(tab)
SLIDES=[("Welcome",["Who is in the room","Why we meet"]),("Budget",["Costs stay the same","Travel is cheaper"]),("Staff",["Two people join in May","One desk is still free"]),("Schedule",["Move in on Monday","Training on Tuesday"]),("Questions",["Ask at any time","Write to the front desk"])]
def slides():
    x=Impress.files[0][1]; m=re.search(r"<draw:page .*?</draw:page>",x,re.S); p=re.sub(r'<draw:frame draw:style-name="gr[34]".*?</draw:frame>\s*',"",m[0],flags=re.S); out=[]
    for i,(t,b) in enumerate(SLIDES,1):
        q=p.replace('"page1"',f'"page{i}"').replace('page-number="1"',f'page-number="{i}"')
        for new in (f"<text:p>{t}</text:p>","<text:list>"+"".join(f"<text:list-item><text:p>{y}</text:p></text:list-item>" for y in b)+"</text:list>"): q=q.replace(' presentation:placeholder="true"',"",1).replace("<draw:text-box/>",f"<draw:text-box>{new}</draw:text-box>",1)
        out.append(q)
    return x[:m.start()]+"\n".join(out)+x[m.end():]
def read(p):
    """[(title, bullets, speaker notes, other text)] of every slide"""
    out=[]
    for g in E.parse(p).getroot().iter(Z("d","page")):
        n=g.find(Z("p","notes")); N=[] if n is None else [t for f in n.iter(Z("d","frame")) if f.get(Z("p","class"))=="notes" for t in paras(f)]; F={"title":[],"outline":[],"":[]}
        for f in g:
            if f is not n: c=f.get(Z("p","class")); F[c if c in F else ""]+=paras(f)
        out.append((" ".join(F["title"]),tuple(F["outline"])," ".join(N)," ".join(F[""])))
    return out
class Impress2(Impress):
    kinds=("drop","order","notes","bullet"); files=[("a.fodp",slides())]
    def make(s,g,k):
        s.k=k; s.i=g.randrange(1,5); t=SLIDES[s.i][0]; s.o=[(a,tuple(b),"","") for a,b in SLIDES]; x=s.o[s.i]; r=s.o[:s.i]+s.o[s.i+1:]
        if k=="drop": return f'Delete the slide with the title "{t}" from this presentation.'
        if k=="order": s.v="last" if s.i<4 and g.random()<.5 else "first"; s.w=[*r,x] if s.v=="last" else [x,*r]; return f'Move the slide with the title "{t}" so that it becomes the {s.v} slide of the presentation.'
        s.v=g.choice(["Thank everyone for coming","Mention the new phone list","Keep this part short"] if k=="notes" else ["Bring your own laptop","Coffee is in the hall","Details follow by mail"])
        return f'Write this speaker note for the slide with the title "{t}": {s.v}' if k=="notes" else f'On the slide with the title "{t}", add one more bullet point at the end of the list: {s.v}'
    def result(s,d):
        a=read(save(d,"a.fodp")); s.got=a; x=s.o[s.i]; r=[y for y in s.o if y!=x]; T_=[y[0] for y in a]
        if s.k=="drop": return x[0] not in T_ and len(a)==4,lost(r,a)
        if s.k=="order": bad=lost(s.o,a)+lost(a,s.o); return T_==[y[0] for y in s.w],bad+(not bad and [y for y in a if y!=x]!=r)
        q=next((y for y in a if y[0]==x[0]),("",(),"","")); n=2 if s.k=="notes" else 1; bad=lost(r,a)+max(0,len(a)-5)+sum(q[j]!=x[j] for j in range(4) if j!=n)
        return (q[2]==s.v,bad) if n==2 else (q[1]==(*x[1],s.v),bad+lost(x[1],q[1]))
SIZE={"Small":12,"Large":20,"Very large":24}; LANG={"Dutch":"nl","Polish":"pl","Turkish":"tr","Danish":"da"}
class Settings2(Settings):
    kinds=("font","engine","language","startup"); url="chrome://settings"
    SEE={"font":("webkit.webprefs.default_font_size",16),"engine":("default_search_provider_data.template_url_data.short_name","Google"),"language":("intl.selected_languages","en-US,en"),"startup":("session.restore_on_startup",5),"pages":("session.startup_urls",[])}
    # settings that must stay as they are, with their value in a new profile; one that was never touched is not in the file
    KEEP={"browser.show_home_button":False,"download.prompt_for_download":False,"bookmark_bar.show_on_all_tabs":False,"browser.theme.color_scheme2":0,"partition.default_zoom_level":{},"enable_do_not_track":False,"credentials_enable_service":True,"browser.enable_spellchecking":True,"background_mode.enabled":True,"safebrowsing.enabled":True,"safebrowsing.enhanced":False,"translate.enabled":True,**{"profile.default_content_setting_values."+x:None for x in ("media_stream_camera","media_stream_mic","geolocation","notifications","popups","javascript","images")}}
    def open(s):
        d=apptask.App.open(s)
        for _ in range(4):              # on a busy computer typed letters can get lost or doubled
            d.key("ctrl+l"); time.sleep(.5); d.type(s.url); time.sleep(.3); d.key("Return"); time.sleep(1); d.settle(quiet=1,limit=8)
            if subprocess.run(["xdotool","search","--name","^Settings"],env={**os.environ,"DISPLAY":d.name},capture_output=True).stdout: return d
        d.close(); raise RuntimeError("the settings page did not open")
    def make(s,g,k):
        s.k=k; s.v=g.choice(sorted({"font":SIZE,"engine":["DuckDuckGo","Bing"],"language":LANG,"startup":["intranet.example.com","news.example.org","wiki.example.net"]}[k]))
        return {"font":f'Set the font size for web pages to "{s.v}".',"engine":f"Make {s.v} the default search engine of the browser.","language":f"Add {s.v} to the preferred languages of the browser. Keep the languages that are already there.","startup":f"Make the browser open the page {s.v} every time it starts, and no other page."}[k]
    def right(s,a):
        if s.k=="startup": return a["startup"]==4 and [re.sub(r"^https?://|/$","",x) for x in a["pages"]]==[s.v]
        if s.k=="language": L=a["language"].split(","); return LANG[s.v] in {x.split("-")[0] for x in L} and {"en-US","en"}<={*L} and len(L)==3
        return a[s.k]==SIZE[s.v] if s.k=="font" else s.v in a[s.k]
    def result(s,d):
        q=d.ps[-1]; os.kill(q.pid,signal.SIGTERM)          # a clean exit writes the settings
        try: q.wait(30)
        except subprocess.TimeoutExpired: pass
        def get(j,k):
            for x in k.split("."): j=j.get(x) if isinstance(j,dict) else None
            return j
        for _ in range(25):                                # the file can be written a little after the process is gone
            try: j=json.load(open(Path(d.tmp)/"p/Default/Preferences"))
            except ValueError: j={}
            a={k:v if (x:=get(j,n)) is None else x for k,(n,v) in s.SEE.items()}
            if s.right(a): break
            time.sleep(.3)
        b={k:x for k,v in s.KEEP.items() if (x:=get(j,k)) is not None and x!=v}; s.got=[a,b]; own={"startup":("startup","pages")}.get(s.k,(s.k,)); return s.right(a),len(b)+sum(a[k]!=v for k,(_,v) in s.SEE.items() if k not in own)
class Files2(Files):
    kinds=("copyin","clean","merge","zip"); TOP="agenda.txt letter.txt minutes.txt budget.csv contacts.csv stock.csv backup.log server.log update.log".split(); SUB={"Contracts":["lease.txt","insurance.txt"],"Inbox":["offer.txt","request.txt","reply.txt"],"Reports":["spring.txt","summer.txt"]}
    files=[(f"Docs/{x}",f"text of {x}\n") for x in [*TOP,*(f"{d}/{f}" for d,L in SUB.items() for f in L)]]
    def make(s,g,k):
        s.k=k; s.o={n[5:]:t for n,t in s.files}; s.w=dict(s.o); s.f,s.u=sorted(g.sample(s.TOP,2)); s.a,s.b=g.sample(sorted(s.SUB),2)
        if k=="copyin": s.w[f"{s.b}/{s.f}"]=s.o[s.f]; return f"Put a copy of the file {s.f} into the folder {s.b}. The original stays here."
        if k=="clean": s.e=g.choice(["txt","csv","log"]); s.t=[x for x in s.TOP if x.endswith(s.e)]; s.w={x:v for x,v in s.o.items() if x not in s.t}; return f"Move all files in this folder whose names end in .{s.e} to the trash. Do not touch the files inside the folders."
        if k=="merge": s.w={f"{s.b}/"+x.split("/")[1] if x.startswith(s.a+"/") else x:v for x,v in s.o.items()}; return f"Move all the files that are in the folder {s.a} into the folder {s.b}. Keep the empty folder {s.a}."
        s.v=g.choice(["for-tax-office","march-backup","to-send","meeting-papers"])+".zip"; return f"Pack the files {s.f} and {s.u} together into one zip file named {s.v} in this folder. Keep the two files themselves."
    def result(s,d):
        time.sleep(1); r=Path(d.tmp)/"Docs"; a={str(x.relative_to(r)):x.read_bytes().decode("latin1") for x in r.rglob("*") if x.is_file() and x.name[0]!="."}; F={x.name for x in r.iterdir() if x.is_dir() and x.name[0]!="."}; new={x for x in a if s.w.get(x)!=a[x]}; gone={x for x in s.w if x not in a}; own={x for x in {*s.w,*s.o} if s.w.get(x)!=s.o.get(x)}
        s.got=[sorted(new),sorted(gone),sorted(F^{*s.SUB})]; ok=not (new|gone)&own; bad=len((new|gone)-own)+len(F^{*s.SUB})
        if s.k=="clean": t={x.name for x in (Path(d.tmp)/".local/share/Trash/files").glob("*")}; s.got.append(sorted(t)); return ok and t>={*s.t},bad
        if s.k!="zip": return ok,bad
        p=r/s.v; z=[x.split("/")[-1] for x in zipfile.ZipFile(p).namelist() if not x.endswith("/")] if zipfile.is_zipfile(p) else []; s.got.append(z); return sorted(z)==[s.f,s.u],bad-(p.name in new)
APP={"calc2":Calc2,"writer2":Writer2,"impress2":Impress2,"settings2":Settings2,"files2":Files2}; apptask.APP.update(APP)
class Slow:
    """a desktop for the scripted hands that gives a busy computer time after every key and click"""
    def __init__(s,d): s.d=d; time.sleep(4)
    def __getattr__(s,n): return getattr(s.d,n)
    def key(s,k): s.d.key(k); time.sleep(.25)
    def click(s,x,y): s.d.click(x,y); time.sleep(.5)
    def type(s,t): subprocess.run(["xdotool","type","--delay","60",t],env={**os.environ,"DISPLAY":s.name}); time.sleep(.3)
def hands():
    from apphand import pick as pick_,para
    def pick(d,n):
        for i in range(12):              # on a busy computer the list of controls can come too late
            try: return pick_(d,n)
            except (AttributeError,StopIteration):
                if i==11: raise
                time.sleep(2)
    X=lambda d,*c:subprocess.run(["xdotool",*map(str,c)],env={**os.environ,"DISPLAY":d.name}); W=lambda t:time.sleep(1.7*t)
    def goto(d,r,c): d.key("ctrl+Home"); [d.key("Down") for _ in range(r)]; [d.key("Right") for _ in range(c)]
    def sum_(a,d): goto(d,13,a.c+1); c="BCDEF"[a.c]; d.type(f"=SUM({c}2:{c}13)"); d.key("Return"); W(1)
    def sort(a,d): goto(d,1,0); d.key("ctrl+shift+End"); W(.5); [d.key("Tab") for _ in range(a.c)]; W(.5); pick(d,"Sort Ascending"); W(1.5)
    def city(a,d): d.key("ctrl+h"); W(3); d.type(a.old); W(.5); d.click(660,269); W(.5); d.type(a.new); W(1); d.click(893,324); W(3); d.key("Escape"); W(1); d.key("Escape"); W(1)
    def sheet(a,d): d.key("alt+s"); W(1.5); d.click(382,280); W(2.5); d.key("ctrl+a"); d.type(a.name); d.key("Return"); W(1.5); d.type(a.v); d.key("Return"); W(1)
    def look(a,d): para(d,a.i); d.key("shift+End"); d.key("ctrl+"+a.v[0]); W(1)
    def move(a,d):
        para(d,a.i); d.key("shift+Down"); d.key("ctrl+x"); W(.5)
        if a.v=="end": d.key("ctrl+End"); d.key("Return")
        else: d.key("ctrl+Home")
        d.key("ctrl+v"); W(1)
    def table(a,d):
        d.key("ctrl+End"); d.key("ctrl+F12"); W(3)
        for x,n in ((510,a.n[1]),(780,a.n[0])): d.click(x,195); W(.3); d.key("ctrl+a"); d.type(str(n)); d.key("Tab"); W(.5)
        d.click(864,630); W(2)
    def header(a,d): d.key("alt+i"); W(1.5); [(d.click(*p),W(1.5)) for p in ((207,690),(500,652),(745,652))]; d.type(a.v); W(1)
    def slide(a,d): d.click(100,192+92*a.i); W(1.5)
    def drop(a,d): slide(a,d); d.key("Delete"); W(1.5)
    def order(a,d): slide(a,d); d.key("shift+alt+"+("End" if a.v=="last" else "Home")); W(1.5)
    def notes(a,d): slide(a,d); d.key("alt+v"); W(1.5); d.click(123,89); W(2.5); d.click(534,450); W(1); d.type(a.v); W(1)
    def bullet(a,d): slide(a,d); d.click(300,351); W(.8); d.click(300,351); W(1); d.key("ctrl+End"); d.key("Return"); d.type(a.v); W(1)
    def font(a,d): pick(d,"Appearance"); W(1.5); d.move(690,500); X(d,"click","--repeat",15,5); W(2); pick(d,"Font size"); d.type(a.v); W(.5); d.key("Return"); W(1.5)
    def engine(a,d): pick(d,"Search engine"); W(1); pick(d,"Change"); W(1.5); d.click(853,361 if a.v=="DuckDuckGo" else 457); W(1); pick(d,"Set as default"); W(1)
    def language(a,d): pick(d,"Languages"); W(1.5); pick(d,"Add languages"); W(2); d.type(a.v); W(2); pick(d,a.v); d.click(846,609); W(1.5)
    def startup(a,d): pick(d,"On startup"); W(1); pick(d,"Open a specific page"); W(1); pick(d,"Add a new page"); W(1.5); d.type(a.v); W(1); d.key("Return"); W(1.5)
    def at(n): i=sorted([*Files2.TOP,*Files2.SUB],key=str.lower).index(n); return 478+167*(i%4),210+139*(i//4)
    def sel(d,n,*more): d.click(*at(n)); W(.7); [(X(d,"keydown","ctrl","mousemove",*at(x),"click",1,"keyup","ctrl"),W(.7)) for x in more]
    def copyin(a,d): sel(d,a.f); d.key("ctrl+c"); sel(d,a.b); d.key("Return"); W(2); d.key("ctrl+v"); W(2)
    def clean(a,d): sel(d,*a.t); d.key("Delete"); W(1.5)
    def merge(a,d): sel(d,a.a); d.key("Return"); W(2); d.key("ctrl+a"); W(1); d.key("ctrl+x"); W(1); d.key("alt+Up"); W(2.5); sel(d,a.b); d.key("Return"); W(2); d.key("ctrl+v"); W(2)
    def zip_(a,d): sel(d,a.f,a.u); d.move(20,20); d.key("shift+F10"); W(2); [(d.key("Up"),W(.4)) for _ in range(4)]; d.key("Return"); W(2.5); d.type(a.v[:-4]); W(1); d.key("Return"); W(2)
    return dict(zip([(x,k) for x in APP for k in APP[x].kinds],(lambda a,d,h=h:h(a,Slow(d)) for h in (sum_,sort,city,sheet,look,move,table,header,drop,order,notes,bullet,font,engine,language,startup,copyin,clean,merge,zip_))))
def other(a):
    """the same task with a wrong target: what a mix-up would do"""
    b=copy.copy(a); n=lambda L,x:next(y for y in L if y not in (x,a.__dict__.get("a"),a.__dict__.get("u"))); k=a.k
    if k in ("sum","sort"): b.c=n((1,2,3,4) if k=="sum" else (1,2,6),a.c)
    elif k=="city": b.old=n(("Oslo","Leeds"),a.old)
    elif k=="sheet": b.name="Sheet9"
    elif k in ("look","move","drop","order","notes","bullet"): b.i=n((3,2),a.i)
    elif k=="table": b.n=(a.n[0]+1,a.n[1])
    elif k=="header": b.v=a.v[:-3]
    elif isinstance(a,Settings2): b.v=n({"font":SIZE,"engine":["DuckDuckGo","Bing"],"language":LANG,"startup":["wiki.example.net","news.example.org"]}[k],a.v)
    elif k=="clean": e=n(("txt","csv"),a.e); b.t=[x for x in a.TOP if x.endswith(e)]
    elif k=="zip": b.f=n(a.TOP,a.f)
    else: b.b=n(sorted(a.SUB),a.b)
    return b
if __name__=="__main__":
    import argparse, threading, traceback; from concurrent.futures import ThreadPoolExecutor
    p=argparse.ArgumentParser(); p.add_argument("--seeds",default="990"); p.add_argument("--only",default=""); p.add_argument("--workers",type=int,default=3); o=p.parse_args(); H=hands(); g=threading.Semaphore(9)
    apptask.HAND.update(H); apptask.HAND.update({(x+"-none",k):lambda a,d:None for x,k in H}); apptask.HAND.update({(x+"-wrong",k):lambda a,d,h=h:h(other(a),d) for (x,k),h in H.items()}); apptask.APP.update({x+z:c for x,c in APP.items() for z in ("-none","-wrong")})
    def go(j):
        try: return apptask.one(j[0],j[1],"hand",j[2],g)
        except Exception: return {"app":j[0],"kind":j[1],"error":traceback.format_exc()[-400:]}
    def good(r): z=r["app"].partition("-")[2]; return "error" not in r and ({"":r.get("ok") is True and not r["bad"],"none":not r["ok"] and not r["bad"],"wrong":not r["ok"]}[z])
    J=[(x+z,k,int(s)) for s in o.seeds.split(",") for x,k in H if not o.only or k in o.only.split(",") for z in ("","-none","-wrong")]; n=0
    with ThreadPoolExecutor(o.workers) as ex:
        for j,r in zip(J,ex.map(go,J)): ok=good(r); n+=ok; print("ok  " if ok else "FAIL",j[2],str(r)[:500],flush=True)
    print(n,"of",len(J),"checks passed")
