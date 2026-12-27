"""Loopback adapter in front of the local gateway for third-party agents.
- adds the gateway key, so the agent process never sees it
- the shared Qwen replica accepts one image per request: keep the newest screenshot, replace older ones with a text note
- STRIP=n: the n frames before the newest go under it as small pictures, so the model can see movement with one image per request
- records latency, tokens and which backend answered"""
import base64, io, json, os, sys, time
from PIL import Image
from aiohttp import web, ClientSession, ClientTimeout, FormData
from micro import api_key
UP="http://127.0.0.1:8900"; LOG=open(sys.argv[2],"a",buffering=1)
STRIP=int(os.environ.get("STRIP","0"))
def strip(url,older):
    """newest frame at the top left in its own pixels (coordinates stay valid), older ones underneath, oldest on the left"""
    f=lambda u:Image.open(io.BytesIO(base64.b64decode(u.split(",",1)[1]))).convert("RGB"); im=f(url); w=im.width//max(3,STRIP); h=w*im.height//im.width
    o=Image.new("RGB",(im.width,im.height+h+4)); o.paste(im,(0,0)); [o.paste(f(u).resize((w-4,h)),(i*w,im.height+4)) for i,u in enumerate(older)]
    b=io.BytesIO(); o.save(b,"JPEG",quality=80); return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
async def chat(rq):
    b=await rq.json(); left=0; dropped=0
    older=[]; newest=None
    for m in reversed(b["messages"]):
        if isinstance(m.get("content"),list):
            for i in range(len(m["content"])-1,-1,-1):
                if m["content"][i].get("type")=="image_url":
                    left+=1
                    if left>1:
                        if len(older)<STRIP: older.append(m["content"][i]["image_url"]["url"])
                        m["content"][i]={"type":"text","text":"[older screenshot omitted]"}; dropped+=1
                    else: newest=m["content"][i]
    if older: newest["image_url"]={"url":strip(newest["image_url"]["url"],older[::-1])}
    think=b.get("chat_template_kwargs",{}).get("enable_thinking"); t=time.perf_counter(); first=None; use=None; tail=b""; own=b.get("stream") and not (b.get("stream_options") or {}).get("include_usage")
    if own: b["stream_options"]={**(b.get("stream_options") or {}),"include_usage":True}      # ask for token counts, but do not pass the extra chunk on
    async with rq.app["s"].post(UP+"/v1/chat/completions",json=b) as r:
        o=web.StreamResponse(status=r.status,headers={"Content-Type":r.headers.get("Content-Type","application/json")}); await o.prepare(rq); err=b""
        try:
            async for c in r.content.iter_any():
                first=first or time.perf_counter()
                if r.status!=200: err+=c
                if not b.get("stream") or r.status!=200: tail+=c; await o.write(c); continue
                *lines,tail=(tail+c).split(b"\n"); keep=[]; skip=False
                for l in lines:
                    if b'"usage"' in l and l.startswith(b"data: {"):
                        j=json.loads(l[6:]); use=j.get("usage") or use
                        if own and not j.get("choices"): skip=True; continue
                    if skip and not l.strip(): skip=False; continue
                    keep.append(l+b"\n")
                if keep: await o.write(b"".join(keep))
            if b.get("stream") and tail: await o.write(tail)
            if not b.get("stream") and r.status==200: use=json.loads(tail).get("usage")
        finally:
            LOG.write(json.dumps({"t":time.time(),"status":r.status,"think":think,"dropped":dropped,"in":use and use["prompt_tokens"],"out":use and use["completion_tokens"],"ttft":first and (first-t)*1e3,"total":(time.perf_counter()-t)*1e3,"base":r.headers.get("x-litellm-model-api-base"),"err":err[:300].decode(errors="ignore")})+"\n")
        await o.write_eof(); return o
async def asr(rq):
    f=FormData(); t=time.perf_counter()
    async for p in await rq.multipart():
        d=await p.read(); f.add_field(p.name,d if p.filename else d.decode(),filename=p.filename,content_type="audio/wav" if p.filename else None)
    async with rq.app["s"].post(UP+"/v1/audio/transcriptions",data=f) as r:
        body=await r.read(); LOG.write(json.dumps({"t":time.time(),"asr":(time.perf_counter()-t)*1e3,"status":r.status,"text":body[:300].decode(errors="ignore")})+"\n")
        return web.Response(body=body,status=r.status,content_type="application/json")
async def models(rq): return web.json_response({"object":"list","data":[{"id":"qwen3.8-27b","object":"model","max_model_len":131072}]})
async def up(app): app["s"]=ClientSession(timeout=ClientTimeout(total=120),headers={"Authorization":"Bearer "+api_key()})
async def down(app): await app["s"].close()
a=web.Application(client_max_size=64<<20); a.on_startup.append(up); a.on_cleanup.append(down)
a.router.add_post("/v1/chat/completions",chat); a.router.add_post("/v1/audio/transcriptions",asr); a.router.add_get("/v1/models",models)
web.run_app(a,host="127.0.0.1",port=int(sys.argv[1]),print=None)
