"""Aladdone for a conversation: a connector (MCP, over stdin/stdout) for Claude Code or any other program that speaks it. LLM_API_KEY must be set.
{"mcpServers":{"aladdone":{"command":"python","args":["…/hand/server.py"],"env":{"LLM_API_KEY":"${LLM_API_KEY}"}}}}"""
import atexit, json, os, sys, time
for k in("LLM_URL","LLM_MODEL","LLM_API_KEY","ASR_MODEL"):          # a setting that the user left empty may arrive as its own name
    if os.environ.get(k,"").startswith("${"): del os.environ[k]
from typing import Any
from urllib.parse import urlparse
import anyio, httpx
from mcp.server.fastmcp import Context, FastMCP
from hand import Hand, Book, spread
from live import NoBrowser, wanted
from app import NoApp
OWN=wanted()!="private"          # the browser of the user
H=[None]; B=Book(); ONLY=[False]; AT=[None]; PRACTICE=[]
M=FastMCP("aladdone",instructions="Aladdone fills in web forms and does other jobs on web pages: it opens a page "+("in a window of its own in the user's browser, with the user's logins; it touches no other tab" if OWN else "in its own private browser (no logins, nothing of the user's session)")+", carries out one job and reports what it really saw. You keep the conversation, the background and the judgement; give it only what this job needs. It gets faster with every repeat of the same kind of job. It also fills in the fields and presses the buttons of programs outside the browser: give `app` in place of `url`; this needs Cua Driver on this computer. To try it out, the url \"practice\" opens a practice order form that comes with it (customers such as Elmstead Labs, items such as Office chair)."+(" The first call of a conversation makes the browser ask the user whether to allow remote debugging: tell the user beforehand to click Allow." if OWN else ""))
def close(tabs=True):
    if H[0]: h,H[0]=H[0],None; h.close(tabs)
atexit.register(close,False)          # a window in the user's browser stays, with what is filled in
def begin(url): H[0]=Hand(url,B,live=wanted() if OWN or native(url) else None)
def native(at): return (at or "").startswith("app:")
def apart(url,old):
    """From a page to a program or back: the other one is let go of, with what is filled in there."""
    if H[0] and url and native(url)!=native(old): close(False)
def gone():
    """The user closed the tab or the browser: begin anew next time."""
    if H[0] and H[0].live and H[0].d.dead: close()
def site(url):
    """"practice" stands for a practice form that comes with the program: a make-believe office, served on this computer only."""
    if url!="practice": return url
    if not PRACTICE: from office import Office; PRACTICE.append(Office())
    return PRACTICE[0].url+"#new"
TALK=[None]; BUSY="The user is working by voice at the moment; wait for the answer of talk, or end it with stop."; WORK=[0]          # one talk at a time, and no other job on the page during it, whichever began first
async def tried(work,talk=False):
    if TALK[0] and not talk: return {"error":BUSY}
    WORK[0]+=1
    try: return await anyio.to_thread.run_sync(work)
    except (NoBrowser,NoApp) as e: return {"error":str(e)}
    except httpx.TransportError as e:
        no=not os.environ.get("LLM_URL"); return {"error":("No model is set up. " if no else f"The model at LLM_URL does not answer ({type(e).__name__}). ")+"Aladdone needs one to press buttons and to carry out tests; filling in the fields of a form (fill_only) works without. What was filled in is still there. The user sets the model address in the settings of the plugin, or as LLM_URL."}
    finally: WORK[0]-=1
