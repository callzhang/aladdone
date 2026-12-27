"""Checks for paragraphs in the list (no GPU): the harness puts the text cursor at the start of the right paragraph, whatever had the keyboard. Run: python test_para.py"""
import random, sys, time
from apptask import APP
from controls import Controls
from delta import DeltaLoop
def setup(kind): a=APP["writer"](); a.make(random.Random("p3"),kind); return a,a.open()
a,d=setup("pagebreak"); c=Controls(d)
try:
    def go(i): L=c.read(); r=c.use(L.at[f"P{i}"][2]); c.read(); q=[(p["text"],p["caret"]) for p in c.now["doc"] if p["caret"] is not None and p["caret"]>=0]; assert r["ok"] and len(q)==1 and q[0][1]==0,(i,r,q); return q[0][0]
    L=c.read(); print(L.text[L.text.index("Paragraphs"):]); T=[p["text"] for p in c.now["doc"]]; assert len(T)==8
    for i in (5,1,8): assert go(i)==T[i-1]
    print("cursor placed: ok")
    for key in ("ctrl+f","F6"):
        d.key(key); time.sleep(.8); c.read(); assert not any((p["caret"] or -1)>=0 or p["caret"]==0 for p in c.now["doc"]); assert go(3)==T[2]; print("cursor placed although",key,"had moved the keyboard: ok")
    d.type("X"); time.sleep(.3); c.read(); assert c.now["doc"][2]["text"]=="X"+T[2],c.now["doc"][2]; print("typing lands there: ok")
    d.key("Home"); time.sleep(.2); c.read(); c.check(False,False); go(6); t=c.check(True,False); assert "only the text cursor moved" in t and "no change" not in t,t; print("cursor move is reported: ok")
    c.PARAS=False; assert "P1" not in c.read().at; print("switch off: ok")
finally: c.close(); d.close()
a,d=setup("pagebreak"); L=DeltaLoop(d,"autocheck","x"); L.PACE=.5; L.history=[]; L.log=[]; L.shown=[]; L.used=[]; L.ask=lambda pic,note: iter([f"c p{a.i+1}\nk ctrl+Return\n"])
try: L.step(); time.sleep(.5); assert a.result(d)==(True,0),(a.got,L.history); print("page break through the loop: ok;",L.history)
finally: L.reader.close(); d.close()
a,d=setup("word"); L=DeltaLoop(d,"autocheck","x"); L.PACE=.5; L.history=[]; L.log=[]; L.shown=[]; L.used=[]
try:
    L.reader=c=Controls(d); c.read(); b=c.now["doc"][3]["box"]; at=f"c {(b[0]+75)/1.28:.0f} {((b[1]+b[3])/2+27)/.72:.0f}"; L.ask=lambda pic,note: iter([f"{at}\n{at}\n{at}\nt often \n"]); L.step(); time.sleep(.4); c.read()
    t=c.now["doc"][3]["text"]; assert t.lower().split()==["often","must","sign","in","at","reception."] and len(L.history)==3,(t,L.history); print("a place clicked twice selects a word, the third click is dropped: ok;",t)
finally: L.reader.close(); d.close()
d=APP["impress"](); d.make(random.Random(1),"title"); d=d.open(); c=Controls(d)
try: assert "P1" not in c.read().at and c.now["doc"]; print("no paragraph ids in a slide: ok")
finally: c.close(); d.close()
print("all checks passed")
