"""Checks for acting without the pointer in the file manager (no GPU). Run: python test_direct.py"""
import time
from pathlib import Path
from apptask import Files
from controls import Controls
a=Files(); d=a.open(); c=Controls(d); names=lambda:sorted(x.name for x in (Path(d.tmp)/"Docs").iterdir())
def use(n):
    L=c.read(); k=[v for v in L.at.values() if v[1].endswith(f'"{n}"')]; assert k,(n,L.text); t=time.time(); r=c.use(k[0][2]); print(f"  {n}: {r} in {(time.time()-t)*1e3:.0f} ms"); time.sleep(.7); return r
try:
    L=c.read(); print(c.why,"->",c.how,round(c.ms),"ms"); assert c.how=="direct"; assert len([v for v in L.at.values() if v[1].endswith('.txt"')])==12
    x,y=d.W,d.H; use("readme.txt"); r=use("team-list.txt"); assert r["ok"] and r["focus"] and r["selected"]==1; d.key("Delete"); time.sleep(1.2); assert len(names())==11 and "team-list.txt" not in names(),names(); print("only the last chosen file went to the trash")
    use("budget-2025.txt"); d.key("F2"); time.sleep(.8); L=c.read(); d.type("plan"); time.sleep(.3); r=use("Rename"); time.sleep(.6); assert "plan.txt" in names() and len(names())==11,names(); print("renamed with the dialog's own button")
    use("Current Folder Menu"); use("New Folder…"); L=c.read(); print(L.text); d.type("box"); time.sleep(.3); use("Create"); time.sleep(.6); assert "box" in names(),names(); print("folder made through the menu"); print("all checks passed")
finally: c.close(); d.close()
