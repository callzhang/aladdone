"""Talking to Aladdone: the user speaks, the page that is open is operated at once, and speaking again interrupts. It is a part of a conversation, not a program of its own:
the conversation gives what it knows (background), and gets back what was said and done.

A small page on this computer listens (voice.html) and sends each sentence here as sound; ASR_URL and ASR_MODEL turn it into words, the model at LLM_URL into steps.
What may save, send or delete is only pressed after a question and a clear yes: speech is misheard at times ("open the order" as "send the order")."""
import collections, difflib, json, os, queue, re, secrets, threading, time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from hand import PRESS, SAVES, flat, form, page, plain
from micro import H as HTTP, URL, MODEL
from office import Server
PAGE=(Path(__file__).parent/"voice.html").read_text("utf-8"); PORT=8137          # always the same one if it is free, so that the browser remembers that it may listen
def ready():
    """Why it cannot be used, or None."""
    return None if os.environ.get("ASR_MODEL") and os.environ.get("LLM_URL") else "Talking needs a model for speech and one for the steps. The user sets the name of the speech model (asr_model) and the model address in the settings of the plugin, or ASR_MODEL and LLM_URL. The address has to offer /audio/transcriptions."
def words(wav):
    """What was said."""
    r=HTTP.post((os.environ.get("ASR_URL") or os.environ["LLM_URL"]).rstrip("/")+"/audio/transcriptions",data={"model":os.environ["ASR_MODEL"]},files={"file":("said.wav",wav,"audio/wav")},timeout=6); r.raise_for_status(); return flat(r.json().get("text",""))
def agrees(button,said):
    """Whether this is a yes to pressing exactly this button now. The model judges the words; anything else is a no, and what was asked for instead is done."""
    kinds={"agrees":"agrees, and wants nothing else before it (yes / ok / go ahead / do it / 好的 / 可以 / 按吧)","refuses":"refuses or wants to wait","other":"wants something else, first or instead, or changes something, or it cannot be told"}
    f={"type":"json_schema","json_schema":{"name":"answer","schema":{"type":"object","properties":{"answer":{"type":"string","enum":[*kinds]}},"required":["answer"],"additionalProperties":False}}}
    r=HTTP.post(URL,json={"model":MODEL,"temperature":0,"max_tokens":30,"chat_template_kwargs":{"enable_thinking":False},"response_format":f,"messages":[{"role":"user","content":f'A program asked a user aloud: "Shall I press the button {button}?"\nThe user answered aloud: "{said}"\nWhich is it?\n'+"\n".join(f"{k}: {v}" for k,v in kinds.items())+'\nReply with JSON: {"answer": ...}'}]}); r.raise_for_status(); return json.loads(r.json()["choices"][0]["message"]["content"])["answer"]=="agrees"
