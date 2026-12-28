"""What Aladdone sees of programs that come with macOS. Looks at them, and fills in one made-up card in Contacts. python probe.py"""
import json, subprocess, sys, time
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[2]/x) for x in("hand","bench")]
from app import App
# program, menu to open a form with
for name,menu in(("Contacts",["File","New Card"]),("Calendar",["File","New Event"]),("Reminders",None),("TextEdit",["File","New"]),("System Settings",None),("Calculator",None)):
    try:
        t=time.time(); a=App(name); 
        if menu: print("menu",a.c.call("invoke_menu",pid=a.pid,path=menu)["says"][:160]); time.sleep(1.5); a.open(name)
        r=a.read(); print(f"## {name} {time.time()-t:.1f}s window {r['more']['title']!r}, {r['nodes']} nodes, cut {r['cut']}"); print("  fields",json.dumps([x[:3] for x in r["form"]],ensure_ascii=False)[:1300]); print("  buttons",json.dumps([x["name"] for x in r["items"] if x["role"]=="push button"],ensure_ascii=False)[:400]); print("  words",json.dumps([w for w,_ in r["web"]],ensure_ascii=False)[:500],flush=True); a.close()
    except Exception as e: print(f"## {name}: {type(e).__name__}: {str(e)[:300]}",flush=True)
# a made-up card in Contacts, only on a machine for tests: does a program that is not ours take what is entered?
try:
    a=App("Contacts"); from hand import form
    for r,n,v in(("entry","First","Ada"),("entry","Last","Elmstead"),("entry","City","Leeds"),("check box","Company",True)): print("CONTACTS",n,"->",a.fill(r,n,v) or "ok",flush=True)
    print("CONTACTS holds",json.dumps({k[1]:v for k,v in form(a.read()).items() if v},ensure_ascii=False)); print("CONTACTS edit mode",a.press("Done")); a.close()
except Exception as e: print(f"CONTACTS: {type(e).__name__}: {str(e)[:300]}")
