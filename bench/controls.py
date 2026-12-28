"""The harness side of the control list: read it, decide whether it can be trusted, write it for the model."""
import collections, difflib, json, re, select, subprocess, time
from pathlib import Path
PICK="c idN      left click a control of the list by its id, e.g. c id12; c G5 clicks table cell G5. Prefer this; use c X Y only for a target that is not on the list"
PICK2=PICK.replace("c G5 clicks table cell G5","c G5 clicks table cell G5, also one that is not on the screen")+"""
o idN      open an item, e.g. go into a folder (what a double click does); c only selects it, and keys such as ctrl+v still act in the folder that is shown; o X Y for a target that is not on the list
s pN       select the whole text of paragraph pN to format, replace or delete it; s pN WORDS selects only these words of it; s A2 C5 selects these table cells and all between; s row 7 or s col B selects a whole row or column of a table (k ctrl+minus then takes it out; k Delete only empties the cells); s idN selects all text in a field or box, so that typing replaces it"""
PICK3=PICK2+"""
r T        right click T: opens the menu of what can be done with it; choose from that menu in your next reply
a T        add T to what is selected (ctrl+click), after a c on the first item; several at once: a id4 id7 id9
d T T2     drag T to T2 with the button held down
scroll down 5   turn the mouse wheel (up, down, left or right) over the middle of the screen; scroll T down 5 over T
           T is idN, a cell such as G5, or X Y"""
BARE="""r X Y      right click: opens the menu of what can be done with it; choose from that menu in your next reply
o X Y      double click
a X Y      add an item to what is selected (ctrl+click)
d X Y X2 Y2   drag from X Y to X2 Y2 with the button held down
scroll X Y down 5   turn the mouse wheel (up, down, left or right) at X Y"""
BOX={"PresentationTitle":"title","PresentationOutliner":"content","PresentationSubtitle":"subtitle","PresentationNotes":"notes"}       # the boxes of a slide layout
SHORT={"push button":"button","toggle button":"toggle","check box":"checkbox","radio button":"radio","page tab":"tab","combo box":"drop-down","table column header":"column","column header":"column","check menu item":"menu item","radio menu item":"menu item","entry":"field"}
MAX=150          # controls shown, as in Freefall
class Listing:
    def __init__(s,text,at): s.text,s.at=text,at       # at: ID+number or cell address -> ((x,y) on the screen, name)
def fix(items,apps,mouse=False,hand=False):
    """Until its first click LibreOffice reports toolbars, sheet tabs and cells too high by the height of its menu bar; then they are right.
    The sign: toolbar buttons that overlap the menu bar. Its side panel is always right. The menu bar is in the tree twice; the upper one is real."""
    if not any("soffice" in (a[0] or "") for a in apps): return items
    top={}
    for x in items:
        if x["role"]=="menu" and (x["name"] not in top or x["box"][1]<top[x["name"]]["box"][1]): top[x["name"]]=x
    mb=max((x["box"][3] for x in top.values() if x["box"][1]==0),default=0)
    high=sum(x["role"] in ("push button","toggle button") and x["box"][1]<mb-5 for x in items)>3; out=[]
    for x in items:
        if x["role"]=="menu" and top[x["name"]] is not x and not (mouse and x["box"][2]-x["box"][0]>30+top[x["name"]]["box"][2]-top[x["name"]]["box"][0]): continue          # a menu inside an open menu may have the name of one in the bar
        l,t,r,b=x["box"]
        if high and x["role"]!="menu" and (x["role"] in ("cell","page tab","box") or t<90) and not (mouse and "menu" in x["role"]) and not (hand and x.get("pop")) or high and hand and x["role"]=="slide": t+=mb; b+=mb
        if x["role"]=="input box": r=l+(r-l)*.5          # the text is on the left, an arrow on the right
        out.append({**x,"box":[l,t,r,b]})
    return out
