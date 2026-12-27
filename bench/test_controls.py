"""Checks for controls.py and mode auto with a stand-in for the model (no GPU). Run: python test_controls.py"""
import time, delta
from controls import judge, fix, write, Controls
from realdesk import RealDesk, APPS
B=lambda i,role="push button",name=None,**k:{"role":role,"name":name or f"b{i}","box":[i*40,10,i*40+30,40],"on":False,"sel":False,"off":False,**k}
ok=[B(i) for i in range(12)]
assert judge(ok,1280,720) is None and judge(ok,1280,720,True) and judge(ok[:3],1280,720)
assert judge([{**x,"box":[0,0,30,30]} for x in ok],1280,720)=="many controls at one position" and judge([{**x,"box":[2000+i*9,0,2030+i*9,30]} for i,x in enumerate(ok)],1280,720)=="positions outside the screen"
L=write(ok+[B(1,"cell","G5",cell="G5",text="Paid"),B(2,"cell","H5",cell="H5",text="")],1280,720); assert L.at["ID3"][0]==(95,25) and L.at["G5"][1]=="cell G5" and "5 | Paid" in L.text and "H" not in L.text.split("row |")[1]
P=[]; R=[]
class M(delta.DeltaLoop):
    def ask(s,im,note,q=75): P.append((im.size,s.ctl and s.ctl.text,s.rules())); yield R.pop(0) if R else "w"
def run(app):
    d=RealDesk(APPS[app][0],1280,720,APPS[app][1]); P.clear(); d.settle(limit=20); l=M(d,"auto","t"); l.history=[]; return d,l
d,l=run("calc")
try:
    R[:]=["c G5"]; l.step(); time.sleep(.5); assert P[0][0]==(960,540) and "c G5" in P[0][2]; R[:]=["c 14 "]; l.step(); assert "selected: G5" in P[1][1],P[1][1][-900:]; print("calc: list used, c G5 selected G5;",l.history,"list read in",round(l.reader.ms),"ms")
    before=l.ctl.at; d.click(400,400); time.sleep(.5); after=l.reader.read().at; assert before["G5"]==after["G5"] and {v[1]:v[0] for v in before.values()}['button "Bold"' if any(v[1]=='button "Bold"' for v in before.values()) else 'toggle "Bold"'][1]==85.5==[v[0][1] for v in after.values() if v[1].endswith('"Bold"')][0]; print("calc: positions stay right after the first click")
    l.PACE=.5; R[:]=["c A3\nt zz1\nk Enter\nc A9"]; l.force=True; l.step(); time.sleep(.6); c=[x for x in l.reader.raw()["items"] if x.get("cell") in("A3","A9")]; assert c[0]["text"]=="zz1" and c[1]["sel"],c; l.PACE=0; print("calc: four commands of one reply all arrived")
    n=len(l.history); R[:]=["c id999","c 500 500"]; delta.BAD.clear(); l.force=True; l.step(); l.force=True; l.step(); assert len(delta.BAD)==1 and l.history[n:]==["clicked at 500 500 of the full screen"],(delta.BAD,l.history)
finally: l.reader.close(); d.close()
d,l=run("files")
try:
    l.mode="autopos"; R[:]=["c 500 500"]; l.step(); assert P[0][0]==(1920,1080) and P[0][1] is None and "c G5" not in P[0][2]; print("files, autopos: enlarged screen used because:",l.reader.why)
    l.reader.until=0; l.mode="auto"; l.used=[]; l.force=True; R[:]=["w"]; P.clear(); l.step(); i=next(x.split()[0] for x in P[0][1].splitlines() if "readme.txt" in x); assert P[0][0]==(960,540); l.PACE=.5; R[:]=[f"c {i}\nk Delete"]; l.force=True; l.step(); time.sleep(1.2)
    from pathlib import Path; assert not (Path(d.tmp)/"Docs/readme.txt").exists() and l.used[0]["ok"],(l.used,l.history); print("files, auto: chosen and deleted without the pointer;",l.history)
finally: l.reader.close(); d.close()
print("all checks passed")
