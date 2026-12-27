"""A practice copy of a DingTalk approval form: drawn on this machine from the definition of a form, with the same component library as the real page.
python approval.py --lib DIR [--form definition.json] [--port 0] [--look 2]
DIR holds antd.min.css, antd-with-locales.min.js (antd 4.24.16), react and react-dom .production.min.js (17.0.2) and moment-with-locales.min.js (2.29.4), all from npm. Without --form an invented purchase request is shown."""
import argparse, json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
LIB=Path(os.environ.get("APPROVAL_LIB","."))
def f(kind,id,label,required=True,**k): return {"componentName":kind,"props":{"id":id,"label":label,"required":required,"placeholder":"请选择" if kind in("DDSelectField","DDDateField","InnerContactField") else "请输入",**k}}
def pick(*o): return [{"key":f"o{i}","value":v} for i,v in enumerate(o)]
SAMPLE={"title":"设备采购申请","description":"练习用，内容为虚构","items":[
 f("DDSelectField","kind","采购类型",options=pick("首次采购","追加采购"),behaviorLinkage=[{"value":"o1","targets":[{"behavior":"NORMAL","fieldId":"old"}]}],ratio=50), f("NumberField","old","原采购单号",ratio=50),
 f("TextField","name","采购名称"), f("DDDateField","day","期望到货时间"),
 {**f("TableField","parts","采购明细",False,actionName="添加",statField=[{"id":"sum","label":"小计（元）"}]),"children":[f("TextField","what","设备名称"),f("DDSelectField","grade","设备等级",options=pick("标准","高配")),f("NumberField","n","数量"),f("InnerContactField","who","使用人"),f("NumberField","sum","小计（元）",rely={"formula":'IF(EQ(${grade},"高配"),900*${Number_n},400*${Number_n})'.replace("Number_n","NumberField_n")})]},
 f("NumberField","ship","运输费用"), f("CalculateField","all","采购总金额",False,formula=[{"id":"sum"},"+",{"id":"ship"}]), f("TextareaField","why","采购理由"), f("TextareaField","more","备注",False)]}
for c in SAMPLE["items"][4]["children"]: c["props"]["id"]={"n":"NumberField_n"}.get(c["props"]["id"],c["props"]["id"])
PEOPLE=[{"id":f"p{i}","name":n,"dept":d} for i,(n,d) in enumerate((("林若溪","平台组"),("周明远","平台组"),("许安澜","算法组"),("沈知行","算法组"),("顾清和","交付组"),("陆一鸣","交付组"),("陆一鸣然","测试组"),("唐思齐","测试组")))]
class Approval:
    """One private copy. draft: what the page holds now, for the judge only; log: what was submitted."""
    def __init__(s,form=None,port=0,look=1,lib=None):
        s.form=form or SAMPLE; s.look=look; s.draft={}; s.log=[]; me=s; lib=Path(lib or LIB); page=Path(__file__).with_name("approval.html").read_bytes()
        class H(BaseHTTPRequestHandler):
            protocol_version="HTTP/1.1"
            def log_message(s,*a): pass
            def send(s,b,t="application/json"): s.send_response(200); s.send_header("Content-Type",t+"; charset=utf-8"); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
            def do_GET(s):
                if s.path=="/form": return s.send(json.dumps({"form":me.form,"people":PEOPLE,"look":me.look}).encode())
                p=lib/os.path.basename(s.path); s.send(p.read_bytes(),"text/css" if p.suffix==".css" else "text/javascript") if s.path.startswith("/lib/") and p.is_file() else s.send(page if s.path=="/" else b"","text/html")
            def do_POST(s):
                b=json.loads(s.rfile.read(int(s.headers["Content-Length"])))
                if s.path=="/draft": me.draft=b
                else: me.log.append(b)
                s.send(b"{}")
        s.http=ThreadingHTTPServer(("127.0.0.1",port),H); s.url=f"http://127.0.0.1:{s.http.server_port}/"; threading.Thread(target=s.http.serve_forever,daemon=True).start()
    def held(s):
        """What the page holds, by label: {label: text} and for a table {label: [{label: text}, ...]}."""
        t=lambda v:v["name"] if isinstance(v,dict) else v or ""; out={}
        for c in s.form["items"]:
            p=c["props"]
            if p["id"] in s.draft: out[p["label"]]=[{x["props"]["label"]:t(r.get(x["props"]["id"])) for x in c["children"]} for r in s.draft[p["id"]]] if c["componentName"]=="TableField" else t(s.draft[p["id"]])
        return out
    def close(s): s.http.shutdown(); s.http.server_close()
def load(p):
    d=json.loads(Path(p).read_text()); d=d.get("result") or d; c=d.get("content",d); return json.loads(c) if isinstance(c,str) else c
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("--lib"); a.add_argument("--form"); a.add_argument("--port",type=int,default=0); a.add_argument("--look",type=int,default=1); a=a.parse_args(); o=Approval(load(a.form) if a.form else None,a.port,a.look,a.lib); print(o.url,flush=True); threading.Event().wait()
