"""Reads the controls of the app in this session; stays running. Run with /usr/bin/python3. One request line in, one JSON line out:
"width height" reads the controls; "do K" acts on control K of the last read without the pointer; "in K" tells whether keyboard focus is where it acts.
Each control: role, name, box as the app reports it, on (pressed / checked / selected), and for table cells the address and the text."""
import os, sys, json, time, gi
gi.require_version("Atspi","2.0"); from gi.repository import Atspi
S=Atspi.StateType; Atspi.set_timeout(1500,3000)
OK={"push button","button","toggle button","check box","radio button","combo box","menu","menu item","check menu item","radio menu item","page tab","entry","list item","table column header","column header","link","spin button","switch","text","tree item","paragraph","heading"}
PRESS=("click","press","toggle","jump")      # never "activate" on a text field: that is its Enter key
OBJ=[]           # the objects behind the last read
SEEN=[]          # the objects behind the last look
TAB=[None]       # the last big table
NEW=bool(os.environ.get("AX_NEW"))       # also read headings, formatting and selections (mode autocheck2)
MOUSE=os.environ.get("AX_NEW") in("2","3")      # mode autocheck3: an item of a list counts as selected only when it is, not when it just has the keyboard
HAND=os.environ.get("AX_NEW")=="3"       # mode autocheck4: the text of a web page, also below the screen; the slides of the slide panel; what lies in a dialog or an open list
if HAND: OK.add("password text")
LOOKS={"paragraph-style":"style","size":"text size","weight":"bold","style":"italic","underline":"underline","strikethrough":"strikethrough","fg-color":"text colour","bg-color":"background colour","family-name":"font","justification":"alignment","left-margin":"left indent"}
def looks(o,most=12):
    """How a text looks: for each property the pieces of text and their values, neighbours with the same value joined."""
    q=o.get_text_iface(); n=Atspi.Text.get_character_count(q); i=0; R={}
    while i<n and most:
        a,_,e=Atspi.Text.get_attribute_run(q,i,True); most-=1; e=e if e>i else n; t=Atspi.Text.get_text(q,i,e)
        for k,w in LOOKS.items():
            v=a.get(k)
            if k=="weight" and v: v="on" if int(float(v))>=600 else "off"
            if k=="style" and v: v="on" if v!="normal" else "off"
            L=R.setdefault(w,[])
            if L and L[-1][1]==v: L[-1][0]+=t
            else: L.append([t,v])
        i=e
    return R
BIG=2000         # a table with more children than this is read by position, never child by child
def words(o,n=60):
    q=o.get_text_iface()
    if not q: return ""
    k=Atspi.Text.get_character_count(q); return Atspi.Text.get_text(q,0,min(k,n)) if k>0 else ""       # asking beyond the end gives nothing in LibreOffice
def label(o,d=0):
    """A name for a control that has none: its description, the label that belongs to it, or the text inside it."""
    v=(o.get_description() or "").strip()
    if v or d>3: return v
    if d==0:
        p=o
        for _ in range(3):
            for r in p.get_relation_set() or []:
                if r.get_relation_type()==Atspi.RelationType.LABELLED_BY and r.get_n_targets(): g=r.get_target(0); v=(g.get_name() or words(g)).strip()      # GTK 4 menu items keep their words in the label's text
            p=p.get_parent()
            if v or not p or p.get_child_count()>3: break
    inner=""
    for i in range(min(o.get_child_count(),4)):
        c=o.get_child_at_index(i)
        if c: inner=(c.get_name() or "").strip() if c.get_role_name()=="label" else label(c,d+1)
        if inner: break
    if d==0 and not v and not inner:          # a switch in a row of settings: the row has the name
        p=o
        for _ in range(6):
            p=p.get_parent()
            if not p: break
            if p.get_role_name()=="list item" and p.get_name(): return p.get_name().strip()
    return " ".join(x for x in (v,inner) if x)
def value(o,d=0):
    """What a closed drop-down of a web page shows: the one item of its list that is on the screen."""
    for i in range(min(o.get_child_count(),60)):
        c=o.get_child_at_index(i)
        if not c: continue
        if c.get_child_count() and d<3:          # the list itself is hidden, its chosen item is not
            if (v:=value(c,d+1)): return v
        elif c.get_state_set().contains(S.SHOWING) and (v:=(c.get_name() or "").strip()): return v
    return ""
