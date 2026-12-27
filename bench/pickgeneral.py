"""One-step pick on non-table screens, tasks worded by purpose, target areas marked by hand from the screenshot. usage: gen.py <capture dir>. Nothing is clicked."""
import sys,json,re,random,base64,io,time,collections
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from micro import H,URL
from PIL import Image
D=Path(sys.argv[1]); W,Ht=1280,720
Q={"writer":[("make the text bold",591,68,624,103),("start a numbered list",1137,68,1168,103),("centre the paragraph",986,68,1019,103),("insert a picture",657,29,690,64),("add a comment",1066,29,1099,64),("change the colour of the letters",857,68,888,103),("export the document as a PDF",144,29,177,64),("make the letters slanted",624,68,657,103),("cross the text out with a line",701,68,734,103),("start a new page at this point",764,29,797,64),("open the Table menu in the menu bar",287,0,335,27),("open the Gallery in the right sidebar",1236,237,1268,269),("click into the font size field",483,70,547,101),("zoom in with the plus sign at the bottom right",1210,700,1228,718)],
"impress":[("choose the layout that has only a title",901,522,983,588),("choose the empty slide layout",901,456,983,522),("pick the tool for drawing a rectangle",207,68,240,103),("start the presentation from the first slide",706,29,739,64),("add another slide",1115,29,1143,64),("hide the master objects",1018,370,1193,393),("click the title placeholder on the slide",235,222,835,284),("insert a chart",890,29,923,64),("open the drop-down for the slide background",1018,234,1193,266),("open the drop-down for the slide orientation",1018,197,1193,229),("insert a video or sound",857,29,890,64),("close the Slides panel on the left",160,113,180,135),("choose the layout with a title and four content boxes",1065,588,1147,654),("click the body text area on the slide",235,294,835,511)],
"settings":[("open the settings for downloaded files",0,570,250,606),("change which sites may use the camera",353,472,1033,536),("change which sites may send notifications",353,602,1033,666),("change the browser's language",0,530,250,566),("choose what opens when the browser starts",0,473,250,509),("search within the settings",351,97,1043,133),("go back with the round arrow next to 'Site settings'",362,155,395,187),("bookmark this page",1038,51,1062,75),("open a new tab",278,6,306,34),("reload the page",78,46,112,80),("open the browser's three-dot menu",1240,46,1274,80),("change which sites may use the microphone",353,537,1033,601),("change the browser's theme",0,353,250,389),("see the data that sites have stored",353,314,1033,356)],
"files":[("select the invoice number 0471",895,160,1060,285,"invoice-0471.txt"),("select the roadmap of the first quarter",895,300,1060,425,"roadmap-q1.txt"),("select the final version of the notes",562,300,728,425,"notes-final.txt"),("search inside this folder",848,99,876,127,"Search Current Folder"),("close the window",1043,99,1071,127,"Close"),("open the trash",207,295,373,329,"Open Trash"),("select last year's budget (2025)",395,160,562,285,"budget-2025.txt"),("search in all folders, not just this one",209,99,237,127,"Search Everywhere"),("open the main menu of the app",343,99,371,127,"Main Menu"),("open the desktop folder",207,257,373,291,"Open the contents of your desktop in a folder"),("select the team list",728,440,895,565,"team-list.txt"),("select the readme",728,300,895,425,"readme.txt")]}
def table(app):
    T=json.load(open(D/f"{app}.json")); lo=app in("writer","impress"); out=[]; seen=set(); first=set()
    for x in T:
        l,t,r,b=x["box"]
        if x["role"] in("label",): continue
        if lo and x["role"]=="menu":
            if x["name"] in first: continue
            first.add(x["name"])
        elif lo and t<90: t+=27; b+=27              # LibreOffice leaves the menu bar's height out
        k=(x["name"],l,t) if app!="files" else x["name"]
        if k in seen: continue
        seen.add(k); out.append((x["role"],x["name"],[l,t,r,b]))
    return out[:150]