@M.tool(name="do")
async def do_(goal:str,values:dict[str,Any]|str={},url:str|None=None,skill:str|None=None,background:str="",limits:str="",expect:list[str]=[],allow:list[str]=[],fill_only:bool|None=None,sources:list[str]=[],corrects:str="",app:str|None=None,press:list[str]=[])->str:
    """Carry out one job on a web page, e.g. fill in and save a form, or go through the steps of a test.

    goal: what to do, in one or two sentences, without the data. values: every piece of data to enter or choose, by name, exactly as it should appear (dates in the format of the page, yes/no for checkboxes). Rows of a table in the form: a list with one entry per row, {NAME OF THE TABLE:[{COLUMN:VALUE,COLUMN:VALUE},{COLUMN:VALUE,COLUMN:VALUE}]}.
    url: the page to start from; leave it out to continue on the page that is open. skill: a short stable name for this kind of job (look at `skills` first and use the same name and the same value names again).
    sources: for a form: the names of all files, notes and lists that the values came from or whose rules you followed. The names of files are kept with this form, and `look` gives them the next time.
    fill_only: true if the job is only to fill in a form and to press nothing at the end (taken as true after `look` unless you say false). Then call `look` first and name the values exactly like the fields it lists (a table: its name, with its columns as names): the program enters them by itself, at once and without a mix-up; a name that is no field is reported back. Without url the page goes on as it is: give only what is to be added or changed. To take rows out of a table begin afresh, with url and all values.
    corrects: only if THE USER said that something was filled in wrong and this call puts it right on the open page: a value that went into the wrong field, a wrong value, something left out. Say in a few words what kind of thing was wrong ("the delivery instructions were in the wrong field"), without the data themselves. Give the right values by the names of the fields, and "" for a field that has to be empty again. The program compares the form before and after, learns from it, and `look` warns the next time. Not if only the facts have changed since. If the user also gave a rule or a reason, keep it with `note`.
    background: only what Aladdone needs to know to do this. limits: what it must not do. expect: texts that must be on the page at the end if the page works correctly; work them out yourself beforehand. They are compared by the program and not shown to its model.
    app: in place of url: the name of a program on this computer whose window is to be filled in, "NAME" or "NAME/TITLE OF THE WINDOW". Some programs keep at once what is entered. What is not in values or press is not done there: goal alone does nothing in a program.
    press: only with app: the names of the buttons to press there after filling in, in order, exactly as `look` lists them. Aladdone stops before every button that may save, send or discard something and says so; ask THE USER, then call again with allow.
    allow: names of buttons that cannot be undone (delete, send, submit, pay ...) and that THE USER has agreed to. Never fill this in without the user's OK; without it Aladdone stops there and says so.

    The answer: state (done, stuck, no reaction, needs your OK, stopped); entered: for each value whether it was really in the form; fields: in which field it is, check this the first times, a value in the wrong field is learned too; empty (fill_only): the fields that hold nothing now, those that are required apart, also those that only appeared after a choice; to fill them in call again without url; a fill_only answer is short: how many values are in the form, and only what is not as asked; expect: for each text whether it is on the page; screen: the words on the page.
    Reading it as a test result: entered all true and an expected text missing, or "no reaction": a fault of the page. entered false somewhere: Aladdone's mistake, not a fault of the page; run it again."""
    if TALK[0]: return json.dumps({"error":BUSY})
    url="app:"+app if app else site(url)
    if url and not app and urlparse(url).scheme not in("http","https"): return "Only http and https addresses."
    if native(url or AT[0]):
        if not values and not press: return "Nothing was done: in a program give the values for the fields, the names of the buttons as press, or both."
        fill_only=True
    elif press: return "Nothing was done: press is for programs (app). On a web page say in goal what is to be pressed."
    if isinstance(values,str):          # a local model sometimes writes them as text, with a bracket too many
        try: v,n=json.JSONDecoder().raw_decode(values.strip()); assert isinstance(v,dict) and not values.strip()[n:].strip("}] \n\t"); values=v
        except (ValueError,AssertionError): return "Nothing was done: values must be an object, {name of the field: value}."
    if (fill_only or fill_only is None and ONLY[0] and url in(None,AT[0])) and not values and not press: return "Nothing was done: values is empty. Give every value to enter, by the name of its field; this tool sees only what you give it here."
    if fill_only is not None or url and url!=AT[0]: ONLY[0]=bool(fill_only)
    same=url==AT[0]
    old=AT[0]
    if url: AT[0]=url          # what adds to a form is of the same kind as what was done before on this page
    fill_only=ONLY[0]
    lost=[]
    def work():
        gone(); apart(url,old)
        if not H[0]:
            if not url: return {"error":"No page is open yet; give a url."}
            begin(url)
        elif url:
            if fill_only and same: lost.extend(H[0].holds())
            if not (native(url) and same and not values): H[0].go(url)          # only to press goes on in the window that is open, which may be a question of the program
        if press and not values: return H[0].press(press,allow)
        r=H[0].do({"goal":goal,"values":values,"skill":skill,"background":background,"limits":limits,"expect":expect,"allow":allow,"fill_only":fill_only,"sources":sources,"corrects":corrects},max(120,60+6*len(spread(values))),40)
        if press: r={**r,**H[0].press(press,allow)} if r["state"]=="done" and all(r["entered"].values()) else {**r,"pressed":[],"not pressed":press}          # never with a value missing
        return r
    def short(r):
        """For a form that was only filled in: what is worth reading, the rest is as asked."""
        if not fill_only or "entered" not in r: return r
        no=[k for k,v in r["entered"].items() if not v]; other={k:f for k,f in r.get("fields",{}).items() if k!=f}
        return {k:r[k] for k in("state","by","ask","why","program stopped","note","pressed","not pressed","after","holds","buttons","learned from the correction","held back","the page said","calls","tokens","secs") if k in r}|{"empty":[x for x in r.get("empty",[]) if not x.endswith(" (required)")]}|({"empty but required: find the value or ask the user":[x[:-11] for x in need]} if (need:=[x for x in r.get("empty",[]) if x.endswith(" (required)")]) else {})|{"entered":f"{len(r['entered'])-len(no)} of {len(r['entered'])}"}|({"not entered":no,"screen":r["screen"]} if no else {})|({"in a field of another name":other} if other else {})|({"the page was loaded afresh because you gave url, and these are empty again; to add to a page leave url out":gone} if (gone:=[x for x in lost if x in {y.removesuffix(" (required)") for y in r.get("empty",[])}]) else {})
    return json.dumps(short(await tried(work)),ensure_ascii=False)
