"""Checks for the mouse commands of mode autocheck3 (no GPU): scripted replies in real apps. Run: python test_mouse.py [name ...]"""
import os, sys, traceback
os.environ["MODE"]="autocheck3"
from concurrent.futures import ThreadPoolExecutor
import newtasks2
from test_general import loop, nid
q=lambda n: '"'+n+'"'
def several():
    """ctrl+click in an app that gives no positions; only what is selected may be reported as selected."""
    L,a,t,r=loop("files2","clean",lambda L,a:"c "+nid(L,q("agenda.txt"))+"\n",lambda L,a:"c "+nid(L,q("letter.txt"))+"\n",lambda L,a:"c "+nid(L,q("agenda.txt"))+"\na "+nid(L,q("letter.txt"))+" "+nid(L,q("minutes.txt"))+"\n","w\n")
    assert '"letter.txt" is now selected' in t[2][1] and '"agenda.txt" is now selected' not in t[2][1],t[2][1]
    s=[l for l in t[3][0].splitlines() if "(selected)" in l and " cell " in l]; assert len(s)==3 and not any("backup" in x for x in s),(s,L.history)
def zipped():
    def names(L,a): F=[w.strip(",.") for w in a.task.split() if "." in w.strip(",.")]; return F[:2],F[2]
    L,a,t,r=loop("files2","zip",lambda L,a:"c "+nid(L,q(names(L,a)[0][0]))+"\na "+nid(L,q(names(L,a)[0][1]))+"\nr "+nid(L,q(names(L,a)[0][1]))+"\nc id1\n",lambda L,a:"c "+nid(L,"Compress")+"\n",lambda L,a:f"k ctrl+a\nt {names(L,a)[1][:-4]}\nk Return\n","w\n")
    assert "not carried out: c id1" in t[1][1] and "Compress" in t[1][0],t[1]; assert r==(True,0),(r,a.got,L.history,t[3])
def sheet():
    L,a,t,r=loop("calc2","sheet",lambda L,a:"c "+nid(L,'button "Add"')+"\n",lambda L,a:"r "+nid(L,'tab "Sheet2"')+"\n","w\n"); assert 'tab "Sheet2"' in t[1][0]; assert "Rename Sheet" in t[2][0],t[2][0][:600]
def menu():
    L,a,t,r=loop("writer2","table",lambda L,a:"c "+nid(L,'menu "Table"')+"\n",lambda L,a:"c "+nid(L,"Insert Table...")+"\n","w\n"); assert t[1][0].count('menu "Insert"')==2,t[1][0][:900]; assert "Insert Table" in t[2][0].splitlines()[0]+t[2][1] and "dialog" in t[2][0]+t[2][1],(t[2][0][:300],t[2][1])
def reordered():
    """A slide to another place by its right-click menu. (Dropping a slide in the slide panel works only now and then on a virtual desktop.)"""
    L,a,t,r=loop("impress2","order","r 78 520\n",lambda L,a:"c "+nid(L,'menu "Move"')+"\n",lambda L,a:"c "+(nid(L,"to Start") if any("to Start" in v[1] for v in L.ctl.at.values()) else print([v[1] for v in L.ctl.at.values() if "menu item" in v[1]]) or "id1")+"\n","w\n"); assert t[0][0].count(' menu "Slide"')==1,t[0][0][:600]; n=[x[0] for x in a.got]; assert n==["Staff","Welcome","Budget","Schedule","Questions"],(n,L.history,t[2][0][:900])
def dropped():
    """A file into a folder."""
    L,a,t,r=loop("files2","merge","d 373 330 373 535\n","w\n"); f=str(a.got); assert "Contracts/agenda.txt" in f,(f,L.history,t[1][1])
def moved():
    L,a,t,r=loop("calc2","sort","s B3 B4\nd B4 J8\n","w\n"); assert 'cell B3: "' in t[1][1] and '-> ""' in t[1][1] and "cell J8:" in t[1][1],t[1][1]
def wheel():
    L,a,t,r=loop("calc2","sort","scroll down 10\n","scroll 300 500 up 20\n","scroll sideways\n","w\n"); rows=lambda x:[int(l.split(" | ")[0]) for l in x.splitlines() if " | " in l and l.split(" | ")[0].isdigit()]
    assert max(rows(t[1][0]))>max(rows(t[0][0])) and max(rows(t[2][0]))==max(rows(t[0][0])),[rows(x[0])[-1:] for x in t]; assert "say scroll down 5" in t[3][1],t[3][1]; assert r[1]==0
def marked():
    L,a,t,r=loop("calc2","sum","c B3\na D5 E7\nk Delete\n","r B9\n","k Escape\n","r id999\nk Delete\n","w\n"); assert all(f'cell {c}:' in t[1][1] for c in ("B3","D5","E7")) and "cell C4:" not in t[1][1],t[1][1]; assert "Clear Contents" in t[2][0] or "Delete" in t[2][0],t[2][0][:900]; assert "id999 is not on the list" in t[4][1] and "not carried out: k Delete" in t[4][1],t[4][1]
def number():
    """A number typed into a number field that still holds the old one."""
    L,a,t,r=loop("writer2","table",lambda L,a:"c "+nid(L,'menu "Table"')+"\n",lambda L,a:"c "+nid(L,"Insert Table...")+"\n",lambda L,a:"c "+nid(L,'number of rows that you want in')+"\nt 6\nk Tab\n",lambda L,a:"s "+nid(L,'number of rows that you want in')+"\nt 6\nk Tab\n","k Escape\n")
    assert "text that was there before is still in it" in t[3][1] and "not carried out: k Tab" in t[3][1],t[3]; assert "still in it" not in t[4][1] and '"6"' in t[4][1]+t[4][0],t[4]
def words():
    """A right click on a paragraph, and typing while its menu is open."""
    L,a,t,r=loop("writer2","look","r p2\n","t hello\n","k Escape\n","w\n"); assert "Paste" in t[1][0],t[1][0][:600]
ALL=[several,zipped,sheet,menu,reordered,dropped,moved,wheel,marked,number,words]
def run(f):
    try: return f.__name__,"ok",f()
    except Exception: return f.__name__,"FAILED",traceback.format_exc()[-1500:]
if __name__=="__main__":
    W=[f for f in ALL if not sys.argv[1:] or f.__name__ in sys.argv[1:]]
    with ThreadPoolExecutor(3) as ex: R=list(ex.map(run,W))
    for n,s,x in R: print("==",n,s,x or "")
    bad=any(s!="ok" for _,s,_ in R); print("SOME FAILED" if bad else "all checks passed"); sys.exit(bad)
