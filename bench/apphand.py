"""Scripted right answers for apptask.py --check: shows that each task can be done and that the judge accepts it."""
import time
from controls import Controls
from apptask import PARA
def pick(d,*names):
    for n in names:
        c=Controls(d); L=c.read(); c.close(); p=next(v[0] for v in L.at.values() if v[1].endswith(f'"{n}"') or v[1]=="cell "+n or v[1].split('"')[1:2] and v[1].split('"')[1].startswith(n)); d.click(*p); time.sleep(1)
def para(d,i): d.key("ctrl+Home"); [d.key("Down") for _ in range(i)]; d.key("Home")
A=lambda a:"ABCDEFG"[a.t[1]]+str(a.t[0]+1)
def typ(a,d): pick(d,A(a)); d.type(a.w[a.t][0]); d.key("Return")
def rename(a,d,new=False):
    v=next(x for x in a.own if "." not in x); f=next((x for x in a.own if x.endswith(".txt") and x!=v+".txt"),None)
    if new: d.key("ctrl+shift+n"); time.sleep(1); d.type(v); d.key("Return"); return time.sleep(1)
    n=sorted(x.split("/")[1] for x,_ in a.files).index(f); d.click(478+167*(n%4),210+139*(n//4)); time.sleep(.5)
    if v+".txt" in a.w: d.key("F2"); time.sleep(1); d.key("ctrl+a"); d.type(v+".txt"); d.key("Return")
    else: d.key("Delete")
    time.sleep(1)
def menu(a,d):
    c=Controls(d)
    for n in ("View",{"lines":"Show Line","margin":"Show Right","spaces":"Spaces","wrap":"Text Wrap","indent":"Automatic","spelling":"Check"}[a.k]): L=c.read(); print(c.use(next(v[2] for v in L.at.values() if v[1].split('"')[1].startswith(n)))); time.sleep(.8)
    c.close()
HAND={("calc","status"):typ,("calc","amount"):typ,("calc","centre"):lambda a,d:pick(d,A(a),"Align Center"),
("writer","centre"):lambda a,d:(para(d,a.i),pick(d,"Center")),("writer","numbered"):lambda a,d:(para(d,a.i),pick(d,"Ordered List")),("writer","pagebreak"):lambda a,d:(para(d,a.i),pick(d,"Page Break")),
("writer","insert"):lambda a,d:(para(d,a.i),d.type(a.new),d.key("Return")),("writer","word"):lambda a,d:(para(d,a.i),[d.key("ctrl+Right") for _ in range(2)],d.key("ctrl+shift+Right"),d.type(a.v+" ")),
("impress","title"):lambda a,d:(d.click(534,252),time.sleep(.5),d.type(a.v),time.sleep(.5)),("impress","layout"):lambda a,d:pick(d,"Title and 2 Content"),("impress","newslide"):lambda a,d:pick(d,"New Slide"),
("settings","home"):lambda a,d:pick(d,"Appearance","Show home button"),("settings","ask"):lambda a,d:pick(d,"Downloads","Ask where to save"),("settings","camera"):lambda a,d:pick(d,"Camera","Don"),
("files","trash"):rename,("files","rename"):rename,("files","folder"):lambda a,d:rename(a,d,True),
**{("editor",k):menu for k in ("lines","margin","spaces","wrap","indent","spelling")}}
