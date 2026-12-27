"""Checks for mode autocheck4 (no GPU): scripted replies in real apps. Run: python test_hand.py [name ...]"""
import os, sys, time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","hand"))
import newtasks3, test_mouse
os.environ["MODE"]="autocheck4"          # after test_mouse, which sets its own
from test_general import loop, nid
from apptask import APP, App
from realdesk import CH
from office import Office
class Web(App):
    kinds=("new",)
    def make(s,g,k): return "none"
    def open(s): s.site=Office(); s.cmd=CH+[s.site.url+"#new"]; return super().open()
    def result(s,d): s.got=s.site.state(); s.site.close(); return True,0
APP["web"]=Web
def paper():
    """A tab of a dialog and a row of an open list are where the list says."""
    L,a,t,r=loop("writer3","paper",lambda L,a:"c "+nid(L,'menu "Format"')+"\n",lambda L,a:"c "+nid(L,"Page Style")+"\n",lambda L,a:"c "+nid(L,'tab "Page"')+"\n","c 375 264\n",lambda L,a:"c "+nid(L,'cell "A5"')+"\n","k Escape\n")
    assert 'tab "Page" is now selected' in t[3][1],t[3][1]; assert '"Height:" now contains "8.27' in t[5][1],t[5][1]
def slides():
    L,a,t,r=loop("impress3","skip",lambda L,a:"c "+nid(L,'slide "Slide 3"')+"\n",lambda L,a:"r "+nid(L,'slide "Slide 5"')+"\n","k Escape\n"); assert t[1][1].count("Staff"),t[1][1]; assert "Hide Slide" in t[2][0],t[2][0][:500]
def size():
    """Typing into the font size box twice must not touch the text."""
    f=lambda L:nid(L,'box "Font Size"'); L,a,t,r=loop("writer3","size",lambda L,a:f"k ctrl+a\nc {f(L)}\nt 16\nk Return\n",lambda L,a:f"s {f(L)}\nt 16\nk Return\n","w\n"); assert a.got["text"]=="same" and list(a.got["sizes"])==["16pt"],(a.got,t[1][1],t[2][1])
def freeze():
    L,a,t,r=loop("calc3","freeze",lambda L,a:"c A1\nc "+nid(L,"Freeze Panes")+"\n","w\n"); assert "selected already" not in t[1][1],t[1][1]
def web():
    L,a,t,r=loop("web","new",lambda L,a:"c "+nid(L,'field "Quantity"')+"\nk ctrl+a\nt 7\nk Tab\nt 2027-02-03\nk Tab\nk space\nk Tab\nt ring twice\n",lambda L,a:"c "+nid(L,'button "Save order"')+"\n","c X 40 Y 149\n",lambda L,a:"c "+nid(L,"Open O-2103")+"\n",lambda L,a:"c "+nid(L,'button "Delete order"')+"\n","w\n")
    assert 'drop-down "Customer" = "Choose a customer"' in t[0][0],t[0][0]; assert 'text appeared: "Choose a customer."' in t[2][1],t[2][1]; assert "Orders" in t[3][1] and "6 orders shown" in t[3][1],t[3][1]; assert "O-2103 was deleted" in t[5][1],t[5][1]; assert len(a.got["orders"])==5 and L.came and L.history,L.came
def below():
    """What is further down a page is named, and can be reached."""
    L,a,t,r=loop("web","new",lambda L,a:"c "+nid(L,'link "Expenses"')+"\n","scroll down 10\n","w\n",setup=lambda L,a:L.d.key("ctrl+plus") or L.d.key("ctrl+plus") or L.d.key("ctrl+plus") or L.d.key("ctrl+plus") or time.sleep(1)); assert "Further down this page" in t[0][0] and 'button "Save order"' in t[0][0].split("Further down")[1],t[0][0][-400:]
test_mouse.ALL[:]=[paper,slides,size,freeze,web,below]
if __name__=="__main__":
    W=[f for f in test_mouse.ALL if not sys.argv[1:] or f.__name__ in sys.argv[1:]]
    with test_mouse.ThreadPoolExecutor(3) as ex: R=list(ex.map(test_mouse.run,W))
    for n,s,x in R: print("==",n,s,x or "")
    bad=any(s!="ok" for _,s,_ in R); print("SOME FAILED" if bad else "all checks passed"); sys.exit(bad)
