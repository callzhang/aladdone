"""Checks for the screen-change trigger in arenaloop.py, with a stand-in for the model (no GPU). Run: python test_gate.py"""
import os; os.environ.update(GATE="1",STRIP="3")
import base64, io, json, tempfile, time, numpy as np
import arenaloop as A
from PIL import Image
from desk import Desk
SEEN=[]; REPLY=["-"]
class Fake:
    status_code=200; headers={}
    def __enter__(s): return s
    def __exit__(s,*a): pass
    def iter_lines(s): return ["data: "+json.dumps({"choices":[{"delta":{"content":REPLY[0]}}],"usage":{"prompt_tokens":1,"completion_tokens":1}})]
class H:
    def stream(s,m,u,json): SEEN.append((time.time(),json["messages"][1]["content"])); return Fake()
A.H=H(); d=Desk("data:text/html,<body style='margin:0;background:white'><div id=b style='position:absolute;left:0;top:300px;width:60px;height:60px;background:red'></div>",(),800)
L=A.ArenaLoop(d,"test",tempfile.mktemp(dir=d.tmp))
try:
    end=time.time()+7
    while time.time()<end: L.step()
    n=len(SEEN); print("calls in 7+ s without any change:",n); assert n<=5
    lat=[]
    for i in range(5):
        L.step(); time.sleep(.3)
        import threading; t=[0]
        def ch(i=i): t[0]=time.time(); D2.js(f"document.querySelector('#b').style.left='{100+150*i}px'")
        D2=d; ch(); L.step(); lat.append(SEEN[-1][0]-t[0])
    print("change -> model call, ms:",[round(x*1e3) for x in lat]); assert max(lat)<.35
    im=np.asarray(Image.open(io.BytesIO(base64.b64decode(SEEN[-1][1][0]["image_url"]["url"].split(",")[1]))).convert("RGB")).astype(int)
    red=(im[...,0]>200)&(im[...,1]<90); x=[red[604:,i*320:(i+1)*320].nonzero()[1].mean()/320*1280 for i in range(3)]; now=red[:600].nonzero()[1].mean()/960*1280
    print("square centre in the small pictures, then now:",[round(v) for v in x],round(now),SEEN[-1][1][1]["text"][-60:]); assert sorted(x)==x and x[-1]<now+1
    d.js("window.C=null;addEventListener('mousedown',e=>C=[e.clientX,e.clientY])"); REPLY[0]=f"c 500 {round(300/im.shape[0]*1000)}"; d.js("document.querySelector('#b').style.left='20px'"); L.step(); time.sleep(.2)
    print("click asked at the middle of the large picture landed at",d.js("C")); c=d.js("C"); assert abs(c[0]-640)<4 and abs(c[1]-400)<4
    print("all checks passed")
finally: L.eye.on=False; L.eye.join(2); d.close()
