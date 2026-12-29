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
    d=tempfile.mkdtemp(prefix="voice-"); o=Office(); f=sound(d,[4,"Set the quantity to twelve.",60])
    p=subprocess.Popen(["xvfb-run","-a","google-chrome",f"--user-data-dir={d}/chrome","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--password-store=basic","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream",f"--use-file-for-fake-audio-capture={f}%noloop","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    told=[]
    async def go():
        async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("server.py"))],env={**os.environ,"HAND_BOOK":d+"/skills.json","ALADDONE_BROWSER":d+"/chrome"}),errlog=open(os.devnull,"w")) as (r,w):
            async with ClientSession(r,w) as s:
                await s.initialize(); out=[]
                async def progress(a,b,m): told.append(m)
                async def talk(): out.append((await s.call_tool("talk",{"url":o.url+"#new"},progress_callback=progress)).content[0].text)
                async with anyio.create_task_group() as g:
                    g.start_soon(talk)
                    with anyio.move_on_after(50):          # until it is done, however slow the machine is
                        while not any("12" in (x or "") and x.startswith("set ") for x in told): await anyio.sleep(.3)
                    await anyio.sleep(1.5); await s.call_tool("stop",{})
                v=json.loads((await s.call_tool("look",{"url":o.url+"#new"})).content[0].text); return json.loads(out[0]),v
    try:
        time.sleep(3); r,v=anyio.run(go); print("== tool",json.dumps(r,ensure_ascii=False)[:700],"| told",told); assert any("12" in x for l in r["said and done"] for x in l["steps"]) and told and not o.log; assert next(f for f in v["fields"] if f["name"]=="Quantity").get("holds now")=="12",v
    finally: os.killpg(p.pid,15); p.wait(); o.close(); time.sleep(.5); shutil.rmtree(d,ignore_errors=True)
def logic():
    """Who wins when things happen at the same moment. Without a model, a microphone or a browser: a make-believe hand with one risky button."""
    import threading, voice; from types import SimpleNamespace as N; from hand import Loop
    page_={"items":[{"k":i,"role":"push button","name":n,"box":[100,100*i,200,100*i+30],"web":True} for i,n in enumerate(["Next","Delete","Delete",""],1)],"form":[],"web":[["Orders",1]]}
    class L_(Loop):
        def __init__(s,press): s.ver=0; s.acts=0; s.history=[]; s.log=[]; s.shown=[]; s.until=time.time()+20; s.same=0; s.fin=False; s.note=""; s.press_=press; s.trail=[]; s.skipped=None
        def look(s): return page_
        def step(s):
            time.sleep(.2); v=s.ver; time.sleep(.3)          # the page comes to rest, then the model answers
            if s.ver!=v or s.paused(): return
            if s.press_ is None: s.fin=True; return
            hit=page_["items"][s.press_]
            if s.asks(hit,page_): return
            s.acts+=1; P.append(s.press_); s.history.append(f'clicked {hit["name"]}'); s.shown=[(0,"w")]
    P=[]; which=[1]
    class H_:
        L=None; live=True
        def stop(s):
            if s.L: s.L.stop=True; s.L.until=0; s.L.ver+=1
        def do(s,job,*a): L=s.L=L_(which[0]); ok=s.think(L,30); time.sleep(.1); r={"state":"needs your OK" if L.halt else "stopped" if L.stop else "done" if ok else "stuck","steps":L.history}; return r
    say=lambda v,n,t,began=None:(v.hush(n),began and v.open.update({n:began}),time.sleep(.05),v.ears.put((n,None,t)))
    def new():
        P.clear(); which[0]=1; v=Voice(H_()); return v
    def until(f,t=6):
        e=time.time()+t
        while time.time()<e and not f(): time.sleep(.02)
        return f()
    old=voice.agrees,voice.words; voice.agrees=lambda b,t:(time.sleep(.5),t.lower().startswith(("yes","ok")))[1]
    try:
        v=new(); say(v,"1","delete it"); assert until(lambda:v.ask) and not P; say(v,"2","yes"); assert until(lambda:P==[1]); assert until(lambda:not v.ask and len(v.log)==2); say(v,"3","delete it"); assert until(lambda:v.ask) and P==[1],P; v.end(); v.result()          # a yes counts once
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); which[0]=2; say(v,"2","yes"); assert until(lambda:len(v.log)==2) and not P and v.ask,P; v.end(); v.result()          # and for the button that was meant
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); say(v,"2","yes"); time.sleep(.2); which[0]=0; say(v,"3","no wait"); time.sleep(2); assert 1 not in P,P; v.end(); v.result()          # taken back while the yes is judged
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); say(v,"2","yes"); time.sleep(.2); v.end(); v.result(); time.sleep(1); assert not P,P          # ended while the yes is judged
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); say(v,"2","yes"); v.hush("3"); time.sleep(2); assert not P,P; v.ears.put(("3",None,"...")); assert until(lambda:P==[1]); v.end(); v.result()          # the next sentence has begun: wait for it; it was a noise: go on
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); say(v,"2","yes"); time.sleep(.6); v.hush("3"); voice.words=lambda w:1/0; v.ears.put(("3",b"","")); time.sleep(2); assert not P and any(m["kind"]=="unheard" for m in v.news),P; v.end(); v.result()          # it could not be recognised: it may have been a no
        v=new(); say(v,"1","delete it"); until(lambda:v.ask); say(v,"2","ok good",time.time()-5); assert until(lambda:len(v.log)==2) and not P and v.ask,P; v.end(); v.result()          # said before the question
        v=new(); which[0]=3; say(v,"1","press that"); assert until(lambda:v.ask) and not P; v.end(); v.result()          # a button without a name
        v=new(); which[0]=0; v.spoke=('shall i press "delete"?',time.time()-1,time.time()+5); v.open["1"]=time.time(); voice.words=lambda w:'Shall I press "Delete"?'; v.ears.put(("1",b"","")); time.sleep(.7); assert not v.log and not P; say(v,"2","next"); assert until(lambda:P==[0]); p=v.w.server_port; v.end(); r=v.result(); time.sleep(1.5); assert len(r["said and done"])==1 and "think" not in v.h.__dict__          # its own voice
        v=new(); which[0]=0; voice.words=lambda w:(time.sleep(.5),1/0); v.hush("1"); v.ears.put(("1",b"","")); time.sleep(.2); v.end(); v.result(); H=v.h; n=[]; H.stop=lambda:n.append(1); time.sleep(1.5); assert not n          # not recognised, but only after the end: the next job goes on
        v=new(); which[0]=None; say(v,"1","choose the customer"); assert until(lambda:v.log) and until(lambda:v.news[-1]["kind"]=="nothing") and not any(m["kind"]=="done" for m in v.news),v.news; v.end(); v.result(); time.sleep(1.5)          # not called done if nothing was done
        w=Voice(H_()); assert w.w.server_port==p or p!=voice.PORT; w.end()          # the same address again
    finally: voice.agrees,voice.words=old
    print("== logic ok",flush=True)