def texts(o,out,skip=None,d=0):
    """The pieces of text in a part of a page, each with the element right around it."""
    for i in range(min(o.get_child_count(),60)):
        c=o.get_child_at_index(i)
        if not c or c==skip or c.get_role_name() in("list box","table"): continue
        if c.get_role_name()=="static": v=" ".join((c.get_name() or "").split()); v and out.append((v,o))
        elif d<6: texts(c,out,skip,d+1)
    return out
def picked(o):
    """What a drop-down shows that is drawn by the page itself: the chosen item stands next to its input, and so does the hint while nothing is chosen."""
    p=o
    for _ in range(4):
        q=p.get_parent(); r=q and q.get_extents(Atspi.CoordType.SCREEN)
        if not q or r.height>90: return ""
        p=q
        if (T:=texts(p,[],o)): return ", ".join(v for v,e in T if e!=p and "placeholder" not in ((e.get_attributes() or {}).get("class") or "").lower())
    return ""
def tied(o): return any(r.get_relation_type()==Atspi.RelationType.LABELLED_BY and r.get_n_targets() for r in o.get_relation_set() or [])
def dead(st): return not st.contains(S.SENSITIVE) and not (HAND and st.contains(S.READ_ONLY))          # a field one can only pick into, such as a date, is read-only but not disabled
def near(a,b):
    """Whether a text at a is the label of what is at b: right above it, or to its left in the same line."""
    return 0<=b.y-(a.y+a.height)+6<=40 and b.x-60<=a.x<=b.x+max(b.width,30) or 0<=b.x-(a.x+a.width)+4<=160 and abs(a.y+a.height/2-b.y-b.height/2)<=max(14,b.height/2)
def choices(o,d=0):
    """The names in a closed drop-down."""
    out=[]
    for i in range(min(o.get_child_count(),60)):
        c=o.get_child_at_index(i)
        if c: out+=choices(c,d+1) if c.get_child_count() and d<3 else [c.get_name()] if c.get_name() else []
    return out[:60]
def press(o):
    a=o.get_action_iface(); return next((i for i in range(min(a.get_n_actions(),32)) if (a.get_action_name(i) or "").lower() in PRESS),None) if a else None
def holds(o,d=0):
    """Whether a row has a control of its own inside; then that control is the thing to use."""
    for i in range(min(o.get_child_count(),8)):
        c=o.get_child_at_index(i)
        if c and (c.get_role_name()!="label" and c.get_state_set().contains(S.FOCUSABLE) or d<6 and holds(c,d+1)): return True
    return False
def way(o,role,st):
    """How this control can be used without the pointer: press, select, focus, or not at all."""
    try:
        if role in("entry","text"): return "focus" if st.contains(S.FOCUSABLE) else None
        if press(o) is not None: return "press"
        p=o.get_parent(); return "select" if (role=="cell" or role=="list item" and st.contains(S.SELECTABLE) and not holds(o)) and p and p.get_selection_iface() and st.contains(S.FOCUSABLE) else None
    except Exception: return None
def chosen(p): return [i for i in range(min(p.get_child_count(),2000)) if p.get_child_at_index(i).get_state_set().contains(S.SELECTED)]
def do(k):
    o=OBJ[k]; o.clear_cache_single() if hasattr(o,"clear_cache_single") else o.clear_cache(); st=o.get_state_set(); i=press(o)
    if o.get_role_name()=="paragraph":            # the text cursor goes to its start
        q=o.get_text_iface(); Atspi.Text.set_caret_offset(q,0); time.sleep(.05); o.clear_cache(); return {"ok":Atspi.Text.get_caret_offset(q)==0,"how":"caret","focus":o.get_state_set().contains(S.FOCUSED)}
    if not st.contains(S.SENSITIVE): return {"ok":False,"why":"disabled"}
    if i is not None: return {"ok":bool(o.get_action_iface().do_action(i)),"how":"press","focus":True}
    if o.get_role_name() in("entry","text"): return {"ok":True,"how":"focus","focus":inside(k)}
    p=o.get_parent(); s=p.get_selection_iface(); n=o.get_index_in_parent()        # selecting adds to what is selected, a click replaces it
    for j in chosen(p):
        if j!=n: s.deselect_child(j)
    if [j for j in chosen(p) if j!=n]: s.clear_selection()
    s.select_child(n); time.sleep(.05); c=chosen(p); return {"ok":c==[n],"how":"select","selected":len(c),"focus":inside(k)}
