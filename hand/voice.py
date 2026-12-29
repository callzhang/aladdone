"""Talking to Aladdone: the user speaks, the page that is open is operated at once, and speaking again interrupts. It is a part of a conversation, not a program of its own:
the conversation gives what it knows (background), and gets back what was said and done.

A small page on this computer listens (voice.html) and sends each sentence here as sound; ASR_URL and ASR_MODEL turn it into words, the model at LLM_URL into steps.
What may save, send or delete is only pressed after a question and a clear yes: speech is misheard at times ("open the order" as "send the order")."""
import collections, difflib, json, os, queue, re, secrets, threading, time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from hand import flat, page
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
class Voice:
    """One spell of talking over an open page. hand: a Hand with a page open."""
    def __init__(s,hand,background="",tell=lambda t:None):
        s.h=hand; s.background=background; s.tell=tell; s.q=queue.Queue(); s.ears=queue.Queue(); s.log=[]; s.over=threading.Event(); s.ask=None; s.news=[]; s.wake=threading.Condition(); s.spoken=""; s.quiet=threading.Event(); s.quiet.set(); s.heard=0; s.last=time.time(); s.key=secrets.token_urlsafe(12); me=s
        hand.think=s.think
        class Page(BaseHTTPRequestHandler):
            protocol_version="HTTP/1.1"
            def log_message(s,*a): pass
            def send(s,b,t="application/json",c=200): s.send_response(c); s.send_header("Content-Type",t); s.send_header("Content-Length",str(len(b))); s.send_header("Cache-Control","no-store"); s.end_headers(); s.wfile.write(b)
            def mine(s): return s.path.startswith(f"/{me.key}/") and s.headers.get("Host")==me.host or s.send(b"{}",c=404)
            def do_GET(s):
                if not s.mine(): return
                if s.path.endswith("/"): return s.send(PAGE.encode(),"text/html; charset=utf-8")
                n=int(s.path.rsplit("/",1)[1])          # what is new since the n-th message
                with me.wake: me.wake.wait_for(lambda:len(me.news)>n or me.over.is_set(),20)
                s.send(json.dumps({"news":me.news[n:],"over":me.over.is_set()},ensure_ascii=False).encode())
            def do_POST(s):
                b=s.rfile.read(int(s.headers.get("Content-Length",0)))
                if not s.mine(): return
                s.send(b"{}"); w=s.path.rsplit("/",1)[1]
                if w=="speaks": me.hush()
                elif w=="said": me.ears.put(b)
                elif w=="typed": me.hush(); me.take(flat(b.decode()))
                elif w=="end": me.end()
        try: s.w=Server(("127.0.0.1",PORT),Page)
        except OSError: s.w=Server(("127.0.0.1",0),Page)
        s.w.daemon_threads=True; s.host=f"127.0.0.1:{s.w.server_port}"; s.url=f"http://{s.host}/{s.key}/"; threading.Thread(target=s.w.serve_forever,daemon=True).start(); threading.Thread(target=s.run,daemon=True).start(); threading.Thread(target=s.listen,daemon=True).start()
    def show(s,kind,text,**k):
        with s.wake: s.news.append({"kind":kind,"text":text,**k}); s.wake.notify_all()
        s.tell(text)
    def hush(s):
        """The user begins to speak: nothing more is done until it is clear what they want. A reply of the model that is on its way is thrown away."""
        s.quiet.clear(); s.heard=time.time()
        if s.h.L: s.h.L.ver+=1
    def listen(s):
        """One sentence after the other, in the order in which they were said."""
        while not s.over.is_set():
            try: s.hear(s.ears.get(timeout=.5))
            except queue.Empty: pass
    def hear(s,wav):
        t=time.time()
        try:
            try: said=words(wav)
            except Exception: said=words(wav)          # once more: a busy service lets a request hang at times
        except Exception as e: s.show("error",f"The speech could not be recognised ({type(e).__name__})."); s.quiet.set(); return
        echo=s.spoken and difflib.SequenceMatcher(None,said.lower(),s.spoken.lower()).ratio()>.8          # its own voice out of the loudspeaker
        if not re.search(r"\w",said) or echo: s.quiet.set(); return          # a noise: go on as before
        s.take(said,round(time.time()-t,2))
    def take(s,said,secs=None):
        s.last=time.time(); s.show("said",said); s.q.put((said,time.time(),secs)); s.h.stop(); s.quiet.set()
    def think(s,L,calls):
        """In place of the hand's own loop: no second look at the end, and still while the user speaks."""
        lost=0; n=len(L.history)
        while lost<3 and L.same<4 and len(L.log)<calls and not L.stop and time.time()<L.until and not L.halt and not L.over:
            if not s.quiet.wait(15): s.quiet.set()          # the sentence never came
            if L.stop: break
            x=L.acts; was=page(L.look()); L.began=s.began; L.step()
            for h in L.history[n:]: s.show("step",h)
            n=len(L.history); last=(L.shown[-1][1] if L.shown else "").split()
            if L.fin or L.acts>x and last and last[-1]=="w" and not L.note and page(L.look())==was: return True          # finished, unless another page came: that one it has not seen yet
            lost=0 if L.acts>x or not s.quiet.is_set() else lost+1
        return bool(L.over)
    first=None
    def began(s):
        if s.first is None: s.first=time.time()
    def job(s,said):
        past="\n".join(f'- "{x["said"]}": '+("; ".join(x["steps"][-6:]) or "nothing was done")+(" (the user went on speaking before this was finished)" if x["state"]=="stopped" else "") for x in s.log[-8:])
        return "The user looks at this page and operates it by speaking to you. "+(f"What they said before and what was done:\n{past}\n" if past else "")+f'Now they say: "{said}"\nDo what they ask now, no more. What was not finished before still has to be done, unless they have changed it or taken it back: look at the page for what is missing. Give all commands that are certain in one reply, and w as the last line if they complete it. The words come from speech recognition: a name that sounds alike on the page is the one they mean. If they only want you to stop or to wait, or if it is nothing to do on this page, emit w at once.'
    def run(s):
        while not s.over.is_set():
            try: said,at,secs=s.q.get(timeout=.5)
            except queue.Empty: continue
            while not s.q.empty(): more,at,secs=s.q.get(); said+=" "+more          # said on while this was being worked out
            try: s.one(said,at,secs)
            except Exception as e: s.show("error",f"{type(e).__name__}: {str(e)[:200]}"); s.log.append({"said":said,"steps":[],"state":"error"})
    def one(s,said,at,secs):
        a,s.ask=s.ask,None; s.first=None; allow=[]; goal=s.job(said)
        if a and agrees(a["button"],said): allow=[a["button"]]; goal=a["goal"]
        r=s.h.do({"goal":goal,"values":{},"background":s.background,"allow":allow},120,30); new=[x for x in r["steps"] if not (a and allow and x in a["steps"])]
        s.log.append({"said":said,"steps":new,"state":r["state"],"title":r.get("title",""),"tokens":r.get("tokens"),"secs to the first command":round(s.first-at,2) if s.first else None,"recognised in":secs,**({"the page said":r["the page said"]} if r.get("the page said") else {})})
        if r["state"]=="needs your OK": b=re.search(r'"(.+?)"',r["ask"])[1]; s.ask={"button":b,"goal":goal,"steps":r["steps"]}; s.speak("ask",b)
        elif r["state"] in("stuck","no reaction"): s.speak("stuck","")
        elif r["state"]=="done": s.speak("done",(r.get("the page said") or [""])[0])
    def speak(s,kind,text): s.spoken=text; s.show(kind,text)
    def end(s):
        s.h.stop(); s.over.set()
        with s.wake: s.wake.notify_all()
        threading.Thread(target=s.w.shutdown,daemon=True).start()
    def result(s): return {"said and done":s.log,**({"still open":f'The button "{s.ask["button"]}" was not pressed: the user has not agreed.'} if s.ask else {})}
