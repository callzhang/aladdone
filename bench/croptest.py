"""Why do small native crops miss table rows? Same cells, different crop sizes and enlargement. usage: croptest.py <capture dir> 480x270x2 ..."""
import json,random,statistics as st,sys
D=sys.argv[1]
from PIL import Image; from concurrent.futures import ThreadPoolExecutor
from pathlib import Path; from realtest import ask,xy
def cells(w,g): T=[x for x in json.load(open(f"{D}/calc_{w}.json")) if x["role"]=="table cell" and x["box"][1]>190]; return [{**x,"w":w} for x in g.sample(T,28)]
g0=random.Random(7); I={w:Image.open(f"{D}/calc_{w}.png").convert("RGB") for w in (1920,1280)}; Q=[q for w in I for q in cells(w,g0)]
def go(a):
    q,cw,ch,up=a; im=I[q["w"]]; w,h=im.size; b=q["box"]; g=random.Random(q["name"])
    l=min(max(0,b[2]-cw+g.randrange(max(1,cw-b[2]+b[0]))),w-cw); u=min(max(0,b[3]-ch+g.randrange(max(1,ch-b[3]+b[1]))),h-ch); c=im.crop((l,u,l+cw,u+ch))
    if up>1: c=c.resize((round(cw*up),round(ch*up)),Image.LANCZOS)
    t,i,o=ask(c,f'Click the cell that contains "{q["name"]}".',g.randrange(256)); p=xy(t,cw,ch)
    if not p: return False,i,None
    x,y=p[0]+l,p[1]+u; return b[0]<=x<=b[2] and b[1]<=y<=b[3],i,(x-(b[0]+b[2])/2,y-(b[1]+b[3])/2)
with ThreadPoolExecutor(2) as ex, open(Path(__file__).parent.parent/"results/crop_summary.txt","a") as f:
    for v in [tuple(float(n) if i==2 else int(n) for i,n in enumerate(a.split("x"))) for a in sys.argv[2:]]:
        o=list(ex.map(go,[(q,*v) for q in Q])); e=[x[2] for x in o if x[2]]
        s=f"crop {v[0]}x{v[1]} enlarged x{v[2]}: {sum(x[0] for x in o)}/{len(o)} tokens {st.mean(x[1] for x in o):.0f} no-click {sum(not x[2] for x in o)} right column {sum(abs(a[0])<41 for a in e)} within one row {sum(abs(a[1])<26 for a in e)} median dy {st.median(a[1] for a in e):.0f} median |dy| {st.median(abs(a[1]) for a in e):.0f}"; print(s,flush=True); f.write(s+"\n"); f.flush()