def aim(k):
    """Where to click so that the click reaches this control of a web page: scrolled into view if it is not, or if something lies over it. clear: nothing does."""
    o=SEEN[k]
    def top():
        r=o.get_extents(Atspi.CoordType.SCREEN); x,y=r.x+r.width//2,r.y+r.height//2; p=o
        while p and p.get_role_name()!="document web": p=p.get_parent()
        if not p: return r,True
        d=p.get_extents(Atspi.CoordType.SCREEN)
        if not (d.x<=x<d.x+d.width and d.y<=y<d.y+d.height): return r,False
        for i in range(3): h=p.get_component_iface().get_accessible_at_point(x,y,Atspi.CoordType.SCREEN); i<2 and time.sleep(.07)          # the browser's first answer is a guess, it looks properly after that
        for a,b in ((h,o),(o,h)):          # the control itself, something in it, or what it is in
            for _ in range(8):
                if not a: break
                if a==b: return r,True
                a=a.get_parent() if b is o or a.get_child_count()<3 else None
        if o.get_role_name()=="combo box":          # what it was set to is drawn over it, inside the same frame
            f=o
            for _ in range(2):
                f=f.get_parent(); e=f and f.get_extents(Atspi.CoordType.SCREEN)
                if not f or e.height>r.height+14 or e.width>r.width+80: break
                a=h
                for _ in range(6):
                    if not a: break
                    if a==f: return r,True
                    a=a.get_parent()
        return r,False
    def rest():
        """The same, once it has stopped moving: during a scroll the browser reports places that are already past."""
        was=None
        for _ in range(12):
            o.clear_cache(); r,ok=top(); now=(r.x,r.y,r.width,r.height,ok)
            if now==was: break
            was=now; time.sleep(.1)
        return r,ok
    r,ok=top(); side=not o.get_state_set().contains(S.SHOWING)
    for i,y in enumerate((300,420,220,300)) if not ok else ():          # a table may have to be moved to the side as well, though a bit of the field is in view
        o.get_component_iface().scroll_to_point(Atspi.CoordType.SCREEN,max(300,min(r.x,500)) if side or i%2 else max(20,r.x),y); time.sleep(.3); r,ok=rest()
        if ok: break
    return {"ok":True,"box":[r.x,r.y,r.x+r.width,r.y+r.height],"clear":ok}
def also(k):
    """Add an item to what is selected, or take it out again, as ctrl+click does."""
    o=OBJ[k]; p=o.get_parent(); s=p.get_selection_iface() if p else None; n=o.get_index_in_parent()
    if not s: return {"ok":False,"why":"not an item of a list"}
    a=chosen(p); (s.deselect_child if n in a else s.select_child)(n); time.sleep(.05); c=chosen(p); return {"ok":set(c)==set(a)^{n},"selected":len(c),"focus":inside(k)}
def state(k): o=OBJ[k]; o.clear_cache_single() if hasattr(o,"clear_cache_single") else o.clear_cache(); return {"ok":o.get_state_set().contains(S.SELECTED),"focus":inside(k)}
def inside(k):
    """Whether keys go to the text field, or for a selected item to its list."""
    o=OBJ[k]
    if o.get_role_name() in("entry","text"): o.clear_cache(); return o.get_state_set().contains(S.FOCUSED)
    p=o.get_parent(); p.clear_cache(); return p.get_state_set().contains(S.FOCUSED) or any(p.get_child_at_index(i).get_state_set().contains(S.FOCUSED) for i in range(min(p.get_child_count(),2000)))
