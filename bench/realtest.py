"""Same question about a real screen at several sent sizes. usage: realtest.py <capture dir> [per_kind]"""
import base64, io, json, random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from micro import H, URL, LIVE
from realdesk import rows
D=Path(sys.argv[1]); N=int(sys.argv[2]) if sys.argv[2:] and sys.argv[2].isdigit() else 14; HERE=Path(__file__).parent
def ask(im,task,nonce,plain=False):
    im=im.copy(); im.putpixel((0,0),(nonce,9,99)); b=io.BytesIO(); im.save(b,"JPEG",quality=75)
    r=H.post(URL,json={"model":"qwen3.8-27b","temperature":0,"max_tokens":60,"chat_template_kwargs":{"enable_thinking":False},"messages":([] if plain else [{"role":"system","content":LIVE+"\n\nTask: "+task}])+[{"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}}]+([{"type":"text","text":task}] if plain else [])}]}); r.raise_for_status(); base=r.headers.get("x-litellm-model-api-base") or ""
    if "127.0.0.1" not in base: raise SystemExit(f"answered by {base}, not by the local model")
    j=r.json()
    return j["choices"][0]["message"]["content"] or "",j["usage"]["prompt_tokens"],j["usage"]["completion_tokens"]
def xy(t,w,h):
    m=re.search(r"(?m)^\s*c\s+(\d+)[ ,]+(\d+)",t); return m and (int(m[1])*w/1000,int(m[2])*h/1000)
def one(q,im,mode):
    w,h=im.size; rd=q["kind"]=="read"; size=int(re.sub(r"\D","",mode) or w); small=im if size==w else im.resize((size,h*size//w),Image.BILINEAR); n=random.randrange(256); t0=time.perf_counter()
    if mode.startswith("crop"):   # a native crop that is known to contain the target: what sending only the changed area gives at best
        b=q["box"]; l=min(max(0,b[2]-480+random.randrange(max(1,480-b[2]+b[0]))),w-480); u=min(max(0,b[3]-270+random.randrange(max(1,270-b[3]+b[1]))),h-270); t,i,o=ask(im.crop((l,u,l+480,u+270)),q["task"],n); p=xy(t,480,270); p=p and (p[0]+l,p[1]+u); c=1
    elif "look" in mode:         # whole screen first, then a 320x180 area around that guess, enlarged x2
        t,i,o=ask(small,q["find"],n); p=xy(t,w,h); c=1
        if p:
            l=int(min(max(0,p[0]-160),w-320)); u=int(min(max(0,p[1]-90),h-180)); t,i2,o2=ask(im.crop((l,u,l+320,u+180)).resize((640,360),Image.LANCZOS),q["task"],n,rd); i+=i2; o+=o2; c=2; p=xy(t,320,180); p=p and (p[0]+l,p[1]+u)
    elif mode=="best":           # a 320x180 area known to contain the target, enlarged x2
        b=q["box"]; l=min(max(0,b[2]-320+random.randrange(max(1,320-b[2]+b[0]))),w-320); u=min(max(0,b[3]-180+random.randrange(max(1,180-b[3]+b[1]))),h-180); t,i,o=ask(im.crop((l,u,l+320,u+180)).resize((640,360),Image.LANCZOS),q["task"],n); p=xy(t,320,180); p=p and (p[0]+l,p[1]+u); c=1
    elif "zoom" in mode:           # find the area on the small image, then look at a native 480x270 crop of it
        t,i,o=ask(small,q["find"],n); p=xy(t,w,h); c=1
        if p:
            l=int(min(max(0,p[0]-240),w-480)); u=int(min(max(0,p[1]-135),h-270)); t,i2,o2=ask(im.crop((l,u,l+480,u+270)),q["task"],n,rd); i+=i2; o+=o2; c=2; p=xy(t,480,270); p=p and (p[0]+l,p[1]+u)
    else: t,i,o=ask(small,q["task"],n,rd); p=xy(t,w,h); c=1
    if q["kind"]=="read": ok=t.strip()==q["want"]
    else: b=q["box"]; ok=bool(p) and b[0]<=p[0]<=b[2] and b[1]<=p[1]<=b[3]
    return {**{k:q[k] for k in ("app","kind","name")},"screen":w,"mode":mode,"ok":ok,"none":p is None and q["kind"]!="read","reply":t[:80],"at":p,"box":q.get("box"),"want":q.get("want"),"in":i,"out":o,"calls":c,"ms":(time.perf_counter()-t0)*1e3}
def questions():
    g=random.Random(7); Q=[]; R=rows()
    for app in ("calc","writer","impress","settings","flags"):
        for w in (1920,1280):
            T=json.load(open(D/f"{app}_{w}.json")); K={"icon":[],"text":[],"cell":[]}; lo=app in ("calc","writer","impress")
            for x in T:
                l,t,r,b=x["box"]; role=x["role"]
                if role=="table cell": K["cell"].append(x) if t>190 else None
                elif lo and role in ("push button","toggle button") and t<112: K["icon"].append(x)
                elif lo and (role in ("menu","check box") or role=="push button" and r-l>60): K["text"].append(x)
                elif not lo and role in ("link","page tab","menu item","push button","entry") and t>86 and r-l>60: K["text"].append(x)
            for k,v in K.items():
                v=g.sample(v,min(len(v),N*(2 if k=="cell" else 1)))
                for x in v:
                    s={"icon":f'Click the toolbar button "{x["name"]}".',"text":f'Click "{x["name"]}".',"cell":f'Click the cell that contains "{x["name"]}".'}[k]; Q.append({"app":app,"kind":k,"name":x["name"],"box":x["box"],"task":s,"find":s,"w":w})
            if app=="calc":
                seen={x["name"] for x in T}
                for r in g.sample([r for r in R[1:] if r[0] in seen],min(N*2,18)):
                    c=g.choice([2,4,5]); Q.append({"app":app,"kind":"read","name":r[0]+" "+R[0][c],"want":r[c],"task":f"What is the {R[0][c].lower()} of order {r[0]}? Reply with the value only.","find":f"Click the {R[0][c].lower()} cell in the row of order {r[0]}.","w":w})
    return Q
if __name__=="__main__":
    Q=questions(); I={(q["app"],q["w"]):Image.open(D/f"{q['app']}_{q['w']}.png").convert("RGB") for q in Q}; J=[(q,I[q["app"],q["w"]],m) for q in Q for m in ([] if q["kind"]=="read" else ["crop480"])+(["1920"] if q["w"]==1920 else [])+["1280","960","640","zoom640","zoom960"]]; X=next((a[8:].split(",") for a in sys.argv if a.startswith("--modes=")),None)
    if X: J=[(q,I[q["app"],q["w"]],m) for q in Q if q["w"]==1280 for m in X if m!="best" or q["kind"]!="read"]
    random.Random(1).shuffle(J); t=time.time()
    out=HERE.parent/("results/real_zoom.jsonl" if X else "results/real.jsonl"); old=[json.loads(l) for l in open(out)] if out.exists() else []; J=[j for j in J if j[0]["kind"]=="read" or j[2]=="crop480"] if "--fix" in sys.argv else J; keep=[r for r in old if r["kind"]!="read" and r["mode"]!="crop480"] if "--fix" in sys.argv else []
    with ThreadPoolExecutor(2) as ex, open(out,"w") as f:       # accuracy does not depend on load; two at a time leaves room for others
        for r in keep: f.write(json.dumps(r)+"\n")
        for r in ex.map(lambda a:one(*a),J): f.write(json.dumps(r)+"\n"); f.flush()
    print(len(Q),"questions",len(J),"answers in",round(time.time()-t),"s")
