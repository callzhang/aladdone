"""Checks for the general improvements of mode autocheck2 (no GPU): scripted replies in real apps. Run: python test_general.py [name ...]"""
import os, random, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
import newtasks
from apptask import APP, PARA
from delta import DeltaLoop
def loop(app,kind,*replies,setup=None):
    """Run the loop with these replies instead of the model. Returns the loop, the app and what the model was told before each reply."""
    a=APP[app](); a.task=a.make(random.Random("g1"),kind); d=a.open(); L=DeltaLoop(d,os.environ.get("MODE","autocheck2"),a.task); L.PACE=.5; L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.reports=[]; told=[]; R=iter(replies)
    def ask(pic,note): told.append((L.ctl.text if L.ctl else "",L.report)); r=next(R); yield r(L,a) if callable(r) else r
    L.ask=ask; setup and setup(L,a)
    try:
        for _ in replies: L.force=True; L.step(); L.prev=None
        return L,a,told,a.result(d)
    finally: L.reader and L.reader.close(); d.close()
nid=lambda L,s: next(k for k,v in L.ctl.at.items() if s in v[1]).lower()
def cells():
    L,a,t,r=loop("calc+","addrow",lambda L,a:f"c A46\nt {a.new[0]}\nk Tab\nt {a.new[1]}\nk Tab\nt {a.new[2]}\nk Enter\n","w\n"); assert "last filled row is 45" in t[0][0],t[0][0][-200:]; assert r==(True,0),(r,a.got,L.history)
def wrong_column():
    L,a,t,r=loop("calc+","addrow","c G46\nt oops\nk Enter\n","c A1\n","w\n","w\n"); assert 'cell G46: "" -> "oops"' in t[1][1],t[1][1]; assert 'cell G46: "" -> "oops"' in t[3][1],t[3][1]
def only_selected():
    L,a,t,r=loop("calc+","addrow","c B5\n","w\n","w\n"); assert "Only the selection has changed" in t[2][1],t[2][1]
def replace():
    L,a,t,r=loop("impress+","content",lambda L,a:f"c {nid(L,'box '+chr(34)+'content')}\nt first text\n",lambda L,a:f"s {nid(L,'box '+chr(34)+'content')}\nt {a.t}\n","w\n"); assert r==(True,0),(r,a.got,t[2][1])
def stuck():
    L,a,t,r=loop("calc+","addrow",*["c B5\n"]*7); assert [bool(x[0]) for x in t]==[True]*5+[False,True],[bool(x[0]) for x in t]; assert L.same==5,L.same
def unconfirmed():
    L,a,t,r=loop("calc+","addrow",lambda L,a:f"c A46\nt {a.new[0]}\nk Tab\nt {a.new[1]}\nk Tab\nt {a.new[2]}\n","w\n","k Enter\n","w\n"); assert "is in no cell yet" in t[2][1],t[2][1]; assert "is in no cell yet" not in L.reader.check(False,True,"x"); assert r==(True,0),(r,a.got)
def selected_already():
    L,a,t,r=loop("files","trash",lambda L,a:f"c {nid(L,'readme')}\n",lambda L,a:f"c {nid(L,'readme')}\n","k Escape\n"); assert '"readme.txt" is selected already' in t[2][1],t[2][1]
def whole_row():
    L,a,t,r=loop("calc+","delrow",lambda L,a:f"s row {a.r+1}\nk ctrl+minus\n","s col C\n","w\n"); assert "was taken out" in t[1][1],t[1][1]; assert "selected cells are now C1:C" in t[2][1],t[2][1]; assert r==(True,0),(r,a.got)
def unknown():
    L,a,t,r=loop("calc+","addrow","c id999\nt WRONG\nk Tab\n","w\n"); assert "id999 is not on the list" in t[1][1] and "not carried out: t WRONG; k Tab" in t[1][1],t[1][1]; assert r[1]==0 and not L.history,(r,L.history)
def area():
    L,a,t,r=loop("calc+","delrow","s B3 C4\nk Delete\n","w\n"); assert 'cell B3:' in t[1][1] and 'cell C4:' in t[1][1] and 'cell B5:' not in t[1][1],t[1][1]
def keys():
    L,a,t,r=loop("writer+","delete","c p2\nk Shift\nk End\n","c p2\nk shift+end\nk del\n","k Foo\nk Tab\n","w\n"); assert "does nothing by itself" in t[1][1] and "k End" in t[1][1],t[1][1]; assert "Travel requests" in t[2][1],t[2][1]; assert 'no key "Foo"' in t[3][1]; assert PARA[1] not in a.got[0]
def paragraph():
    L,a,t,r=loop("writer+","delete",lambda L,a:f"s p{a.i+1}\nk Delete\nk Delete\n","w\n"); assert r==(True,0),(r,a.got,t[1])
def some_words():
    L,a,t,r=loop("writer","word",lambda L,a:f"s p{a.i+1} {a.old}\nt {a.v}\n","s p1 nonsense\nk Delete\n","w\n"); assert r==(True,0),(r,a.got,t[1]); assert 'does not contain "nonsense"' in t[2][1],t[2][1]
def heading():
    L,a,t,r=loop("writer+","heading",lambda L,a:f"c p{a.i+1}\nc 78 119\nt Heading 1\nk Return\n","c 78 119\nk ctrl+a\nt Heading 1\n","k Return\n","w\n"); assert "neither in the document" in t[1][1] and "not carried out: k Return" in t[1][1],t[1][1]; return r,t[2][1][:200]