TB={a:table(a) for a in Q}; IM={a:Image.open(D/f"{a}.png").convert("RGB") for a in Q}
M=("small","big","list","names"); SYS="You control a desktop. Reply with exactly one command line that does the task's first click, nothing else.\n"; XY="c X Y   click at X Y, both 0-1000 of the image"
RETRY=[]
def ask(a):
    for i in range(3):
        try: return ask1(a)
        except Exception as e:
            if "imeout" not in type(e).__name__ or i==2: raise
            RETRY.append(a[2])
def ask1(a):
    app,q,m=a; im=IM[app]; pic=im.resize((1920,1080),Image.LANCZOS) if m=="big" else im.resize((960,540),Image.BILINEAR); b=io.BytesIO(); pic.save(b,"JPEG",quality=75); T=TB[app]; sysm=SYS+XY; c=[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}}]
    if m in("list","names"):
        sysm=SYS+"press N   click the listed control number N; prefer this when the target is listed\n"+XY+"; use this when the target is not listed"
        c.append({"type":"text","text":"Controls on screen:\n"+"\n".join(f'#{i+1} {r} "{n[:60]}"'+("" if app=="files" or m=="names" else f" @{round((x[0]+x[2])/2/W*1000)},{round((x[1]+x[3])/2/Ht*1000)}") for i,(r,n,x) in enumerate(T))})
    r=H.post(URL,timeout=15,json={"model":"qwen3.8-27b","temperature":0,"max_tokens":30,"chat_template_kwargs":{"enable_thinking":False},"messages":[{"role":"system","content":sysm+"\n\nTask: "+q[0]},{"role":"user","content":c}]}); r.raise_for_status(); assert "127.0.0.1" in (r.headers.get("x-litellm-model-api-base") or ""),"not the local model"
    j=r.json(); o=j["choices"][0]["message"]["content"].strip(); h=re.fullmatch(r"\D*(\d+)\D*",o) if m in("list","names") else None; p=None; ok=False
    if h:
        n=int(h[1])-1
        if n<len(T): p=((T[n][2][0]+T[n][2][2])/2,(T[n][2][1]+T[n][2][3])/2); ok=T[n][1].startswith(q[5][:40]) if app=="files" else q[1]<=p[0]<=q[3] and q[2]<=p[1]<=q[4]; o+=" = "+T[n][1][:40]
    elif (z:=re.findall(r"\d+",o)[:2]) and len(z)==2: p=(int(z[0])*W/1000,int(z[1])*Ht/1000); ok=q[1]<=p[0]<=q[3] and q[2]<=p[1]<=q[4]
    inlist=any(n.startswith(q[5][:40]) for _,n,_ in T) if app=="files" else any(q[1]<=(x[0]+x[2])/2<=q[3] and q[2]<=(x[1]+x[3])/2<=q[4] for _,_,x in T)
    return app,m,ok,j["usage"]["prompt_tokens"],bool(h),inlist,q[0],o
J=[(a,q,m) for a in Q for q in Q[a] for m in M]; random.Random(1).shuffle(J); t=time.time()
with ThreadPoolExecutor(2) as ex: R=list(ex.map(ask,J))
print("retries",RETRY); print(len(J),"answers in",round(time.time()-t),"s;  controls listed:",{a:len(v) for a,v in TB.items()},"; targets in list:",{a:f"{sum(r[5] for r in R if r[0]==a and r[1]=='list')}/{len(Q[a])}" for a in Q})
for a in [*Q,None]:
    print(f"{a or 'ALL':9}"," ".join(f"{m} {sum(r[2] for r in v)}/{len(v)} ({sum(r[3] for r in v)/len(v):.0f} tok)  " for m in M for v in [[r for r in R if r[1]==m and a in(None,r[0])]]))
for w in(True,False): print("target listed" if w else "target NOT listed",{m:f"{sum(r[2] for r in v)}/{len(v)}" for m in M for v in [[r for r in R if r[1]==m and r[5]==w]]})
for r in sorted(R):
    if not r[2]: print(r[0],r[1],"| listed" if r[5] else "| not listed","|",r[6],"|",r[7])
