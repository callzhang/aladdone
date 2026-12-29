"""Changed-region sending for the live loop. usage: delta.py aim|stop|moving|form|idle [--per 60] [--secs 240] [--modes full,skip,low,tiny,delta]
full   every step sends the whole screen (the loop measured in micro.py)
skip   same image, but nothing is sent while the screen is unchanged
low    skip, with the whole screen at 640x360; tiny: at 480x270
delta  skip + small changes are sent as native-size crops packed into one image; clicks are mapped back
inspect      skip at 960x540; the model may ask for an area to be enlarged and gets just that area next (command i)
inspectfull  the same, but the whole screen is enlarged, which is what Skydive's inspect is reported to do
auto   skip; the harness picks per screen: 960x540 plus the app's list of controls if that list can be trusted (controls.py); an app without usable positions is used through its own actions;
       autocheck2: as autocheck, with the general improvements: a command that cannot be carried out stops the rest of the reply and the model is told why; typed text is
       checked and typed again if letters came out of order; cells off the screen can be reached; commands o (open) and s (select); the words of a dialog are read; w only means finished;
       autocheck3: as autocheck2, with the rest of the mouse: r (right click), a (ctrl+click), d (drag), scroll; buttons stay down for a moment; places of menu items put right;
       autocheck4: as autocheck3, with the faults found by comparing with OSWorld's agent put right: places in dialogs and open lists, the list before the picture, all steps so far, what is further down a page;
       autocheck5: as autocheck4, and the model thinks at the three moments that decide: how to go about it before the first step, whether it is really done when it says so, and what else to try when nothing moves;
       autocheck-nopar: as autocheck, but without the paragraphs of a text document in the list;
       autocheck: after each step the model is also told what really changed; else the screen enlarged as in up"""
import argparse, base64, io, json, os, random, re, threading, time, urllib.request
import numpy as np
from PIL import Image, ImageChops
import micro
from controls import Controls, PICK, PICK2, PICK3, BARE, short
from micro import H, URL, MODEL, LIVE, CALLS, BAD
KEYS={"enter":"Return","return":"Return","esc":"Escape","escape":"Escape","del":"Delete","delete":"Delete","backspace":"BackSpace","tab":"Tab","space":"space","home":"Home","end":"End","pageup":"Page_Up","page_up":"Page_Up","pagedown":"Page_Down","page_down":"Page_Down","up":"Up","down":"Down","left":"Left","right":"Right","insert":"Insert","menu":"Menu","control":"ctrl","ctrl":"ctrl","shift":"shift","alt":"alt","super":"super","minus":"minus","plus":"plus"}
LIVE2=LIVE.replace("w          nothing to do on this frame","w          the task is completely finished").replace("If the target is not visible, emit w.","If the target is not visible, bring it into view.")
assert LIVE2.count("finished")==1 and "bring it" in LIVE2
T=32                      # the model's token grid: one token per 32x32 px
MAX_SHARE=.35             # above this share of the screen, send the whole screen instead
HEARTBEAT=.4              # seconds without any change before the whole screen is sent again; doubles each time, up to 5
ZOOM={"delta2":2,"delta2up":2}    # crops are enlarged this much, small text is unreadable for the model otherwise
SIZE={"low":(640,360),"tiny":(480,270),"native":(1280,720),"up":(1920,1080),"delta2":(1280,720),"delta2up":(1920,1080)}   # whole-screen size per mode; every other mode uses 960x540
LOOK={"inspect":"i X1 Y1 X2 Y2   look closer: you get this area enlarged as the next image (left, top, right, bottom)","inspectfull":"i          look closer: you get the whole screen enlarged as the next image"}
WHEN={"inspect":"i 300 200 600 450","inspectfull":"i"}
WHEN={k:f"""

The screen is shown reduced, so table cells, small text and toolbar icons are too blurred to read or hit reliably. You decide when to look closer:
- Before you click a cell or a small icon, look closer first, unless this image is already the enlarged one. Example reply: {v}{" (the area must contain both the row label and the cell to click)" if k=="inspect" else ""}
- Before you emit w, look closer to check that the change is really on the screen, unless you have just seen it enlarged.
- Large buttons and typing need no closer look.
Reply with command lines only, never with sentences.""" for k,v in WHEN.items()}
ZNOTE="This image is the enlarged {} you asked for. Coordinates are relative to this image. Act now if the target is clear."
NOTE="This image shows only the parts of the screen that just changed, stacked. Coordinates are relative to this image."
def changed(prev,cur):
    """Boxes (l,t,r,b), tile aligned with one tile of margin, around each separate changed area."""
    W,Ht=cur.size; bb=ImageChops.difference(prev,cur).getbbox()
    if not bb: return []
    x0,y0=bb[0]//T,bb[1]//T; area=(x0*T,y0*T,bb[2],bb[3])       # only look inside the changed bounds
    p,c=(np.asarray(i.crop(area).convert("RGBX")).view(np.uint32)[...,0] for i in (prev,cur)); d=p!=c      # X11 capture is lossless: any difference is real
    g=np.logical_or.reduceat(np.logical_or.reduceat(d,range(0,d.shape[0],T),0),range(0,d.shape[1],T),1)
    todo={(int(y)+y0,int(x)+x0) for y,x in np.argwhere(g)}; out=[]
    while todo:
        q=[todo.pop()]; c=list(q)
        while q:
            y,x=q.pop()
            for n in [(y+a,x+b) for a in (-1,0,1) for b in (-1,0,1)]:
                if n in todo: todo.remove(n); q.append(n); c.append(n)
        ys,xs=[a for a,_ in c],[b for _,b in c]
        out.append((max(0,min(xs)-1)*T,max(0,min(ys)-1)*T,min(W,(max(xs)+2)*T),min(Ht,(max(ys)+2)*T)))
    return sorted(out)
