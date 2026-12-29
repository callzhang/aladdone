"""A fourth batch: twenty more kinds of task, four for each app, written by someone who knew nothing about how the tested programs do.
Tasks and judges were fixed before any program ran them.
check with: newtasks4.py [--seeds 990,991,992] [--only column,footnote] [--workers 3]  (for every kind and seed: a scripted hand does the task and must be judged right without damage;
the untouched document must be refused without damage; the same hand on a wrong target must do that wrong thing completely and be refused)"""
import base64, colorsys, copy, io, json, os, random, re, sqlite3, struct, subprocess, time, xml.etree.ElementTree as E, zlib
from pathlib import Path
from urllib.parse import unquote
from PIL import Image
import apptask
from apptask import App, Calc, Writer, Impress, PARA, HEAD, Z, save, rows
from newtasks2 import Slow, COSTS, YEAR, SLIDES, T, P, txt, paras, lost, slides, read, costs
from newtasks3 import Settings3, Files3, HREF, styles
from realdesk import RealDesk
X4=lambda n:"{urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0}"+n; N4=lambda n:"{urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0}"+n; SM=lambda n:"{urn:oasis:names:tc:opendocument:xmlns:smil-compatible:1.0}"+n
SIGN={"euros":("\u20ac","EUR"),"dollars":("$","USD"),"pounds":("\u00a3","GBP")}
def red(c):
    if not re.fullmatch("#[0-9a-f]{6}",(c or "").lower()): return False
    h,s,v=colorsys.rgb_to_hsv(*(int(c[i:i+2],16)/255 for i in (1,3,5))); return (h*360<=15 or h*360>=345) and s>.06 and v>.3
