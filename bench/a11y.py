"""Ground truth from the accessibility tree. Run with /usr/bin/python3 inside the app's private session. Prints JSON."""
import sys, json, gi
gi.require_version("Atspi","2.0"); from gi.repository import Atspi
W,H=int(sys.argv[1]),int(sys.argv[2]); OK={"push button","button","toggle button","check box","radio button","combo box","menu","menu item","page tab","entry","table cell","list item","table column header","column header","icon","link","label","text","spin button","switch"}; out=[]; seen=0
def add(o,name=None):
    r=o.get_extents(Atspi.CoordType.SCREEN); n=name or (o.get_name() or "").strip()
    if n and r.width>3 and r.height>3 and r.x>=0 and r.y>=0 and r.x+r.width<=W and r.y+r.height<=H: out.append({"role":o.get_role_name(),"name":n,"box":[r.x,r.y,r.x+r.width,r.y+r.height]})
def walk(o,d=0):
    global seen
    seen+=1
    if d>40 or seen>6000: return
    try:
        st=o.get_state_set(); role=o.get_role_name()
        if d>1 and not st.contains(Atspi.StateType.SHOWING): return
        if role in OK: add(o)
        if role=="table" and o.get_child_count()>5000:
            t=o.get_table_iface()
            for r in range(60):
                for c in range(16):
                    k=t.get_accessible_at(r,c)
                    if k and k.get_state_set().contains(Atspi.StateType.SHOWING):
                        x=k.get_text_iface(); v=x and Atspi.Text.get_text(x,0,-1)
                        if v: add(k,v)
            return
        for i in range(o.get_child_count()):
            c=o.get_child_at_index(i)
            if c: walk(c,d+1)
    except Exception as e: print("skip",e,file=sys.stderr)
desk=Atspi.get_desktop(0)
for i in range(desk.get_child_count()):
    a=desk.get_child_at_index(i); print("app",a and a.get_name(),file=sys.stderr)
    if a: walk(a)
print(json.dumps(out))
