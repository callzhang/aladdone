"""First try: what Cua Driver shows of native programs and what it can set, through its MCP. python probe.py CUA_DRIVER FORM_PROGRAM"""
import json, os, re, subprocess, sys, time
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
CUA,FORM=sys.argv[1:3]; OUT="/tmp/form.json"; state=lambda:json.load(open(OUT))
def text(r): return "\n".join(c.text for c in r.content if c.type=="text")
async def main():
    async with stdio_client(StdioServerParameters(command=CUA,args=["mcp","--legacy-mcp"],env={**os.environ})) as (r,w), ClientSession(r,w) as s:
        await s.initialize(); T={t.name:t for t in (await s.list_tools()).tools}; print(len(T),"tools",sorted(T))
        for n in("get_window_state","set_value","click","run_steps","check_permissions"): 
            if n in T: print(n,json.dumps(T[n].inputSchema.get("properties"))[:1500])
        async def call(n,show=1500,**a):
            t=time.time(); r=await s.call_tool(n,a); x=text(r); print(f"--- {n} {json.dumps(a)[:160]} {time.time()-t:.2f}s err={r.isError}\n{x[:show]}\n   structured: {json.dumps(r.structuredContent)[:show]}",flush=True); return r
        if "check_permissions" in T: await call("check_permissions",**({"prompt":False} if "prompt" in json.dumps(T["check_permissions"].inputSchema) else {}))
        p=subprocess.Popen([FORM,OUT]); time.sleep(3); L=await call("list_windows",600,pid=p.pid); W=(L.structuredContent or {}).get("windows") or []; print("windows",json.dumps(W)[:500])
        if not W: return
        wid=W[0].get("window_id") or W[0].get("id"); A=dict(pid=p.pid,window_id=wid,include_screenshot=False); R=await call("get_window_state",6000,**A)
        J=R.structuredContent or {}; print("keys",list(J)); snap=J.get("snapshot_id"); tree=J.get("tree_markdown") or text(R)
        E=J.get("elements") or []; print("elements",len(E),json.dumps(E)[:5000])
        tok=lambda pat:next((f"{snap}:{m[1]}" for l in tree.splitlines() if re.search(pat,l) and (m:=re.search(r"\[(\d+)\]",l))),None)
        rows=[l for l in tree.splitlines() if re.search(r"\[\d+\]",l)]; f=[re.search(r"\[(\d+)\]",l)[1] for l in rows if "AXTextField" in l]; print("text fields",f)
        steps=[(f"{snap}:{f[0]}","Elmstead Labs"),(f"{snap}:{f[1]}","12"),(tok("AXPopUpButton"),"Office chair"),(tok("AXTextArea"),"ring twice 请按铃"),(tok("AXDateTimeArea|AXDateField|AXDate"),"2027-02-18")] if len(f)>1 else []
        for t,v in steps:
            if t: await call("set_value",500,pid=p.pid,window_id=wid,element_token=t,value=v); print("   program holds:",state(),flush=True)
        if t:=tok("AXCheckBox"): await call("click",500,pid=p.pid,window_id=wid,element_token=t); print("   program holds:",state(),flush=True)
        await call("get_window_state",3000,**A); print("FINAL",state()); p.terminate()
anyio.run(main)
