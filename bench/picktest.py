"""One-step pick: which cell must be clicked? Same 24 orders for each input. Nothing is clicked."""
import json,re,random,base64,io,time,collections
from pathlib import Path
from realdesk import RealDesk,APPS,rows
from micro import H,URL
from PIL import Image
d=RealDesk(APPS["calc"][0],1280,720,APPS["calc"][1])
try: d.settle(limit=20); im=d.grab(); T=d.tree()
finally: d.close()
mb=next(x["box"][3] for x in T if x["role"]=="menu" and x["name"]=="File")
R=rows(); cells=[x for x in T if x["role"]=="table cell"]; xs=sorted({x["box"][0] for x in cells}); ys=sorted({x["box"][1] for x in cells})
G={}
for x in cells: l,t,r,b=x["box"]; G[ys.index(t),xs.index(l)]=(x["name"],[l,t+mb,r,b+mb])
other=[x for x in T if x["role"]!="table cell"]
K=sorted(G); num={k:i+1 for i,k in enumerate(K)}; W,Ht=1280,720
name=lambda k:"ABCDEFGHIJ"[k[1]]+str(k[0]+1)
flat="\n".join(f'#{num[k]} cell "{G[k][0]}" @{round((G[k][1][0]+G[k][1][2])/2*1000/W)},{round((G[k][1][1]+G[k][1][3])/2*1000/Ht)}' for k in K)
grid="columns: "+" | ".join("ABCDEFGHIJ"[c] for c in range(len(xs)))+"\n"+"\n".join(f"{r+1}: "+" | ".join(G.get((r,c),("",))[0] for c in range(len(xs))) for r in range(len(ys)))
SYS="You control a desktop. Reply with exactly one command line that selects the cell to edit, nothing else.\n"
P={"pixels":("c X Y   click at X Y, both 0-1000 of the image",None),"flat":("c #N   click the listed element N",flat),"grid":("c G5   click that cell (column letter, row number)",grid)}
def ask(mode,task):
    s,lst=P[mode]; pic=im.resize((1920,1080),Image.LANCZOS) if mode=="pixels" else im.resize((960,540),Image.BILINEAR); b=io.BytesIO(); pic.save(b,"JPEG",quality=75)
    c=[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()}}]+([{"type":"text","text":"On screen now:\n"+lst}] if lst else [])
    t=time.time(); r=H.post(URL,json={"model":"qwen3.8-27b","temperature":0,"max_tokens":30,"chat_template_kwargs":{"enable_thinking":False},"messages":[{"role":"system","content":SYS+s+"\n\nTask: "+task},{"role":"user","content":c}]}); r.raise_for_status(); j=r.json()
    return j["choices"][0]["message"]["content"].strip(),j["usage"]["prompt_tokens"],time.time()-t
g=random.Random(3); vis=[r for r in range(1,len(ys)) if (r,6) in G]; res=collections.defaultdict(list); bad=[]
print("rows visible",len(ys),"listed cells",len(K))
for i in range(24):
    r=g.choice(vis); c,w=g.choice([(6,"status"),(4,"amount")]); task=f"In this spreadsheet, change the {w} of order {G[r,0][0]}."
    for m in g.sample(list(P),3):
        o,tok,s=ask(m,task); ok=False
        if m=="pixels":
            q=re.findall(r"\d+",o)[:2]
            if len(q)==2: x,y=int(q[0])*W/1000,int(q[1])*Ht/1000; l,t,rr,b=G[r,c][1]; ok=l<=x<rr and t<=y<b
        elif m=="flat": q=re.search(r"#(\d+)",o); ok=bool(q) and int(q[1])==num[r,c]
        else: ok=name((r,c)) in o.split()
        res[m].append((ok,tok,s)); 
        if not ok: bad.append((m,name((r,c)),num[r,c],o))
for m,v in res.items(): print(m,"right",sum(x[0] for x in v),"/",len(v),"prompt tokens",round(sum(x[1] for x in v)/len(v)),"ms",round(sorted(x[2] for x in v)[len(v)//2]*1000))
print(bad[:14])
