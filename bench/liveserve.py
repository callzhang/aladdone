"""Start the MiniSkydive server with the live screen feed that its desktop app normally supplies.
Plain /v1/input/text clients never get that feed, so every `wait` runs to its full length. Here each task's runtime gets changed frames
every ~120 ms through push_live_stream_update, with the framework's own change measure and thresholds.
HARNESS_WAIT=1: the harness decides about waiting: no pause while changed frames are pending, otherwise sleep until the screen changes (max 2.5 s)."""
import asyncio, os, sys, time
from importlib.machinery import SourceFileLoader as F
get=F.get_code; SUB=[("timeout=min(wait_ms, 550) / 1000.0","timeout=0.001"),('wait_ms = max(50, min(int(cmd.args.get("ms", 500)), 2500))',"wait_ms = 2500")]
def get2(self,name):
    if name!="skydive_agent.agent.runtime" or not os.environ.get("HARNESS_WAIT"): return get(self,name)
    src=open(self.path).read()
    for x,y in SUB: assert src.count(x)==1,x; src=src.replace(x,y)
    print("[WAIT] decided by the harness",flush=True); return compile(src,self.path,"exec")
F.get_code=get2
from skydive_agent.agent import runtime as R
from skydive_agent.api.skydive_session import SkydiveAppSession as S
C=R.SkyDiveRuntime; submit=C.submit_text; N={"pushed":0}
async def feed(rt):
    ag=rt.cfg.agent; prev=None; seq=900000; last=0
    while True:
        await asyncio.sleep(.085)
        if rt.is_idle: prev=None; continue
        try:
            seq+=1; f=await asyncio.to_thread(rt._capture_native_screen,max_edge=ag.watch_max_edge,jpeg_quality=ag.jpeg_quality,seq=seq)
            gray,_,_,_,ratio=await asyncio.to_thread(S._estimate_frame_diff_rect,prev,f.jpeg_bytes)
        except Exception as e: print("[FEED]",type(e).__name__,e,flush=True); await asyncio.sleep(1); continue
        if prev is None: prev=gray; continue
        if ratio<ag.active_stream_min_change_ratio or time.monotonic()-last<ag.active_stream_min_interval_s: continue    # compare with the last frame that was passed on
        prev=gray; last=time.monotonic(); rt.push_live_stream_update(frame=f,change_ratio=ratio); N["pushed"]+=1
        if N["pushed"]%50==1: print("[FEED] pushed",N["pushed"],flush=True)
async def submit2(self,*a,**k):
    if not getattr(self,"_feed",None): self._feed=asyncio.create_task(feed(self))
    return await submit(self,*a,**k)
C.submit_text=submit2
from skydive_agent.cli import main
if __name__=="__main__": sys.exit(main())
