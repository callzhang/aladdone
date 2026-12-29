"""Makes the program that needs nothing else on the computer (python build.py one), and the small bundle that starts it (python build.py start).
The bundle, aladdone.mcpb, is what Claude Code and Claude Desktop install; it holds no program, only where to get it (programs.txt: system, SHA-256, MB)."""
import hashlib, json, os, platform, re, stat, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; OUT=ROOT/"dist"; VERSION=(ROOT/"pack/VERSION").read_text().strip()
ABOUT="Fills in web forms, works through web pages and tests web apps in your own browser, and learns from repeats and corrections."; URL="https://github.com/callzhang/aladdone"
def one():
    n=f"aladdone-{platform.system()}-{platform.machine()}"; end=".exe" if os.name=="nt" else ""; data=lambda a,b:["--add-data",f"{ROOT/a}{os.pathsep}{b}"]
    subprocess.run([sys.executable,"-m","PyInstaller","--onefile","--clean","--noconfirm","--name",n,"--distpath",OUT,"--workpath",OUT/"work","--specpath",OUT/"work","--paths",ROOT/"hand","--paths",ROOT/"bench",*data("hand/page.js","."),*data("hand/voice.html","."),*data("pack/VERSION","."),"--copy-metadata","mcp","--python-option","X utf8=1",
        *(x for m in("tkinter","PIL.ImageTk","PIL.AvifImagePlugin","numpy.f2py","numpy.testing","pytest") for x in("--exclude-module",m)),ROOT/"hand/server.py"],check=True)
    print(n,round((OUT/(n+end)).stat().st_size/1e6),"MB")
def start():
    """The small bundle that is the plugin: scripts that start the program of the computer they are on, and download it if it is not there."""
    c=lambda t,d,**k:{"type":"string","title":t,"description":d,"required":False,"default":"",**k}
    m={"manifest_version":"0.3","name":"aladdone","display_name":"Aladdone","version":VERSION,"description":ABOUT,"author":{"name":"The Aladdone authors","url":URL},"repository":{"type":"git","url":URL},"license":"Apache-2.0",
        "server":{"type":"binary","entry_point":"start.sh","mcp_config":{"command":"/bin/sh","args":["${__dirname}/start.sh"],"env":{"LLM_URL":"${user_config.llm_url}","LLM_MODEL":"${user_config.llm_model}","LLM_API_KEY":"${user_config.llm_key}","ASR_MODEL":"${user_config.asr_model}"},
            "platform_overrides":{"win32":{"command":"powershell.exe","args":["-NoProfile","-ExecutionPolicy","Bypass","-File","${__dirname}/start.ps1"]}}}},
        "compatibility":{"platforms":["darwin","linux","win32"]},
        "user_config":{"llm_url":c("Model address","Only for pressing buttons and testing; filling in forms works without. An OpenAI-compatible address of a model that sees pictures, ending in /v1."),"llm_model":c("Model name","The name of that model."),"asr_model":c("Speech model name","Only for operating a page by speaking. A model for speech recognition at the same address (/audio/transcriptions)."),"llm_key":c("Model key","The key of that address, if it needs one.",sensitive=True)}}
    OUT.mkdir(exist_ok=True); f=OUT/"aladdone.mcpb"
    with zipfile.ZipFile(f,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in (("manifest.json",json.dumps(m,indent=1).encode()),*((p.name,p.read_bytes()) for p in(ROOT/"LICENSE",ROOT/"pack/VERSION",ROOT/"pack/programs.txt",ROOT/"pack/start.sh",ROOT/"pack/start.ps1"))):
            i=zipfile.ZipInfo(n,(2026,1,1,0,0,0)); i.external_attr=(stat.S_IFREG|0o644)<<16; i.compress_type=zipfile.ZIP_DEFLATED; z.writestr(i,b)
    print(f,f.stat().st_size,"bytes",hashlib.sha256(f.read_bytes()).hexdigest())
def sums(d,some=False):
    """The checksums of the finished programs in a folder, into programs.txt, the bundle and both installers. Before each release. some: only those that are there, for a test."""
    f=ROOT/"pack/programs.txt"; have=dict((l.split()[0],l) for l in f.read_text().splitlines()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest(); new=[p for p in Path(d).rglob("aladdone-*-*") if p.is_file() and "work" not in p.parts]
    for p in new: n=p.name.removeprefix("aladdone-").removesuffix(".exe"); have[n]=f"{n} {sha(p)} {round(p.stat().st_size/1e6)}"
    assert new and (some or len(new)==4),[p.name for p in new]
    T=[have[k] for k in sorted(have)]; f.write_text("\n".join(T)+"\n",newline="\n"); start(); b=sha(OUT/"aladdone.mcpb"); w=next((l.split() for l in T if l.startswith("Windows")),["",0,0])
    for n,R in {"install.sh":((r'(?s)(?<=^SUMS=").*?(?=")',"\n".join(l for l in T if not l.startswith("Windows"))),(r"(?<=^START=)\w+",b),(r"(?<=^VERSION=)\S+",VERSION)),"install.ps1":((r"(?<=^\$sum=')\w+",w[1]),(r"(?<=^\$start=')\w+",b),(r"(?<=^\$version=')[^']+",VERSION),(r"(?<=^\$mb=)\d+",w[2]))}.items():
        t=(ROOT/n).read_text("utf-8")
        for r,v in R: t,k=re.subn("(?m)"+r if not r.startswith("(?s)") else "(?ms)"+r[4:],lambda m:str(v),t); assert k==1,(n,r,k)
        (ROOT/n).write_text(t,"utf-8",newline="\n")
    print("\n".join(T))
if __name__=="__main__": {"one":one,"start":start,"sums":lambda:sums(sys.argv[2],"--some" in sys.argv)}[sys.argv[1]]()
