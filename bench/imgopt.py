"""What to send per frame? imgopt.py sizes|latency <1280x800 screenshot.png>
The screen is a real screenshot; the change is one 100 px target drawn at a random place."""
import base64, io, json, math, random, re, statistics as st, sys, time
from PIL import Image, ImageChops, ImageDraw
BG=Image.open(sys.argv[2]).convert("RGB"); W,H=BG.size
def frame(rng):
    x,y=rng.randint(60,W-60),rng.randint(60,H-60); im=BG.copy(); d=ImageDraw.Draw(im)
    for r,c in ((50,"#d22"),(36,"#fff"),(20,"#d22")): d.ellipse([x-r,y-r,x+r,y+r],fill=c)
    return im,x,y
def enc(im,fmt,**k): b=io.BytesIO(); im.save(b,fmt,**k); return b.getvalue()
def box(im):          # changed area, padded and snapped to the 32 px token grid, at least 256x256
    a,b,c,d=ImageChops.difference(im,BG).getbbox(); cx,cy=(a+c)//2,(b+d)//2; s=max(256,math.ceil((max(c-a,d-b)+32)/32)*32)
    l=min(max(0,cx-s//2),W-s); t=min(max(0,cy-s//2),H-s); return l,t,l+s,t+s
def transparent(im):
    m=ImageChops.difference(im,BG).convert("L").point(lambda v:255 if v else 0); o=Image.new("RGBA",im.size,(0,0,0,0)); o.paste(im,(0,0),m); return o
V={"full JPEG 1280":lambda i:(enc(i,"JPEG",quality=75),"jpeg",(0,0,W,H)),
   "full JPEG 960 (now)":lambda i:(enc(i.resize((960,960*H//W),Image.BILINEAR),"JPEG",quality=75),"jpeg",(0,0,W,H)),
   "full PNG 1280":lambda i:(enc(i,"PNG"),"png",(0,0,W,H)),
   "transparent PNG 1280":lambda i:(enc(transparent(i),"PNG"),"png",(0,0,W,H)),
   "changed crop JPEG":lambda i:(enc(i.crop(box(i)),"JPEG",quality=75),"jpeg",box(i))}
if sys.argv[1]=="sizes":
    for n,f in V.items():
        r=random.Random(7); s,t=[],[]
        for _ in range(10):
            im,_,_=frame(r); a=time.perf_counter(); b,_,_=f(im); t.append((time.perf_counter()-a)*1e3); s.append(len(b)/1024)
        print(f"{n:22} {st.median(s):7.1f} KB  encode {st.median(t):5.1f} ms")
    im,_,_=frame(random.Random(1)); a=time.perf_counter(); [ImageChops.difference(im,BG).getbbox() for _ in range(20)]; print(f"change check {(time.perf_counter()-a)*50:.1f} ms")
else:
    from micro import H as C, URL
    out={n:[] for n in V}; rng=random.Random(int(time.time()))
    for k in range(14):                       # interleaved, so background load hits every variant equally
        im,x,y=frame(rng)
        for n,f in V.items():
            b,mt,(l,t,r,bt)=f(im); q=time.perf_counter(); first=None; s=""; u=None
            body={"model":"qwen3.8-27b","stream":True,"stream_options":{"include_usage":True},"temperature":0,"max_tokens":20,"chat_template_kwargs":{"enable_thinking":False},"messages":[{"role":"system","content":"You control a mouse. Reply only with the center of the red and white round target as X Y in 0-1000 normalized image coordinates."},{"role":"user","content":[{"type":"image_url","image_url":{"url":f"data:image/{mt};base64,"+base64.b64encode(b).decode()}}]}]}
            with C.stream("POST",URL,json=body) as resp:
                assert resp.status_code==200,resp.read()[:300]
                for line in resp.iter_lines():
                    if line.startswith("data: ") and line!="data: [DONE]":
                        j=json.loads(line[6:]); u=j.get("usage") or u; c=j["choices"] and j["choices"][0]["delta"].get("content")
                        if c: first=first or time.perf_counter(); s+=c
            e=time.perf_counter(); m=re.findall(r"\d+",s); ok=False
            if len(m)>1: px,py=l+int(m[0])/1000*(r-l),t+int(m[1])/1000*(bt-t); ok=math.hypot(px-x,py-y)<50
            if k>1: out[n].append((((first or e)-q)*1e3,(e-q)*1e3,u["prompt_tokens"],ok,len(b)/1024))
    for n,v in out.items(): print(f"{n:22} tokens={st.median(a[2] for a in v):5.0f} ttft={st.median(a[0] for a in v):4.0f}ms total={st.median(a[1] for a in v):4.0f}ms hit={sum(a[3] for a in v)}/{len(v)} {st.median(a[4] for a in v):.1f}KB",flush=True)