def judge(items,W,H,cut=False,few=5):
    """Why the list cannot be used, or None. Only the harness decides this; the model is not asked."""
    if cut: return "too large to read in time"
    items=[x for x in items if not x.get("far")]
    if len(items)<few: return "almost no controls"
    c=collections.Counter(tuple(x["box"][:2]) for x in items)
    if max(c.values())>max(4,.2*len(items)): return "many controls at one position"
    inside=sum(0<=(x["box"][0]+x["box"][2])/2<W and 0<=(x["box"][1]+x["box"][3])/2<H for x in items)
    if inside<.8*len(items): return "positions outside the screen"
def direct(items):
    """For an app that gives no usable positions: only what can be used without the pointer, in the active window, each name once."""
    act=[x for x in items if x.get("act") and (x["name"] or x.get("text"))]; act=[x for x in act if x.get("active")] or act; seen={}; out=[]
    for x in act:
        k=(x["name"],x["act"]=="select")
        if k in seen: continue
        seen[k]=1; out.append({**x,"box":None})
    return out if len(out)>1 else None
def write(items,W,H,doc=(),more=None):
    at={}; out=[]; cells={}; n=0; mid=lambda b:b and ((b[0]+b[2])/2,(b[1]+b[3])/2)
    far=[x for x in items if x.get("far")]; items=[x for x in items if not x.get("far") and (not x["box"] or 0<=mid(x["box"])[0]<W and 0<=mid(x["box"])[1]<H)]+far; twice=collections.Counter(x["name"] for x in items if "cell" not in x)
    for x in items:
        if "cell" in x: cells[x["cell"]]=x; continue
        if n>=MAX: continue
        n+=1; p=mid(x["box"]); r=SHORT.get(x["role"],x["role"]); nm=" ".join(x["name"].split())[:60]; v=x.get("text",""); at[f"ID{n}"]=(p,f'{r} "{nm or v}"',x.get("k"))
        out.append(f'id{n} {r}'+(f' "{nm}"' if nm else "")+(f' = "{v}"' if v and v!=nm else "")+(" (on)" if x["on"] else "")+(" (selected)" if x["sel"] and p else " (selected)" if not p and x["sel"] and not x.get("foc") else " (has the keyboard)" if not p and x.get("foc") else "")+(" (disabled)" if x["off"] else "")+(f" ({x['far']})" if x.get("far") else f" at {p[0]/W*1000:.0f} {p[1]/H*1000:.0f}" if p and (not nm or twice[x["name"]]>1) else ""))
    text="Controls on this screen:\n"+"\n".join(out)
    if cells:
        split=lambda a:(a.rstrip("0123456789"),int(a[len(a.rstrip("0123456789")):])); full=[split(a) for a,x in cells.items() if x["text"]]; key=lambda c:(len(c),c)
        for a,x in cells.items(): at[a]=(mid(x["box"]),f"cell {a}")
        cols=sorted({c for c,_ in full},key=key); rows=sorted({r for _,r in full}); sel=[a for a,x in cells.items() if x["sel"]]
        text+="\n\nTable cells on this screen (column letter + row number)"+(f", selected: {sel[0]}" if sel else "")+":\nrow | "+" | ".join(cols)+"\n"+"\n".join(f"{r} | "+" | ".join(" ".join(cells.get(f"{c}{r}",{"text":""})["text"].split()) for c in cols) for r in rows)
    if cells and more and more.get("last",0)>more.get("shown",0): text+=f"\nThe table goes on below the screen; its last filled row is {more['last']}."
    p=[x for x in doc if "k" in x and x["text"].strip()]
    if p:
        for i,x in enumerate(p,1): at[f"P{i}"]=(None,f'the start of paragraph "{short(x["text"])}"',x["k"],x["text"])
        text+="\n\nParagraphs of the document on this screen. c pN puts the text cursor at the very start of paragraph pN. "+("s pN selects its whole text. For a place" if more is not None else "Use it when a whole paragraph or its start is meant; for a place")+" inside a paragraph click into the text with c X Y:\n"+"\n".join(f'p{i} "{short(x["text"],60)}"'+(" (text cursor here)" if x["caret"] is not None and x["caret"]>=0 else "") for i,x in enumerate(p,1))
    return Listing(text,at)