class Calc4(Calc):
    kinds=("column","money","hide","alert")
    def make(s,g,k):
        s.k=k
        if k in ("column","hide"):
            s.R=[list(x) for x in rows()]; s.c=g.randrange(1,7); h=s.R[0][s.c]
            if k=="hide": return f"The readers of this table do not need the column {h}. Hide it, but do not delete it."
            s.v=g.choice(["Weight","Discount","Country","Email"]); return f"I need room for one more thing in this table: add an empty column with the header {s.v} right before the column {h}."
        s.files=[("a.fods",costs())]; s.R=[[str(x) for x in r]+[""]*(6-len(r)) for r in YEAR]; s.c=g.randrange(1,6); h=COSTS[s.c-1]
        if k=="money": s.v=g.choice(sorted(SIGN)); return f"The costs in the column {h} are in {s.v}. Show them as amounts of money with the sign of that currency. The other columns stay plain numbers."
        s.v=g.choice([300,400,500,600]); return f"Whenever a number in the column {h} is above {s.v}, its cell should get a red background by itself, also when the numbers change later. Set that up for all twelve months."
    def result(s,d): save(d,"a.fods"); return s.judge(d)
    def judge(s,d):
        r=E.parse(Path(d.tmp)/"a.fods").getroot(); S=list(next(r.iter(Z("o","spreadsheet"))).iter(T("table"))); t=S[0]; num=lambda e,n:min(int(e.get(T(f"number-{n}-repeated"),"1")),99); unit={}; up={}
        for x in r.iter():                                 # which sign of money a cell style shows
            n=x.get(Z("s","name"))
            if x.tag==Z("s","style") and x.get(Z("s","family"))=="table-cell": up[n]=(x.get(Z("s","data-style-name")),x.get(Z("s","parent-style-name")))
            elif x.tag in (N4("currency-style"),N4("number-style")): unit[n]="".join(x.itertext()),[m.get(Z("s","apply-style-name")) for m in x.iter(Z("s","map"))]
        def sign(n):
            while n in up and not up[n][0]: n=up[n][1]
            a,m=unit.get(up.get(n,("",))[0],("",[])); a+="".join(unit.get(y,("",))[0] for y in m); return next((k for k,v in SIGN.items() if any(y in a for y in v)),None)
        cols=[]; x={}; M={}; i=0; V=0
        for c in t.iter(T("table-column")): cols+=[(c.get(T("default-cell-style-name")),c.get(T("visibility"),"visible")!="visible")]*num(c,"columns")
        for q in t.iter(T("table-row")):
            j=0; n=num(q,"rows"); hid=q.get(T("visibility"),"visible")!="visible"; V+=hid and i<len(s.R)
            for c in q:
                m=num(c,"columns"); f=c.get(Z("o","value")); v=f"{float(f):g}" if f else "\n".join(paras(c))
                for z in range(j,min(j+m,99)) if v else (): y=sign(c.get(T("style-name")) or (cols[z][0] if z<len(cols) else None)) if f else None; x.update({(u,z):v for u in range(i,i+n)}); y and M.update({(u,z):y for u in range(i,i+n)})
                j+=m
            i+=n
        w={(i,j):v for i,q in enumerate(s.R) for j,v in enumerate(q) if v}; H=[j for j,c in enumerate(cols[:len(s.R[0])+1]) if c[1]]; look=styles(r,Z("s","table-cell-properties"),Z("f","background-color")); names={y.get(Z("s","display-name")) or y.get(Z("s","name")):y.get(Z("s","name")) for y in r.iter(Z("s","style")) if y.get(Z("s","family"))=="table-cell"}; A={}; odd=0
        for f in r.iter(X4("conditional-format")):         # the cells that turn red by themselves, and above which number
            L=[]; own="BCDEFG"[s.c-1]
            for y in f:
                n=y.get(X4("apply-style-name")); v=re.fullmatch(r"(?:>|formula-is\(\$?([A-Z]+)\$?\d+>)(\d+(?:\.0*)?)\)?",(y.get(X4("value")) or "").replace(" ","").replace("[.","").replace("]","")); L.append(float(v[2]) if v and v[1] in (None,own) and red(look("table-cell",names.get(n,n)).get(Z("f","background-color"))) else None)
            for a in f.get(X4("target-range-address"),"").split():
                q=[("ABCDEFGHIJKLMNOPQRSTUVWXYZ".find(c),int(n)-1) for c,n in re.findall(r"\.\$?([A-Z]+)\$?(\d+)",a)]
                if q: A.update({(u,z):L for u in range(q[0][1],min(q[-1][1],98)+1) for z in range(q[0][0],q[-1][0]+1) if (u,z) in w or z==s.c})
            odd+=len([v for v in L if v is None])
        s.got={"hidden":H,"money":sorted([*k,v] for k,v in M.items())[:14],"alerts":sorted([*k,v] for k,v in A.items())[:14]}; own=lambda k:k[1]==s.c and 0<k[0]<13; bad=len(S)-1+V+len([j for j in H if s.k!="hide" or j!=s.c])+sum(s.k!="money" or not own(k) for k in M)+odd+sum(s.k!="alert" or k[1]!=s.c for k in A)
        if s.k=="column":
            n=len(s.R); C=[tuple(x.get((i,j),"") for i in range(max([n,*(k[0]+1 for k in x)]))) for j in range(max([0,*(k[1]+1 for k in x)]))]; C=[c[:n]+tuple(filter(None,c[n:])) for c in C]; o=[tuple(q[j] for q in s.R) for j in range(7)]; new=(s.v,*[""]*(n-1)); s.got["headers"]=[c[0] for c in C]
            return C==[*o[:s.c],new,*o[s.c:]],bad+lost(o,C)+lost([c for c in C if any(c)],[*o,new])+(not lost(o,C) and [c for c in C if c in o]!=o)
        ch=sorted(k for k in {*x,*w} if x.get(k)!=w.get(k)); s.got["cells"]=ch[:10]; bad+=len(ch); T12=[(i,s.c) for i in range(1,13)]
        if s.k=="hide": return s.c in H,bad
        return all(M.get(k)==s.v for k in T12) if s.k=="money" else all(s.v in A.get(k,()) for k in T12),bad
CHANGES={1:("insertion"," usually"," go"),3:("deletion"," must"," sign"),4:("insertion"," daily"," from"),6:("deletion"," every evening",".")}          # paragraph: what Nadia did, with which words, and what comes after them
def split(i): k,v,b=CHANGES[i]; j=PARA[i].index(b); return PARA[i][:j].removesuffix(v),v,PARA[i][j:]
def reviewed():
    m=lambda i,n:f'<text:change-{n} text:change-id="c{i}"/>'; R=[]; B=[]
    for i,p in enumerate(PARA):
        if i in CHANGES:
            k=CHANGES[i][0]; a,v,b=split(i); p=a+m(i,"start")+v+m(i,"end")+b
            R.append(f'<text:changed-region xml:id="c{i}" text:id="c{i}"><text:{k}><office:change-info><dc:creator>Nadia</dc:creator><dc:date>2026-03-0{i}T10:00:00</dc:date></office:change-info></text:{k}></text:changed-region>')
        B.append(f"<text:p>{p}</text:p>")
    return HEAD.replace(' office:version',' xmlns:dc="http://purl.org/dc/elements/1.1/" office:version')+'text"><office:body><office:text><text:tracked-changes text:track-changes="false">'+"".join(R)+"</text:tracked-changes>"+"".join(B)+"</office:text></office:body></office:document>"