def pack(im,boxes):
    """Stack crops top to bottom with a black gutter. Returns the image and [(top, box)]."""
    w=max(256,max(r-l for l,_,r,_ in boxes)); h=sum(b-t for _,t,_,b in boxes)+T*(len(boxes)-1)
    o=Image.new("RGB",(w,max(256,h))); y=0; place=[]
    for b in boxes: o.paste(im.crop(b),(0,y)); place.append((y,b)); y+=b[3]-b[1]+T
    return o,place
def unpack(x,y,place):
    """Pixel in the packed image -> pixel on the screen, or None if it is not on a crop."""
    for top,(l,t,r,b) in place:
        if 0<=x<r-l and top<=y<top+b-t: return l+x,t+y-top
class Quiet:
    """The GPU is shared. Watch the manager's queue; a run that overlaps someone else's request is void."""
    def __init__(s): s.t=[]; threading.Thread(target=s.poll,daemon=True).start()
    def poll(s):
        while True:
            try: s.t.append((time.time(),json.load(urllib.request.urlopen("http://127.0.0.1:8002/admin/status",timeout=2))["slots"][0].get("active_requests",0)))
            except OSError: s.t.append((time.time(),9))
            time.sleep(.03)
    def idle(s,quiet=.25):
        r=[n for t,n in s.t[-40:] if t>time.time()-quiet]; return len(r)>3 and max(r)==0
    def others(s,a,b):            # this script never has more than one request in flight, so >1 means someone else
        return any(n>1 for t,n in s.t if a-.05<=t<=b+.05)