@M.tool(name="look")
async def look_(url:str="",app:str="")->str:
    """Open a form and read what it asks for, before you collect the data: every field with its name, kind, choices, hint and whether it is required, the tables with their columns, and the other words on the page. Enters nothing. Only in some cases: fields that came up at other times after a certain choice. If the page is open already it is not loaded again and nothing is lost: what the fields hold now is given too.

    app: in place of url: a program on this computer, "NAME" or "NAME/TITLE OF THE WINDOW"."""
    if TALK[0]: return json.dumps({"error":BUSY})
    url="app:"+app if app else site(url)
    if not app and urlparse(url).scheme not in("http","https"): return "Give an http or https address, or the name of a program as app."
    def work():
        gone(); apart(url,AT[0])
        if H[0] and AT[0]!=url: H[0].go(url)
        elif not H[0]: begin(url)
        AT[0]=url; ONLY[0]=True; return H[0].view()
    return json.dumps(await tried(work),ensure_ascii=False)
@M.tool(name="note")
async def note_(text:str,replaces:list[int]|None=None,everywhere:bool=False)->str:
    """Keep for the next times how THE USER wants this form filled in: when the user corrects you or says how it is done from now on. `look` gives the notes of a form again, also in other conversations.

    text: one or two sentences, a rule and its reason. No data of this one case (dates, amounts, numbers), nothing secret, and nothing that only a file or a page says.
    replaces: the numbers of the notes that this one takes the place of; put all that still holds into the one new text. []: it is about something new. Leave it out if you do not know of any notes: you are told. text "" with replaces: forget these.
    everywhere: true if the user means all forms, not only the one that is open."""
    def work():
        if not H[0]: return {"kept":False,"why":"No page is open. Open the form with `look` first."}
        return H[0].note(text,replaces,everywhere)
    return json.dumps(await tried(work),ensure_ascii=False)
