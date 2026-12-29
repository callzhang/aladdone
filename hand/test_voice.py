"""Talking to Aladdone, tried with real sound: an open Chrome whose microphone is a sound file. Needs the models (LLM_URL, LLM_API_KEY, ASR_MODEL) and ffmpeg with flite for the voice.
python test_voice.py      each sentence is spoken into the page of voice.py; the practice office is operated by it"""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
os.environ.setdefault("LLM_URL","http://127.0.0.1:8900/v1"); os.environ.setdefault("ASR_MODEL","qwen3-asr")
from hand import Hand, Book
from office import Office
from voice import Voice
def sound(d,parts):
    """One sound file: silence and sentences by turns. parts: seconds of silence, or words."""
    L=[]
    for i,p in enumerate(parts):
        f=f"{d}/{i}.wav"; L.append(f"file '{f}'"); src=f"anullsrc=r=16000:cl=mono:d={p}" if not isinstance(p,str) else f"flite=text='{p}':voice=slt"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i",src,"-ar","16000","-ac","1",f],check=True)
    Path(d,"list").write_text("\n".join(L)); subprocess.run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i",f"{d}/list",f"{d}/all.wav"],check=True); return f"{d}/all.wav"
def spell(parts,secs,at="#new",background=""):
    d=tempfile.mkdtemp(prefix="voice-"); o=Office(); h=v=None; f=sound(d,parts)
    p=subprocess.Popen(["xvfb-run","-a","google-chrome",f"--user-data-dir={d}/chrome","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--password-store=basic","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream",f"--use-file-for-fake-audio-capture={f}%noloop","--autoplay-policy=no-user-gesture-required","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        for _ in range(150):
            if Path(d,"chrome/DevToolsActivePort").exists(): break
            time.sleep(.1)
        time.sleep(1); h=Hand(o.url+at,Book(Path(d,"skills.json")),live=d+"/chrome"); v=Voice(h,background); h.beside(v.url); t=time.time()
        while time.time()-t<secs and not v.over.is_set(): time.sleep(.1)
        r=h.L.look(); [print('   call',{k:round(c[k]) if c.get(k) else None for k in('ttft','total','tokens','out')}) for c in h.L.log]; return v.result(),v.news,{n:x for (_,n),x in __import__("hand").form(r).items()},list(o.log),o
    finally:
        v and v.end(); h and h.close(); os.killpg(p.pid,15); p.wait(); o.close(); time.sleep(.5); shutil.rmtree(d,ignore_errors=True)
def show(name,x): print("==",name); [print("  ",json.dumps(l,ensure_ascii=False)) for l in x[0]["said and done"]]; print("   news",[(n["kind"],n["text"][:60]) for n in x[1]]); print("   form",x[2],"| sent",x[3],"|",x[0].get("still open",""),flush=True)
def fills(): x=spell([2.5,"Choose the customer Elmstead Labs.",6,"Set the quantity to twelve and make it express.",9],27); show("fills",x); assert x[2]["Quantity"]=="12" and x[2]["Customer"]=="Elmstead Labs" and not x[3]
def agreed(): x=spell([2.5,"Go to the orders and delete the order O 2 1 0 2.",16,"Yes, please delete it.",7],33); show("agreed",x); assert "delete" in json.dumps(x[3]).lower(),x[3]
def refused(): x=spell([2.5,"Go to the orders and delete the order O 2 1 0 2.",16,"No, leave it. Show me the customers.",7],33); show("refused",x); assert any(n["kind"]=="ask" for n in x[1]); assert "delete" not in json.dumps(x[3]).lower(),x[3]
def tool():
    """The way a conversation uses it: the connector's tool waits while the user speaks, tells what is done, and gives everything back at the end."""
    import anyio, httpx, re, urllib.request
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    d=tempfile.mkdtemp(prefix="voice-"); o=Office(); f=sound(d,[4,"Set the quantity to twelve.",30])
    p=subprocess.Popen(["xvfb-run","-a","google-chrome",f"--user-data-dir={d}/chrome","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--password-store=basic","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream",f"--use-file-for-fake-audio-capture={f}%noloop","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    told=[]
    async def go():
        async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("server.py"))],env={**os.environ,"HAND_BOOK":d+"/skills.json","ALADDONE_BROWSER":d+"/chrome"}),errlog=open(os.devnull,"w")) as (r,w):
            async with ClientSession(r,w) as s:
                await s.initialize(); out=[]
                async def progress(a,b,m): told.append(m)
                async def talk(): out.append((await s.call_tool("talk",{"url":o.url+"#new"},progress_callback=progress)).content[0].text)
                async with anyio.create_task_group() as g:
                    g.start_soon(talk); await anyio.sleep(16); await s.call_tool("stop",{})
                v=json.loads((await s.call_tool("look",{"url":o.url+"#new"})).content[0].text); return json.loads(out[0]),v
    try:
        time.sleep(3); r,v=anyio.run(go); print("== tool",json.dumps(r,ensure_ascii=False)[:700],"| told",told); assert any("12" in x for l in r["said and done"] for x in l["steps"]) and told and not o.log; assert next(f for f in v["fields"] if f["name"]=="Quantity").get("holds now")=="12",v
    finally: os.killpg(p.pid,15); p.wait(); o.close(); time.sleep(.5); shutil.rmtree(d,ignore_errors=True)
def turns(): x=spell([2.5,"Set the quantity to twelve and write a note for the warehouse that they should ring twice.",1.2,"No wait, the quantity is fifteen.",10],24); show("turns",x); assert x[2]["Quantity"]=="15" and "twice" in x[2]["Note for the warehouse"],x[2]
if __name__=="__main__":
    for f in sys.argv[1:] or ["fills","turns","agreed","refused","tool"]: globals()[f]()
