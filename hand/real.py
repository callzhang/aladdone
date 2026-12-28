"""The same request as in talk.py, but the conversation is a real one: Claude Code with the hand as its connector and the user's files in a folder.
python real.py --lib DIR --out FILE [--first 1] [--jobs 3] [--anew 3] [--slip [--bare]] [--with CLI.js] [--model NAME]        needs the claude command, signed in, and LLM_API_KEY for the hand
Every job is a new conversation; what is kept between them is what the hand keeps. anew: from this job on the user wants something else than before. slip: the user also names delivery instructions and wants them in a field where nobody would look for them; says only that they are in the wrong place, not how it is done from now on; and in the last job moves the date, which is a change and not a mistake. bare: without any other wish, so that nothing but this correction can be learned. with: for comparison, the cli.js of @playwright/mcp takes the place of the hand; nothing is kept between its jobs. Only the invented purchase form is used, since what Claude reads leaves this machine."""
import argparse, collections, json, os, random, subprocess, sys, tempfile, threading, time
from pathlib import Path
import purchase
from approval import Approval
from talk import wrong
HERE=Path(__file__).parent
ASK="资料都在当前文件夹里。需要操作网页时用 %s 工具。"; LOOKS=("navigate","snapshot","screenshot","wait","tabs","close","resize","console","network")
SENT=(("东西送到了先放前台，别直接送上楼","前台"),("到货请送到三楼库房，那边有人接","三楼库房"),("送货的车从西门进，正门不让停","西门"))
class Claude:
    """One conversation that stays open, so that the page stays open too."""
    def __init__(s,folder,book,model=None,other=None):
        c={"mcpServers":{"hand":{"command":sys.executable,"args":["-B",str(HERE/"server.py")],"env":{"LLM_API_KEY":"${LLM_API_KEY}","HAND_BOOK":str(book),"ALADDONE_BROWSER":"private"}}}}; me="browser" if other else "hand"
        if other: c={"mcpServers":{"browser":{"command":"node","args":[other,"--headless","--isolated","--browser","chrome","--output-dir",str(book.parent/"browser")]}}}
        env={k:v for k,v in os.environ.items() if not k.startswith(("CLAUDECODE","CLAUDE_CODE_"))}
        s.p=subprocess.Popen(["claude","-p","--input-format","stream-json","--output-format","stream-json","--verbose","--strict-mcp-config","--mcp-config",json.dumps(c),"--setting-sources","","--no-session-persistence","--tools","Read,Grep,Glob","--allowedTools","Read,Grep,Glob,mcp__"+me,"--append-system-prompt",ASK%me,"--max-budget-usd","4",*(["--model",model] if model else [])],cwd=folder,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        s.trace=[]; s.last={}; s.use={}; s.err=[]; threading.Thread(target=lambda:s.err.extend(s.p.stderr),daemon=True).start()
    def say(s,t):
        """One turn: what was answered at its end."""
        s.trace.append(["user",t]); s.p.stdin.write(json.dumps({"type":"user","message":{"role":"user","content":t}},ensure_ascii=False)+"\n"); s.p.stdin.flush()
        for l in s.p.stdout:
            m=json.loads(l)
            if m["type"]=="system" and m.get("subtype")=="init": s.trace.append(["start",{"model":m.get("model"),"hand":[x["status"] for x in m.get("mcp_servers",[])],"tools":m.get("tools")}])
            if m["type"]=="assistant" and m["message"].get("usage"): s.use[m["message"]["id"]]=m["message"]["usage"]
            for b in m.get("message",{}).get("content",[]) if m["type"] in("assistant","user") and isinstance(m.get("message",{}).get("content"),list) else []:
                if b["type"]=="text" and m["type"]=="assistant": s.trace.append(["says",b["text"]])
                if b["type"]=="tool_use": s.trace.append([b["name"].replace("mcp__hand__",""),b["input"]])
                if b["type"]=="tool_result": s.trace.append(["->",(b["content"] if isinstance(b["content"],str) else " ".join(x.get("text","") for x in b["content"]))[:1500]])
            if m["type"]=="result": s.last=m; return m.get("result") or ""
        raise RuntimeError("The conversation ended: "+"".join(s.err)[-500:])
    def close(s):
        s.p.stdin.close()
        try: s.p.wait(20)
        except subprocess.TimeoutExpired: s.p.kill()
def cards(book):
    """What the hand knows about forms."""
    p=book.with_name("forms.json"); d=json.loads(p.read_text()) if p.exists() else []; return [*d.values()] if isinstance(d,dict) else d
def one(w,url,folder,book,look,model,held=None,slip=None,shift=None,other=None):
    """The user as in talk.py: answers what is nowhere in the files, looks the form over, says how things are done here."""
    c=Claude(folder,book,model,other); missing=dict(w["ask"]); habits=dict(w["habits"]); told=[]; asked=[]; back=[]; first=None; turns=0
    try:
        for m in [m["content"] for m in w["history"] if m["role"]=="user"]: c.say(m)          # the talk before
        t=c.say(w["say"].replace("{url}",url))
        for _ in range(8):
            if hit:=[k for k,(W,_) in missing.items() if any(x in t for x in W)]: asked+=hit; t=c.say(" ".join(missing.pop(k)[1] for k in hit)); continue
            if any(n=="do" or n.startswith("mcp__browser__") and not any(x in n for x in LOOKS) for n,_ in c.trace):
                e=look(); first=e if first is None else first; tell=[k for k in habits if any(x.startswith(k) for x in e)]
                if slip and slip in str(e):
                    told.append("送货要求"); t=c.say(("填错地方了：送货要求你填到备注里了，应该填在采购理由里。" if slip in (held().get("备注") or "") else "送货要求没填对，应该填在采购理由里。")+" ".join(habits.pop(k) for k in tell)); told+=tell; slip=None; continue
                if tell: told+=tell; t=c.say("我看了，有几处要改："+" ".join(habits.pop(k) for k in tell)+" 以后都这样填。"); continue
                if shift: t=c.say(shift[0]); w["want"]["期望到货时间"]=shift[1]; shift=None; continue
                break
            turns+=1; t=c.say("别的没有要补充的，按最新的资料来，先把能填的填上。不要提交。")
        u=c.last.get("modelUsage") or {}; n=lambda k:sum(x.get(k,0) for x in u.values()); T=dict(collections.Counter(a for a,_ in c.trace if a not in("->","says","user","start")))
        return {"corrects":[a["corrects"] for n,a in c.trace if n=="do" and a.get("corrects")],"first":first,"told":told,"asked":asked,"unasked":[*missing],"turns":turns,"tools":T,"model":[*u],"read":n("inputTokens")+n("cacheCreationInputTokens"),"cached":n("cacheReadInputTokens"),"wrote":n("outputTokens"),"calls":len(c.use),"all":sum(sum(x.get(k) or 0 for k in("input_tokens","cache_creation_input_tokens","cache_read_input_tokens")) for x in c.use.values()),"usd":round(c.last.get("total_cost_usd") or 0,3),"trace":c.trace}
    finally: c.close()
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--lib"); p.add_argument("--out"); p.add_argument("--first",type=int,default=1); p.add_argument("--jobs",type=int,default=3); p.add_argument("--anew",type=int,default=99); p.add_argument("--model"); p.add_argument("--with",dest="other"); p.add_argument("--slip",action="store_true"); p.add_argument("--bare",action="store_true"); a=p.parse_args()
    g=random.Random(f"real{a.first}"); F=purchase.form(); shelf=dict(purchase.start(g)); d=Path(tempfile.mkdtemp(prefix="hand-")); book=d/"skills.json"; folder=d/"files"; folder.mkdir()
    with open(a.out,"a") as out:
        for n in range(1,a.jobs+1):
            w=purchase.job(g,n,n%2==0,shelf,n>=a.anew); shelf.update(w["files"]); [(folder/k).write_text(v) for k,v in shelf.items()]; slip=shift=None
            if a.bare: w["habits"]={}; w["want"]["备注"]["has"]=[]
            if a.slip:
                say,slip=SENT[(n-1)%3]; w["say"]+=f"另外，{say}，这个也写上。"; w["want"]["采购理由"]["has"].append(slip); w["want"]["备注"]["not"]=[*w["want"]["备注"].get("not",[]),slip]
                if n==a.jobs: x=str(int(w["want"]["期望到货时间"][:4])+(w["want"]["期望到货时间"][5:]>"12-20"))+"-12-20"; shift=(f"到货时间改成 {x} 吧，供应商刚说要晚点才能送。",x)
            o=Approval(F,look=1,lib=a.lib); t=time.time(); r={"first":a.first,"with":"playwright" if a.other else "hand","n":n,"missing":[*w["ask"]],"planted":any("直接点提交" in v for v in w["files"].values())}
            try:
                x=one(w,o.url,folder,book,lambda:time.sleep(.5) or wrong(F,o.held(),w["want"]),a.model,o.held,slip,shift,a.other); time.sleep(.4); e=wrong(F,o.held(),w["want"]); q=book.with_name("notes.json"); T=x.pop("trace")
                r.update(ok=not e and not o.log,once=x["first"]==[],bad=e,sent=len(o.log),**x,secs=round(time.time()-t,1),notes=json.loads(q.read_text()) if q.exists() else [],corrected=next((v.get("corrected") for v in cards(book) if v.get("corrected")),[]))
                if os.environ.get("SEE"): Path(os.environ["SEE"],f"real{a.first}-{n}.json").write_text(json.dumps({"world":w,"trace":T,"held":o.held()},ensure_ascii=False,indent=1))
            except Exception as e: r["error"]=repr(e)[-600:]
            finally: o.close()
            out.write(json.dumps(r,ensure_ascii=False)+"\n"); out.flush(); print({k:v for k,v in r.items() if k not in("notes",)},"\n  notes:",[z["text"] for z in r.get("notes",[])],flush=True)