@M.tool(name="skills")
def skills_()->str:
    """The kinds of jobs Aladdone has done before, with the names of their values. ready: the program does it by itself, without a model. trial: done once, still being checked."""
    B.fresh(); return json.dumps([{"skill":k,"values":w["values"],"state":w["state"]} for k,W in B.all.items() for w in W if w["state"]!="old"],ensure_ascii=False)
@M.tool(name="confirm")
def confirm_(skill:str,good:bool)->str:
    """Tell Aladdone whether the user found its last job of this kind right. Right: it may do it by itself from now on. Wrong: it forgets how it did it."""
    return B.confirm(skill,good)
@M.tool(name="stop")
def stop_()->str:
    """Stop the job that is running."""
    if t:=TALK[0]: t[0].end() if t[0] else t.append("stop")
    if H[0]: H[0].stop()
    return "stopping"
@M.tool(name="close")
async def close_()->str:
    """Close the browser of Aladdone, or its window in the user's browser with everything that is filled in there and not sent. Not needed at the end of a conversation."""
    if TALK[0]: return BUSY
    await anyio.to_thread.run_sync(close); AT[0]=None; return "closed"
@M.tool(name="talk")
async def talk_(url:str="",background:str="",ctx:Context=None)->str:
    """The user wants to operate a web page by speaking, live: a small window listens, each sentence is carried out at once, and speaking again interrupts. Call it only when the user asks for that. It lasts until the user ends it there; then this answers with everything that was said and done, and you go on from there.

    url: the page to work on; leave it out for the page that is open. background: what you know from this conversation that helps to understand what the user will say: names, numbers, what it is about. Nothing that may be sent, saved or deleted is pressed without a question and a clear yes of the user."""
    from voice import Voice, ready
    if why:=ready(): return json.dumps({"error":why})
    url=site(url) if url else ""
    if url and urlparse(url).scheme not in("http","https"): return "Only http and https addresses."
    if TALK[0]: return json.dumps({"error":BUSY})
    if WORK[0]: return json.dumps({"error":"Another job is still running on the page; wait for its answer, or end it with stop."})
    said=[]; TALK[0]=mine=[None]          # taken before anything is waited for
    def work():
        gone(); apart(url or None,AT[0])
        if url and H[0]: H[0].go(url)
        elif not H[0]:
            if not url: return {"error":"No page is open yet; give a url."}
            begin(url)
        if url: AT[0]=url
        if not H[0].live: return {"error":"Talking needs a browser with a window that the user can see; this one works without."}
        mine[0]=Voice(H[0],background,said.append)
        try: H[0].beside(mine[0].url)
        except Exception as e: return {"error":f"The listening window could not be opened ({type(e).__name__})."}
        return {}
    r={}; n=0
    try:
        if "error" in (r:=await tried(work,True)): return json.dumps(r,ensure_ascii=False)
        v=mine[0]; len(mine)>1 and v.end()          # stopped while it was opening
        while not v.over.is_set():
            await anyio.sleep(.5)
            if len(said)>n: n=len(said); ctx and await ctx.report_progress(n,message=said[-1][:200])
            if v.lost() or H[0] and H[0].live and H[0].d.dead: break          # the window or the browser was closed
    finally:
        with anyio.CancelScope(shield=True):          # also when the conversation gives the call up
            try:
                if v:=mine[0]: v.end(); r=r if "error" in r else await anyio.to_thread.run_sync(v.result)
            finally: H[0] and H[0].__dict__.pop("think",None); TALK[0]=None
    return json.dumps(r,ensure_ascii=False)
if __name__=="__main__":
    if sys.argv[1:]==["--version"]:
        from pathlib import Path
        d=Path(__file__).parent; print("aladdone",next(p.read_text().strip() for p in(d/"VERSION",d.parent/"pack/VERSION") if p.exists()))
    elif sys.argv[1:]==["practice"]:          # the practice site, to try it out
        import threading; from office import Office
        print(Office(port=8123).url+"#new",flush=True); threading.Event().wait()
    else:
        M.run(); sys.stdout=sys.__stdout__=open(os.devnull,"w")          # the connector has closed the real one; the packed program writes to it once more at the end
