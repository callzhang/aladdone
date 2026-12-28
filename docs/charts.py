"""Draws the charts of the README and of how-it-works.md from the files in results/: python docs/charts.py          needs only Python; light and dark, English and Chinese."""
import json, statistics as st
from pathlib import Path
HERE=Path(__file__).parent; OUT=HERE/"img"; OUT.mkdir(exist_ok=True)
read=lambda f:[json.loads(l) for l in (HERE.parent/"results"/f).open()]
INK={"light":dict(bg="#ffffff",ink="#191919",soft="#666666",grid="#e7e7e7",base="#c2c2c2",us="#257de0",them="#f47230",off="#9c9c9c"),"dark":dict(bg="#0d1117",ink="#efefef",soft="#9c9c9c",grid="#303030",base="#474747",us="#338ced",them="#e76624",off="#8a8a8a")}
FONT="system-ui,-apple-system,'Segoe UI','PingFang SC','Microsoft YaHei','Noto Sans CJK SC',sans-serif"
def text(x,y,t,c,size=13,anchor="start",bold=False): return f'<text x="{x:.1f}" y="{y:.1f}" fill="{c}" font-size="{size}" text-anchor="{anchor}"{" font-weight=\"600\"" if bold else ""}>{t}</text>'
def frame(w,h,c,title,sub,body): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}. {sub}" font-family="{FONT}"><rect width="{w}" height="{h}" rx="8" fill="{c["bg"]}"/>{text(24,34,title,c["ink"],18,bold=True)}{text(24,56,sub,c["soft"])}{"".join(body)}</svg>\n'
def lines(c,title,sub,series,top,ticks,xname,w=820,h=400,right=205):
    """series: (values, color, name, second line of the label)."""
    L,T,R,B=70,84,w-right,h-52; X=lambda i:L+14+(R-L-28)*i/9; Y=lambda v:B-(B-T)*v/top; b=[]
    for v,t in ticks: b+=[f'<line x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{c["base"] if not v else c["grid"]}"/>',text(L-10,Y(v)+4,t,c["soft"],12,"end")]
    b+=[text(X(i),B+20,str(i+1),c["soft"],12,"middle") for i in range(10)]+[text((L+R)/2,B+42,xname,c["soft"],12,"middle")]
    for V,col,name,more in series:
        b.append('<polyline fill="none" stroke="%s" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" points="%s"/>'%(col," ".join(f"{X(i):.1f},{Y(v):.1f}" for i,v in enumerate(V))))
        b+=[f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4.5" fill="{col}" stroke="{c["bg"]}" stroke-width="2"/>' for i,v in enumerate(V)]
        y=Y(V[-1]); b+=[text(R+4,y-2,name,c["ink"],14,bold=True)]+[text(R+4,y+16+16*i,t,c["soft"],12) for i,t in enumerate(more)]
    return frame(w,h,c,title,sub,b)
def bars(c,title,sub,groups,w=820):
    """groups: (name, [(label, value 0..1, text, color)])."""
    L,R=250,w-120; y=86; b=[]
    for name,B in groups:
        b.append(text(24,y+12,name,c["ink"],14,bold=True)); y+=26
        for lab,v,t,col in B:
            W=(R-L)*v; b+=[text(L-12,y+14,lab,c["soft"],13,"end")]+[f'<path d="M{L} {y}h{W-4 if W>4 else W:.1f}{"q4 0 4 4v12q0 4 -4 4" if W>4 else "v20"}H{L}z" fill="{col}"/>']*(v>0)+[text(L+W+10,y+15,t,c["ink"],13,bold=True)]; y+=26
        y+=14
    return frame(w,y+6,c,title,sub,b)
def flow(c,t):
    """The way of one job: known fields by the program, the rest by the model, everything read back."""
    def box(x,y,w,h,a,b="",line=None,fill=None): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill or c["bg"]}" stroke="{line or c["base"]}" stroke-width="1.5"/>'+text(x+w/2,y+h/2+(-3 if b else 5),a,c["ink"],14,"middle",True)+(text(x+w/2,y+h/2+15,b,c["soft"],12,"middle") if b else "")
    def go(d,x,y,way):          # the head lies at x,y
        w={"r":"-9 -5l9 5l-9 5","l":"9 -5l-9 5l9 5","d":"-5 -9l5 9l5 -9","u":"-5 9l5 -9l5 9"}[way]; return f'<path d="{d}" fill="none" stroke="{c["soft"]}" stroke-width="1.5"/><path d="M{x} {y}m{w}" fill="none" stroke="{c["soft"]}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>'
    b=[f'<rect x="252" y="72" width="592" height="256" rx="12" fill="{c["grid"]}" opacity=".35"/>',text(268,96,"Aladdone",c["soft"],13,bold=True),
       go("M174 157H276",276,157,"r"),text(213,149,t[0],c["soft"],12,"middle"),go("M406 145C430 145 430 120 460 120",460,120,"r"),text(424,117,t[1],c["soft"],12,"middle"),go("M406 169C430 169 430 200 460 200",460,200,"r"),text(424,209,t[2],c["soft"],12,"middle"),
       go("M620 120C650 120 650 145 676 145",676,145,"r"),go("M620 200C650 200 650 169 676 169",676,169,"r"),go("M750 122V46H99V122",99,122,"d"),text(424,38,t[3],c["soft"],12,"middle"),
       go("M99 192V292H440",440,292,"r"),text(110,284,t[4],c["soft"],12),go("M750 192V292H640",640,292,"l"),text(742,240,t[5],c["soft"],12,"end"),go("M470 266V246H341V192",341,192,"u"),
       box(24,122,150,70,*t[6]),box(276,122,130,70,*t[7]),box(460,92,160,56,*t[8],line=c["us"]),box(460,172,160,56,*t[9],line=c["them"]),box(676,122,150,70,*t[10]),box(440,266,200,50,*t[11])]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 868 344" width="868" height="344" role="img" aria-label="{t[12]}" font-family="{FONT}"><rect width="868" height="344" rx="8" fill="{c["bg"]}"/>{"".join(b)}</svg>\n'