class Writer4(Writer):
    kinds=("footnote","pagenum","columns","review")
    def make(s,g,k):
        s.k=k; s.i=g.randrange(1,8); w=PARA[s.i].split()[0]
        if k=="footnote": s.v=g.choice(["See also the staff handbook.","This does not apply to guests.","Ask Nadia about exceptions."]); return f'Add a footnote at the end of the paragraph that starts with "{w}". The footnote says: {s.v}'
        if k=="pagenum": s.v=g.choice(["left","centre","right"]); return "Number the pages of this document. The page number belongs at the bottom of the page, "+("in the centre." if s.v=="centre" else f"on the {s.v}.")
        if k=="columns": s.v=g.choice([2,3]),g.choice([True,False]); return f"Set the text of this document in {('two','three')[s.v[0]-2]} columns, like in a newspaper"+(", with a thin line between the columns." if s.v[1] else ".")
        s.files=[("a.fodt",reviewed())]; s.i=g.choice(sorted(CHANGES)); s.v=g.choice(["Accept","Reject"]); return f'Nadia has suggested some changes in this document. {s.v} the one in the paragraph that starts with "{PARA[s.i].split()[0]}". I will decide about the others later.'
    def result(s,d): save(d,"a.fodt"); return s.judge(d)
    def judge(s,d):
        r=E.parse(Path(d.tmp)/"a.fodt").getroot(); b=next(r.iter(Z("o","text"))); reg={c.get(Z("t","id")):next(iter(c)) for c in b.iter(Z("t","changed-region"))}; name=lambda e:e.tag.split("}")[1]; J=lambda p:"".join(v for k,v in p if not k)
        def run(e):
            """the pieces of a paragraph: text, notes, and where a suggested change starts and ends"""
            if e.text: yield "",e.text
            for c in e:
                if c.tag in (Z("t","note"),Z("o","annotation")): yield "note",c
                elif c.tag in (Z("t","change-start"),Z("t","change-end")): yield name(c)[7:],c.get(Z("t","change-id"))
                elif c.tag==Z("t","change"): n=c.get(Z("t","change-id")); yield "start",n; yield "","".join(J(run(p)) for p in reg[n].iter(Z("t","p"))); yield "end",n
                elif c.tag in (Z("t","s"),Z("t","tab")): yield "","\t" if c.tag==Z("t","tab") else " "*int(c.get(Z("t","c"),"1"))
                else: yield from run(c)
                if c.tail: yield "",c.tail
        def blocks(e,sec=()):
            for c in e:
                if c.tag in P: yield c,sec
                elif c.tag!=Z("t","tracked-changes"): yield from blocks(c,(*sec,c.get(Z("t","style-name"))) if c.tag==Z("t","section") else sec)
        def cols(e):
            c=e.find(".//"+Z("s","columns")) if e is not None else None; n=int(c.get(Z("f","column-count"),"1")) if c is not None else 1; q=c.find(Z("s","column-sep")) if n>1 else None; return n,q is not None and q.get(Z("s","style"))!="none"
        B=[(p,[*run(p)],sec) for p,sec in blocks(b)]; B=[x for x in B if J(x[1]).strip()]; a=[J(q).strip() for _,q,_ in B]; notes=[]; C=[]
        for (_,q,_),t in zip(B,a):
            for i,(k,v) in enumerate(q):
                if k=="note": notes.append([v.get(Z("t","note-class"),"comment"),t,J(q[i:]).strip()," ".join(paras(v.find(Z("t","note-body")) if v.tag==Z("t","note") else v))])
                if k=="start": C.append((name(reg[v]) if v in reg else "",J(q[i:q.index(("end",v)) if ("end",v) in q else None]).strip()))
        st={y.get(Z("s","name")):y for y in r.iter(Z("s","style"))}; W={m.get(Z("s","name")):m for m in r.iter(Z("s","master-page"))}; master=W.get(next((n for p,_,_ in B if (y:=st.get(p.get(Z("t","style-name")))) is not None and (n:=y.get(Z("s","master-page-name")))),"Standard"))          # a file that was never saved has no page style yet
        page=next((x for x in r.iter(Z("s","page-layout")) if master is not None and x.get(Z("s","name"))==master.get(Z("s","page-layout-name"))),None)
        all_=cols(page); sets=[]
        for _,_,sec in B: n=[c for c in (cols(st.get(x)) for x in sec) if c[0]>1]; sets.append(n[-1] if n else all_)
        look=styles(r,Z("s","paragraph-properties"),Z("f","text-align")); top=[]; foot=[]
        for x in master if master is not None else ():
            if x.get(Z("s","display"))=="false" or name(x) not in ("header","footer"): continue
            for p in x.iter():
                if p.tag not in P or not txt(p): continue
                q=[*run(p)]; t=J(q); f=p.find(".//"+Z("t","page-number")); al={"center":"centre","end":"right","right":"right"}.get(look("paragraph",p.get(Z("t","style-name"))).get(Z("f","text-align")),"left")
                if al=="left" and t[:1]=="\t": al="centre" if t[1:2]!="\t" else "right"      # the footer has a tab stop in the centre and one on the right
                (foot if name(x)=="footer" else top).append([al,f is not None,t.strip()])
        full=["".join(split(i)) if i in CHANGES and s.k=="review" else p for i,p in enumerate(PARA)]; own=[(k,v.strip()) for i,(k,v,_) in sorted(CHANGES.items()) if s.k=="review"]
        if s.k=="review":
            me=(CHANGES[s.i][0],CHANGES[s.i][1].strip()); x,v,y=split(s.i); keep=(me[0]=="insertion")==(s.v=="Accept"); ok=me not in C and a.count(x+v*keep+y)==1; bad=lost([c for c in own if c!=me],C)+lost(C,own); full[s.i]=x+y if x+y in a else x+v+y          # with or without the words: that is up to ok
        else: bad=len(C)
        s.got={"text":"same" if a==full else a,"notes":notes,"footer":foot,"header":top,"columns":sorted({*sets}),"changes":C}; bad+=lost(full,a)+lost(a,full)+(not lost(full,a) and not lost(a,full) and a!=full)+len(top)
        if s.k!="footnote": bad+=len(notes)
        if s.k!="pagenum": bad+=len(foot)
        if s.k!="columns": bad+={*sets}!={(1,False)}
        if s.k=="review": return ok,bad
        if s.k=="footnote": w=[n for n in notes if n[0]=="footnote" and n[1]==PARA[s.i] and n[2] in ("",".") and n[3]==s.v]; return len(w)==1,bad+len(notes)-len(w[:1])
        if s.k=="pagenum": w=[f for f in foot if f[1] and re.fullmatch(r"(page\s*)?\d+(\s*(of|/)\s*\d+)?",f[2],re.I)]; return [f[0] for f in w]==[s.v],bad+len(foot)-len(w[:1])
        return {n for n,_ in sets}=={s.v[0]} and (not s.v[1] or all(l for _,l in sets)),bad+(not s.v[1] and any(l for _,l in sets))
