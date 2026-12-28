"""Fills in the native practice form like a web page, twice, with a correction, and compares with what the program itself says it holds. python check.py FORM_PROGRAM"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
R=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(R/"hand"),str(R/"bench")]; os.environ["HAND_BOOK"]=tempfile.mkdtemp()+"/skills.json"
from hand import Hand
OUT="/tmp/order.json"; p=subprocess.Popen([sys.argv[1],OUT]); time.sleep(2); truth=lambda:(time.sleep(.3),json.load(open(OUT)))[1]
try:
    t=time.time(); h=Hand("app:"+Path(sys.argv[1]).name,live="default"); print("open",round(time.time()-t,1),"s"); t=time.time(); v=h.view(); print("look",round(time.time()-t,1),"s",json.dumps(v,ensure_ascii=False)[:1500])
    V={"Customer":"Elmstead Labs","Quantity":"12","Item":"Office chair","Express delivery":"yes","Note":"ring twice 请按铃"}; r=h.do({"goal":"Fill in the order.","values":V,"fill_only":True}); print(json.dumps(r,ensure_ascii=False)[:1500]); s=truth(); print("PROGRAM HOLDS",json.dumps(s,ensure_ascii=False))
    ok=[s["Customer"]=="Elmstead Labs",s["Quantity"]=="12",s["Item"]=="Office chair",s["Express delivery"] is True,s["Note"]=="ring twice 请按铃",s["saved"]==0]; print("first",ok)
    r=h.do({"goal":"Put it right.","values":{"Customer":"ring twice 请按铃","Note":""},"fill_only":True,"corrects":"the note was in the wrong field"}); print(json.dumps(r,ensure_ascii=False)[:900]); print("corrected",truth()["Customer"],"|",truth()["Note"]); print("warned next time:",json.dumps(h.view().get("the user corrected this before, take care"),ensure_ascii=False))
    d=h.do({"goal":"Fill in the order.","values":{"Delivery date":"2027-02-18","Quantity":"7"},"fill_only":True}); print(json.dumps(d,ensure_ascii=False)[:900]); s=truth(); print("PROGRAM HOLDS",json.dumps(s,ensure_ascii=False))
    P=lambda *n,allow=():(x:=h.press([*n],allow),print("PRESS",n,allow,json.dumps(x,ensure_ascii=False)[:700]))[0]
    a=P("Show details","Save order"); b1=truth(); b=P("Save order",allow=["Save order"]); b2=truth(); c=P("Save order",allow=["Save order"]); b3=truth(); e=P("Archive",allow=["Archive"]); f=P("Nowhere")
    g=P("Delete order",allow=["Delete order"]); k=P("Delete"); g1=truth(); l=P("Keep",allow=["Keep"]); g2=truth(); title=h.view()["title"]; again=P("Delete order",allow=["Delete order"])          # refused: same data
    pressed=[a["state"]=="needs your OK" and a["pressed"]==["Show details"] and a["holds"]["Quantity"]=="7" and b1["saved"]==0,b["state"]=="done" and b2["saved"]==1 and "Order 1 was saved." in b["after"]["new words"],c["state"]=="stuck" and b3["saved"]==1,e["state"]=="no reaction",f["state"]=="stuck",g["state"]=="done" and "Delete" in g["after"]["buttons"],k["state"]=="needs your OK" and g1["deleted"]==0,l["state"]=="done" and g2["deleted"]==0,title=="New order",again["state"]=="stuck" and not again["pressed"],not any("_NS" in w for w in g["after"]["new words"])]; print("pressed",pressed)
    good=all(pressed) and all(ok) and r["state"]=="done" and d["state"]=="stuck" and s["Quantity"]=="7" and s["Delivery date"]!="2027-02-18" and s["saved"]==0; print("ALL RIGHT" if good else "NOT RIGHT"); sys.exit(not good)
finally: p.terminate()