def short(t,n=50): t=" ".join(t.split()); return t if len(t)<=n else t[:n-1]+"…"
def rows_moved(ca,cb):
    """When whole rows were taken out or put in: say that, instead of naming every cell below that moved. Returns the lines and the cells they explain."""
    at=lambda k:(k.rstrip("0123456789"),int(k[len(k.rstrip("0123456789")):])); both=[k for k in cb if k in ca]
    if sum(ca[k]["text"]!=cb[k]["text"] for k in both)<9: return [],()
    R=sorted({at(k)[1] for k in both}); C=sorted({at(k)[0] for k in both},key=lambda c:(len(c),c)); row=lambda c,r:tuple(c.get(f"{x}{r}",{"text":""})["text"] for x in C); A,B=([row(c,r) for r in R] for c in (ca,cb)); out=[]; skip=set()
    if not any(x!=y for x,y in zip(A,B)): return [],()
    ops=difflib.SequenceMatcher(None,A,B,False).get_opcodes(); say=lambda r:short(" | ".join(x for x in r if x) or "empty",60)
    for op,i,j,k,l in ops:
        if op=="equal": skip|={f"{c}{r}" for c in C for r in R[k:l]}
        elif op=="delete" and i<len(R)-2 or op=="replace" and j-i>l-k and j<len(R): out+=[f'row {R[x]} was taken out: "{say(A[x])}"; the rows below moved up' for x in range(i,j)]; skip|={f"{c}{r}" for c in C for r in R[k:l]}
        elif op=="insert" and l<len(R): out+=[f'new row {R[x]}: "{say(B[x])}"; the rows below moved down' for x in range(k,l)]; skip|={f"{c}{r}" for c in C for r in R[k:l]}
        elif op=="insert": skip|={f"{c}{r}" for c in C for r in R[k:l]}              # came into view at the bottom
        elif op=="replace" and j-i==l-k and i!=k:            # rows that moved and were changed too
            for x,y in zip(range(i,j),range(k,l)): out+=[f'cell {c}{R[y]}: "{p}" -> "{q}"' for c,p,q in zip(C,A[x],B[y]) if p!=q]; skip|={f"{c}{R[y]}" for c in C}
    return (out,skip) if any("moved" in x for x in out) else ([],())