class DeltaLoop(micro.Loop):
    prev=None; force=True; seen=-1; NONCE=0; shown=[]; beats=0; history=None; until=float("inf"); zoom=None; looks=0; outs=0; ctl=None; reader=None; log=None; PACE=0; used=(); chain=False; last=None; reps=0; did=False; fin=False; opened=""; same=0; note=""; skipped=None; report=""; reports=()
    NEW=property(lambda s:s.mode in("autocheck2","autocheck3","autocheck4","autocheck5")); MOUSE=property(lambda s:s.mode in("autocheck3","autocheck4","autocheck5")); HAND=property(lambda s:s.mode in("autocheck4","autocheck5")); came=None; extra=""; thoughts=(); todo=""; since=mute=checks=stuck=0; began=None; MOST=200          # tokens of one reply
    # ---- autocheck5: the moments that decide
    def think(s,ask,most=3000):
        """One question to the model with its thinking on, about the screen as it is now at full size. Everything it needs is in the question; its thoughts are not kept."""
        im=s.d.grab(); s.reader and (setattr(s,"ctl",s.reader.read())); b=io.BytesIO(); im.save(b,"JPEG",quality=85)
        did="\n".join(f"{i+1}. {h}"+(f" -> {s.came[i]}" if s.came and i in s.came else "") for i,h in enumerate(s.history or []))
        text=(s.ctl.text+"\n\n" if s.ctl else "")+(f"Done so far, oldest first, and what came of it:\n{did}\n\n" if did else "")+f"The task: {s.task}\n\n{ask}"
        t=time.perf_counter(); r=H.post(URL,json={"model":MODEL,"temperature":0,"max_tokens":most,"chat_template_kwargs":{"enable_thinking":True},"messages":[{"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}},{"type":"text","text":text}]}]}); j=r.json()
        if r.status_code!=200: raise RuntimeError(str(j)[:300])
        u=j["usage"]; a=(j["choices"][0]["message"].get("content") or "").split("</think>")[-1].strip()
        (s.log if s.log is not None else CALLS).append({"ttft":None,"total":(time.perf_counter()-t)*1e3,"base":r.headers.get("x-litellm-model-api-base"),"tokens":u["prompt_tokens"],"out":u["completion_tokens"],"list":bool(s.ctl),"how":"thinks"}); s.thoughts=[*s.thoughts,a]; return a
    def plan(s):
        a=s.think("You operate this program with mouse and keyboard. Before the first step: how is this done in this program? Answer with at most six short lines: the shortest reliable way (menu paths, dialogs, keys, by their names), what could be hit by mistake and has to stay as it is, and in the last line what the screen shows when it is really done. If there are several ways, take the one with the fewest places to aim at. No introduction.")
        if a: s.extra+="\n\nHow to go about it, thought out before the start. If the screen shows otherwise, the screen is right:\n"+a[:1500]
    def done(s,acted):
        """After each step: True if the task is over. Thinks when the model says so, and when nothing moves."""
        if s.fin and s.history:
            if s.todo and not s.since:          # it was told what is missing and did nothing about it
                s.fin=False; s.force=True; s.mute+=1; s.mute==2 and s.advice(); return s.mute>3
            if s.checks>=3 or s.finished(): return True
            s.checks+=1; s.since=s.mute=0; return False
        s.since+=acted
        if s.stuck<2 and (s.same>=3 or len(s.history)>5 and len(set(s.history[-6:]))<=2): s.stuck+=1; s.advice()
        return False
    def finished(s):
        """The model has said it is done. True if a second look agrees; otherwise the next step is told what is missing."""
        s.reader and s.reader.read(); c=s.reader.check(False,True,"","") if s.reader else ""; c=c.split("\nThe task:")[0].replace("You said the task is finished. ","")
        a=s.think((c+"\n\n" if c else "")+"Someone else did these steps and says the task is finished. Often that is not so: the step had no effect, hit the neighbouring item, covers only a part, or waits in a dialog or a box for OK or Enter. Compare what the task asks for with what is on the screen now, item by item. If the screen does not show whether it worked, it is not finished: say where to look.\nAnswer with the first line DONE or NOT DONE, and if it is not done, one or two sentences: what is wrong or not shown, and the next step.")
        if a.upper().lstrip("*# ").startswith("DONE") or not a: return True
        s.todo=re.sub(r"^\W*NOT DONE\W*","",a,flags=re.I)[:600]; s.fin=False; s.force=True; return False
    def advice(s):
        a=s.think("The last steps led nowhere. What is the reason, and which other way leads to the goal? Answer with at most three short sentences that name the next steps. Do not suggest what has been tried already.")
        s.todo=""
        if a: s.note="Nothing moved with the last steps. Another way: "+a[:600]; s.force=True; s.same=0
    def rules(s):
        if s.NEW: return (LIVE2.replace("t TEXT ",(PICK3 if s.MOUSE else PICK2)+"\nt TEXT ") if s.ctl else LIVE2.replace("t TEXT ",BARE+"\nt TEXT ") if s.MOUSE else LIVE2)+"\nReply with command lines only, never with sentences."
        return LIVE.replace("w          nothing",LOOK[s.mode]+"\nw          nothing")+WHEN[s.mode] if s.mode in LOOK else LIVE.replace("t TEXT ",PICK+"\nt TEXT ")+"\nReply with command lines only, never with sentences." if s.ctl else LIVE+("\nReply with command lines only, never with sentences." if s.history is not None else "")
    def ask(s,im,note,q=75):
        crop=bool(note)
        b=io.BytesIO(); im.save(b,"JPEG",quality=q); v=s.ver; c=[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}}]
        if s.HAND and s.history: note=(note+"\n" if note else "")+"All your steps so far, oldest first, and what came of them:\n"+"\n".join(f"{i+1}. {h}"+(f" -> {(s.came or {})[i]}" if i in (s.came or {}) else "") for i,h in list(enumerate(s.history))[-40:])+"\nDo not repeat a step that worked; continue with the next one, or emit w if the task is finished."
        elif s.history: note=(note+"\n" if note else "")+"You already did, oldest first: "+"; ".join(s.history[-6:])+". Do not repeat a step that worked; continue with the next one, or emit w if the task is finished."
        if s.todo: note="The task is NOT finished. Someone who looked at the result says what is missing: "+s.todo+("\nDo that now, step by step, with commands for what is on this screen. w is not allowed in this reply." if not s.since else "\nIf that is done now, emit w; else go on.")+("\n\n"+note.replace(", or emit w if the task is finished","") if note else "")
        if (s.ctl or s.NEW) and s.report and not (s.todo and "said the task is finished" in s.report): note=s.report+("\n\n"+note if note else "")
        if s.ctl and s.HAND: c.insert(0,{"type":"text","text":s.ctl.text})          # after the picture the list spoils the coordinates the model gives
        elif s.ctl: note=s.ctl.text+("\n\n"+note if note else "")
        if note: c.append({"type":"text","text":note})
        body={"model":MODEL,"stream":True,"stream_options":{"include_usage":True},"temperature":0,"max_tokens":s.MOST,"chat_template_kwargs":{"enable_thinking":False},"messages":[{"role":"system","content":s.rules()+"\n\nTask: "+s.task+s.extra},{"role":"user","content":c}]}
        t=time.perf_counter(); first=u=base=None
        with H.stream("POST",URL,json=body) as r:
            if r.status_code!=200: raise RuntimeError(r.read()[:300])
            base=r.headers.get("x-litellm-model-api-base")
            for l in r.iter_lines():
                if s.ver!=v: break
                if not l.startswith("data: ") or l=="data: [DONE]": continue
                j=json.loads(l[6:]); u=j.get("usage") or u; x=j["choices"] and j["choices"][0]["delta"].get("content")
                if x: first=first or time.perf_counter(); yield x
        (s.log if s.log is not None else CALLS).append({"ttft":first and (first-t)*1e3,"total":(time.perf_counter()-t)*1e3,"base":base,"tokens":u and u["prompt_tokens"],"out":u and u["completion_tokens"],"kb":len(b.getvalue())/1024,"crop":crop,"px":im.size,"list":bool(s.ctl),"how":s.reader.how if s.mode.startswith("auto") and s.ctl else None,"ax_ms":s.reader.ms if s.mode.startswith("auto") else None})
    def pace(s):
        """Between two commands of one reply the harness waits until the app has answered the first: a change, then 0.1 s of rest, at most PACE seconds."""
        t=q=time.time(); last=s.before; moved=False
        while time.time()-t<s.PACE:
            n=s.d.grab().tobytes()
            if n!=last: last,q,moved=n,time.time(),True
            elif moved and time.time()-q>.1: break
            time.sleep(.02)
    def enter(s,x,y):
        """Go into a box of a toolbar with its old text selected. Mouse only: ctrl+a, or typing after a click that was not taken, would reach the document. True if the box shows it."""
        see=lambda:s.d.grab().crop((int(x)-25,int(y)-14,int(x)+45,int(y)+14)).tobytes()
        s.d.move(x,y+60); time.sleep(.15); n=see()          # not under the pointer, that alone changes how it looks
        for _ in range(4):
            for _ in range(3): s.d.click(x,y); time.sleep(.06)
            s.d.move(x,y+60); time.sleep(.25)
            if see()!=n: return True
        return False
    def act(s,k,a,name=None):
        if s.PACE:
            if s.chain: s.pace()
            s.chain=True; s.before=s.d.grab().tobytes()
        box=s.HAND and (name or "").startswith('input box "'); s.looks=s.outs=0; None if box and k=="c" else super().act(k,a)
        if box and k=="c":
            s.acts+=1
            if not s.enter(a[0]*s.d.W/1000,a[1]*s.d.H/1000): s.fail(f"The harness could not get into {name}; nothing was typed.")
        s.opened=(name or "") if k in "ca" else ""
        if k=="t" and s.mode.startswith("autocheck") and s.reader:       # is the field right before anything is confirmed?
            s.pace(); s.chain=False; s.note=(s.reader.arrived(a) if s.NEW else s.reader.typed(a)) or ""
            if "neither in the document" in s.note and s.history and (s.history[-1]=="pressed ctrl+a" or s.HAND and s.history[-1].startswith('clicked input box "')): s.note=""          # it cannot be checked, but nothing old can be left either
            if s.note: s.skipped=[]
        if k=="a":               # no position: the app does it itself
            r=s.reader.use(a); s.used.append(r)
            if not r.get("ok"): name=name+" but it did not respond"; s.NEW and s.fail(f"The harness could not click {name.removesuffix(" but it did not respond")}.")
        if s.history is not None: s.history.append(f"clicked {name}" if name else f"clicked at {a[0]:.0f} {a[1]:.0f} of the full screen" if k=="c" else f"typed {a!r}" if k=="t" else f"pressed {a}")
    def seen_change(s,boxes):
        """What came of the last step, by the picture alone: for a program that does not give a list of its controls."""
        d=s.d; A=[b for b in boxes if (b[2]-b[0])*(b[3]-b[1])>0]; at=lambda b:f"{b[0]*1000//d.W} {b[1]*1000//d.H} to {b[2]*1000//d.W} {b[3]*1000//d.H}"
        if not A: return "After your last step the harness compared the screen with before:\n- found no change: nothing on the screen looks different\nDoing the same again will not help. If the step may have worked without a visible sign and nothing else is missing, emit w; otherwise do it another way: another place, a key, or a double click."
        return "After your last step the harness compared the screen with before:\n- the picture changed at "+", ".join(at(b) for b in sorted(A,key=lambda b:(b[0]-b[2])*(b[3]-b[1]))[:4])+" of the full screen\nLook there first: is it what you wanted?"
    def barred(s,h,second=False): return False          # hand.Loop: whether this place may be pressed without asking
    def paused(s): return False          # voice.py: the user is speaking, nothing more is carried out
    def fail(s,why): s.note=(s.note+" "+why).strip(); s.skipped=s.skipped or []
    def spot(s,q):
        """What a command points at: (position in 0-1000, name, key for the app's own action, text), or None. q: idN, pN, a cell address, or X Y"""
        if m:=re.fullmatch(r"(\d+)[ ,]+(\d+)",q): return ((int(m[1]),int(m[2])),f"at {m[1]} {m[2]} of the full screen",None,"")
        h=s.ctl and (s.ctl.at.get(q.upper().lstrip("#")) or s.ctl.at.get("ID"+q)); return h and (h[0] and (h[0][0]/s.d.W*1000,h[0][1]/s.d.H*1000),h[1],*(h+(None,""))[2:4])
    def mouse(s,l):
        """The mouse commands of autocheck3. True if the line has been dealt with."""
        d=s.d; m=re.fullmatch(r"(r|a|d|scroll)\s+(.+)",l)
        if not m: return
        k,q=m.groups(); px=lambda h:(h[0][0]*d.W/1000,h[0][1]*d.H/1000)
        if k=="scroll":
            m=re.fullmatch(r"(.*?)\s*\b(up|down|left|right)\b\s*(\d+)?",q); h=m and (s.spot(m[1].strip()) if m[1].strip() else ((500,500),"","",""))
            if not (h and h[0]): s.fail(f'"{l}" was not carried out: say scroll down 5, or scroll X Y down 5.'); return True
            return s.did_mouse(lambda:d.wheel(*px(h),m[2],min(30,int(m[3] or 5))),f"scrolled {m[2]}"+(f" over {h[1]}" if h[1] else ""))
        T=[x for x in re.findall(r"\d+[ ,]+\d+(?![\w])|#?[A-Za-z]+\d+|\d+",q.replace("->"," "))]; H=[s.spot(x.strip()) for x in T]; no=next((t for t,h in zip(T,H) if not h),None)
        if not T or no: s.fail(f'"{l}" was not carried out: {no or q} is not on the list of controls.'); return True
        if k=="d":
            if len(H)!=2 or not all(h[0] for h in H): s.fail(f'"{l}" was not carried out: a drag needs two places on the screen; give both as X Y if they are not on the list.'); return True
            return s.did_mouse(lambda:d.pull(*map(px,H)),f"dragged {H[0][1]} to {H[1][1]}")
        if k=="r":
            h=H[0]; s.did_mouse((lambda:d.click(*px(h),3)) if h[0] else lambda:s.reader.menu(h[2]) or s.fail(f"The harness could not right click {h[1]}."),f"right clicked {h[1]}")
            s.opened='menu "right click"'; s.skipped=s.skipped or []; return True          # the menu's items get their numbers with the next look
        for h in H:
            if s.skipped is None and not s.barred(h): s.did_mouse((lambda:d.with_key("ctrl",lambda:d.click(*px(h)))) if h[0] else lambda:s.reader.add(h[2]) or s.fail(f"The harness could not add {h[1]} to the selection."),f"added {h[1]} to the selection")
        return True
    def did_mouse(s,f,said):
        s.acts+=1; s.first=s.first or time.time(); s.chain and s.pace(); s.chain=True; s.before=s.d.grab().tobytes(); s.opened=""; f(); s.history.append(said); return True
    def more(s,l):
        """The commands and checks of autocheck2. True if the line has been dealt with."""
        d=s.d
        if s.MOUSE and s.mouse(l): return True
        if l.startswith("t ") and s.opened.startswith('menu "'): s.fail(f"{s.opened} is open now; text cannot be typed into it. Choose an item of it."); return True
        if m:=re.fullmatch(r"k\s+(.+)",l):
            p=[KEYS.get(x.lower(),x if re.fullmatch(r"F\d+",x) or len(x)>1 else x.lower()) for x in re.split(r"\s*\+\s*",m[1].strip())]
            if all(x in("ctrl","shift","alt","super") for x in p): s.fail(f'"k {m[1]}" does nothing by itself; name the whole combination, e.g. k shift+End.'); return True
            if any(len(x)>1 and x not in KEYS.values() and not re.fullmatch(r"F\d+",x) and not micro_key(x) for x in p): s.fail(f'There is no key "{m[1]}".'); return True
            s.act("k","+".join(p)); return True
        if (m:=re.fullmatch(r"c\s+#?([A-Za-z]{1,3}\d+)",l)) and not s.spot(m[1]):
            a=m[1].upper()
            if not s.ctl: s.fail("There is no list of controls for this picture; use c X Y.")
            elif any(x.startswith("cell ") for _,x,*_ in s.ctl.at.values()) and not a.startswith("ID") and s.reader.goto(a): s.acts+=1; s.history.append(f"clicked cell {a}"); s.chain=True; s.before=d.grab().tobytes()
            else: s.fail(f"{m[1]} is not on the list of controls.")
            return True
        if m:=re.fullmatch(r"o\s+(.+)",l):
            h=s.spot(m[1].strip())
            if not h: s.fail(f"{m[1]} is not on the list of controls."); return True
            if h[0]: s.act("c",h[0],h[1]); s.chain=False; s.skipped is None and not s.barred(h,True) and d.click(h[0][0]*d.W/1000,h[0][1]*d.H/1000); s.chain=True
            else:
                s.act("a",h[2],h[1])
                if s.skipped is None: d.key("Return")
            if s.history: s.history[-1]=s.history[-1].replace("clicked","opened",1)
            return True
        if m:=re.fullmatch(r"s\s+#?([pP]\d+)(?:\s+(.+))?",l):
            h=s.spot(m[1]); w=(m[2] or "").strip().strip('"'); w="" if h and re.fullmatch(r"[pP]\d+",w) and w.lower()==m[1].lower() else w
            e=f"{m[1]} is not on the list." if not h else s.reader.select(h[2],h[3],w)
            if e: s.fail(f'"{l}" was not carried out: {e}')
            else: s.acts+=1; s.chain=True; s.before=d.grab().tobytes(); s.history.append(f'selected {chr(34)+w+chr(34)+" in" if w else "the text of"} {h[1].replace("the start of ","")}')
            return True
        if m:=re.fullmatch(r"s\s+(row|col|column)\s+(\w+)",l,re.I):
            r=m[1].lower()=="row"; a="A"+m[2] if r else m[2].upper()+"1"
            if re.fullmatch(r"[A-Z]{1,3}\d+",a) and s.ctl and any(x.startswith("cell ") for _,x,*_ in s.ctl.at.values()) and s.reader.goto(a): s.act("k","shift+space" if r else "ctrl+space"); s.history[-1]=f"selected {m[1].lower()} {m[2]}"
            else: s.fail(f'"{l}" was not carried out: there is no such row or column.')
            return True
        if m:=re.fullmatch(r"s\s+#?(\w+)(?:\s*[: ]\s*#?(\w+))?",l):
            a,b=(x and s.spot(x) for x in m.groups())
            if a and not m[2]:
                s.act("c" if a[0] else "a",a[0] or a[2],a[1])
                if s.skipped is None and a[1].startswith(('box "','field "','text "','drop-down "')+(('spin button "',) if s.MOUSE else ())): s.pace(); s.act("k","ctrl+a")
            elif a and b and a[0] and b[0]: s.acts+=1; s.chain and s.pace(); s.before=d.grab().tobytes(); s.chain=True; d.drag(*((x[0][0]*d.W/1000,x[0][1]*d.H/1000) for x in (a,b))); s.history.append(f"selected from {a[1]} to {b[1]}")
            else: s.fail(f'"{l}" was not carried out: both ends must be on the screen.')
            return True
        if re.fullmatch(r"c\s+(\d+)",l) and not s.spot(l[1:].strip()): s.fail(f"{l[1:].strip()} is not on the list of controls."); return True
    def step(s):
        d=s.d; zoom,s.zoom=s.zoom,None; s.last=None
        if s.MOUSE: d.HOLD=.03
        if s.PACE and s.chain: s.pace()          # let the app finish answering before the next look
        if s.mode=="full": time.sleep(.03)       # fixed repaint wait; the other modes watch for the change instead
        im=d.grab(); v=s.ver
        if s.mode!="full":
            boxes=[] if s.prev is None else changed(s.prev,im); t=time.time()
            while s.prev is not None and not zoom and not boxes and not s.force and s.ver==s.seen and time.time()-t<min(5,HEARTBEAT*2**s.beats) and time.time()<s.until:
                time.sleep(.005); im=d.grab(); boxes=changed(s.prev,im)
            if time.time()>=s.until: return
            s.beats=0 if boxes or s.force or s.ver!=s.seen else s.beats+1
            v=s.ver; place=None
            if s.mode.startswith("delta") and boxes and not s.force and v==s.seen:
                pic,place=pack(im,boxes)
                z=ZOOM.get(s.mode,1); fw,fh=SIZE.get(s.mode,(960,540))
                if pic.width*pic.height>MAX_SHARE*im.width*im.height or z>1 and pic.width*pic.height*z*z>.7*fw*fh: place=None
                elif z>1: pic=pic.resize((pic.width*z,pic.height*z),Image.LANCZOS)
        else: place=None
        s.prev,s.seen,s.force=im,v,False
        if zoom:                 # one more call on the area the model asked for
            l,t,r,b=zoom; z=max(1.5,min(3,1920/(r-l),(1100*1024/((r-l)*(b-t)))**.5)) if s.mode=="inspect" else 1.5; place=[(0,zoom)]
            pic=im.crop(zoom).resize((round((r-l)*z),round((b-t)*z)),Image.LANCZOS); note=ZNOTE.format("area" if s.mode=="inspect" else "screen")
        elif place: note=NOTE
        elif s.mode.startswith("auto"):          # autopos: as auto, but never through the app's own actions
            s.reader=s.reader or Controls(d); s.reader.DIRECT=s.mode!="autopos"; s.reader.PARAS=s.mode!="autocheck-nopar"; s.reader.NEW=s.NEW; s.reader.MOUSE=s.MOUSE; s.reader.HAND=s.HAND; s.reader.idle=not s.history; s.reader.did=(s.history or [""])[-1]; s.reader.wrote=next((x[7:-1] for x in reversed(s.history or []) if x.startswith("typed ")),""); s.ctl=s.reader.read(); note=None
            if s.NEW and s.same==3: s.ctl=None; note="Your last replies changed nothing. This is the same screen, enlarged and without the list of controls. Look at it anew and do something else."         # another view, as the same input gives the same reply
            s.report=s.reader.check(s.did,s.fin if s.NEW else not s.did,s.task,s.note) if s.mode.startswith("autocheck") else ""; s.reports=[*s.reports,s.report]
            if s.NEW and s.ctl is None and s.did and s.history and not s.fin and s.mode.startswith("autocheck"): s.report=s.seen_change(boxes)+(" "+s.note if s.note else "")
            if s.HAND and s.did and s.history: s.came={**(s.came or {}),len(s.history)-1:short(next((l[2:] for l in s.report.splitlines() if l.startswith("- ")),"no change"),80)}
            pic=im.resize((960,540) if s.ctl else SIZE["up"],Image.BILINEAR if s.ctl else Image.LANCZOS)
        else: pic,note=im.resize(SIZE.get(s.mode,(960,540)),Image.LANCZOS if SIZE.get(s.mode,(0,0))[0]>im.width else Image.BILINEAR),None
        pic.putpixel((0,0),(s.NONCE,s.NONCE//2,99)); W,Ht=pic.size; buf=buf0=""; acted=False      # nonce: no cached image from another run
        def line(l):
            nonlocal acted
            if s.HAND: l=re.sub(r"^\s*([craod]|scroll)\s+X\s*(\d+)[ ,]+Y\s*(\d+)",r"\1 \2 \3",l)          # "c X 541 Y 461"
            if s.ver!=v or s.zoom or s.paused(): return
            if s.began and l.strip()!="w": s.began()
            if s.skipped is not None:
                if l.strip() and l.strip()!="w": s.skipped.append(l.strip())
                return
            if s.NEW and s.PACE and s.more(l.strip()): acted=True; return
            again=l.startswith("c ") and l.strip()==s.last; s.reps=s.reps+1 if again else 0; s.last=l.strip()
            if s.PACE and again:                 # the same click again within one reply: a place clicked twice is a double click, anything more is a loop
                if s.reps>1 or not re.fullmatch(r"\s*c\s+\d+[ ,]+\d+\s*",l): return
                s.chain=False                    # no pause, or it would be two single clicks
            m=re.match(r"\s*i\b\s*(.*)",l) if s.mode in LOOK else None
            if m:
                if place and zoom and (s.looks>=2 or s.mode=="inspectfull" or [int(x) for x in re.findall(r"\d+",m[1])][:4]==[0,0,1000,1000]): s.force=True; s.outs+=1; s.acts+=s.outs<3; acted=True; return     # it wants out of the close-up: whole screen next
                q=[int(x)/1000 for x in re.findall(r"\d+",m[1])][:4]; W0,H0,f=d.W,d.H,(lambda x,y:unpack(x*W/z,y*Ht/z,place) if place else (x*d.W,y*d.H))
                if s.mode=="inspectfull": s.zoom=(0,0,W0,H0)
                elif len(q)==4 and (a:=f(min(q[0],q[2]),min(q[1],q[3]))) and (b:=f(min(.999,max(q[0],q[2])),min(.999,max(q[1],q[3])))):
                    w,h=max(320,b[0]-a[0]),max(180,b[1]-a[1]); x,y=(a[0]+b[0])/2,(a[1]+b[1])/2; l=int(min(max(0,x-w/2),W0-w)); t=int(min(max(0,y-h/2),H0-h)); s.zoom=(l,t,int(l+w),int(t+h))
                if s.zoom: s.looks+=1; s.acts+=1; acted=True
                else: BAD.append(l)
                return
            if s.ctl and (m:=re.match(r"\s*c\s+#?([A-Za-z]{1,3}\d+)\b",l) or re.fullmatch(r"\s*c\s+(\d+)\s*",l)):      # an id of the list or a cell address; one bare number is an id too
                h=s.ctl.at.get(m[1].upper()) or s.ctl.at.get("ID"+m[1])
                if h and h[0]: acted=True; s.act("c",(h[0][0]/d.W*1000,h[0][1]/d.H*1000),h[1])
                elif h: acted=True; s.act("a",h[2],h[1])
                else: BAD.append(l)
                return
            m=re.match(r"\s*c\s+(\d+)[ ,]+(\d+)",l)
            if m:
                x,y=int(m[1])/1000,int(m[2])/1000
                p=unpack(x*W/z,y*Ht/z,place) if place else (x*d.W,y*d.H)
                if p: acted=True; s.act("c",(p[0]/d.W*1000,p[1]/d.H*1000))
                else: BAD.append(l)
            elif l.startswith("t "): acted=True; s.act("t",l[2:])
            elif l.startswith("k "): acted=True; s.act("k",l[2:].strip())
        s.chain=False; s.note=""; s.skipped=None
        for x in s.ask(pic,note):
            buf+=x
            while "\n" in buf: l,buf=buf.split("\n",1); buf0+=l+"\n"; line(l)
        if buf: line(buf)
        if s.skipped: s.note+=" The harness stopped there; not carried out: "+"; ".join(s.skipped[:4])+"."
        s.fin=not acted and any(x.strip()=="w" for x in (buf0+buf).splitlines())
        if s.NEW and not acted and not s.fin: s.note="Your last reply contained no command."
        r=(buf0+buf).strip(); s.same=s.same+1 if not s.fin and (s.ctl is None and s.same or "found no change" in s.report or "is selected already" in s.report) else 0
        s.shown.append((pic,buf0+buf,place)); s.did=acted or s.NEW and not s.fin
        if place and not acted: s.force=True      # the crop was not enough to decide: look at the whole screen
def micro_key(n):
    import desk; return desk.X.XStringToKeysym(n.encode())
def main():
    """The mode is drawn at random for every single target on one page, so outside load falls on all modes alike.
    Each trial also records whether someone else's request overlapped it."""
    a=argparse.ArgumentParser(); a.add_argument("test"); a.add_argument("--per",type=int,default=60); a.add_argument("--secs",type=float,default=240); a.add_argument("--v",type=int,default=400); a.add_argument("--modes",default="full,skip,low,tiny,delta"); a.add_argument("--out",default="tokens.jsonl"); a=a.parse_args()
    M=a.modes.split(","); q=Quiet(); rng=random.Random(); out=open(micro.HERE.parent/"results"/a.out,"a",buffering=1); clean={m:0 for m in M}; t0=time.time()
    if a.test in ("form","idle"):
        micro.Loop=DeltaLoop; micro.TASK["idle"]="Wait. Do nothing until the word FINISHED appears on the screen."; done=0
        while time.time()-t0<a.secs and done<a.per*len(M):
            if done%len(M)==0: rng.shuffle(M)
            while not q.idle() and time.time()-t0<a.secs: time.sleep(.05)
            m=M[done%len(M)]; done+=1; DeltaLoop.NONCE=rng.randrange(256); s=time.time()
            if a.test=="form": r=micro.run("form",m,rng.randrange(9**9),1,20); r["ms"]=r["secs"]*1e3 if r["ok"] else None
            else:                                    # nothing on screen changes for 20 s
                d=Desk(f"file://{micro.HERE}/page.html?m=stop&seed=1&n=9"); CALLS.clear(); L=DeltaLoop(d,m,micro.TASK["idle"]); s=time.time(); L.until=s+20
                try:
                    while time.time()<L.until: L.step()
                    span=time.time()-s
                    r={"ok":L.acts==0,"miss":L.acts,"secs":span}
                finally: d.close()
            r.update(test=a.test,mode=m,others=q.others(s,time.time()),calls=list(CALLS)); out.write(json.dumps(r)+"\n")
        return print(a.test,"runs",done,"in",round(time.time()-t0),"s")
    KEY={"aim":"hit","stop":"print","moving":"show"}[a.test]; cnt=f"L.filter(e=>e.e=='{KEY}').length"; miss="L.filter(e=>e.e=='miss').length"; hits="L.filter(e=>e.e=='hit').length"
    page=lambda:Desk(f"file://{micro.HERE}/page.html?m={a.test}&seed={rng.randrange(9**9)}&n=100000&v={a.v}")
    d=page(); L=DeltaLoop(d,"full",micro.TASK[a.test]); warm=False
    try:
        last=None                                    # page time at which the current target appeared
        while time.time()-t0<a.secs and min(clean.values())<a.per:
            if a.test!="moving" and not warm and not q.idle(): time.sleep(.05); continue       # stay out of the way while others use the GPU
            CALLS.clear(); BAD.clear(); L.shown=[]; L.mode=rng.choice(M); L.NONCE=rng.randrange(256); n0,m0,h0=d.js(f"[{cnt},{miss},{hits}]"); s=time.time(); n=n0
            while n==n0 and time.time()-s<8:
                k=L.acts; L.step(); w=time.time()
                while True:                          # give the page a moment to register the click
                    n,m1,h1,at,fin=d.js(f"[{cnt},{miss},{hits},(L.findLast(e=>e.e=='{KEY}')||{{t:0}}).t,window.done]")
                    if n!=n0 or fin or L.acts==k or time.time()-w>.1: break
                if fin: break
            e=time.time(); void=q.others(last/1e3 if last else s,e)
            r={"test":a.test,"mode":L.mode,"ms":at-last if last else None,"warm":warm,"others":void,"ok":n>n0,"miss":m1-m0,"hit":h1>h0,"calls":[{k:c[k] for k in ("ttft","total","tokens","out","kb","crop","base")} for c in CALLS],"bad":len(BAD)}
            if m1>m0 and os.environ.get("MISS_DIR"):       # keep what the model saw during a trial with a misclick
                for i,(pic,txt,pl) in enumerate(L.shown):
                    f=f"{os.environ['MISS_DIR']}/{a.test}_{int(e*1e3)}_{i}"; pic.save(f+".png"); open(f+".txt","w").write(repr((txt,pl)))
            out.write(json.dumps(r)+"\n"); clean[L.mode]+=warm and not void; last=at if n>n0 else None; warm=n>n0 and not void
            if a.test=="moving":
                warm=True
                if fin: d.close(); d=page(); L=DeltaLoop(d,"full",micro.TASK[a.test]); last=None
    finally: d.close()
    print(a.test,"clean trials",clean,"in",round(time.time()-t0),"s")
if __name__=="__main__":
    from desk import Desk
    main()