def alone():
    """One talk at a time, nothing else works on the page meanwhile, and a call that is given up leaves the hand as it was."""
    import anyio, server, voice; from types import SimpleNamespace as N
    class H_:
        L=None; live=True; d=N(dead=False)
        def stop(s): pass
        def go(s,u): pass
        def beside(s,u): time.sleep(.3)
        def think(s,*a): return "own"
    old=voice.ready,server.gone,server.apart; voice.ready=lambda:""; server.gone=lambda:None; server.apart=lambda *a:None; h=server.H[0]=H_()
    async def go():
        async with anyio.create_task_group() as g:
            out=[]
            async def talk(): out.append(await server.talk_("http://127.0.0.1:1/"))
            g.start_soon(talk); await anyio.sleep(.1); assert "error" in json.loads(await server.talk_("http://127.0.0.1:1/")) and "error" in json.loads(await server.do_("x",{})) and "error" in json.loads(await server.look_("http://127.0.0.1:1/")) and "error" in json.loads(await server.note_("x")) and await server.close_()==server.BUSY and server.H[0] is h; await anyio.sleep(1)
            assert "think" in h.__dict__; server.stop_(); await anyio.sleep(2.5); assert "said and done" in json.loads(out[0]) and "think" not in h.__dict__ and server.TALK[0] is None          # ended
        for wait in(.1,1):          # given up while it opens, and later
            with anyio.move_on_after(wait): await server.talk_("http://127.0.0.1:1/")
            assert "think" not in h.__dict__ and server.TALK[0] is None,wait
        async with anyio.create_task_group() as g:          # a job that is running already is not disturbed
            g.start_soon(server.tried,lambda:time.sleep(.6)); await anyio.sleep(.1); assert "error" in json.loads(await server.talk_("http://127.0.0.1:1/")) and "think" not in h.__dict__ and server.TALK[0] is None
        assert server.WORK[0]==0
    try: anyio.run(go); print("== alone ok",flush=True)
    finally: voice.ready,server.gone,server.apart=old; server.H[0]=None
def turns(): x=spell([2.5,"Set the quantity to twelve and write a note for the warehouse that they should ring twice.",1.2,"No wait, the quantity is fifteen.",10],24); show("turns",x); assert x[2]["Quantity"]=="15" and "twice" in x[2]["Note for the warehouse"],x[2]
if __name__=="__main__":
    for f in sys.argv[1:] or ["logic","alone","fills","turns","agreed","refused","tool"]: globals()[f]()