def changes(a,b,most=12,new=False):
    """What is really different between two reads, in words. The harness compares; the model is only told."""
    out=[]; ta,tb=((r.get("more") or {}).get("title") for r in (a,b))
    if new and ta and tb and ta!=tb: out.append(f'window title: "{ta}" -> "{tb}"')
    said=lambda x:f'{SHORT.get(x["role"],x["role"])} "{short(x["name"])}"'; key=lambda x:(x["role"],x["name"])
    ca,cb=({x["cell"]:x for x in r["items"] if "cell" in x} for r in (a,b))
    if ca and cb:
        moved,skip=rows_moved(ca,cb) if new else ([],()); out+=moved
        for k in cb:
            if k in ca and ca[k]["text"]!=cb[k]["text"] and k not in skip: out.append(f'cell {k}: "{ca[k]["text"]}" -> "{cb[k]["text"]}"')
        sa,sb=([k for k,x in c.items() if x["sel"]][:1] for c in (ca,cb))
        if new and (sa:=marked(ca))!=(sb:=marked(cb)) and sb and ":" in sa+sb: out.append(f"selected cells are now {sb}")
        elif sa!=sb and sb and not new or new and sa!=sb and sb: out.append(f"selected cell is now {sb if new else sb[0]}")
    da,db=a.get("doc") or [],b.get("doc") or []; pa,pb=a.get("page") or {},b.get("page") or {}
    for k,w in (("total-pages","number of slides" if str(pb.get("page-name","")).startswith("Slide") else "number of pages"),("page-name","current page")):
        if pa.get(k)!=pb.get(k) and pb.get(k): out.append(f"{w}: {pa.get(k)} -> {pb[k]}")
    where=lambda p:f' in {p["in"]}' if p["in"] else ""; same_page=pa.get("page-name")==pb.get("page-name")
    for op,i,j,k,l in difflib.SequenceMatcher(None,[p["in"]+p["text"] for p in da],[p["in"]+p["text"] for p in db],False).get_opcodes():
        if op=="equal":
            for x,y in zip(da[i:j],db[k:l]):
                if new: out+=[f'paragraph "{short(y["text"])}"{where(y)}: {z}' for z in relook(x.get("looks"),y.get("looks"))]
                elif x["align"]!=y["align"] and x["align"] and y["align"]: out.append(f'paragraph "{short(y["text"])}"{where(y)}: alignment {x["align"]} -> {y["align"]}')
        elif op=="replace" and j-i==l-k: out+=[f'paragraph text{where(y)}: "{short(x["text"])}" -> "{short(y["text"])}"' for x,y in zip(da[i:j],db[k:l])]
        elif same_page or op=="insert" or op=="replace" and j-i<3:
            out+=[f'paragraph "{short(p["text"])}" is gone or out of view' for p in da[i:j] if p["text"]]+[f'new paragraph "{short(p["text"])}"{where(p)}' for p in db[k:l]]
    old=[p["text"] for p in da]
    for y in db:                                     # also when the first part is on a page that is out of view
        x=next((x for x in old if y["text"] and y["text"] not in old and len(x)>len(y["text"]) and x.endswith(y["text"])),None)
        if x and not any(p["text"].endswith(x) for p in db): out.append(f'paragraph "{short(x)}" was cut in two: "{short(x[:-len(y["text"])])}" and "{short(y["text"])}"')
    if a.get("web") and b.get("web"):               # words that came or went on a web page
        P,Q=(collections.Counter(t for t,_ in r["web"]) for r in (a,b)); own={x["name"] for r in (a,b) for x in r["items"]}
        for w,p,q in (("text appeared",Q,P),("text gone",P,Q)):
            n=[t for t in p if p[t]>q[t] and t not in own]
            if n: out.append(f"{w}: "+", ".join(f'"{short(t,90)}"' for t in n[:8])+(f" and {len(n)-8} more" if len(n)>8 else ""))
    A,B=({} ,{})
    for r,D in ((a,A),(b,B)):
        for x in r["items"]:
            if "cell" not in x and x["name"]: D.setdefault(key(x),x)
    for k,x in B.items():
        y=A.get(k)
        if y and x.get("text","")!=y.get("text",""): out.append(f'{said(x)} now contains "{short(x.get("text",""))}"')
        if y and x["on"]!=y["on"]: out.append(f'{said(x)} is now {"on" if x["on"] else "off"}')
        if y and x["sel"]!=y["sel"] and x["sel"] and (x["role"]=="cell" or not x.get("foc")): out.append(f"{said(x)} is now selected")
        if not y and x.get("text") and x["role"]!="spin button": out.append(f'{said(x)} contains "{short(x["text"])}"')
    for w,p,q in (("appeared",B,A),("gone",A,B)):
        n=[said(x)+(" (on)" if w=="appeared" and x["on"] else "") for k,x in p.items() if k not in q and x["role"]!="page tab"]
        if n: out.append(f"{w}: "+", ".join(n[:6])+(f" and {len(n)-6} more" if len(n)>6 else ""))
    return out[:most]+([f"and {len(out)-most} more changes"] if len(out)>most else [])
def marked(c):
    """The selected cells as a range, e.g. A4:G4."""
    k=[(len(a.rstrip("0123456789")),a.rstrip("0123456789"),int(a[len(a.rstrip("0123456789")):])) for a,x in c.items() if x["sel"]]
    if not k: return ""
    a,b=min(k)[1]+str(min(x[2] for x in k)),max(k)[1]+str(max(x[2] for x in k)); return a if a==b else f"{a}:{b}"
def relook(a,b):
    """What is different in how a text looks."""
    out=[]
    for w,y in (b or {}).items():
        x=(a or {}).get(w) or []
        if x==y or not x or not y: continue
        if len(y)==1: out.append(f"{w} {x[0][1] if len(x)==1 else 'mixed'} -> {y[0][1]}") if len(x)>1 or x[0][1]!=y[0][1] else None
        else: out+=[f'{w} of "{short(t)}" is now {v}' for t,v in y if len(x)>1 and [t,v] not in x or len(x)==1 and v!=x[0][1]]
    return out[:5]
