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
    good=all(ok) and r["state"]=="done" and d["state"]=="stuck" and s["Quantity"]=="7" and s["Delivery date"]!="2027-02-18" and s["saved"]==0; print("ALL RIGHT" if good else "NOT RIGHT"); sys.exit(not good)
finally: p.terminate()
