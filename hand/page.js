// Reads a web page from inside and says the same things in the same form as bench/ax_reader.py does through the accessibility interface,
// so that everything above it, and what has been learned, is the same for both. Lives in a world of its own: the page cannot see it.
(()=>{
const flat=t=>String(t??"").replace(/\s+/g," ").trim(), strip=t=>flat(t).replace(/^[*＊:： ]+|[*＊:： ]+$/g,"");
const OK=new Set(["push button","toggle button","check box","radio button","combo box","menu","menu item","page tab","entry","list item","column header","link","spin button","switch","text","tree item","paragraph","heading","password text"]);
const ROLE={button:"push button",link:"link",checkbox:"check box",radio:"radio button",switch:"switch",combobox:"combo box",textbox:"entry",searchbox:"entry",spinbutton:"spin button",tab:"page tab",menuitem:"menu item",menuitemcheckbox:"menu item",menuitemradio:"menu item",menu:"menu",option:"list item",listitem:"list item",treeitem:"tree item",heading:"heading",dialog:"dialog",alertdialog:"dialog",alert:"alert",table:"table",grid:"table",treegrid:"table",row:"table row",cell:"table cell",gridcell:"table cell",columnheader:"column header",listbox:"list box",paragraph:"paragraph",presentation:"",none:""};
const TAG={BUTTON:"push button",SUMMARY:"push button",TEXTAREA:"entry",SELECT:"combo box",OPTION:"list item",LI:"list item",P:"paragraph",H1:"heading",H2:"heading",H3:"heading",H4:"heading",H5:"heading",H6:"heading",TABLE:"table",TR:"table row",TD:"table cell",TH:"column header",LABEL:"label",DIALOG:"dialog"};
const INPUT={checkbox:"check box",radio:"radio button",password:"password text",number:"spin button",button:"push button",submit:"push button",reset:"push button",image:"push button",file:"push button",range:"slider",hidden:"",color:"color"};
const FIELD=new Set(["entry","text","combo box","spin button","password text"]), TICK=new Set(["check box","radio button","switch"]), PUSH=new Set(["push button","toggle button"]);
let OBJ=[],SEEN=[];
const win=e=>e.ownerDocument.defaultView, tag=e=>e.tagName.toUpperCase();
function role(e){
  const a=(e.getAttribute("role")||"").trim().split(/\s+/)[0], t=tag(e);
  if(a&&a in ROLE&&!(t==="INPUT"&&["password","hidden"].includes(e.type))){ const r=ROLE[a]; return r==="push button"&&e.hasAttribute("aria-pressed")?"toggle button":r; }
  if(t==="A"||t==="AREA") return e.hasAttribute("href")||style(e).cursor==="pointer"?"link":"";
  if(t==="INPUT") return e.type in INPUT?INPUT[e.type]:e.hasAttribute("list")?"combo box":"entry";
  if(t==="SELECT"&&(e.multiple||e.size>1)) return "list box";
  if(t==="BUTTON"&&e.hasAttribute("aria-pressed")) return "toggle button";
  if(t in TAG) return TAG[t];
  return e.isContentEditable&&!(e.parentElement&&e.parentElement.isContentEditable)?"entry":"";
}
function shift(w){ let x=0,y=0; while(w!==top&&w.frameElement){ const f=w.frameElement,r=f.getBoundingClientRect(); x+=r.left+f.clientLeft; y+=r.top+f.clientTop; w=w.parent; } return [x,y]; }
function rect(e){
  let r;
  if(e.nodeType===3){ const g=e.ownerDocument.createRange(); g.selectNodeContents(e); r=g.getBoundingClientRect(); }
  else{ r=e.getBoundingClientRect(); if((r.width<4||r.height<4)&&e.labels&&e.labels[0]&&["checkbox","radio"].includes(e.type)) r=e.labels[0].getBoundingClientRect(); }   // a box drawn by the page over a hidden one
  const [x,y]=shift(win(e)); return {x:r.left+x,y:r.top+y,width:r.width,height:r.height};
}
const parent=n=>n.parentElement||(n.getRootNode()instanceof ShadowRoot?n.getRootNode().host:null)||(n.ownerDocument.defaultView!==top?n.ownerDocument.defaultView.frameElement:null);
const style=e=>win(e).getComputedStyle(e);
function here(n,r){          // whether some of it can be seen: in the window and not cut off by what it lies in
  let l=Math.max(0,r.x),t=Math.max(0,r.y),R=Math.min(innerWidth,r.x+r.width),b=Math.min(innerHeight,r.y+r.height);
  if(R<=l||b<=t) return false;
  let fixed=n.nodeType===1&&style(n).position==="fixed";
  for(let p=parent(n);p;p=parent(p)){
    const c=style(p);
    if(!fixed&&(c.overflowX!=="visible"||c.overflowY!=="visible")&&p!==p.ownerDocument.body&&p!==p.ownerDocument.documentElement){ const q=rect(p); if(c.overflowX!=="visible"){l=Math.max(l,q.x);R=Math.min(R,q.x+q.width);} if(c.overflowY!=="visible"){t=Math.max(t,q.y);b=Math.min(b,q.y+q.height);} if(R<=l||b<=t) return false; }
    if(c.position==="fixed") fixed=true;
    if(tag(p)==="IFRAME") fixed=false;
  }
  return true;
}
function gone(e){ const c=style(e); return c.display==="none"||e.getAttribute("aria-hidden")==="true"||e.hasAttribute("inert"); }
const unseen=e=>style(e).visibility!=="visible";
function kids(e){
  if(tag(e)==="IFRAME"||tag(e)==="FRAME"){ try{ const d=e.contentDocument; return d&&d.body?[d.body]:[]; }catch{ return []; } }
  if(e.shadowRoot) return [...e.shadowRoot.childNodes];
  if(tag(e)==="SLOT"){ const a=e.assignedNodes(); if(a.length) return a; }
  return ["SCRIPT","STYLE","NOSCRIPT","TEMPLATE","SVG","CANVAS","VIDEO","AUDIO","OBJECT","TEXTAREA"].includes(tag(e))?[]:[...e.childNodes];
}
const quoted=(e,w)=>{ const c=win(e).getComputedStyle(e,w).content, m=/^"((?:[^"\\]|\\.)*)"$/.exec(c); return m?flat(m[1].replace(/\\(.)/g,"$1")):""; };          // the star of a required field is often drawn this way
function inner(e,d=0){          // the text inside, as a name
  if(d>12) return "";
  let o=quoted(e,"::before");
  for(const c of kids(e)){
    if(c.nodeType===3){ o+=c.data; continue; }
    if(c.nodeType!==1||gone(c)||unseen(c)&&!c.children.length) continue;
    const a=c.getAttribute("aria-label"); const v=a?flat(a):tag(c)==="IMG"?c.alt:["INPUT","SELECT","TEXTAREA"].includes(tag(c))?"":inner(c,d+1);
    o+=/^inline/.test(style(c).display)?v:" "+v+" ";
  }
  return o+quoted(e,"::after");
}
const ids=(e,a)=>(e.getAttribute(a)||"").split(/\s+/).filter(Boolean).map(i=>e.getRootNode().getElementById?.(i)).filter(Boolean);
const labels=e=>{ const a=ids(e,"aria-labelledby"); return a.length?a:e.labels?[...e.labels]:[]; };
const CONTENT=new Set(["push button","toggle button","link","page tab","menu item","list item","tree item","heading","column header","table cell","cell","check box","radio button","switch"]);
function name(e,r=role(e)){
  let v=flat(ids(e,"aria-labelledby").map(x=>x.getAttribute("aria-label")||inner(x)).join(" ")); if(v) return v;
  if((v=flat(e.getAttribute("aria-label")))) return v;
  if(e.labels&&(v=flat([...e.labels].map(x=>inner(x)).join(" ")))) return v;
  if(tag(e)==="INPUT"&&["button","submit","reset"].includes(e.type)) return flat(e.value)||{submit:"Submit",reset:"Reset"}[e.type]||"";
  if(tag(e)==="INPUT"&&e.type==="image") return flat(e.alt);
  if(tag(e)==="OPTION") return flat(e.label);
  if(CONTENT.has(r)&&!(tag(e)==="LI"&&!e.hasAttribute("role"))&&(v=flat(inner(e)))) return v;
  return flat(e.getAttribute("title"))||flat(e.getAttribute("placeholder"))||flat(e.getAttribute("aria-placeholder"));
}
const tied=e=>labels(e).some(x=>flat(inner(x))||x.getAttribute("aria-label"));
const active=e=>{ let a=top.document.activeElement; while(a){ if(a===e) return true; if(a.shadowRoot&&a.shadowRoot.activeElement) a=a.shadowRoot.activeElement; else if(tag(a)==="IFRAME"){ try{a=a.contentDocument.activeElement;}catch{return false;} } else return a.contains(e)&&a.isContentEditable; } return false; };
const off=e=>!!e.disabled||e.matches(":disabled")||e.getAttribute("aria-disabled")==="true", ticked=e=>"checked"in e?!!e.checked:e.getAttribute("aria-checked")==="true";
const words=e=>"value"in e&&tag(e)!=="LI"&&tag(e)!=="BUTTON"?String(e.value):e.isContentEditable?e.innerText.replace(/\n$/,""):"";
function texts(e,out,skip,d=0){
  for(const c of kids(e).slice(0,60)){
    if(c===skip) continue;
    if(c.nodeType===3){ const v=flat(c.data); if(v) out.push([v,e]); continue; }
    if(c.nodeType!==1||gone(c)||unseen(c)||["list box","table"].includes(role(c))) continue;
    if(d<6) texts(c,out,skip,d+1);
  }
  return out;
}
function picked(e){          // what a drop-down shows that is drawn by the page: the chosen item stands next to its input, and so does the hint while nothing is chosen
  let p=e;
  for(let i=0;i<4;i++){
    const q=parent(p); if(!q||rect(q).height>90) return ""; p=q;
    const T=texts(p,[],e); if(T.length) return T.filter(([v,x])=>x!==p&&!/placeholder/i.test(x.className?.baseVal??x.className??"")).map(x=>x[0]).join(", ");
  }
  return "";
}
function shown(e){ return tag(e)==="SELECT"?flat(e.selectedOptions[0]?.label):words(e)||(role(e)==="combo box"?tag(e)==="INPUT"?picked(e):flat(texts(e,[]).map(x=>x[0]).join(", ")):""); }
const near=(a,b)=>{ const v=b.y-(a.y+a.height)+6,h=b.x-(a.x+a.width)+4; return v>=0&&v<=40&&b.x-60<=a.x&&a.x<=b.x+Math.max(b.width,30)||h>=0&&h<=160&&Math.abs(a.y+a.height/2-b.y-b.height/2)<=Math.max(14,b.height/2); };
const focusable=e=>(e.tabIndex>=0||e.isContentEditable)&&!e.disabled;
function holds(e,d=0){ return kids(e).slice(0,8).some(c=>c.nodeType===1&&!gone(c)&&(tag(c)!=="LABEL"&&focusable(c)||d<6&&holds(c,d+1))); }
function look(W,H){
  const t0=performance.now(),out=[],web=[],low=[],held=[],say=[],tabs=[],btn=[],lab=[null,null],O=[]; let n=0,cut=false;
  const st=()=>({cap:"",head:[],row:0,fresh:false});
  function title(e,r){
    const nm=name(e,r);
    if(TICK.has(r)&&nm) return nm;
    if(tied(e)){ lab[0]=null; return strip(nm)||nm; }
    const b=rect(e),T=tabs[tabs.length-1];
    if(T&&T.row){ const c=b.x+b.width/2,h=T.head.find(([x,y,v])=>x<=c&&c<=y&&v); if(h) return [T.cap,String(T.row),h[2]].filter(Boolean).join(" "); }
    for(const l of [lab[0],nm?null:lab[1]]) if(l&&near(l[1],b)) return l[0];
    return nm;
  }
  function ahead(e,r,v){
    const T=tabs[tabs.length-1];
    if(r==="label"){ const w=strip(texts(e,[]).map(x=>x[0]).join("")); if(w) lab[0]=[w,rect(e)]; }
    else if(r==="static"){ const w=strip(v); if(w) lab[1]=[w,rect(e)]; }
    else if(r==="table"){ const b=rect(e),l=lab.find(l=>l&&near(l[1],b)); tabs.push({...st(),cap:l?l[0]:""}); }
    else if(r==="table row"&&T) T.fresh=true;
    else if(r==="table cell"&&T&&T.fresh){ T.row++; T.fresh=false; }
    else if(r==="column header"&&T){ const b=rect(e); T.head.push([b.x,b.x+b.width,strip(name(e,r))]); }
    else if((r==="push button"||r==="toggle button"||r==="link")&&(v=name(e,r))) btn.push([r,v,T&&T.row?`${T.cap} ${T.row}`.trim():lab[0]?lab[0][0]:""]);
  }
  function add(e,r,b,mine,pop,more){
    const nm=mine?held[held.length-1][1]:name(e,r); let k={};
    if(FIELD.has(r)&&r!=="password text") k={text:(mine?String(held[held.length-1][2]):shown(e)).slice(0,60)};
    if(r==="password text") k={text:"•".repeat(words(e).length)};
    if(b.width<=3||b.height<=3||!(nm||"text"in k||PUSH.has(r))) return;
    const foc=active(e),sel=e.getAttribute("aria-selected")==="true"||foc&&!(r==="cell"||r==="list item");
    out.push({role:r,name:nm,box:[b.x,b.y,b.x+b.width,b.y+b.height].map(Math.round),on:TICK.has(r)?ticked(e):e.getAttribute("aria-pressed")==="true",sel,off:off(e),foc,...(e.readOnly?{ro:true}:{}),act:null,active:true,k:O.length,pop,web:true,...(mine?{f:held.length-1}:btn.length&&(PUSH.has(r)||r==="link")?{b:btn.length-1}:{}),...k,...more}); O.push(e);
  }
  function walk(c,d,box,pop){
    if(++n>9000||d>120||performance.now()-t0>1500){ cut=cut||n>9000||performance.now()-t0>1500; return; }
    if(c.nodeType===3){
      const v=flat(c.data); if(!v||unseen(c.parentElement)) return;
      const h=here(c,rect(c)); if(web.length<600) web.push([v.slice(0,4000),h]); ahead(c,"static",v); if(box&&h&&say.length<5&&!say.includes(v)) say.push(v.slice(0,200)); return;
    }
    if(c.nodeType!==1||gone(c)) return;
    const r=role(c),b=rect(c),h=here(c,b)&&!unseen(c),i=held.length;
    for(const w of ["::before"]) { const v=quoted(c,w); if(v&&!unseen(c)&&web.length<600) web.push([v,h]); }
    if(r==="label"&&c.control&&TICK.has(role(c.control))){ for(const x of c.querySelectorAll("input")) walk(x,d+1,box,pop); return; }          // its words are the name of the box already
    if(!unseen(c)){
      ahead(c,r);
      if(FIELD.has(r)&&(r!=="text"||focusable(c))||TICK.has(r)){
        const v=TICK.has(r)?ticked(c):r==="password text"?"•".repeat(words(c).length):shown(c).slice(0,300), t=title(c,r), w=name(c,r);
        held.push([r,t,v,tag(c)==="SELECT"?[...c.options].map(x=>flat(x.label)).filter(Boolean).slice(0,60):[],off(c)&&!c.readOnly,w!==t?w:""]);
      }
    }
    const mine=held.length>i,opens=r==="dialog"||r==="alert"||c.getAttribute("aria-modal")==="true";
    if(opens&&h){ box=pop=true; const v=name(c,"dialog"); if(v&&!say.includes(v)) say.push(v); }
    if(!unseen(c)){
      if(!h){
        if(mine&&r!=="password text"||PUSH.has(r)) add(c,r,b,mine,pop,{far:b.y>=H-4?"further down":b.y+b.height<4?"further up":"to the side"});
        else if(OK.has(r)&&!["menu item","paragraph"].includes(r)&&b.y>=H-4&&low.length<14){ const v=name(c,r); if(v) low.push([r,v.slice(0,50),r==="link"?btn.length-1:null]); }
      }
      else if(r==="table cell"){ if(!holds(c)) add(c,"cell",b,mine,pop); }
      else if(OK.has(r)) add(c,r,b,mine,pop);
    }
    if(PUSH.has(r)||TICK.has(r)){}          // what is inside is its name
    else if(r!=="combo box"||c.getAttribute("aria-expanded")==="true"&&tag(c)!=="SELECT"){ const inbox=box&&!PUSH.has(r); for(const x of kids(c).slice(0,1500)) walk(x,d+1,inbox,pop); }
    if(r==="table") tabs.pop();
    const v=quoted(c,"::after"); if(v&&!unseen(c)&&web.length<600) web.push([v,h]);
  }
  if(document.body) walk(document.body,0,false,false);
  const of={}; for(const [a,b,c] of btn) (of[a+"|"+b]??=new Set()).add(c);
  const full=(i,v)=>i!=null&&btn[i]&&btn[i][2]&&btn[i][1]===flat(v)&&of[btn[i][0]+"|"+btn[i][1]].size>1?`${v} (${btn[i][2]})`:v;
  for(const x of out) if("b"in x){ x.name=full(x.b,x.name); delete x.b; }
  return [O,{apps:[["browser","page"]],items:out,doc:[],page:{},more:{title:flat(document.title).slice(0,80)},say,boxes:[],web,low:low.map(([a,b,i])=>[a,full(i,b)]),form:held,nodes:n,cut,ms:performance.now()-t0}];
}
function at(x,y){ let d=document,e=null; for(let i=0;i<8;i++){ const h=d.elementFromPoint(x,y); if(!h) return e; e=h; if(h.shadowRoot&&h.shadowRoot.elementFromPoint(x,y)&&h.shadowRoot.elementFromPoint(x,y)!==h){ d=h.shadowRoot; continue; } if(tag(h)==="IFRAME"){ try{ const r=h.getBoundingClientRect(); x-=r.left+h.clientLeft; y-=r.top+h.clientTop; if(!(d=h.contentDocument)) return e; }catch{ return e; } } else return e; } return e; }
function clear(e){          // whether a click in its middle reaches it
  const r=rect(e),x=r.x+r.width/2,y=r.y+r.height/2; if(x<0||y<0||x>=innerWidth||y>=innerHeight) return [r,false];
  const h=at(x,y); if(!h) return [r,false];
  for(let a=h,i=0;a&&i<8;i++,a=parent(a)) if(a===e||(e.labels&&[...e.labels].includes(a))) return [r,true];
  for(let a=e,i=0;a&&i<8;i++){ if(a===h) return [r,true]; const p=parent(a); if(!p||p.children.length>2) break; a=p; }
  if(role(e)==="combo box"){          // what it was set to is drawn over it, inside the same frame
    let f=e; for(let i=0;i<2;i++){ f=parent(f); if(!f) break; const q=rect(f); if(q.height>r.height+14||q.width>r.width+80) break; if(f.contains(h)) return [r,true]; }
  }
  return [r,false];
}
function aim(k){
  const e=SEEN[k]; if(!e||!e.isConnected) return {ok:false}; let [r,ok]=clear(e);
  for(const [b,i] of ok?[]:[["center","nearest"],["center","center"],["end","center"],["start","center"]]){ e.scrollIntoView({block:b,inline:i,behavior:"instant"}); [r,ok]=clear(e); if(ok) break; }
  return {ok:true,box:[r.x,r.y,r.x+r.width,r.y+r.height].map(Math.round),clear:ok};
}
function now(k){ const e=SEEN[k]; if(!e||!e.isConnected) return {ok:false}; const r=role(e); return {ok:true,foc:active(e),v:TICK.has(r)?ticked(e):r==="password text"?"•".repeat(words(e).length):shown(e).slice(0,300)}; }
function where(t){
  const out=[]; let n=0;
  (function go(c,d){
    if(++n>9000||d>120) return;
    if(c.nodeType===3){
      if(flat(c.data)!==t||unseen(c.parentElement)) return; const r=rect(c); if(r.width<=1||r.height<=1||!here(c,r)) return;
      let p=c.parentElement,w=null; for(let i=0;p&&i<5&&!w;i++,p=parent(p)) if(p.onclick||style(p).cursor==="pointer"||["list item","menu item","push button","link","tree item","page tab"].includes(role(p))&&p.hasAttribute("role")||["A","BUTTON"].includes(tag(p))) w="click";
      out.push([[r.x,r.y,r.x+r.width,r.y+r.height].map(Math.round),w]); return;
    }
    if(c.nodeType!==1||gone(c)||["SELECT","OPTION"].includes(tag(c))) return; for(const x of kids(c)) go(x,d+1);
  })(document.body,0); return {at:out};
}
function pick(k,v){          // a list of the browser itself opens outside of the page, on some systems in a window of the system: set it from inside, as the page would notice it
  const e=SEEN[k],o=e&&[...e.options].find(x=>flat(x.label)===v); if(!o||o.disabled||off(e)) return {ok:false};
  e.focus(); if(e.value!==o.value||e.selectedIndex!==o.index){ Object.getOwnPropertyDescriptor(win(e).HTMLSelectElement.prototype,"selectedIndex").set.call(e,o.index); for(const n of ["input","change"]) e.dispatchEvent(new (win(e).Event)(n,{bubbles:true,composed:n==="input"})); } return {ok:true};
}
globalThis.aladdone=q=>{
  const [w,...a]=q.split(" "), rest=q.slice(w.length+1);
  if(w==="look"){ const [o,r]=look(+a[0],+a[1]); SEEN=o; return r; }
  if(w==="print"){ let v=location.href+"|"+(document.title||""),n=0; (function go(c){ if(++n>9000) return; if(c.nodeType===3){ v+=c.data; return; } if(c.nodeType!==1||gone(c)) return; if("value"in c&&!["LI","BUTTON"].includes(tag(c))) v+="="+(c.type==="password"?c.value.length:c.value)+(c.checked?"x":""); if(c.scrollTop) v+="^"+Math.round(c.scrollTop); for(const x of kids(c)) go(x); })(document.documentElement); let h=5381; for(let i=0;i<v.length;i++) h=(h*33^v.charCodeAt(i))|0; return h+"/"+v.length+"/"+Math.round(scrollY); }
  if(w==="aim") return aim(+a[0]); if(w==="now") return now(+a[0]); if(w==="where") return where(JSON.parse(rest)); if(w==="choose") return pick(+a[0],JSON.parse(rest.slice(a[0].length+1)));
  if(/^\d+$/.test(w)){ const [o,r]=look(+w,+a[0]); OBJ=o; return r; }
  if(w==="in"||w==="state") return {ok:OBJ[+a[0]]?.getAttribute?.("aria-selected")==="true",focus:!!OBJ[+a[0]]&&active(OBJ[+a[0]])};
  return {ok:false,focus:false,items:[],apps:[]};
};
})()
