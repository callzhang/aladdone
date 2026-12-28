"""Makes the program that needs nothing else on the computer (python build.py one), and puts those of several systems into one bundle (python build.py bundle FOLDER).
The bundle, aladdone.mcpb, is what Claude Code and Claude Desktop install."""
import json, os, platform, stat, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; OUT=ROOT/"dist"; VERSION=(ROOT/"pack/VERSION").read_text().strip()
START='#!/bin/sh\n# the program for this computer\nd=$(cd "$(dirname "$0")" && pwd); p="$d/aladdone-$(uname -s)-$(uname -m)"\n[ -f "$p" ] || { echo "Aladdone has no program for $(uname -s) $(uname -m)." >&2; exit 1; }\n[ -x "$p" ] || chmod +x "$p"\nexec "$p" "$@"\n'
def one():
    n=f"aladdone-{platform.system()}-{platform.machine()}"; data=lambda a,b:["--add-data",f"{ROOT/a}{os.pathsep}{b}"]
    subprocess.run([sys.executable,"-m","PyInstaller","--onefile","--clean","--noconfirm","--name",n,"--distpath",OUT,"--workpath",OUT/"work","--specpath",OUT/"work","--paths",ROOT/"hand","--paths",ROOT/"bench",*data("hand/page.js","."),*data("pack/VERSION","."),"--copy-metadata","mcp",
        *(x for m in("tkinter","PIL.ImageTk","PIL.AvifImagePlugin","numpy.f2py","numpy.testing","pytest") for x in("--exclude-module",m)),ROOT/"hand/server.py"],check=True)
    print(n,round((OUT/n).stat().st_size/1e6),"MB")
def manifest(systems):
    c=lambda t,d,**k:{"type":"string","title":t,"description":d,"required":False,"default":"",**k}
    return {"manifest_version":"0.3","name":"aladdone","display_name":"Aladdone","version":VERSION,"description":"Fills in web forms, works through web pages and tests web apps in your own browser, and learns from repeats and corrections.",
        "author":{"name":"The Aladdone authors","url":"https://github.com/callzhang/aladdone"},"repository":{"type":"git","url":"https://github.com/callzhang/aladdone"},"license":"Apache-2.0",
        "server":{"type":"binary","entry_point":"server/start.sh","mcp_config":{"command":"/bin/sh","args":["${__dirname}/server/start.sh"],"env":{"LLM_URL":"${user_config.llm_url}","LLM_MODEL":"${user_config.llm_model}","LLM_API_KEY":"${user_config.llm_key}"}}},
        "compatibility":{"platforms":systems},
        "user_config":{"llm_url":c("Model address","Only for pressing buttons and testing; filling in forms works without. An OpenAI-compatible address of a model that sees pictures, ending in /v1."),"llm_model":c("Model name","The name of that model."),"llm_key":c("Model key","The key of that address, if it needs one.",sensitive=True)}}
def bundle(d):
    P=sorted(Path(d).rglob("aladdone-*-*")); P=[p for p in P if p.is_file()]; assert P,"no programs in "+str(d); OUT.mkdir(exist_ok=True); f=OUT/"aladdone.mcpb"
    systems=[s for s,n in(("darwin","-Darwin-"),("linux","-Linux-")) if any(n in p.name for p in P)]
    with zipfile.ZipFile(f,"w",zipfile.ZIP_DEFLATED) as z:
        def put(name,data,mode=0o644): i=zipfile.ZipInfo(name,(2026,1,1,0,0,0)); i.external_attr=(stat.S_IFREG|mode)<<16; i.compress_type=zipfile.ZIP_DEFLATED; z.writestr(i,data)
        put("manifest.json",json.dumps(manifest(systems),indent=1)); put("LICENSE",(ROOT/"LICENSE").read_bytes()); put("server/start.sh",START,0o755)
        for p in P: put("server/"+p.name,p.read_bytes(),0o755)
    print(f,round(f.stat().st_size/1e6),"MB",[p.name for p in P])
if __name__=="__main__": one() if sys.argv[1]=="one" else bundle(sys.argv[2])
