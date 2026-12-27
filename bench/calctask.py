"""Whole tasks in real LibreOffice Calc through the live loop; judged from the saved file. usage: calctask.py [--per 8] [--secs 240] [--modes ...]"""
import argparse, json, random, re, time, xml.etree.ElementTree as E
from pathlib import Path
import delta
from delta import DeltaLoop, CALLS, BAD, Quiet
from realdesk import RealDesk, APPS, rows
N={"t":"{urn:oasis:names:tc:opendocument:xmlns:table:1.0}","x":"{urn:oasis:names:tc:opendocument:xmlns:text:1.0}","s":"{urn:oasis:names:tc:opendocument:xmlns:style:1.0}","f":"{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}"}
def read(p):
    """{(row, column): (text, centred)} of the saved flat ODF file"""
    r=E.parse(p).getroot(); mid={s.get(N["s"]+"name") for s in r.iter(N["s"]+"style") if any(q.get(N["f"]+"text-align")=="center" for q in s.iter(N["s"]+"paragraph-properties"))}; D={}; i=0
    for row in r.iter(N["t"]+"table-row"):
        k=int(row.get(N["t"]+"number-rows-repeated","1")); j=0
        for c in row:
            m=int(c.get(N["t"]+"number-columns-repeated","1")); t="".join("".join(x.itertext()) for x in c.iter(N["x"]+"p")); a=c.get(N["t"]+"style-name") in mid
            if (t or a) and k<100 and m<100:
                for y in range(k):
                    for z in range(m): D[i+y,j+z]=(t,a)
            j+=m
        i+=k
    return D
def save(d):
    p=Path(d.tmp)/"orders.fods"; m=p.stat().st_mtime_ns; d.key("Escape"); d.key("Escape"); d.key("ctrl+s"); t=time.time()
    while p.stat().st_mtime_ns==m and time.time()-t<3: time.sleep(.05)
    time.sleep(.25); return p.stat().st_mtime_ns!=m,read(p)
def fresh(): d=RealDesk(APPS["calc"][0],1280,720,APPS["calc"][1]); d.settle(limit=20); return d
def main():
    a=argparse.ArgumentParser(); a.add_argument("--per",type=int,default=8); a.add_argument("--secs",type=float,default=240); a.add_argument("--modes",default="full,native,up,delta2,delta2up"); a=a.parse_args()
    M=a.modes.split(","); R=rows(); g=random.Random(); q=Quiet(); out=open(Path(__file__).parent.parent/"results/calctask.jsonl","a",buffering=1); t0=time.time(); d=fresh(); plan=[(m,k) for _ in range(a.per) for k in ("status","amount","centre") for m in M]; before=read(Path(d.tmp)/"orders.fods"); n=0
    blocks=[plan[i:i+len(M)] for i in range(0,len(plan),len(M))]; plan=[x for b in blocks for x in g.sample(b,len(b))]
    try:
        for m,k in plan:
            if time.time()-t0>a.secs: break
            r=g.choice([r for r in range(1,25) if not before.get((r,0),("",0))[1]] or [1]); o=before[r,0][0]
            if k=="status": c,v=6,g.choice(["Shipped","Returned","Pending"]); task=f"In this spreadsheet, change the status of order {o} to {v}. If it already says {v}, there is nothing left to do."
            elif k=="amount": c,v=4,f"{g.randrange(100,999)}.{g.randrange(10,99)}"; task=f"In this spreadsheet, change the amount of order {o} to {v}. If it already says {v}, there is nothing left to do."
            else: c,v=0,None; task=f'In this spreadsheet, centre the cell {o} with the "Align Center" toolbar button. If its text is already centred, there is nothing left to do.'
            want={**before,(r,c):(v or before[r,c][0],True if v is None else before.get((r,c),("",False))[1])}
            d.key("ctrl+Home"); time.sleep(.4); CALLS.clear(); BAD.clear(); DeltaLoop.NONCE=g.randrange(256); L=DeltaLoop(d,m,task); L.history=[]; s=time.time(); last=s; idle=0; L.until=s+20
            while idle<2 and len(CALLS)<12 and time.time()<L.until:
                x=L.acts; L.step(); idle=0 if L.acts>x else idle+1; last=time.time() if L.acts>x else last
            e=time.time(); saved,after=save(d); wrong=sum(after.get(z)!=want.get(z) for z in {*after,*want}-{(r,c)}); ok=after.get((r,c))==want[r,c]; cs=list(CALLS)
            out.write(json.dumps({"mode":m,"kind":k,"task":task,"ok":ok,"collateral":wrong,"saved":saved,"secs":last-s,"total_s":e-s,"others":q.others(s,e),"looks":sum(bool(re.match(r"\s*i\b",x[1])) for x in L.shown),"replies":[x[1][:80] for x in L.shown],"calls":[{z:x[z] for z in ("total","tokens","out","crop","base")} for x in cs]})+"\n"); L.shown.clear(); n+=1; before=after
            if wrong or not saved: d.close(); d=fresh(); before=read(Path(d.tmp)/"orders.fods")      # a damaged sheet must not affect the next task
    finally: d.close()
    print(n,"tasks in",round(time.time()-t0),"s")
if __name__=="__main__": main()
