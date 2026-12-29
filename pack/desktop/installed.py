"""Uses the installed program on a native program like a conversation does. python installed.py PROGRAM missing | blocked | works FORM_PROGRAM"""
import json, subprocess, sys, time
from pathlib import Path
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
cmd,want=sys.argv[1:3]; OUT=Path("/tmp/installed.json"); truth=lambda:json.loads(OUT.read_text())
async def main():
    async with stdio_client(StdioServerParameters(command=cmd)) as(r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            async def q(t,**a): t0=time.time(); x="\n".join(c.text for c in (await s.call_tool(t,a)).content if c.type=="text"); print(t,round(time.time()-t0,1),"s",x[:700],flush=True); return x
            if want=="missing": x=await q("look",app="Contacts"); assert "--desktop" in x,x
            elif want=="blocked": x=await q("look",app="form"); assert "Accessibility" in x and "turn on" in x,x
            else:
                x=await q("look",app="form/order"); assert "Customer" in x and "New order" in x,x; x=await q("look",app="form/no such"); assert "has no window" in x and "It has: New order" in x,x; await q("look",app="form")
                await q("do",app="form",goal="Fill in the order.",values={"Customer":"Elmstead Labs","Quantity":"12","Item":"Office chair","Express delivery":True,"Note":"ring twice 请按铃"}); V=truth()
                assert (V["Customer"],V["Quantity"],V["Item"],V["Express delivery"],V["Note"],V["saved"])==("Elmstead Labs","12","Office chair",True,"ring twice 请按铃",0),V
                x=await q("do",app="form",goal="Save it.",press=["Save order"]); assert "needs your OK" in x and truth()["saved"]==0,x
                x=await q("do",app="form",goal="Save it.",press=["Save order"],allow=["Save order"]); assert truth()["saved"]==1,x
p=subprocess.Popen([sys.argv[3],str(OUT)]) if len(sys.argv)>3 else None
try: time.sleep(2 if p else 0); anyio.run(main); print("AS IT SHOULD BE:",want)
finally:
    if p: p.kill()
