"""OSWorld's QwenAgent, unchanged, with a plain local desktop in place of its virtual machine: picture in, its pyautogui code out. One picture per request (image_max=1), because that is what the shared model service accepts."""
import io, os, sys, time
from PIL import ImageGrab
os.environ.setdefault("OSWORLD_MAX_RETRY_TIMES","2")
import pyautogui
from mm_agents.qwen import QwenAgent
pyautogui.FAILSAFE=False
a=QwenAgent(model="qwen3.8-27b",base_url="http://127.0.0.1:8900/v1",api_key="none",image_max=1,fold_size=1); a.reset()
for step in range(40):
    b=io.BytesIO(); ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).save(b,"PNG"); said,code=a.predict(sys.argv[1],{"screenshot":b.getvalue()}); print(step,code,flush=True)
    for c in code or ["WAIT"]:
        if c in ("DONE","FAIL"): sys.exit()
        if c=="WAIT": time.sleep(1); continue
        try: exec(c,{"pyautogui":pyautogui,"time":time})
        except Exception as e: print("failed:",repr(e),flush=True)
    time.sleep(.5)
