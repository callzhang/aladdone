"""The installed plugin on another computer: the Claude app copies the plugin's folder to the computer a conversation runs on, and nothing else.
python elsewhere.py FOLDER   (the plugin's folder after an installation, for example ~/.local/share/aladdone-app/plugin)"""
import json, os, shutil, signal, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
def command(plugin):
    """What Claude Code runs: the bundle in the plugin, unpacked on the computer it is on."""
    d=plugin/"unpacked"; zipfile.ZipFile(plugin/json.loads((plugin/".claude-plugin/plugin.json").read_text())["mcpServers"]).extractall(d); c=json.loads((d/"manifest.json").read_text())["server"]["mcp_config"]; c={**c,**c.get("platform_overrides",{}).get(sys.platform,{})}
    return [x.replace("${__dirname}",str(d)) for x in (c["command"],*c["args"])]
async def tools(cmd,env):
    t=time.time()
    async with stdio_client(StdioServerParameters(command=cmd[0],args=cmd[1:],env=env)) as (r,w):
        async with ClientSession(r,w) as s: await s.initialize(); n=len((await s.list_tools()).tools); print(n,"tools after",round(time.time()-t,1),"s"); return n
async def together(cmd,env,k):
    got=[]
    async def one(): got.append(await tools(cmd,env))
    async with anyio.create_task_group() as g:
        for _ in range(k): g.start_soon(one)
    return got
def main():
    with tempfile.TemporaryDirectory(prefix="aladdone-elsewhere-") as d:
        d=Path(d); plugin=d/"copy"; shutil.copytree(sys.argv[1],plugin)
        for f in plugin.rglob("*"):
            if f.is_file(): f.chmod(0o600)          # as the app copies them
        cmd=command(plugin); env={k:v for k,v in os.environ.items() if k in("PATH","LANG","DISPLAY","ALADDONE_FROM")}
        def home(n): h=d/n; h.mkdir(); return {**env,"HOME":str(h)},h/".local/share/aladdone-app"
        e,_=home("one"); print("nothing there, three conversations at once"); assert anyio.run(together,cmd,e,3)==[7,7,7]
        print("already there"); assert anyio.run(tools,cmd,e)==8
        e,app=home("two"); print("given up while it downloads"); p=subprocess.Popen(cmd,env=e,stdin=subprocess.PIPE,stdout=subprocess.PIPE,start_new_session=True); time.sleep(.3)
        for s in (signal.SIGINT,signal.SIGTERM): os.killpg(p.pid,s)
        p.wait(10); assert anyio.run(tools,cmd,e)==8
        e,app=home("three"); print("half a download, a damaged one, and the mark of a download that died"); app.mkdir(parents=True); v=(plugin/"unpacked/VERSION").read_text().strip()
        (app/f"aladdone.{v}.part").write_bytes((d/"one/.local/share/aladdone-app/aladdone").read_bytes()[:5_000_000]); (app/"aladdone").write_bytes(b"not a program"); (app/"downloading").symlink_to("999999999"); assert anyio.run(tools,cmd,e)==8
        assert sorted(x.name for x in app.iterdir())==["aladdone"],list(app.iterdir())
    print("ALL RIGHT: starts on a computer it was not installed on")
if __name__=="__main__": main()