def garbled():
    n=[]
    def setup(L,a):
        f=L.d.type
        def bad(x,ms=4): n.append(ms); f(x if ms>4 else x[0]+x[2:]+x[1],40)
        L.d.type=bad
    L,a,t,r=loop("impress+","content",lambda L,a:f"c 414 583\nt {a.t}\n","w\n",setup=setup); assert r==(True,0) and n==[4],(r,a.got,n,t[1])
def slides():
    L,a,t,r=loop("impress+","second",lambda L,a:f"c 421 347\nt {a.v} oops\n",lambda L,a:f"k Escape\nk Escape\nk ctrl+m\n",lambda L,a:f"c 421 347\nt {a.u}\n","w\n","w\n"); assert f'Slide 1 now holds: "{a.v} oops"' in t[4][1] and "Slide 2 now holds" in t[4][1],t[4][1]
def files():
    L,a,t,r=loop("files+","movein","k ctrl+shift+n\n",lambda L,a:f"t {a.v}\nk Return\n",lambda L,a:f"c {nid(L,a.f)}\nk ctrl+x\nc {nid(L,chr(34)+a.v+chr(34))}\nk ctrl+v\n","k Escape\n",lambda L,a:f"c {nid(L,a.f)}\nk ctrl+x\no {nid(L,chr(34)+a.v+chr(34))}\nk ctrl+v\n","w\n"); assert "A dialog is open. It says: You cannot move a file over itself." in t[3][0] and "A dialog has opened" in t[3][1],t[3]; assert "window title: \"Docs\" -> \"archive\"" in t[5][1].replace(a.v,"archive"),t[5][1]; assert r==(True,0),(r,a.got,L.history)
def finished():
    L,a,t,r=loop("files+","dup","w\n","I will copy it.\n",lambda L,a:f"c {nid(L,a.f)}\nk ctrl+c\nk ctrl+v\n","w\n"); assert "nothing has been done yet" in t[1][1] and "contained no command" in t[2][1],t; assert L.fin and r==(True,0),(r,a.got)
def rows():
    """No app: a deleted row must be named as such, and another cell changed by mistake must still show."""
    from controls import changes
    R=[[f"SO-{i}",f"name {i}","x"] for i in range(20)]; r=lambda R:{"items":[{"cell":f"{'ABC'[j]}{i+1}","text":v,"sel":False,"role":"cell","name":""} for i,x in enumerate(R[:15]) for j,v in enumerate(x)]}; Q=[list(x) for x in R]; Q[2][0]=""; del Q[8]; c=changes(r(R),r(Q),new=True); assert len(c)==2 and any('row 9 was taken out: "SO-8 |' in x for x in c) and any('cell A3: "SO-2" -> ""' in x for x in c),c
    Q=[list(x) for x in R]; Q.insert(5,["","",""]); c=changes(r(R),r(Q),new=True); assert len(c)==1 and "new row 6" in c[0],c
def feedback():
    L,a,t,r=loop("writer+","heading","s p3\n",lambda L,a:f"c {nid(L,chr(34)+'Styles')}\nt Heading 1\nk Return\n","k Escape\n"); assert 'selected text: "Parking is closed' in t[1][1],t[1][1]; assert "text cannot be typed into it" in t[2][1] and "k Return" in t[2][1],t[2][1]; assert t[0][1]=="",t[0][1]
def boxes():
    L,a,t,r=loop("impress+","content",lambda L,a:f"c {nid(L,'box '+chr(34)+'content')}\nt {a.t}\n","w\n"); assert 'box "title" = "Click to add Title"' in t[0][0],t[0][0][-900:]; assert r==(True,0),(r,a.got,t[1])
def formatting():
    L,a,t,r=loop("writer+","heading",lambda L,a:f"c p{a.i+1}\nc 78 119\nk ctrl+a\nt Heading 1\nk Return\n","s p1 figures\nk ctrl+b\n","w\n"); assert "style Default Paragraph Style -> Heading 1" in t[1][1],t[1][1]; assert 'bold of "figures" is now on' in t[2][1],t[2][1]; assert r==(True,0),(r,a.got)
def cell_formatting():
    L,a,t,r=loop("calc+","addrow","s B3 C4\n","k ctrl+b\n","c A1\n","w\n"); assert "selected cells are now B3:C4" in t[1][1],t[1][1]; assert "cells B3, C3, B4, C4: bold off -> on" in t[2][1],t[2][1]; assert "bold" not in t[3][1],t[3][1]; assert "B3" in " ".join(L.reader.faces()),L.reader.cells
ALL=[whole_row,unconfirmed,selected_already,wrong_column,only_selected,replace,stuck,formatting,cell_formatting,rows,feedback,boxes,cells,unknown,area,keys,paragraph,some_words,heading,garbled,slides,files,finished]
def run(f):
    try: return f.__name__,"ok",f()
    except Exception as e: return f.__name__,"FAILED",(repr(e) if isinstance(e,AssertionError) else traceback.format_exc())[-1500:]
if __name__=="__main__":
    with ThreadPoolExecutor(4) as ex: R=list(ex.map(run,[f for f in ALL if not sys.argv[1:] or f.__name__ in sys.argv[1:]]))
    for n,s,x in R: print("==",n,s,x or "")
    print("all checks passed" if all(s=="ok" for _,s,_ in R) else "SOME FAILED")