def main(W,H,limit=1.5):
    out=[]; t0=time.time(); n=0; OBJ.clear(); top=[None,False]; web=[]; low=[]; held=[]; doc=[]; page={}; more={}; say=[]; boxes=[]; lab=[None,None]; tabs=[]; btn=[]          # lab: the last label and the last text of a web page; tabs: the tables it is in; btn: its buttons and links with the place they belong to
    def add(o,role,st,**k):
        r=o.get_extents(Atspi.CoordType.SCREEN); name=held[-1][1] if HAND and over[1] and mine[0] else (o.get_name() or "").strip()
        if not name and role in("push button","toggle button","combo box","check box","entry","menu item","check menu item","radio menu item","button","switch") or MOUSE and not name and role=="spin button": name=label(o)
        if role in("combo box","entry","text","spin button") and not k:          # a drop-down or field often has no name; its content tells what it is
            v=words(o)
            if not v and o.get_selection_iface() and (c:=o.get_selection_iface().get_selected_child(0)): v=c.get_name()
            if HAND and role=="combo box" and not v.strip("\ufffc "): v=held[-1][2] if over[1] and mine[0] else value(o)
            k={"text":v or ""}
        if role=="text" and not name: return
        if r.width>3 and r.height>3 and (name or k or role in("push button","toggle button")): out.append({"role":role,"name":name,"box":[r.x,r.y,r.x+r.width,r.y+r.height],"on":any(st.contains(x) for x in (S.PRESSED,S.CHECKED)),"sel":st.contains(S.SELECTED) or st.contains(S.FOCUSED) and not (MOUSE and not k and role in("cell","list item")),"off":dead(st),"foc":st.contains(S.FOCUSED),**({"ro":True} if HAND and over[1] and st.contains(S.READ_ONLY) else {}),"act":way(o,role,st),"active":top[0],"k":len(OBJ),**({"pop":over[0],"web":over[1],**({"f":len(held)-1} if over[1] and mine[0] else {"b":len(btn)-1} if over[1] and btn and role in("push button","button","link") else {})} if HAND else {}),**k}); OBJ.append(o)
    over=[False,False]; mine=[False]          # mine: the last field noted is the control at hand
    def title(o,role):
        """The name of a field. If the page does not tie a label to it: the heading of its column with the number of its row, or the label or text next to it. A hint such as "Enter text" is no name."""
        nm=" ".join((o.get_name() or label(o)).split())
        if role in("check box","radio button","switch") and nm: return nm
        if tied(o): lab[0]=None; return nm
        b=o.get_extents(Atspi.CoordType.SCREEN); T=tabs[-1] if tabs else None
        if T and T["row"]:
            c=b.x+b.width/2; h=next((n for x,y,n in T["head"] if x<=c<=y and n),None)
            if h: return " ".join(x for x in (T["cap"],str(T["row"]),h) if x)
        for l in (lab[0],None if nm else lab[1]):
            if l and near(l[1],b): return l[0]
        return nm
    def ahead(o,role):
        """Notes labels, headings of columns and rows on the way to the fields."""
        if role in("label","static","table","column header"): b=o.get_extents(Atspi.CoordType.SCREEN)
        if role=="label":
            v="".join(x for x,_ in texts(o,[])).strip("*＊:： "); lab[0]=(v,b) if v else lab[0]
        elif role=="static" and (v:=" ".join((o.get_name() or "").split()).strip("*＊:： ")): lab[1]=(v,b)
        elif role=="table": l=next((l for l in lab if l and near(l[1],b)),None); tabs.append({"cap":l[0] if l else "","head":[],"row":0,"new":False})
        elif role=="table row" and tabs: tabs[-1]["new"]=True
        elif role=="table cell" and tabs and tabs[-1]["new"]: tabs[-1]["row"]+=1; tabs[-1]["new"]=False
        elif role=="column header" and tabs: tabs[-1]["head"].append((b.x,b.x+b.width," ".join((o.get_name() or "").split()).strip("*＊:： ")))
        elif role in("push button","button","link") and (v:=" ".join((o.get_name() or "").split())): btn.append([role,v,f'{tabs[-1]["cap"]} {tabs[-1]["row"]}'.strip() if tabs and tabs[-1]["row"] else lab[0][0] if lab[0] else "",None])
    def hold(o,role,st):          # what a field of a web page holds, on the screen or not
        if role in("entry","text","combo box","spin button","password text"): v=value(o) or picked(o) if role=="combo box" and not words(o).strip("\ufffc ") else words(o,300)
        elif role in("check box","radio button","switch"): v=st.contains(S.CHECKED)
        else: return
        if role!="text" or st.contains(S.FOCUSABLE): n=title(o,role); w=" ".join((o.get_name() or "").split()); held.append([role,n,v,choices(o) if role=="combo box" else [],dead(st),w if w!=n else ""])          # last: the hint inside the field
    def table(o):
        t=o.get_table_iface(); c=o.get_component_iface(); b=c.get_extents(Atspi.CoordType.SCREEN); f=None
        for dx,dy in ((60,30),(120,60),(20,10)):          # first cell on screen
            k=c.get_accessible_at_point(max(0,b.x)+dx,max(0,b.y)+dy,Atspi.CoordType.SCREEN)
            if k and k.get_role_name()=="table cell": f=k; break
        i=f.get_index_in_parent() if f else 0; cols=t.get_n_columns(); R,C=(i//cols,i%cols) if 0<=i<2**31-1 else (0,0)
        r=max(0,R-3); miss=0; wide=None
        while miss<4 and r<R+70:
            k=max(0,C-2); any_=False; gap=0
            while gap<3 and k<C+40 and (wide is None or k<=wide):
                x=t.get_accessible_at(r,k); st=x and x.get_state_set()
                if st and st.contains(S.SHOWING) and st.contains(S.VISIBLE):
                    any_=True; q=x.get_text_iface(); marked=NEW and more.get("marked",0)<40 and (st.contains(S.SELECTED) or st.contains(S.FOCUSED)); more["marked"]=more.get("marked",0)+bool(marked); add(x,"cell",st,**({"looks":looks(x)} if marked and q and Atspi.Text.get_character_count(q) else {}),cell=x.get_name() or f"R{r+1}C{k+1}",text=(Atspi.Text.get_text(q,0,-1) if q else "")[:60]); gap=0
                elif any_: gap+=1
                k+=1
            if any_: more["shown"]=r+1
            miss=0 if any_ else miss+1; r+=1
        TAB[0]=o; L=more.get("shown",0); full=lambda r:any((q:=t.get_accessible_at(r,k).get_text_iface()) and Atspi.Text.get_character_count(q)>0 for k in range(C,min(cols,C+8))); t1=time.time()      # how far the filled part goes on below the screen
        while L and full(L) and time.time()-t1<.3: L+=1
        more["last"]=L
    def walk(o,d=0,box=False,zone=False,page_=None):
        nonlocal n
        n+=1
        if d>40 or n>4000 or time.time()-t0>limit: return
        try:
            st=o.get_state_set(); role=o.get_role_name(); k=o.get_child_count()
            if HAND and page_ is not None:           # the words of a web page, on the screen or not
                here=st.contains(S.SHOWING); nm=" ".join((o.get_name() or "").split())
                if role=="static" and nm and len(web)<400: web.append([nm[:4000],here])
                over[1]=True; i_=len(held); ahead(o,role); hold(o,role,st); mine[0]=len(held)>i_
                if role=="table":
                    try: return inner(o,d,box,zone,page_,st,role,k,here,nm)
                    finally: tabs.pop()
                return inner(o,d,box,zone,page_,st,role,k,here,nm)
            inner(o,d,box,zone,page_,st,role,k,True,"")
        except Exception: pass
    def inner(o,d,box,zone,page_,st,role,k,here,nm):
        nonlocal n
        try:
            if HAND and page_ is not None:
                if not here:
                    r=o.get_extents(Atspi.CoordType.SCREEN)
                    if mine[0] and role!="password text" or role in("push button","button"):          # fields and buttons that are not in view: they can be used, the harness scrolls to them
                        j=len(out); add(o,role,st)
                        if len(out)>j: out[-1]["far"]="further down" if r.y>=page_ else "further up" if r.y+r.height<100 else "to the side"
                    elif role in OK and role not in("menu item","paragraph") and nm and r.y>=page_ and len(low)<14: low.append([role,nm[:50],len(btn)-1 if role=="link" else None])
                    for i in range(min(k,400)) if role!="combo box" else ():
                        if (c:=o.get_child_at_index(i)): walk(c,d+1,box,zone,page_)
                    return
            if HAND and role=="document web": r=o.get_extents(Atspi.CoordType.SCREEN); page_=r.y+r.height-4
            if HAND: over[1]=page_ is not None
            if HAND and d==1: over[0]=role not in("frame",)          # an open list or menu is a window of its own
            if d>1 and not st.contains(S.SHOWING): return
            if d==1:
                top[0]=st.contains(S.ACTIVE)
                if role in("frame","window") and (top[0] or "title" not in more): more["title"]=(o.get_name() or "").strip()[:80]
            if role=="document text": top[1]=True
            if role in("document text","document presentation"): page.update({k_:v for k_,v in (o.get_attributes() or {}).items() if k_ in("page-name","total-pages")})
            if (role=="paragraph" or NEW and role=="heading") and len(doc)<80 and page:          # the text of a document: for the check after each step, not for the list
                q=o.get_text_iface(); a=Atspi.Text.get_attribute_run(q,0,True)[0] if q else {}; up=o.get_parent(); doc.append({"text":words(o,2000),"ref":len(OBJ),"align":a.get("justification",""),"caret":Atspi.Text.get_caret_offset(q) if q and st.contains(S.FOCUSED) else None,"in":(up.get_name() or "").strip() if up.get_role_name()=="panel" else ""})
                if NEW and q and doc[-1]["text"]: doc[-1]["looks"]=looks(o)
                if q and Atspi.Text.get_n_selections(q)>0: r=Atspi.Text.get_selection(q,0); doc[-1]["sel"]=Atspi.Text.get_text(q,*sorted((r.start_offset,r.end_offset)))
                if boxes and doc[-1]["text"] and boxes[-1]["in"]==doc[-1]["in"]:
                    if not boxes[-1]["text"]: e=o.get_extents(Atspi.CoordType.SCREEN); boxes[-1]["box"]=[e.x,e.y,e.x+max(8,e.width),e.y+max(8,e.height)]      # its first line: in the middle there can be buttons
                    boxes[-1]["text"]=(boxes[-1]["text"]+" "+doc[-1]["text"]).strip()
                if top[1]: e=o.get_extents(Atspi.CoordType.SCREEN); doc[-1].update(k=len(OBJ),box=[e.x,e.y,e.x+e.width,e.y+e.height])       # text the cursor can be put into
                OBJ.append(o)
                return
            if role in("dialog","alert","file chooser"):
                box=True; over[0]=over[0] or HAND
                if (v:=(o.get_name() or "").strip()): say.append(v)
            zone=zone or (role=="tool bar" and "bar") or role in("document presentation","document text")
            if box and role in("label","static","heading") and len(say)<5 and (v:=(o.get_name() or words(o,200)).strip()) and v not in say: say.append(v[:200])
            if role=="panel" and zone and (v:=(o.get_name() or "").strip()) and not v.startswith("PageShape"):          # a text box, picture or shape on a slide
                e=o.get_extents(Atspi.CoordType.SCREEN); boxes.append({"role":"input box" if HAND and zone=="bar" else "box","in":v,"name":v,"text":"","box":[e.x,e.y,e.x+e.width,e.y+e.height],"on":False,"sel":st.contains(S.SELECTED),"off":False,"foc":False,"act":None,"active":True,"k":len(OBJ)}); OBJ.append(o)
            if HAND and role=="panel" and (o.get_name() or "").startswith("Slide ") and (o.get_parent().get_name() or "")=="Slides View": add(o,"slide",st)
            if role=="table" and k>BIG: return table(o)
            if role=="table cell" and not (HAND and page_ is not None and holds(o)): add(o,"cell",st)
            elif role=="text" and st.contains(S.FOCUSABLE) and st.contains(S.SINGLE_LINE): add(o,"entry",st)
            elif role in OK: add(o,role,st)
            if role=="combo box" and not st.contains(S.EXPANDED): return       # closed
            for i in range(min(k,400)):
                c=o.get_child_at_index(i)
                if c: walk(c,d+1,box and role not in("push button","button","toggle button"),zone,page_)
        except Exception: pass
    D=Atspi.get_desktop(0); app=[]
    for i in range(D.get_child_count()):
        a=D.get_child_at_index(i)
        if a: app.append([a.get_name(),a.get_toolkit_name()]); walk(a)
    of={}; [of.setdefault((a,b),set()).add(c) for a,b,c,_ in btn]          # buttons with the same name in different places are told apart by the place
    full=lambda i,n:f"{n} ({btn[i][2]})" if i is not None and i<len(btn) and btn[i][2] and btn[i][1]==" ".join(n.split()) and len(of[btn[i][0],btn[i][1]])>1 else n
    for x in out:
        if "b" in x: x["name"]=full(x.pop("b"),x["name"])
    low[:]=[[a,full(i,b)] for a,b,i in low]
    return {"apps":app,"items":out,"doc":doc,"page":page,"more":more,"say":say,"boxes":boxes,**({"web":web,"low":low,"form":held} if HAND else {}),"nodes":n,"cut":n>4000 or time.time()-t0>limit,"ms":(time.time()-t0)*1e3}
def pick(o,a,b):
    """Select the characters a..b of a text; the cursor ends up behind them."""
    q=o.get_text_iface(); Atspi.Text.set_caret_offset(q,a); time.sleep(.05)
    for i in range(Atspi.Text.get_n_selections(q)-1,-1,-1): Atspi.Text.remove_selection(q,i)
    Atspi.Text.add_selection(q,a,b); time.sleep(.05); r=Atspi.Text.get_selection(q,0); o.clear_cache(); return {"ok":(r.start_offset,r.end_offset)==(a,b),"focus":o.get_state_set().contains(S.FOCUSED)}
def put(k,a,b,t):
    """Replace the characters a..b of a looked-at text by t in one go, through the app's own text interface; the cursor goes behind it."""
    o=SEEN[k]; q=o.get_text_iface(); e=o.get_editable_text_iface()
    if not e: return {"ok":False}
    Atspi.EditableText.delete_text(e,a,b); Atspi.EditableText.insert_text(e,a,t,len(t.encode())); time.sleep(.05); Atspi.Text.set_caret_offset(q,a+len(t)); o.clear_cache(); return {"ok":Atspi.Text.get_text(q,a,a+len(t))==t}
def cell(r,c):
    """Go to a cell of a big table, on the screen or not."""
    x=TAB[0].get_table_iface().get_accessible_at(r,c); ok=x.get_component_iface().grab_focus(); time.sleep(.1); x.clear_cache(); return {"ok":bool(ok) and x.get_state_set().contains(S.FOCUSED)}
def look(w,h):
    """A read in the middle of a reply: the numbers the model is using stay as they are."""
    keep=OBJ[:]
    try: return main(w,h)
    finally: SEEN[:]=OBJ; OBJ[:]=keep
def now(k):
    """One field of the last look: what it holds, whether the keyboard is in it."""
    o=SEEN[k]; o.clear_cache(); st=o.get_state_set(); role=o.get_role_name(); return {"ok":True,"foc":st.contains(S.FOCUSED),"v":st.contains(S.CHECKED) if role in("check box","radio button","switch") else value(o) or picked(o) if role=="combo box" and not words(o).strip("\ufffc ") else words(o,300)}
def where(t):
    """The places on the screen that show exactly this text, outside of fields: the choices of an open list, the hits of a search."""
    out=[]; seen=0
    def go(o,d=0):
        nonlocal seen
        seen+=1
        if d>40 or seen>4000: return
        st=o.get_state_set(); role=o.get_role_name()
        if role=="static" and st.contains(S.SHOWING) and " ".join((o.get_name() or "").split())==t:
            r=o.get_extents(Atspi.CoordType.SCREEN); p=o; w=None
            for _ in range(5):
                p=p.get_parent()
                if not p: break
                a=p.get_action_iface(); w=w or ("click" if a and any(a.get_action_name(i) in("click","press","jump","select") for i in range(a.get_n_actions())) else None)
            if r.width>1 and r.height>1: out.append([[r.x,r.y,r.x+r.width,r.y+r.height],w])
        for i in range(min(o.get_child_count(),400)):
            c=o.get_child_at_index(i)
            if c: go(c,d+1)
    D=Atspi.get_desktop(0); [go(a) for a in (D.get_child_at_index(i) for i in range(D.get_child_count())) if a]; return {"at":out}
for l in sys.stdin:
    try: r=now(int(l.split()[1])) if l.startswith("now") else where(json.loads(l[6:])) if l.startswith("where") else put(*json.loads(l[4:])) if l.startswith("put ") else aim(int(l.split()[1])) if l.startswith("aim") else look(*map(int,l.split()[1:])) if l.startswith("look") else also(int(l.split()[1])) if l.startswith("also") else state(int(l.split()[1])) if l.startswith("state") else do(int(l.split()[1])) if l.startswith("do") else {"focus":inside(int(l.split()[1]))} if l.startswith("in") else pick((SEEN if l.startswith("seen") else OBJ)[int(l.split()[1])],int(l.split()[2]),int(l.split()[3])) if l.startswith(("pick","seen")) else cell(int(l.split()[1]),int(l.split()[2])) if l.startswith("cell") else main(*map(int,l.split()))
    except Exception as e: r={"apps":[],"items":[],"error":repr(e)[:200],"ms":0,"ok":False,"focus":False}
    print(json.dumps(r),flush=True)
