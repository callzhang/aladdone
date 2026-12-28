"""The forms of forms.py, same seeds, same data, same local model, filled in with Playwright MCP instead: for comparison. Nothing is kept from one form to the next. Never submits.
python other.py --lib DIR --cli <cli.js of @playwright/mcp> --out FILE [--first 401] [--chains 3] [--jobs 10] [--think]      needs node and LLM_API_KEY"""
import argparse, collections, json, os, random, statistics as st, sys, tempfile, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from approval import Approval, SAMPLE
from forms import NAMES, make, wrong
from hand import spread
sys.path.insert(0,str(Path(__file__).parent.parent/"bench")); from micro import MODEL, URL
def model(M,T,think):
    b={"model":MODEL,"messages":M,"tools":T,"temperature":0,"max_tokens":4000,"chat_template_kwargs":{"enable_thinking":think}}
    for n in range(4):
        try: r=json.load(urllib.request.urlopen(urllib.request.Request(URL,json.dumps(b).encode(),{"Content-Type":"application/json","Authorization":"Bearer "+os.environ["LLM_API_KEY"]}),timeout=180)); return r["choices"][0]["message"],r["usage"]
        except urllib.error.HTTPError as e:
            if e.code==400 or n==3: raise RuntimeError(e.read()[:300])
            time.sleep(3*n+2)
        except OSError:
            if n==3: raise
            time.sleep(3*n+2)
async def fill(url,said,title,cli,think,most=60):
    n=collections.Counter(); used=[]; d=tempfile.mkdtemp(prefix="other-"); say=""
    M=[{"role":"system","content":"You carry out one job in a web page with the browser tools. When it is done, say so in one sentence."},
       {"role":"user","content":f"打开 {url} ，填写“{title}”，把下面的内容填到对应的位置。填好就停，不要提交。\n"+json.dumps(said,ensure_ascii=False,indent=1)}]
    async with stdio_client(StdioServerParameters(command="node",args=[cli,"--headless","--isolated","--browser","chrome","--output-dir",d]),errlog=open(os.devnull,"w")) as (r,w):
        async with ClientSession(r,w) as c:
            await c.initialize(); T=[{"type":"function","function":{"name":t.name,"description":t.description,"parameters":t.inputSchema}} for t in (await c.list_tools()).tools]
            while n["calls"]<most:
                m,u=await anyio.to_thread.run_sync(model,M,T,think); n["calls"]+=1; n["tokens"]+=u["total_tokens"]; n["out"]+=u["completion_tokens"]; n["longest"]=max(n["longest"],u["total_tokens"])
                M.append({"role":"assistant","content":m.get("content") or "",**({"tool_calls":m["tool_calls"]} if m.get("tool_calls") else {})})
                if not m.get("tool_calls"): say=m.get("content") or ""; break
                for q in m["tool_calls"]:
                    used.append(q["function"]["name"])
                    try: y=await c.call_tool(q["function"]["name"],json.loads(q["function"]["arguments"] or "{}")); x="\n".join(b.text for b in y.content if b.type=="text")
                    except Exception as e: x=repr(e)[:300]
                    M.append({"role":"tool","tool_call_id":q["id"],"content":x})
    if os.environ.get("SEE"): Path(os.environ["SEE"],f"{time.time():.0f}.json").write_text(json.dumps(M,ensure_ascii=False,indent=1))
    return {**n,"done":bool(say),"says":say[:300],"tools":dict(collections.Counter(used))}
LOCK=threading.Lock()
def chain(seed,a,out):
    g=random.Random(f"form{seed}"); M=[True]*max(1,round(10*.3))+[False]*10; M=M[:10]; g.shuffle(M)          # as in forms.py
    for n,more in enumerate(M[:a.jobs],1):
        said,want=make(SAMPLE,NAMES,g,more); o=Approval(SAMPLE,look=1 if n<=6 else 2,lib=a.lib); r={"seed":seed,"arm":"playwright","n":n,"more":more,"values":len(spread(said)),"think":a.think}; t=time.time()
        try:
            x=anyio.run(fill,o.url,said,SAMPLE["title"],a.cli,a.think); time.sleep(.3); bad=wrong(SAMPLE,o.held(),want); r.update(ok=not bad and not o.log and x["done"],bad=bad[:9],sent=len(o.log),**x,secs=round(time.time()-t,1))
        except BaseException as e:
            while getattr(e,"exceptions",None): e=e.exceptions[0]
            r["error"]=repr(e)[:400]
        finally: o.close()
        with LOCK: out.write(json.dumps(r,ensure_ascii=False)+"\n"); out.flush(); print({k:r.get(k) for k in("seed","n","values","ok","tokens","calls","longest","secs","sent","bad","error")},flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--lib"); p.add_argument("--cli"); p.add_argument("--out"); p.add_argument("--first",type=int,default=401); p.add_argument("--chains",type=int,default=3); p.add_argument("--jobs",type=int,default=10); p.add_argument("--think",action="store_true"); a=p.parse_args(); t=time.time()
    with open(a.out,"a") as f, ThreadPoolExecutor(3) as ex: list(ex.map(lambda s:chain(s,a,f),range(a.first,a.first+a.chains)))
    print("took",round(time.time()-t),"s")
