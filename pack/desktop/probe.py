"""What Cua Driver shows of a native form, and which way a native date field takes a date. python probe.py FORM_PROGRAM"""
import json, subprocess, sys, time
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[2]/x) for x in("hand","bench")]
from app import Driver
OUT="/tmp/form.json"; p=subprocess.Popen([sys.argv[1],OUT]); time.sleep(2); c=Driver(); T={t["name"]:t for t in c.ask("tools/list")["tools"]}
for n in("type_text","press_key","click"): print(n,json.dumps(T[n]["inputSchema"]["properties"])[:1600])
W=c.call("list_windows",pid=p.pid)["windows"][0]; A=dict(pid=p.pid,window_id=W["window_id"])
def look(): return c.call("get_window_state",**A,include_screenshot=False,tree_format="elements")
g=look(); print("KEYS",list(g)); [print("  E",json.dumps(e)) for e in g["elements"]]; [print("  O",json.dumps(e)) for e in g.get("observations") or []]
def date(g): return next(e for e in g["elements"] if e["role"]=="AXDateTimeArea")
def show(w,r): time.sleep(.4); print(f"## {w}: ok={r['ok']} {r['says'][:260]!r} -> program: {json.load(open(OUT))['Delivery date']}, read: {json.dumps(date(look()))}",flush=True)
for w,v in(("type",{"text":"02/18/2027"}),("type",{"text":"02182027"})): show(w+" "+v["text"],c.call("type_text",**A,element_token=date(look())["element_token"],**v))
e=date(look()); b,f=W["bounds"],e.get("frame")
if f:
    show("click on the month",c.call("click",**A,x=f["x"]-b["x"]+8,y=f["y"]-b["y"]+f["h"]/2)); show("type after a click",c.call("type_text",**A,text="03/19/2027"))
for v in("2027-02-18 00:00:00 +0000","2027-02-18T00:00:00Z"): show("set "+v,c.call("set_value",**A,element_token=date(look())["element_token"],value=v))
p.terminate(); c.close()
