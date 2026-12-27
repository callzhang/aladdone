"""Checks for the inspect command in delta.py with a stand-in for the model (no GPU). Run: python test_inspect.py"""
import time, delta, micro
from desk import Desk
P=[]; R=[]
class L(delta.DeltaLoop):
    def ask(s,im,note,q=75): P.append((im.copy(),note)); yield R.pop(0) if R else "w"
d=Desk("data:text/html,<body style='margin:0;background:white'><div style='position:absolute;left:1000px;top:500px;width:20px;height:10px;background:red'></div><script>C=null;addEventListener('mousedown',e=>C=[e.clientX,e.clientY])</script>")
def red(im): p=[(x,y) for y in range(0,im.height,2) for x in range(0,im.width,2) if (lambda c:c[0]>200 and c[1]<90)(im.getpixel((x,y)))]; return sum(x for x,_ in p)/len(p)/im.width*1000,sum(y for _,y in p)/len(p)/im.height*1000
time.sleep(1)      # first paint
try:
    for mode,first in (("inspect","i 720 640 860 760"),("inspect","i 780 690 790 700"),("inspectfull","i")):
        P.clear(); d.js("C=null"); l=L(d,mode,"t"); l.history=[]; R[:]=[first]; l.step(); assert l.zoom,first; box=l.zoom
        x,y=red(P[0][0]); R[:]=["w"]; probe=l.zoom; l.step(); x,y=red(P[1][0]); size=P[1][0].size; l.zoom=box; R[:]=[f"c {round(x)} {round(y)}"]; l.step(); time.sleep(.3); c=d.js("C"); print(mode,first,"-> area",box,"sent as",size,"click landed at",c,"(target 1010 505)"); assert abs(c[0]-1010)<=3 and abs(c[1]-505)<=3
    l=L(d,"inspect","t"); l.history=[]; R[:]=["i 100 100 500 500","i 100 100 500 500","i 100 100 500 500"]; [l.step() for _ in range(3)]; print("third look in a row shows the whole screen instead:",l.zoom is None and l.force); assert l.zoom is None and l.force
    assert "i X1" in l.rules() and "i X1" not in L(d,"up","t").rules(); print("all checks passed")
finally: d.close()