def same(a,b): return difflib.SequenceMatcher(None,a,b).ratio()>.8 or len(a)>=.5*len(b) and b.startswith(a)          # the voice is cut off when a sound is heard
class Voice:
    """One spell of talking over an open page. hand: a Hand with a page open. Each sentence has a number and the time at which the user began to speak it."""
    GONE=45          # seconds without a sign of the listening page: it was closed
    def __init__(s,hand,background="",tell=lambda t:None):
        s.h=hand; s.background=background; s.tell=tell; s.q=queue.Queue(); s.ears=queue.Queue(); s.log=[]; s.over=threading.Event(); s.ask=None; s.news=[]; s.wake=threading.Condition(); s.open={}; s.turn=0; s.spoke=("",0,0); s.sure=None; s.sign=time.time(); s.key=secrets.token_urlsafe(12); me=s
        hand.think=s.think
        class Page(BaseHTTPRequestHandler):
            protocol_version="HTTP/1.1"
            def log_message(s,*a): pass
            def send(s,b,t="application/json",c=200): s.send_response(c); s.send_header("Content-Type",t); s.send_header("Content-Length",str(len(b))); s.send_header("Cache-Control","no-store"); s.end_headers(); s.wfile.write(b)
            def mine(s):
                if s.path.startswith(f"/{me.key}/") and s.headers.get("Host")==me.host and int(s.headers.get("Content-Length") or 0)<4_000_000: me.sign=time.time(); return True
                s.close_connection=True; s.send(b"{}",c=404)
            def do_GET(s):
                if not s.mine(): return
                if s.path.endswith("/"): return s.send(PAGE.encode(),"text/html; charset=utf-8")
                n=int(s.path.rsplit("/",1)[1])          # what is new since the n-th message
                with me.wake: me.wake.wait_for(lambda:len(me.news)>n or me.over.is_set(),15)
                s.send(json.dumps({"news":me.news[n:],"over":me.over.is_set()},ensure_ascii=False).encode())
            def do_POST(s):
                if not s.mine(): return
                b=s.rfile.read(int(s.headers.get("Content-Length") or 0)); s.send(b"{}"); w,_,n=s.path.split("/",2)[2].partition("/"); now=time.time()
                if w=="speaks": me.hush(n)
                elif w=="said": me.open.setdefault(n,now); me.ears.put((n,b,None))
                elif w=="typed": me.hush(n:="typed"+str(now)); me.ears.put((n,None,flat(b.decode())))
                elif w=="aloud": me.spoke=(b.decode().lower(),now,now+60)          # the page begins to speak this
                elif w=="silent": me.spoke=(*me.spoke[:2],now+.8)
                elif w=="end": me.end()
        try: s.w=Server(("127.0.0.1",PORT),Page)
        except OSError: s.w=Server(("127.0.0.1",0),Page)
        s.w.daemon_threads=True; s.host=f"127.0.0.1:{s.w.server_port}"; s.url=f"http://{s.host}/{s.key}/"; threading.Thread(target=s.w.serve_forever,daemon=True).start(); s.runs=threading.Thread(target=s.run,daemon=True); s.runs.start(); threading.Thread(target=s.listen,daemon=True).start()
    def show(s,kind,text,**k):
        with s.wake: s.news.append({"kind":kind,"text":text,**k}); s.wake.notify_all()
        s.tell(text)
    # ---- listening
    def hush(s,n):
        """The user begins to speak: nothing more is done until it is clear what they want. A reply of the model that is on its way is thrown away."""
        s.open[n]=time.time()
        if s.h.L: s.h.L.ver+=1
    def speaking(s):
        for n,t in list(s.open.items()):
            if time.time()-t>50: s.open.pop(n,None)          # the sentence never came
        return bool(s.open)
    def listen(s):
        """One sentence after the other, in the order in which they were said."""
        while not s.over.is_set():
            try: x=s.ears.get(timeout=.5)
            except queue.Empty: continue
            try: s.hear(*x)
            finally: s.open.pop(x[0],None)
    def hear(s,n,wav,said):
        t=time.time(); began=s.open.get(n,t); secs=None
        if wav is not None:
            try:
                try: said=words(wav)
                except Exception: said=words(wav)          # once more: a busy service lets a request hang at times
            except Exception as e:
                if s.over.is_set(): return          # the hand may be at another job by now
                s.turn+=1; s.h.stop(); s.show("unheard",f"The speech could not be recognised ({type(e).__name__}). What was being done is stopped.",ask=bool(s.ask)); return          # it may have been a no
            secs=round(time.time()-t,2); a,b,c=s.spoke
            if a and b<=began<=c and same(said.lower(),a): return          # its own voice out of the loudspeaker
        if s.over.is_set() or not re.search(r"\w",said): return          # a noise: go on as before
        s.turn+=1; s.show("said",said); s.q.put((s.turn,said,began,t,secs)); s.h.stop()
    # ---- doing
    def stale(s,n): return s.turn!=n or s.over.is_set()
    def think(s,L,calls):
        """In place of the hand's own loop: no second look at the end, and still while the user speaks."""
        k=s.now; lost=0; n=len(L.history); L.paused=lambda:s.speaking() or s.stale(k); L.began=s.began; s.guard(L)
        while lost<3 and L.same<4 and len(L.log)<calls and not L.stop and not s.stale(k) and time.time()<L.until and not L.halt and not L.over:
            if s.speaking(): time.sleep(.03); continue
            x,v,was=L.acts,L.ver,page(L.look()); L.step()
            for h in L.history[n:]: s.show("step",h)
            n=len(L.history); last=(L.shown[-1][1] if L.shown else "").split()
            if L.ver==v and (L.fin or L.acts>x and last and last[-1]=="w" and not L.note and page(L.look())==was): return True          # finished, unless another page came: that one it has not seen yet
            lost=0 if L.acts>x or L.ver!=v else lost+1
        if s.stale(k): L.stop=True
        return bool(L.over)
    def guard(s,L):
        """What is asked about here: more words than usual, buttons without a name, and a yes counts once, for the one button that was meant, on the page as it was."""
        def risk(hit): return hit["role"] in PRESS and (type(L).risk(L,hit) or bool(SAVES.search(plain(hit["name"]))) or hit["role"] in("push button","button") and not flat(hit["name"]))
        def asks(hit,r):
            if not hit or not risk(hit): return False
            X=[i for i in r.get("items") or [] if i["role"]==hit["role"] and i["name"]==hit["name"]]; near=[flat(i["name"]) for i in r.get("items") or [] if i is not hit and i["role"] in PRESS and i["name"]!=hit["name"] and i.get("web") and abs(sum(i["box"][1::2])-sum(hit["box"][1::2]))<20 and flat(i["name"])]
            place={"role":hit["role"],"name":flat(hit["name"]),"nth":next((k for k,i in enumerate(X) if i["box"]==hit["box"]),0),"of":len(X),"page":page(r),"form":sorted(map(str,form(r).items()))}
            if place==s.sure: s.sure=None; return False
            L.halt=flat(hit["name"]) or "a button without a name"; s.place={**place,"near":near[:2] if len(X)>1 else []}; L.skipped=[]; return True
        L.risk,L.asks=risk,asks
    first=None; now=0; place=None
    def began(s):
        if s.first is None: s.first=time.time()
    def job(s,said):
        past="\n".join(f'- "{x["said"]}": '+("; ".join(x["steps"][-6:]) or "nothing was done")+(" (the user went on speaking before this was finished)" if x["state"]=="stopped" else "") for x in s.log[-8:])
        return "The user looks at this page and operates it by speaking to you. "+(f"What they said before and what was done:\n{past}\n" if past else "")+f'Now they say: "{said}"\nDo what they ask now, no more. What was not finished before still has to be done, unless they have changed it or taken it back: look at the page for what is missing. Give all commands that are certain in one reply, and w as the last line if they complete it. The words come from speech recognition: a name that sounds alike on the page is the one they mean. If they only want you to stop or to wait, or if it is nothing to do on this page, emit w at once.'
    def run(s):
        while not s.over.is_set():
            try: X=[s.q.get(timeout=.5)]
            except queue.Empty: continue
            while not s.q.empty(): X.append(s.q.get())          # said on while this was being worked out
            n,_,_,at,secs=X[-1]; said=" ".join(x[1] for x in X); s.now=n
            try: s.one(n,said,X[0][2],at,secs)
            except Exception as e: s.show("error",f"{type(e).__name__}: {str(e)[:200]}"); s.log.append({"said":said,"steps":[],"state":"error"})
    def one(s,n,said,began,at,secs):
        a,s.ask=s.ask,None; s.first=None; s.sure=None; goal=s.job(said); late=a and began<a["shown"]
        if a and not late and agrees(a["button"],said): goal=a["goal"]; s.sure=a["place"]
        if s.stale(n): s.ask=a; s.log.append({"said":said,"steps":[],"state":"stopped"}); return          # the user is saying more already
        r=s.h.do({"goal":goal,"values":{},"background":s.background},120,30); yes=goal==(a or {}).get("goal"); new=r["steps"][len(a["steps"]):] if yes and r["steps"][:len(a["steps"])]==a["steps"] else r["steps"]
        s.log.append({"said":said,"steps":new,"state":r["state"],"title":r.get("title",""),"tokens":r.get("tokens"),"secs to the first command":round(s.first-at,2) if s.first else None,"recognised in":secs,**({"the page said":r["the page said"]} if r.get("the page said") else {})})
        if r["state"]=="needs your OK": b=s.h.L.halt; s.place and s.place.get("near") and s.show("step","next to: "+", ".join(s.place["near"])); s.show("ask",b,near=(s.place or {}).get("near",[])); s.ask={"button":b,"goal":goal,"steps":r["steps"],"place":{k:v for k,v in (s.place or {}).items() if k!="near"},"shown":time.time()}
        elif s.stale(n): pass
        elif r["state"] in("stuck","no reaction"): s.show("stuck","")
        elif r["state"]=="done" and not new: s.show("nothing","Nothing was done on the page.")          # never "done" for that
        elif r["state"]=="done": s.show("done",(r.get("the page said") or [""])[0])
    # ---- the end
    def lost(s): return time.time()-s.sign>s.GONE
    def end(s):
        if s.over.is_set(): return
        s.over.set(); s.h.stop()
        with s.wake: s.wake.notify_all()
        def shut(): time.sleep(1); s.w.shutdown(); s.w.server_close()          # the page still fetches that it is over
        threading.Thread(target=shut,daemon=True).start()
    def result(s):
        """After the end: waits for the step that is being done, then gives everything back and the hand its own loop."""
        s.runs.join(15); s.h.__dict__.pop("think",None); left=[x[1] for x in list(s.q.queue)]
        return {"said and done":s.log,**({"said but not carried out":left} if left else {}),**({"still open":f'The button "{s.ask["button"]}" was not pressed: the user has not agreed.'} if s.ask else {})}