FLOW={"en":("values","yes","no","evidence: what the page really holds","your corrections","right twice",("Your assistant","context, files"),("Field known?",),("Program","0 tokens"),("Vision model","new fields"),("Read back","and verify"),("Memory","per field, 3 text files"),"How a job runs: known fields are filled in by a program, new ones by a model; every value is read back; memory grows from successes and corrections"),
 "zh":("数据","会","不会","证据：页面上真实的内容","你的纠正","填对两次",("你的助手","背景、文件"),("这一栏学会了吗？",),("程序直接填","0 token"),("视觉模型","没学会的栏位"),("读回核对",),("记忆","按栏位存，三个文本文件"),"一次任务的流程：学会的栏位由程序填，没学会的由模型填，每个值都读回核对，记忆来自成功和纠正")}
def mean(R,arm,key="tokens"): return [st.mean(r[key] for r in R if r["arm"]==arm and r["n"]==n) for n in range(1,11)]
each=lambda R,arm:[sum(r["tokens"] for r in R if r["arm"]==arm and r["n"]==n)/sum(r["values"] for r in R if r["arm"]==arm and r["n"]==n) for n in range(1,11)]          # per value entered: the forms are not equally long
F=read("forms.jsonl"); P=read("forms_playwright.jsonl"); T=read("talk3.jsonl"); u1,p1=each(F,"memory"),each(P,"playwright"); us,off,them=mean(F,"memory"),mean(F,"fresh"),mean(P,"playwright"); K=lambda v:f"{v/1000:.1f}K" if v<1e5 else f"{v/1000:.0f}K"
at=lambda arm,N:[r["once"] for r in T if r["arm"]==arm and r["n"] in N]; share=lambda a,N:(sum(at(a,N))/len(at(a,N)),f"{sum(at(a,N))} / {len(at(a,N))}")
W={"en":dict(t1="Tokens per value filled in, first form = 100%",s1="The same kind of form ten times in a row, new data every time. Same local model, 3 series.",x="how many times the form has been filled in",
   p=[f"{K(p1[0])} → {K(p1[-1])} tokens per value"],a=[f"{K(u1[0])} → 0 tokens per value"],
   t2="Tokens per form, with and without memory",s2="Purchase form with 9 to 22 values, mean of 3 series",m="memory on",o="memory off",
   t3="Right at the first attempt, without a correction by the user",s3="The data have to be found in files, and one office rule is known only to the user. 3 series of 10 forms.",g=("Aladdone","Aladdone with its memory switched off"),l=("1st form","2nd to 10th form")),
 "zh":dict(t1="每填一个值用的 token，以第一张表为 100%",s1="同一种表单连填十次，每次数据都不同；同一个本地模型，三组",x="第几次填这种表单",
   p=[f"每个值 {K(p1[0])} → {K(p1[-1])} token"],a=[f"每个值 {K(u1[0])} → 0 token"],
   t2="每张表用的 token：有记忆和没有记忆",s2="采购申请表，9 到 22 个值，三组平均",m="有记忆",o="关掉记忆",
   t3="一次填对、不需要用户纠正的比例",s3="数据要自己从文件里找，还有一条公司规矩只有用户知道；三组，每组 10 张",g=("Aladdone","Aladdone，关掉记忆"),l=("第 1 张","第 2 到 10 张"))}
if __name__=="__main__":
    for l,t in W.items():
        for m,c in INK.items():
            A,B=[100*v/u1[0] for v in u1],[100*v/p1[0] for v in p1]; top=max(125,max(A+B)*1.05); e=f"-{l}-{m}.svg"
            (OUT/("flow"+e)).write_text(flow(c,FLOW[l]))
            (OUT/("curve"+e)).write_text(lines(c,t["t1"],t["s1"],[(B,c["them"],"Playwright MCP",t["p"]),(A,c["us"],"Aladdone",t["a"])],top,[(v,f"{v}%") for v in range(0,int(top)+1,25)],t["x"]))
            (OUT/("memory"+e)).write_text(lines(c,t["t2"],t["s2"],[(off,c["off"],t["o"],[]),(us,c["us"],t["m"],[])],36000,[(v,f"{v//1000}K" if v else "0") for v in range(0,36001,10000)],t["x"],right=130))
            (OUT/("firsttry"+e)).write_text(bars(c,t["t3"],t["s3"],[(g,[(t["l"][i],*share(a,N),col) for i,N in enumerate(((1,),range(2,11)))]) for g,a,col in zip(t["g"],("memory","fresh"),(c["us"],c["off"]))]))
    print("Aladdone",[round(v) for v in us],"\nmemory off",[round(v) for v in off],"\nPlaywright MCP",[round(v) for v in them],"\nper value:",[round(v) for v in u1],[round(v) for v in p1],"\nall ten:",round(sum(us)),round(sum(off)),round(sum(them)),"\nright:",{a:f"{sum(r['ok'] for r in R)}/{len(R)}" for a,R in (("memory",[r for r in F if r["arm"]=="memory"]),("off",[r for r in F if r["arm"]=="fresh"]),("playwright",P))})
