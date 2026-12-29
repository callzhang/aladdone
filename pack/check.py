"""Uses the finished program like a conversation does, on the practice site, in a Chrome that is open: python check.py COMMAND [ARGUMENT ...]
With DEFAULT=1 in the default browser with its own user data, where Chrome asks for permission; something else has to click "Allow" (see permission.sh)."""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import anyio
ROOT=Path(__file__).resolve().parent.parent; sys.path[:0]=[str(ROOT/"hand"),str(ROOT/"bench")]
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from office import Office
MAC=sys.platform=="darwin"; WIN=os.name=="nt"; CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" if MAC else os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe") if WIN else "google-chrome"
def chrome(d,url): return subprocess.Popen([*([] if MAC or WIN or os.environ.get("DISPLAY") else ["xvfb-run","-a"]),CHROME,f"--user-data-dir={d}","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--password-store=basic","--use-mock-keychain",url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
def ready(d):
    for _ in range(200):
        if (Path(d)/"DevToolsActivePort").exists(): time.sleep(1); return
        time.sleep(.2)
    raise SystemExit("Chrome did not start")
async def talk(cmd,env,url):
    t=time.time()
    async with stdio_client(StdioServerParameters(command=cmd[0],args=cmd[1:],env={**os.environ,**env})) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize(); print("started in",round(time.time()-t,1),"s; tools:",[x.name for x in (await s.list_tools()).tools])
            async def call(n,**a): t=time.time(); x=(await s.call_tool(n,a)).content[0].text; print(n,round(time.time()-t,1),"s",x[:700]); return json.loads(x)
            v=await call("look",url=url); names=[f["name"] for f in v["fields"]]; assert "Quantity" in names,names
            a=await call("do",goal="Fill in the order.",values={"Customer":"Elmstead Labs","Item":"Office chair","Quantity":"12","Note for the warehouse":"ring twice 请按铃"},url=url,fill_only=True); assert a["state"]=="done" and a["by"]=="program" and a["calls"]==0,a
            return await call("look",url=url)
def main():
    cmd=sys.argv[1:]; own=os.environ.get("DEFAULT"); o=Office(); d=None if own else tempfile.mkdtemp(prefix="aladdone-"); p=None
    try:
        if not own: p=chrome(d,"about:blank"); ready(d)
        book=tempfile.mkdtemp(prefix="aladdone-book-"); env={"HAND_BOOK":book+"/skills.json","ALADDONE_BROWSER":d or "default","LLM_URL":"","LLM_API_KEY":""}
        v=anyio.run(talk,cmd,env,o.url+"#new"); assert not o.log,("something was sent",o.log)
        now={f["name"]:f.get("holds now") for f in v["fields"]}; print("the fields hold:",now); assert "12" in json.dumps(v) and "ring twice 请按铃" in json.dumps(v,ensure_ascii=False)
        print("ALL RIGHT: filled in, nothing sent")
    finally:
        o.close()
        if p: p.terminate()
        if d: time.sleep(1); shutil.rmtree(d,ignore_errors=True)
if __name__=="__main__": main()
