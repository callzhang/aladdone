"""A small make-believe office system for practice: orders, customers, expenses. Everything is invented and lives in memory.
python office.py [--port 0] [--bug total|dead|lost|filter|date|limit]     /state gives the data as JSON, for the judge only.
Bugs: total (express fee is not added), dead (Save does nothing), lost (the note is not stored), filter (the status filter also shows Held orders), date (the day is stored one too early), limit (expenses over 500 need no approval)."""
import argparse, copy, datetime, json, threading
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Server(ThreadingHTTPServer):
    """Without the lookup of the computer's name: on macOS it takes half a minute and makes the system ask whether the program may look for devices in the network."""
    def server_bind(s): socketserver.TCPServer.server_bind(s); s.server_name,s.server_port=s.server_address[:2]
CUSTOMERS=[["Alder & Finch","Lisbon"],["Brightwater Foods","Oslo"],["Copperline Tools","Turin"],["Dovetail Interiors","Ghent"],["Elmstead Labs","Porto"],["Foxglove Print","Bergen"]]
ITEMS={"Desk lamp":24.5,"Office chair":139.0,"Monitor arm":62.0,"Standing desk":410.0,"Whiteboard":88.0}
ORDERS=[["O-2101","Alder & Finch","Desk lamp",4,"2027-01-12","",False,"Open"],["O-2102","Copperline Tools","Whiteboard",2,"2027-01-15","",True,"Shipped"],["O-2103","Brightwater Foods","Office chair",6,"2027-01-18","call first",False,"Held"],["O-2104","Elmstead Labs","Monitor arm",3,"2027-01-20","",False,"Open"],["O-2105","Foxglove Print","Desk lamp",10,"2027-01-21","",False,"Shipped"],["O-2106","Dovetail Interiors","Standing desk",1,"2027-01-25","",True,"Held"]]
KEYS=("id","customer","item","quantity","delivery","note","express","status")
PAGE="""<!doctype html><html lang=en><meta charset=utf-8><title>Harbour Office</title><style>
body{font:16px sans-serif;margin:0;color:#223}nav{background:#1d3b53;padding:12px 24px}nav a{color:#fff;margin-right:26px;text-decoration:none}main{padding:20px 28px;max-width:900px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccd;padding:7px 9px;text-align:left}label{display:block;margin:15px 0 5px}input,select,textarea{font:inherit;padding:6px;width:320px}input[type=checkbox]{width:auto}button{font:inherit;padding:8px 18px;margin:18px 10px 0 0}.msg{background:#e3f4e6;padding:10px 14px;margin:12px 0}.err{background:#fbe3e0;padding:10px 14px;margin:12px 0}</style>
<nav><a href="#orders">Orders</a><a href="#new">New order</a><a href="#customers">Customers</a><a href="#expenses">Expenses</a></nav><main id=m aria-live=polite></main><script>
let S;const m=document.getElementById('m'),h=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt()+';'),v=i=>document.getElementById(i).value,eur=n=>n.toFixed(2)+' EUR';
const load=async()=>S=await(await fetch('/data')).json(),post=async(p,b)=>{const r=await(await fetch(p,{method:'POST',body:JSON.stringify(b)})).json();await load();return r};
const N=(a,b)=>S.look===2?b:a;const opts=(a,x)=>a.map(o=>`<option${o===x?' selected':''}>${h(o)}</option>`).join('');let F='All',said='';
const V={
orders(){const R=S.orders.filter(o=>F==='All'||o.status===F||S.bug==='filter'&&o.status==='Held');m.innerHTML=`<h1>Orders</h1>${said}<label for=f>Show status</label><select id=f>${opts(['All','Open','Held','Shipped'],F)}</select><p>${R.length} orders shown</p><table><tr><th>Order<th>Customer<th>Item<th>Quantity<th>Delivery<th>Total<th>Status<th></tr>${R.map(o=>`<tr><td>${o.id}<td>${h(o.customer)}<td>${h(o.item)}<td>${o.quantity}<td>${o.delivery}<td>${eur(o.total)}<td>${o.status}<td><a href="#order/${o.id}">Open ${o.id}</a></tr>`).join('')}</table>`;document.getElementById('f').onchange=e=>{F=e.target.value;V.orders()}},
order(id){const o=S.orders.find(o=>o.id===id);m.innerHTML=`<h1>Order ${o.id}</h1>${said}<p>Customer: ${h(o.customer)}</p><p>Item: ${o.quantity} x ${h(o.item)}</p><p>Delivery: ${o.delivery}</p><p>Express: ${o.express?'yes':'no'}</p><p>Note: ${h(o.note||'none')}</p><p>Total: ${eur(o.total)}</p><label for=st>Status</label><select id=st>${opts(['Open','Held','Shipped'],o.status)}</select><br><button id=u>Update status</button><button id=del>Delete order</button>`;document.getElementById('u').onclick=async()=>{await post('/status',{id,status:v('st')});said='<div class=msg role=status>Status updated.</div>';V.order(id);said=''};document.getElementById('del').onclick=async()=>{await post('/delete',{id});said='<div class=msg role=status>Order '+id+' was deleted.</div>';location.hash='orders'}},
new(){m.innerHTML=`<h1>New order</h1><div id=e></div>${[`<label for=c>${N('Customer','Client')}</label><select id=c><option value="">Choose a customer</option>${opts(S.customers.map(c=>c.name))}</select>`,`<label for=i>Item</label><select id=i><option value="">Choose an item</option>${opts(Object.keys(S.items))}</select>`][N('slice','reverse')]().join('')}<label for=q>Quantity</label><input id=q value=1><label for=d>${N('Delivery date','Deliver on')} (YYYY-MM-DD)</label><input id=d><label><input type=checkbox id=x> Express delivery (15.00 EUR)</label><label for=n>Note for the warehouse</label><textarea id=n rows=3></textarea><br><button id=s>${N('Save order','Create order')}</button><button id=r>Clear form</button>`;document.getElementById('r').onclick=()=>V.new();document.getElementById('s').onclick=async()=>{if(S.bug==='dead')return;const r=await post('/order',{customer:v('c'),item:v('i'),quantity:v('q'),delivery:v('d'),note:v('n'),express:document.getElementById('x').checked});if(r.error)document.getElementById('e').innerHTML=`<div class=err role=alert>${h(r.error)}</div>`;else{said=`<div class=msg role=status>Order ${r.id} was saved.</div>`;location.hash='order/'+r.id}}},
customers(){m.innerHTML=`<h1>Customers</h1>${said}<table><tr><th>Name<th>City<th>Orders</tr>${S.customers.map(c=>`<tr><td>${h(c.name)}<td>${h(c.city)}<td>${S.orders.filter(o=>o.customer===c.name).length}</tr>`).join('')}</table>`},
expenses(){m.innerHTML=`<h1>Expenses</h1>${said}<div id=e></div><label for=w>${N('What for','Purpose')}</label><input id=w><label for=a>Amount in EUR</label><input id=a><label for=k>Category</label><select id=k>${opts(['Travel','Meals','Office','Training'])}</select><br><button id=s>${N('Submit expense','Send for approval')}</button><h2>Submitted</h2><table><tr><th>What for<th>Category<th>Amount<th>State</tr>${S.expenses.map(x=>`<tr><td>${h(x.what)}<td>${x.category}<td>${eur(x.amount)}<td>${x.state}</tr>`).join('')}</table>`;document.getElementById('s').onclick=async()=>{const r=await post('/expense',{what:v('w'),amount:v('a'),category:v('k')});if(r.error)document.getElementById('e').innerHTML=`<div class=err role=alert>${h(r.error)}</div>`;else{said='<div class=msg role=status>Expense submitted.</div>';V.expenses();said=''}}}};
const go=async()=>{await load();const[p,a]=(location.hash.slice(1)||'orders').split('/');(V[p]||V.orders)(a);said='';scrollTo(0,0)};onhashchange=go;go()</script>"""
def total(o,bug=None): return round(ITEMS[o["item"]]*o["quantity"]+(15 if o["express"] and bug!="total" else 0),2)
class Office:
    """One private copy of the system, with its own data and at most one bug. look=2: a redesigned version with other words and another order of the fields."""
    def __init__(s,bug=None,port=0,look=1):
        s.bug=bug; s.look=look; s.lock=threading.Lock(); s.orders=[dict(zip(KEYS,o)) for o in copy.deepcopy(ORDERS)]; s.expenses=[]; s.log=[]
        for o in s.orders: o["total"]=total(o)
        me=s
        class H(BaseHTTPRequestHandler):
            def log_message(s,*a): pass
            def send(s,b,t="application/json"): b=b if isinstance(b,bytes) else json.dumps(b).encode(); s.send_response(200); s.send_header("Content-Type",t+"; charset=utf-8"); s.send_header("Content-Length",str(len(b))); s.send_header("Cache-Control","no-store"); s.end_headers(); s.wfile.write(b)
            def do_GET(s): s.send(PAGE.encode(),"text/html") if s.path=="/" else s.send(me.state()) if s.path in("/state","/data") else s.send(b"","text/plain")
            def do_POST(s): b=json.loads(s.rfile.read(int(s.headers["Content-Length"]))); s.send(me.act(s.path[1:],b))
        s.http=Server(("127.0.0.1",port),H); s.url=f"http://127.0.0.1:{s.http.server_port}/"; threading.Thread(target=s.http.serve_forever,daemon=True).start()
    def state(s): return {"orders":s.orders,"customers":[dict(zip(("name","city"),c)) for c in CUSTOMERS],"items":ITEMS,"expenses":s.expenses,"bug":s.bug,"look":s.look}
    def act(s,what,b):
        with s.lock:
            s.log.append([what,b])
            if what=="order":
                if not b["customer"]: return {"error":"Choose a customer."}
                if b["item"] not in ITEMS: return {"error":"Choose an item."}
                if not str(b["quantity"]).strip().isdigit() or not 0<int(b["quantity"])<1000: return {"error":"The quantity must be a whole number from 1 to 999."}
                try: d=datetime.date.fromisoformat(b["delivery"].strip())
                except ValueError: return {"error":"The delivery date must look like 2027-01-31."}
                o={"id":f"O-{2101+len(s.orders)+sum(x[0]=='delete' for x in s.log)}","customer":b["customer"],"item":b["item"],"quantity":int(b["quantity"]),"delivery":str(d-datetime.timedelta(s.bug=="date")),"note":"" if s.bug=="lost" else b["note"].strip(),"express":b["express"],"status":"Open"}; o["total"]=total(o,s.bug); s.orders.append(o); return {"id":o["id"]}
            if what=="status": next(o for o in s.orders if o["id"]==b["id"])["status"]=b["status"]; return {}
            if what=="delete": s.orders=[o for o in s.orders if o["id"]!=b["id"]]; return {}
            if what=="expense":
                try: a=round(float(str(b["amount"]).replace(",",".")),2); assert 0<a<100000
                except (ValueError,AssertionError): return {"error":"The amount must be a number above 0."}
                if not b["what"].strip(): return {"error":"Say what the expense was for."}
                s.expenses.append({"what":b["what"].strip(),"amount":a,"category":b["category"],"state":"Needs approval" if a>500 and s.bug!="limit" else "Accepted"}); return {}
            return {"error":"unknown"}
    def close(s): s.http.shutdown(); s.http.server_close()
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("--port",type=int,default=0); a.add_argument("--bug"); a.add_argument("--look",type=int,default=1); a=a.parse_args(); o=Office(a.bug,a.port,a.look); print(o.url,flush=True); threading.Event().wait()