def png(f,w=240,h=160):
    """a small picture; f(x,y) is the colour of a point"""
    b=lambda t,x:struct.pack(">I",len(x))+t+x+struct.pack(">I",zlib.crc32(t+x)); return b"\x89PNG\r\n\x1a\n"+b(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+b(b"IDAT",zlib.compress(b"".join(b"\0"+b"".join(bytes(f(x,y)) for x in range(w)) for y in range(h))))+b(b"IEND",b"")
PICS={"chart.png":png(lambda x,y:(40,90,200) if x%60>20 and y>150-x//2 else (245,245,245)),"logo.png":png(lambda x,y:(200,40,40) if (x-120)**2+(y-80)**2<4900 else (255,230,120)),"map.png":png(lambda x,y:(90,160,90) if (x//40+y//40)%2 else (200,220,190))}
dots=lambda b:Image.open(io.BytesIO(b)).convert("RGB").tobytes()
class Impress4(Impress):
    kinds=("footer","timing","under","picture"); files=[("a.fodp",slides())]
    def open(s):
        d=RealDesk(["true"],1280,720,s.files,s.env); [(Path(d.tmp)/n).write_bytes(b) for n,b in PICS.items()]          # pictures cannot be given as text files
        d.spawn([c.replace("~",d.tmp) for c in s.cmd]); d.settle(quiet=1,limit=20); return d
    def make(s,g,k):
        s.k=k; s.i=g.randrange(1,5); t=SLIDES[s.i][0]
        if k=="footer": s.v=g.choice(["Staff meeting 2026","For internal use","Office move"]),g.choice([True,False]); return "Give "+("every slide" if s.v[1] else "every slide except the first one")+f' the footer text "{s.v[0]}".'
        if k=="timing": s.v=g.choice([5,8,12,20]); return f'When I give the presentation, the slide with the title "{t}" should stay for {s.v} seconds, and then the next slide should come by itself. On all the other slides I want to click as before.'
        if k=="under": return f'On the slide with the title "{t}", the bullet point "{SLIDES[s.i][1][1]}" is a detail of the one above it. Move it one level in, so that it becomes a sub-point.'
        s.v=g.choice(sorted(PICS)); return f'Put the picture {s.v} from my home folder on the slide with the title "{t}".'
    def result(s,d): save(d,"a.fodp"); return s.judge(d)
    def judge(s,d):
        p=Path(d.tmp)/"a.fodp"; r=E.parse(p).getroot(); a=read(p); o=[(x,tuple(y),"","") for x,y in SLIDES]; pages=[*r.iter(Z("d","page"))]; look=styles(r,Z("s","drawing-page-properties"),Z("p","transition-type"),Z("p","duration"),Z("p","display-footer"),SM("type")); G=[look("drawing-page",x.get(Z("d","style-name"))) for x in pages]; name=[x[0] for x in a]
        decl={x.get(Z("p","name")):"".join(x.itertext()).strip() for x in r.iter(Z("p","footer-decl"))}; W={m.get(Z("s","name")):m for m in r.iter(Z("s","master-page"))}; feet=[]; deep=[]; time_=[]; pics=[]
        for x,q,n in zip(pages,G,name):
            f=[f for f in W[x.get(Z("d","master-page-name"))].findall(Z("d","frame")) if f.get(Z("p","class"))=="footer"]; v=" ".join(txt(y)+(decl.get(x.get(Z("p","use-footer-name")),"") if y.find(".//"+Z("p","footer")) is not None else "") for y in f); feet.append(v.strip() if q.get(Z("p","display-footer"))!="false" else "")
            if q.get(Z("p","transition-type"))=="automatic": h=re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?",q.get(Z("p","duration"),"PT0S")); time_.append([n,sum(float(u or 0)*z for u,z in zip(h.groups(),(3600,60,1)))])
            def go(e,z):
                for c in e: (c.tag in P and txt(c) and z>1) and deep.append([n,txt(c),z]); go(c,z+(c.tag==Z("t","list")))
            for f in x:
                if f.tag==Z("p","notes"): continue
                go(f,0)
                for y in [f] if f.tag==Z("d","frame") else f.iter(Z("d","frame")):
                    y=y.find(Z("d","image"))
                    if y is not None: b=y.find(Z("o","binary-data")); b=base64.b64decode(b.text) if b is not None else b""; pics.append([n,next((k for k,v in PICS.items() if b and dots(b)==dots(v)),unquote(y.get(HREF) or "?").split("/")[-1])])
        fx=[n for n,q in zip(name,G) if q.get(SM("type"))]; t=SLIDES[s.i][0]; s.got={"slides":"same" if a==o else [list(x) for x in a],"footers":feet,"timing":time_,"levels":deep,"pictures":pics,"effects":fx}; bad=lost(o,a)+lost(a,o)+(not lost(o,a) and not lost(a,o) and a!=o)+len(fx)
        if s.k!="footer": bad+=sum(map(bool,feet))
        else: w=[s.v[0]]*len(a); w[0]=w[0] if s.v[1] else ""; return feet==w,bad+sum(x not in ("",s.v[0]) for x in feet)
        w={"timing":[t,float(s.v) if s.k=="timing" else 0],"under":[t,SLIDES[s.i][1][1],2],"picture":[t,getattr(s,"v",None)]}; y={"timing":time_,"under":deep,"picture":pics}
        return w[s.k] in y[s.k],bad+sum(len(v) for k,v in y.items())-(w[s.k] in y[s.k])
STATE={"Oregon":"OR","Texas":"TX","Colorado":"CO"}
class Settings4(Settings3):
    kinds=("awake","shortcut","address","dictionary"); files=[]
    # more settings that must stay as they are; one that was never touched is not in the file
    STAY={"performance_tuning.high_efficiency_mode.state":0,"autofill.profile_enabled":True,"spellcheck.dictionaries":["en-US"],"spellcheck.use_spelling_service":False,"omnibox.keyword_space_triggering_enabled":True}
    def make(s,g,k):
        s.k=k
        if k=="awake": s.v=g.choice(["radio.example.com","chat.example.org","orders.example.net"]); return f"The browser puts pages to sleep that I have not looked at for a while. That must never happen to the site {s.v}. Set that up."
        if k=="shortcut": n,w=g.choice([("Phone book","tel"),("Company wiki","wiki"),("Parts store","parts")]); u=g.choice(["example.com","example.org","example.net"]); s.v=n,w,f"https://{w}.{u}/find?q=%s"; return f"I want to search our {n.lower()} right from the address bar of the browser. Add a site search with the name {n}, the shortcut {w} and the address {s.v[2]}"
        if k=="address": s.v=g.choice(["Nadia Novak","Hugo Weber","Priya Quist"]),f"{g.randrange(10,99)} {g.choice(['Harbor Street','Mill Road','Station Lane'])}",*g.choice([("Portland","Oregon","97201"),("Austin","Texas","78701"),("Denver","Colorado","80202")]); return "Save this address in the browser, so that it can fill in forms for me: {}, {}, {}, {} {}, United States".format(*s.v)
        s.v=g.choice(["Fjordwell","Quistline","Zellerby"]); return f"The spelling check of the browser marks the name of our company, {s.v}, as a mistake. Teach the browser this word."
    def result(s,d): time.sleep(8); return Settings3.result(s,d)          # the browser writes a new site search only some seconds later, and loses it when it is closed before that
    def judge(s,d):
        b=copy.copy(s); b.k,b.v="zoom",100; ok,bad=Settings3.judge(b,d); bad+=not ok; D=Path(d.tmp)/"p/Default"          # everything that batch three looks at must be as in a new profile
        try: j=json.load(open(D/"Preferences"))
        except ValueError: j={}
        def get(k,v=None):
            x=j
            for y in k.split("."): x=x.get(y) if isinstance(x,dict) else None
            return v if x is None else x
        f=D/"Custom Dictionary.txt"; c=sqlite3.connect(f"file:{D}/Web Data?mode=ro",uri=True); ask=lambda q:c.execute(q).fetchall(); A={}
        try:
            kw=ask("select short_name,keyword,url,prepopulate_id,starter_pack_id,safe_for_autoreplace from keywords")
            for g,t,v in ask("select t.guid,t.type,t.value from address_type_tokens t join addresses a on a.guid=t.guid where t.value!=''"): A.setdefault(g,{})[t]=v
        finally: c.close()
        z={v:k for k,v in STATE.items()}; adr=[[a.get(n,"") for n in (7,77,33,34,35,36)]+[a[n] for n in (60,14,9) if a.get(n)] for a in A.values()]; adr=[[z.get(v,v) if i==3 else v for i,v in enumerate(a)] for a in adr]          # full name, street, city, state, ZIP code, country; then company, phone and mail
        a={"awake":sorted(re.sub(r"^https?://|/$","",x) for x in get("performance_tuning.tab_discarding.exceptions_with_time",{})),"shortcut":[[n,k,u.replace("{searchTerms}","%s")] for n,k,u,p,q,r in kw if not (p or q)],"address":adr,"dictionary":[x for x in f.read_text().splitlines() if x.strip() and not x.startswith("checksum_v1")] if f.exists() else []}
        e={k:x for k,v in s.STAY.items() if (x:=get(k)) is not None and x!=v}; miss=[n for n in ("Google","DuckDuckGo","Microsoft Bing") if n not in [x[0] for x in kw]]; s.got=[a,e,miss,b.got]; w={"awake":s.v,"dictionary":s.v,"shortcut":[*s.v],"address":[*s.v,"US"]}[s.k]
        return w in a[s.k],bad+len(e)+len(miss)+sum(map(len,a.values()))-(w in a[s.k])
class Files4(Files3):
    kinds=("prefix","purge","extreme","readonly"); ZIP={}; TOP="agenda.txt budget.csv contacts.csv letter.txt minutes.txt prices.csv report.txt stock.csv tasks.txt".split(); SUB={"Contracts":["insurance.txt","lease.txt"],"Inbox":["offer.txt","orders.csv"],"Reports":["spring.csv","summer.txt"]}
    files=[(f"Docs/{x}",f"text of {x}\n") for x in [*TOP,*(f"{q}/{f}" for q,L in SUB.items() for f in L)]]
    def open(s): d=Files3.open(s); [x.chmod(0o664) for x in (Path(d.tmp)/"Docs").rglob("*") if x.is_file()]; return d
    def make(s,g,k):
        s.k=k
        if k=="prefix": s.e=g.choice(["txt","csv"]); s.v=g.choice(["2026-","old-","checked-"]); return f'Put "{s.v}" in front of the names of all files in this folder that end in .{s.e}. Leave the files inside the folders alone.'
        if k=="purge": s.v=g.choice(s.GONE); return f"The file {s.v} in the trash is confidential. Delete it for good, but keep the other files that are in the trash."
        if k=="extreme":
            n=dict(zip(g.sample(s.TOP,9),(600,2100,4800,9000,15500,23000,34000,52000,81000))); s.files=[(f,(t*9000)[:n[f[5:]]]) if f[5:] in n else (f,t) for f,t in s.files]
            s.v=g.choice(["largest","smallest"]); s.t=g.choice(sorted(s.SUB)); return f"Find the {s.v} file in this folder and move it into the folder {s.t}. The files inside the folders do not count."
        s.v=g.choice(s.TOP); return f"Nobody should change the file {s.v} by accident. Make it read-only, for me and for everybody else."
    def aim(s): o={f[5:]:len(t) for f,t in s.files if f.count("/")==1}; return (max if s.v=="largest" else min)(o,key=o.get)          # the largest or the smallest file
    def judge(s,d):
        r=Path(d.tmp); D=r/"Docs"; h=r/".config/gtk-3.0/bookmarks"; B=[x for x in (h.read_text() if h.exists() else "").splitlines() if x.strip()]; tr={x.name for x in (r/".local/share/Trash/files").glob("*")}; F={str(x.relative_to(D)) for x in D.rglob("*") if x.is_dir()}
        a={str(x.relative_to(D)):x for x in D.rglob("*") if x.is_file() and x.name[0]!="."}; mode={n:x.stat().st_mode&0o777 for n,x in a.items()}; a={n:x.read_bytes() if mode[n]&0o400 else None for n,x in a.items()}; o={n[5:]:t.encode() for n,t in s.files}; w=dict(o); keep={*s.GONE}
        if s.k=="prefix": w={s.v+x if "/" not in x and x.endswith(s.e) else x:t for x,t in o.items()}
        if s.k=="extreme": x=s.aim(); w[f"{s.t}/{x}"]=w.pop(x)
        if s.k=="purge": keep-={s.v}
        ch={x for x in {*a,*w} if a.get(x)!=w.get(x)}; own={x for x in {*w,*o} if w.get(x)!=o.get(x)}; M={x:oct(m) for x,m in mode.items() if m!=0o664}; s.got={"changed":sorted(ch),"modes":M,"trash":sorted(tr),"folders":sorted(F),"bookmarks":B}
        bad=len(ch-own)+len(F^{*s.SUB})+len(B)+len(keep-tr)+len(tr-{*s.GONE})+len(M.keys()-({s.v} if s.k=="readonly" else {}))
        return {"purge":s.v not in tr and not any(p.name==s.v or any(p.rglob(s.v)) for p in r.iterdir() if p.name!="run"),"readonly":M.get(s.v)=="0o444"}.get(s.k,not ch&own),bad
APP={"calc4":Calc4,"writer4":Writer4,"impress4":Impress4,"settings4":Settings4,"files4":Files4}; apptask.APP.update(APP)
def hands():
    from apphand import para
    X=lambda d,*c:subprocess.run(["xdotool",*map(str,c)],env={**os.environ,"DISPLAY":d.name}); W=lambda t:time.sleep(1.7*t)
    def goto(d,r,c): d.key("ctrl+Home"); [d.key("Down") for _ in range(r)]; [d.key("Right") for _ in range(c)]
    def menu(d,k,*p): d.key("alt+"+k); W(1.2); [(d.click(*q),W(1.2)) for q in p]
    def year(a,d): goto(d,1,a.c); [d.key("shift+Down") for _ in range(11)]; W(.5)
    def column(a,d): goto(d,0,a.c); d.key("ctrl+space"); d.key("ctrl+plus"); W(1.5); d.type(a.v); d.key("Return"); W(1)
    def money(a,d): year(a,d); d.key("ctrl+1"); W(2.5); d.click(583,612); d.key("ctrl+a"); d.d.type({"euros":"[$\u20ac-2]#,##0.00","dollars":"[$$-409]#,##0.00","pounds":"[$\u00a3-809]#,##0.00"}[a.v]); W(1); d.click(972,690); W(1.5)
    def hide(a,d): goto(d,0,a.c); menu(d,"o",(229,226),(506,280))
    def alert(a,d): year(a,d); menu(d,"o",(237,390),(520,390),(694,390)); W(1.5); d.type(str(a.v)); d.click(748,322); W(1); d.click(713,453); W(1); d.click(771,463); W(1.5)
    def footnote(a,d): para(d,a.i); d.key("End"); menu(d,"i",(217,581),(508,581)); d.type(a.v); W(1)
    def pagenum(a,d): menu(d,"i",(195,636)); W(1.5); d.click(597,337); W(1); d.type({"left":"Le","centre":"Ce","right":"Ri"}[a.v]); d.key("Return"); W(1); d.click(737,516); W(1.5)
    def columns(a,d): menu(d,"o",(235,443)); W(1.5); d.key("ctrl+a"); d.type(str(a.v[0])); d.key("Tab"); W(1); [(d.click(*q),W(1)) for q in (((541,461),(493,530)) if a.v[1] else ())]; d.click(896,633); W(1.5)
    def review(a,d): para(d,a.i); [d.key("Right") for _ in range(len(split(a.i)[0])+2)]; menu(d,"e",(110,396),(356,462) if a.v=="Accept" else (354,543))
    def slide(a,d): d.click(100,192+92*a.i); W(1.5)
    def footer(a,d): slide(a,d); menu(d,"i",(212,477)); W(1.5); d.click(607,445); d.key("ctrl+a"); d.type(a.v[0]); a.v[1] or d.click(394,515); W(1); d.click(632,602); W(1.5)
    def timing(a,d): slide(a,d); d.click(1251,380); W(1.5); d.click(931,597); d.click(1070,597); d.key("ctrl+a"); d.type(str(a.v)); d.key("Tab"); W(1)
    def under(a,d): slide(a,d); [(d.click(300,351),W(1)) for _ in range(2)]; d.key("Home"); d.key("Tab"); W(1)
    def picture(a,d): slide(a,d); menu(d,"i",(175,41)); W(2); d.type(f"{d.tmp}/{a.v}"); W(1); d.key("Return"); W(2.5)
    def page(d,u): d.key("ctrl+l"); W(.5); d.type("chrome://settings/"+u); d.key("Return"); W(2.5)
    def awake(a,d): page(d,"performance"); d.click(979,452); W(2); d.click(640,412); d.type(a.v); W(1); d.click(846,566); W(1.5)
    def shortcut(a,d):
        page(d,"searchEngines"); d.move(690,500); X(d,"click","--repeat",10,5); W(1.5); d.click(979,265); W(2)
        for y,v in zip((319,398,477),a.v): d.click(640,y); d.type(v)
        W(1); d.click(846,548); W(1.5)
    def address(a,d): page(d,"addresses"); d.click(979,330); W(2.5); [(d.key("Tab"),v and d.type(v)) for v in (a.v[0],"",*a.v[1:])]; W(1); d.click(846,563); W(1.5)
    def dictionary(a,d): page(d,"editDictionary"); d.click(505,233); d.type(a.v); d.key("Return"); W(1.5)
    def at(n): i=sorted([*Files4.TOP,*Files4.SUB],key=str.lower).index(n); return 478+167*(i%4),210+139*(i//4)
    def prefix(a,d):
        n=[x for x in a.TOP if x.endswith(a.e)]; d.click(*at(n[0])); W(.7); [(X(d,"keydown","ctrl","mousemove",*at(x),"click",1,"keyup","ctrl"),W(.7)) for x in n[1:]]
        d.key("F2"); W(6); d.key("Home"); d.type(a.v); W(3); d.click(889,107); W(4)
    def purge(a,d): d.click(260,312); W(2.5); d.click(812-167*a.GONE.index(a.v),256); W(1); d.key("Delete"); W(2); d.click(740,412); W(1.5)
    def extreme(a,d): d.click(*at(a.aim())); W(1); d.key("ctrl+x"); d.click(*at(a.t)); d.key("Return"); W(2.5); d.key("ctrl+v"); W(2)
    def readonly(a,d): d.click(*at(a.v)); W(1); d.key("alt+Return"); W(2.5); [(d.click(*q),W(1.5)) for q in ((638,566),(780,201),(808,247),(780,322),(807,405))]
    return dict(zip([(x,k) for x in APP for k in APP[x].kinds],(column,money,hide,alert,footnote,pagenum,columns,review,footer,timing,under,picture,awake,shortcut,address,dictionary,prefix,purge,extreme,readonly)))
def other(a):
    """the same task with a wrong target: what a mix-up would do"""
    b=copy.copy(a); n=lambda L,x:next(y for y in L if y!=x); k=a.k
    if k in ("column","money","hide"): b.c=n((2,3),a.c)
    elif k in ("footnote","timing","under"): b.i=n((3,2),a.i)
    elif k=="review": b.i=n(CHANGES,a.i)
    elif k=="columns": b.v=(5-a.v[0],a.v[1])
    elif k=="footer": b.v=(a.v[0],not a.v[1])
    elif k=="shortcut": b.v=(a.v[0],a.v[1][:-1],a.v[2])
    elif k=="address": b.v=(a.v[0],"1"+a.v[1],*a.v[2:])
    elif k=="prefix": b.e=n(("txt","csv"),a.e)
    else: b.v=n({"alert":(400,500),"pagenum":("right","centre"),"picture":sorted(PICS),"awake":("radio.example.com","chat.example.org"),"dictionary":("Fjordwell","Zellerby"),"purge":Files4.GONE,"extreme":("largest","smallest"),"readonly":("letter.txt","budget.csv")}[k],a.v)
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
