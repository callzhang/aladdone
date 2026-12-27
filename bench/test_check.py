"""Checks for the report after each step (no GPU): a scripted hand works in each app, the report must say what happened. Run: python test_check.py [app-kind ...]"""
import random, sys, time
from concurrent.futures import ThreadPoolExecutor
import apphand
from apptask import APP
from controls import Controls
WANT={"calc-status":['"Shipped"'],"calc-centre":["is now"],"writer-centre":["alignment left -> center","text cursor is in"],"writer-numbered":['Ordered List" is now on'],"writer-pagebreak":["number of pages: 1 -> 2","current page: 1 -> 2","at its start"],"impress-title":["Quarterly results"],"impress-newslide":["number of slides: 1 -> 2"],"impress-layout":['Title and 2 Content" is now selected'],"settings-ask":['Ask where to save each file before downloading" (on)'],"files-rename":['appeared: cell "urgent.txt"','gone: cell "budget-2025.txt"'],"files-trash":['gone: cell "invoice-0471.txt"'],"files-folder":['appeared: cell "shared"']}
def one(k):
    app,kind=k.split("-"); a=APP[app](); a.make(random.Random(f"{app}{kind}0"),kind); d=a.open(); c=Controls(d)
    try:
        c.read(); c.check(False,False); apphand.HAND[app,kind](a,d); time.sleep(.8); c.read(); t=c.check(True,False); c.read(); u=c.check(True,False); c.read(); v=c.check(False,True); return k,[w for w in WANT[k] if w not in t],t,"no change after" in u or u,"You said" in v
    finally: c.close(); d.close()
def typed(_=0):
    """Typing into a field that still holds old text: the rest of the reply must wait, and the numbers of the controls must stay."""
    from delta import DeltaLoop
    a=APP["files"](); a.make(random.Random("filesrename0"),"rename"); d=a.open(); L=DeltaLoop(d,"autocheck","x"); L.PACE=.5; L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.reports=[]; said=[]
    def ask(pic,note): said.append(L.report); n=next((k for k,v in L.ctl.at.items() if "budget-2025" in v[1]),""); yield f"c {n}\nk F2\nt urgent.txt\nk Enter\n" if len(said)==1 else "k ctrl+a\nt urgent.txt\nk Enter\n" if len(said)==2 else "w\n"
    L.ask=ask
    try:
        L.step(); L.step(); L.step(); return ["stopped" if "urgent.txt.txt" in said[1] and "not carried out: k Enter" in said[1] else "NOT STOPPED","fixed" if 'appeared: cell "urgent.txt"' in said[2] and "still in it" not in said[2] else "NOT FIXED",said[1:]]
    finally: L.reader.close(); d.close()
def split():
    """A paragraph cut in two must be named, also when its first half has scrolled out of view; a whole one must not."""
    from controls import changes
    r=lambda n,*t: {"items":[],"doc":[{"text":x,"align":"left","caret":None,"in":""} for x in t],"page":{"page-name":n,"total-pages":n}}; a=r("1","Budget is due.","Lunch is served from noon.","Keys.")
    return any('cut in two: "Lunch is served f" and "rom noon."' in x for x in changes(a,r("2","rom noon.","Keys."))) and not any("cut in two" in x for x in changes(a,r("2","Lunch is served from noon.","Keys.")))
bad=0
if not sys.argv[1:]: r=split(); print("== cut paragraph:",r); bad+=not r
if not sys.argv[1:]: r=typed(); print("== typed over old text:",r); bad+=r[:2]!=["stopped","fixed"]
with ThreadPoolExecutor(6) as ex:
    for k,miss,t,quiet,end in ex.map(one,sys.argv[1:] or WANT): print(f"== {k}: {'MISSING '+str(miss) if miss else 'ok'}; quiet when nothing happens: {quiet if quiet is True else 'NO '+str(quiet)[:200]}; end report {end}\n{t[:900]}"); bad+=bool(miss) or quiet is not True or not end
print("all checks passed" if not bad else f"{bad} FAILED")