def chosen(r):
    t=" ".join(p["sel"] for p in r.get("doc") or [] if p.get("sel")); return f'selected text: "{short(t)}"' if t else ""
def cursor(r):
    for p in r.get("doc") or []:
        if p["caret"] is not None and p["caret"]>=0 and p["text"]:
            c=p["caret"]; w="at its start" if c==0 else "at its end" if c>=len(p["text"]) else f'in the middle, after "{p["text"][max(0,c-15):c]}"'; return f'The text cursor is in the paragraph "{short(p["text"])}", {w}.'
class Controls:
    RETRY=10         # seconds before an app that reports no usable positions is asked again; other reasons may pass at once (a page still loading)
    FEW=5            # an app with fewer controls than this has not been read properly
    WEB=None         # which controls are listed, if not all
    PARAS=True       # list the paragraphs of a text document; the harness puts the cursor at their start
    DIRECT=True      # use such an app through its own actions instead of falling back to the enlarged screen
    def __init__(s,d): s.d=d; s.how=None; s.first=s.last=s.now=None; s.p=None; s.ms=0; s.why=None; s.until=0
    def ask(s,q,wait=3):
        if not s.p or s.p.poll() is not None: s.p=subprocess.Popen(["/usr/bin/python3",str(Path(__file__).parent/"ax_reader.py")],env={**s.d.env,**({"AX_NEW":"3" if s.HAND else "2" if s.MOUSE else "1"} if s.NEW else {})},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        s.p.stdin.write(q+"\n"); s.p.stdin.flush()
        if not select.select([s.p.stdout],[],[],wait)[0]: s.close(); return None
        return json.loads(s.p.stdout.readline())
    NEW=False        # the general improvements of mode autocheck2
    HAND=False       # mode autocheck4: right places in dialogs and open lists, slides, the words of a web page and what is further down
    MOUSE=False      # mode autocheck3: right click, adding to a selection, dragging, the wheel
    pages=None; cells=None; grid=None; was={}; end=0; did=""; wrote=""; seen=None; idle=False; mute=False
    def raw(s):
        r=s.ask(f"{s.d.W} {s.d.H}")
        if s.NEW and (not r or r.get("cut") or len(r["items"])<s.FEW): time.sleep(.3); r=s.ask(f"{s.d.W} {s.d.H} 4",6) or r        # the app was busy or still opening
        for x in (r or {}).get("items",()):          # how a cell looks is only read while it is selected
            if "looks" in x and s.NEW: s.cells=s.cells or {}; s.cells.setdefault(x["cell"],[x["looks"],None,x["text"]])[1]=x["looks"]
        s.page(r); s.table(r); return r
    def table(s,r):
        """Remember every table cell that was seen, first and last: the view scrolls, and rows below the filled part are known to be empty."""
        c={x["cell"]:x["text"] for x in (r or {}).get("items",()) if "cell" in x}; m=(r or {}).get("more") or {}
        if not s.NEW or not c or r.get("cut"): return
        if not s.grid: s.grid=({},{}); s.end=m.get("last",0)
        num=lambda a:int(a[len(a.rstrip("0123456789")):])
        for a,t in c.items():
            if a in s.grid[0] or num(a)<=s.end or not s.end: s.grid[0].setdefault(a,t)
            else: s.grid[0][a]=""
        s.was,s.grid=s.grid[1],(s.grid[0],{**s.grid[1],**c})
    def full(s,r,known):
        """The read r with the cells that are out of view added from memory."""
        if not s.grid or not any("cell" in x for x in r["items"]): return r
        have={x["cell"] for x in r["items"] if "cell" in x}; new=[a for a in s.grid[0] if a not in have]
        return {**r,"items":r["items"]+[{"cell":a,"text":known.get(a,s.grid[0][a]),"sel":False,"role":"cell","name":""} for a in new]}
    def faces(s,only=None):
        """Cells that look different: against the last read (only) or against when they were first selected."""
        out={}
        for c,(a,b,_) in (s.cells or {}).items():
            if only is None or c in only:
                for z in relook(only[c] if only else a,b): z=re.sub(r' of "[^"]*"',"",z); out.setdefault(z,[]).append(c)
        return [f'cell{"s" if len(v)>1 else ""} {", ".join(v[:8])}{f" and {len(v)-8} more" if len(v)>8 else ""}: {z}' for z,v in out.items()]
    def page(s,r):
        """Remember what each slide held when it was first and last seen; it cannot be read while another one is shown."""
        n=((r or {}).get("page") or {}).get("page-name","")
        if s.NEW and n.startswith("Slide") and r.get("doc"): s.pages=s.pages or {}; s.pages.setdefault(n,[r["doc"],None])[1]=r["doc"]
    def slides(s,now):
        out=[]
        for n,(a,b) in (s.pages or {}).items():
            if n==(now.get("page") or {}).get("page-name") and n==(s.first.get("page") or {}).get("page-name"): continue
            out+=[f"{n} now holds: "+(", ".join(f'"{short(p["text"])}"'+(f' in {p["in"]}' if p["in"] else "") for p in b if p["text"].strip()) or "no text")]
        return out
    def goto(s,a):
        c=a.rstrip("0123456789"); n=0
        for x in c: n=n*26+ord(x)-64
        return bool((s.ask(f"cell {int(a[len(c):])-1} {n-1}") or {}).get("ok"))
    def select(s,k,text,words=""):
        """Select a paragraph of the list, or only these words of it. Returns what went wrong, or None."""
        i=text.lower().find(words.lower()) if words else 0
        if i<0: return f'the paragraph does not contain "{words}"'
        s.use(k); r=s.ask(f"pick {k} {i} {i+len(words or text)}") or {}
        if not (r.get("ok") and r.get("focus")): return "the text could not be selected"
    def add(s,k):
        """ctrl+click without the pointer."""
        r=s.ask(f"also {k}") or {}
        for key in [] if r.get("focus") else ["Tab"]*14:
            s.d.key(key); time.sleep(.06)
            if (s.ask(f"in {k}") or {}).get("focus"): break
        return bool(r.get("ok"))
    def menu(s,k):
        """Right click without the pointer: the item is selected, unless it is part of a selection already, and the menu key opened."""
        r=s.ask(f"state {k}") or {}; ok=r.get("ok") and r.get("focus") or s.use(k).get("ok")
        if ok: s.d.key("Menu")
        return bool(ok)
    def use(s,k):
        """Act on control k of the last list without the pointer. A selected item or a field also needs the keyboard: the harness moves focus and checks."""
        r=s.ask(f"do {k}") or {"ok":False,"why":"no answer"}
        if r.get("how")=="caret":
            if not (r["ok"] and r["focus"]):          # the keyboard is elsewhere, such as in a side panel: click into the text first
                x=next((x for x in (s.now or {}).get("doc",[]) if x.get("k")==k),None)
                if x: b=x["box"]; s.d.click(b[0]+20,(b[1]+b[3])/2); time.sleep(.15); r=s.ask(f"do {k}") or r
            r["ok"]=bool(r["ok"] and r["focus"]); return r
        if r.get("ok") and not r.get("focus"):
            for key in ["ctrl+Down"]*(r["how"]=="select")+["Tab"]*14:          # these only move the focus
                s.d.key(key); time.sleep(.06)
                if (s.ask(f"in {k}") or {}).get("focus"): r["focus"]=True; break
            if r["how"]=="select": r["ok"]=bool((s.ask(f"do {k}") or {}).get("ok"))       # still the only one selected
        return r
    def read(s):
        t=time.time(); s.ms=0; s.now=None
        if t<s.until: return None
        r=s.raw() or {"items":[],"apps":[],"cut":True};
        for x in r["items"] if s.WEB else ():          # half in view: the middle, where a click goes, is not
            if x.get("web") and x["box"] and not x.get("far") and not 0<=(x["box"][1]+x["box"][3])/2<s.d.H: x["far"]="further down" if x["box"][1]>0 else "further up"
        s.now=r if r["items"] and not r.get("cut") else None; items=fix([x for x in r["items"] if s.WEB is None or s.WEB(x)]+([{**x,"name":BOX.get(x["name"],x["name"])} for x in r.get("boxes",()) if x["text"] or not x["name"].startswith("Text Frame")] if s.NEW and not r.get("cut") else []),r["apps"],s.MOUSE,s.HAND); s.why=judge(items,s.d.W,s.d.H,r.get("cut"),s.FEW); s.ms=(time.time()-t)*1e3
        if s.MOUSE:              # whether such an item is selected is known; that it also has the keyboard would only hide it
            for x in items: x["foc"]=x.get("foc") and x["role"] not in("cell","list item")
        if s.why=="many controls at one position" and s.DIRECT and (x:=direct(items)): s.how="direct"; return s.said(write(x,s.d.W,s.d.H),r)
        s.how="positions"
        if s.why:
            if "position" in s.why: s.until=time.time()+s.RETRY
            return None
        return s.said(write(items,s.d.W,s.d.H,r.get("doc",()) if s.PARAS else (),r.get("more",{}) if s.NEW else None),r)
    def said(s,L,r):
        if s.NEW and (r.get("more") or {}).get("title"): L.text=f"Window: {r['more']['title']}\n"+L.text
        if s.HAND and r.get("low"): L.text+="\n\nFurther down this page, not on the screen yet (scroll down to reach it): "+", ".join(f'{SHORT.get(a,a)} "{b}"' for a,b in r["low"])
        if s.NEW and r.get("say"): L.text="A dialog is open. It says: "+" / ".join(r["say"])+"\n\n"+L.text
        return L
    def still(s,quiet=.45,most=3):
        """Wait until the screen has not changed for a moment."""
        t=q=time.time(); last=s.d.mark()
        while time.time()-t<most and time.time()-q<quiet:
            time.sleep(.03); n=s.d.mark()
            if n!=last: last,q=n,time.time()
    def arrived(s,t,again=True,late=False):
        """After typing: is the text where it should be? Letters that a busy app put in the wrong order are replaced in one go."""
        r=s.ask(f"look {s.d.W} {s.d.H}")
        if not r or r.get("cut"): r=s.ask(f"look {s.d.W} {s.d.H} 4",6) or {"items":[]}
        t=t.strip(); s.page(r); I=r["items"]; D=r.get("doc") or []; low=lambda x:x.lower().replace("“",'"').replace("”",'"').replace("’","'").replace("\xa0"," ")
        if not t or r.get("cut") or not I: return
        for x in I:
            if x.get("foc") and x["role"] in(("entry","text","spin button") if s.MOUSE else ("entry","text")):
                v=x.get("text","").strip()
                if v==t or len(v)>=60: return
                if t in v: return f'After you typed "{short(t)}", the field "{short(x["name"])}" contains "{short(v)}": text that was there before is still in it.'+(" Select all of it first (s idN), then type again." if s.MOUSE else "")
        T=low(t)
        if any("cell" in x for x in I) or not D or any(T in low(v) for v in [p["text"] for p in D]+[x.get("text","") for x in I]+[x["name"] for x in I]): return
        if not late: s.still(.3); return s.arrived(t,again,True)         # a busy app may still be taking the letters
        n=len(T); o=sorted(T)
        for p in D:
            v=low(p["text"]); i=next((i for i in range(len(v)-n+1) if sorted(v[i:i+n])==o),None) if n>2 else None
            if i is None: continue
            if again and (s.ask("put "+json.dumps([p["ref"],i,i+n,t])) or {}).get("ok"): s.still(.2); return s.arrived(t,False,True)
            return f'The app did not take the typed text properly: instead of "{short(t)}" it now holds "{short(p["text"])}". Correct that first.'
        if max((difflib.SequenceMatcher(None,T,low(p["text"]),False).find_longest_match().size for p in D),default=0)>=.7*n: return        # the app corrected a word itself
        return f'After you typed "{short(t)}", the harness found that text neither in the document nor in a field it can read. Look at the picture: letters may have been lost, or, if you typed into a box, its old text may still be there (click the box, k ctrl+a, then type again).'
    def typed(s,t):
        """After typing: a note if the text field with the keyboard does not hold just what was typed (old text was left in it)."""
        for x in (s.ask(f"look {s.d.W} {s.d.H}") or {"items":[]})["items"]:
            if x.get("foc") and x["role"] in("entry","text") and t.strip() and t in x.get("text","") and x["text"].strip()!=t.strip():
                return f'After you typed "{short(t)}", the field "{short(x["name"])}" contains "{short(x["text"])}": text that was there before is still in it.'
    def check(s,acted,done,task="",note=""):
        """The report for the model after a step: what changed since its last look; once it says it is finished, everything since the start."""
        n,l=s.now,s.last; s.last=n or l; s.first=s.first or n
        if s.NEW and done and s.idle: return "You said the task is finished, but nothing has been done yet, so it is not. Do not emit w now; reply with the commands for the first step.\nThe task: "+task
        if s.NEW and done and not n: return f"You said the task is finished. The harness could not read this screen, so look at the picture. The task: {task}\nIf something is open, missing or wrong, go on; if everything is right, emit w."
        if not n or not l: return note
        if done:
            c=(changes(s.full(s.first,s.grid[0]),s.full(n,s.grid[1]),new=True) if s.NEW and s.grid else changes(s.first,n,new=s.NEW))+(s.slides(n)+s.faces() if s.NEW else [])
            t="You said the task is finished. The harness compared the screen with the start. "+("All changes since the start:\n- "+"\n- ".join(c) if c else "Nothing has changed since the start.")+f"\nThe task: {task}\nCompare the changes with the task, word by word. If something is missing, wrong, or was changed by mistake, correct it now (k ctrl+z undoes the last step). If everything is right, emit w."
        elif acted:
            c=(changes(s.full(l,s.was),s.full(n,s.grid[1]),new=True) if s.NEW and s.grid else changes(l,n,new=s.NEW))+(s.faces(s.seen) if s.NEW and s.seen else [])+([chosen(n)] if s.NEW and chosen(n)!=chosen(l) and chosen(n) else []) or (["only the text cursor moved"] if cursor(n)!=cursor(l) else []); t="What really changed after your last commands, measured by the harness:\n- "+"\n- ".join(c)+"\nIf this is what the task needs, go on, or emit w. Correct only what is wrong." if c else "The harness found no change after your last commands. Do not repeat them; try another way."
        else: return ""
        if s.NEW:
            i=next((x for x in n["items"] if x["sel"] and x["name"] and "cell" not in x and f'"{x["name"]}"' in s.did),None)
            if s.HAND and i and i["role"] in("push button","button","toggle button","link","check box"): i=None          # a button can have the keyboard; that does not mean it is done
            if not c and i and s.did.startswith("clicked"): t=f'"{short(i["name"])}" is selected already; clicking it again does nothing. Act on it now, with a key or a menu.'
            if done and s.wrote and s.grid and not any(s.wrote in v for v in s.grid[1].values()) and not any(s.wrote in (x.get("text") or "") for x in n["items"]): t=f'What you typed last, "{short(s.wrote)}", is in no cell yet: confirm it with k Enter.\n'+t
            if done and not [x for x in c if not x.startswith(("selected","the selected","only"))]: t=t.replace("All changes since the start:","Only the selection has changed since the start; the content is as it was:")
            if n.get("say") and n.get("say")!=(l.get("say") or []): t='A dialog has opened. It says: "'+" / ".join(n["say"])+'"\n'+t
        if s.NEW: s.seen={c:v[1] for c,v in (s.cells or {}).items()}
        k=cursor(n); return (note+"\n" if note else "")+t+("\n"+k if k else "")
    def close(s):
        if s.p: s.p.kill(); s.p.wait(); s.p=None
