"""Does the first conversation of Claude Code get Aladdone's tools? No login is needed to see that. Waits until the connection is there or has failed."""
import json, os, shutil, subprocess, time
t=time.time(); o=subprocess.run([shutil.which("claude"),"-p","hi","--output-format","stream-json","--verbose"],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding="utf-8",env={**os.environ,"MCP_CONNECTION_NONBLOCKING":"0"}).stdout
i=next(d for d in map(json.loads,filter(None,o.splitlines())) if d.get("subtype")=="init"); m=[s["status"] for s in i["mcp_servers"] if "aladdone" in s["name"]]; n=len([t for t in i["tools"] if "aladdone" in t]); print(m,n,"tools",round(time.time()-t,1),"s"); assert (m,n)==(["connected"],8)
