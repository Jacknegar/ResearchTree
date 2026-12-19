"use strict";
(() => {
const $ = id => document.getElementById(id);
const t = ___MESSAGES___;
const data = JSON.parse($("research-data").textContent);
const {model, overview: info, handoff, delta} = data;
const byId = new Map(model.nodes.map(n => [n.id,n]));
const nodes = info.order.map(id => byId.get(id));
const children = new Map(nodes.map(n => [n.id, []]));

const warnings = new Set(model.warnings.map(w => w.split(" · ")[0]));
const pending = new Set(handoff?.pending || []);
const source=handoff?.has_checkpoint?handoff:delta;
const changeRows=new Map(), via=new Map(Object.entries(source.via||{}));
if(!source.initial){
  for(const kind of ["changed","added"])for(const row of source[kind]){
    const id=typeof row==="string"?row:row.id;
    changeRows.set(id,{kind,...(typeof row==="string"?source.details?.[id]:row)});
  }
}
const changesCount=changeRows.size+(source.initial?0:source.removed.length);
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const mobile = matchMedia("(max-width: 760px)");
const icons = {
  rotate:"M4 4v16h15m-5-5 5 5-5 3M1 9l3-5 4 5M10 5h9v7h-9Z",
  map:"M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16",
  plus:"M5 12h14M12 5v14",minus:"M5 12h14",
  locate:"M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 1v6m0 10v6M1 12h6m10 0h6",
  next:"M7 10l5 5 5-5",prev:"M7 14l5-5 5 5",close:"M6 6l12 12M6 18 18 6",
};
function el(tag, text, cls) {
  const item=document.createElement(tag);
  if (cls) item.className=cls;
  if (text!=null) item.textContent=text;
  return item;
}
function svg(tag, attrs) {
  const item=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for(const [key,value] of Object.entries(attrs)) item.setAttribute(key,value);
  return item;
}
function icon(key) {
  const s=svg("svg",{class:"icon",viewBox:"0 0 24 24","aria-hidden":"true"});
  s.append(svg("path",{d:icons[key]})); return s;
}
function button(text, action, cls) {
  const b=el("button",text,cls); b.type="button"; b.onclick=action; return b;
}
function shorten(value,max=100) {
  const line=String(value || "").replace(/\s+/g," ").trim();
  return line.length>max?line.slice(0,max)+"…":line;
}
function store(key,value) {
  try { if(value===undefined) return localStorage.getItem("yanji-"+key);
    localStorage.setItem("yanji-"+key,value); } catch {}
}
function badge(text, tone="muted") {return el("span",text,"badge tag "+tone+" "+({green:"repo",blue:"paper",red:"critique",amber:"blog",purple:"bench"}[tone]||""));}
const statusTone={completed:"green",running:"blue",blocked:"amber",failed:"red"};
const outcomeTone={supported:"green",negative:"amber",mixed:"purple",inconclusive:"amber"};
const label = n => n.outcome==="unassessed"?t[n.status]:t[n.outcome];
const tone = n => n.outcome==="unassessed"?statusTone[n.status]||"muted":outcomeTone[n.outcome];
const heading = n => n.origin==="git"?n.revision.slice(0,8):n.stage;
const filter=$("filter"), input=$("search"), viewport=$("viewport"), feed=$("feed");
const board=document.querySelector(".board"), views=document.querySelectorAll("[data-view]");
let current=byId.get(location.hash.slice(1))||byId.get(info.focus), pathRoot=null;
let mode=location.hash==="#/atlas"||!location.hash?"list":"tree", zoom=null, scale=1, layout=null, priorFocus, timer, listLimit=100;
const graphNodes = new Map(), wires=new Map();
let highlighted=null;
let orientation=null, horizontal=false, selectedStage="";
let tour=null;
const statuses=["running","blocked","failed","completed","planned","paused","unreviewed"];
const outcomes=["negative","mixed","supported","inconclusive","unassessed"];
const searchIndex=new Map();
for(const n of nodes) {
  for(const p of n.parents) children.get(p.id).push({id:n.id,kind:p.kind});
  searchIndex.set(n.id,[n.id,n.title,n.stage,n.revision,n.observation,n.decision,n.reason,n.issue,n.question,n.lesson,n.original,
    ...n.metrics.flatMap(m=>[m.name,m.value,m.scope,m.protocol]),...n.sources.map(s=>s.ref)].join(" ").toLowerCase());
}
for(const item of document.querySelectorAll("[data-t]")) item.textContent=t[item.dataset.t];
if(changesCount)document.querySelector('[data-view="changes"]').append(el("span",changesCount,"bubble"));
for(const item of document.querySelectorAll("[data-icon]")) item.prepend(icon(item.dataset.icon));
for(const item of document.querySelectorAll("[data-label]")) {
  item.title=t[item.dataset.label];item.setAttribute("aria-label",item.title);
}
document.title=model.title+" · "+t.brand;
const gitOnly=model.git_limit!=null&&nodes.every(n=>n.origin==="git");
const focus=byId.get(info.focus);
const focusLabel=info.focus_source==="suggested"?t.suggested:"★ "+t.focus;
const {entries=[]}=model.landscape||{};
const {gates=[],ladder=[],phases=[],scenarios=[]}=model.governance||{};
let pageOne=entries.length?"field":"list", active=[], selectedEntry, relation;
if(mode==="list")mode=pageOne;
const groups=new Map();
const stageOf=n=>n.stage||t.other;
for(const n of nodes){
  const stage=stageOf(n);
  if(!groups.has(stage))groups.set(stage,[]);
  groups.get(stage).push(n);
}
const stages=[...groups.keys()];
const stageIds=new Map(stages.map((stage,i)=>[stage,i]));
const stageNumber=key=>stageIds.get(key);
const seq=i=>i<20?String.fromCodePoint(0x2460+i):String(i+1)+".";
const paint=i=>"var(--c"+(i%7+1)+")";
const countLabel=(label,value)=>label+" "+value;
$("time").textContent=shorten(model.title,24)+" · "+data.generated_at.slice(0,10);
$("time").title=data.generated_at+" "+(data.timezone||"");
$("focusName").textContent=focus?focusLabel+" · "+focus.title:t.summary;
$("focusCard").disabled=!focus;
$("focusCard").onclick=()=>{viewOnTree(focus);if(mobile.matches)sheet(true);};
$("summary").textContent=shorten(info.summary,90);
$("summary").title=info.summary;
$("next").textContent=info.next?t.next+" · "+shorten(info.next,135):"";
$("next").title=info.next;
$("next").hidden=!info.next;
const statGroups=[
  [t.negative,info.negative,...(info.failed.length?[t.failed,info.failed]:[t.forks,info.forks])],
  [t.openWork,nodes.filter(n=>["running","planned","blocked"].includes(n.status)).map(n=>n.id),t.revisions,info.revisions],
  [focusLabel,focus?[focus.id]:[],t.summary,[]]
];
for(const [i,[primary,keys,alternate,fallback]] of statGroups.entries()){
  const ids=keys.length?keys:fallback,name=keys.length?primary:alternate;
  const n=byId.get(ids.find(id=>id!==info.focus)||ids.at(-1)),card=button("",()=>{choose(n,true);},"prop p"+(i+1));
  const title=el("span",null,"pt");
  title.append(el("span","P"+(i+1)+" · "+name),el("span",i===2?"":ids.length));
  const note=i===2?[info.summary,info.next].filter(Boolean).join(" · "):
    n?(n.title+" · "+(n.observation||n.decision||label(n))):t.noMatch;
  card.disabled=!n;card.title=note;
  card.append(title,el("span",shorten(note,50),"prop-text"));
  $("indexFacts").append(card);
}
const stageFacts=[...$("indexFacts").children];
function header(tree){
  if(mode==="field"){fieldHeader();return;}
  $("indexFacts").replaceChildren(...stageFacts);
  $("project").textContent=model.title+" · "+(tree?t.treeTitle:t.overviewTitle);
  const counts=[t.stage+" "+stages.length,t.nodes+" "+nodes.length,
    ...(!gitOnly?[t.completed+" "+info.completed+"/"+nodes.length]:[]),t.evidence+" "+info.evidence];
  $("sub").replaceChildren(el("strong",counts.join(" · ")),
    "　"+[t.forks+" "+info.forks.length,t.joins+" "+info.joins.length,t.revisions+" "+info.revisions.length].join(" · "));
  if(model.question)$("sub").append(el("br"),el("em",model.question));
  $("indexFacts").hidden=tree;
  $("focusCard").hidden=!tree;
  $("inspectorTitle").textContent=tree?t.phaseDetail:t.inspector;
}
input.placeholder=t.search;
for(const key of ["all",...statuses,...outcomes,"forks","joins","revisions","review","evidence"]){
  filter.add(new Option(t[key],key));
}
if (model.warnings.length || info.boundary) {
  const w=$("warnings"); w.hidden=false;
  w.firstElementChild.textContent=t.review+" · "+(model.warnings.length+info.boundary);
  if (info.boundary) w.lastElementChild.append(el("p",t.incomplete+" · "+info.boundary));
  for (const msg of model.warnings) w.lastElementChild.append(el("p",msg));
}
document.documentElement.dataset.theme=store("theme")==="dark"?"dark":"light";
$("theme").onclick=()=>{
  const root=document.documentElement;
  const dark=root.dataset.theme==="dark";
  root.dataset.theme=dark?"light":"dark";store("theme",root.dataset.theme);
};
function section(article,title,cls="") {
  const b=el("section",null,"block "+cls);b.append(el("div",title,"sec-label"));article.append(b);return b;
}
function pairs(row){
  const values=[];
  for(const key of ["status","outcome"])if(row[key])values.push([t[key],...row[key].map(v=>t[v])]);
  if(row.count)values.push([t.counter,...row.count]);
  for(const m of row.measurements||[])values.push([m.name,m.before,m.after+(m.unit?" "+m.unit:"")]);
  return values;
}
function summaryOf(row,n){
  if(!row)return "";
  if(row.legacy)return t.legacy;
  const parts=pairs(row).map(([name,a,b])=>([t.status,t.outcome].includes(name)?"":name+" ")+a+" → "+b);
  if(row.files?.length)parts.push(...row.files.slice(0,3));
  if(row.removed_files)parts.push(t.removedFiles+" "+row.removed_files);
  if(!parts.length&&row.fields?.length)parts.push(row.fields.join(" · "),n.decision||n.observation);
  return parts.join(" · ");
}
function viewOnTree(n){
  sheet(false);
  choose(n,false,false);
  zoom=null;setMode("tree");graphNodes.get(n.id)?.focus({preventScroll:true});
  if(mobile.matches)sheet(true);
}
function details(animate=true) {
  const article=el("article",null,animate?"changed":"");
  const n=current;
  const field=mode==="field", i=active.indexOf(field?selectedEntry:current);
  $("pos").textContent=i<0?"":(i+1)+" / "+active.length;
  $("prev").disabled=i<=0;
  $("following").disabled=i<0||i===active.length-1;
  if(field)return entryDetails(article);
  if(!n) { $("reading").replaceChildren(el("p",t.help,"muted"));return; }
  const tags=el("div",null,"badges meta");
  tags.append(badge(t[n.status],statusTone[n.status]));
  if(n.outcome!=="unassessed") tags.append(badge(t[n.outcome],outcomeTone[n.outcome]));
  if(warnings.has(n.id))tags.append(badge(t.review,"amber"));
  if(pending.has(n.id))tags.append(badge(t.pending,"amber"));
  if(n.id===info.focus)tags.prepend(el("span",focusLabel,"status-badge st-lock"));
  const row=changeRows.get(n.id);
  if(row)tags.append(badge(t[row.kind],"blue"));
  if(revisions.has(n.id))tags.append(badge(t.revises,"purple"));
  article.append(el("h2",n.title),tags);
  const meta=[n.stage,n.level,n.revision,n.original].filter(Boolean).join(" · ");
  if(meta)article.append(el("small",meta,"metadata"));
  if(mode!=="tree"){
    const links=el("div",null,"row");
    if(n.report?.href&&n.report.exists!==false){
      const report=el("a",t.reportLink,"linkButton");
      report.href=n.report.href;report.target="_blank";report.rel="noreferrer noopener";links.append(report);
    }
    links.append(button(t.seeTree+" →",()=>viewOnTree(n),"linkButton"));article.append(links);
  }
  const revised=children.get(n.id).filter(e=>e.kind==="revises");
  if(revised.length)nodeLinks(section(article,t.revisedBy,"callout warn revised"),revised.map(e=>e.id));
  if(n.observation)article.append(el("p",n.observation));
  if(row?.kind==="changed"){
    const b=section(article,handoff?.has_checkpoint?t.since+" · "+handoff.acked_at:t.last,"deltaBox");
    if(row.legacy)b.append(el("p",t.legacy));
    for(const [name,old,value] of pairs(row)){
      const line=el("div",null,"pair");
      line.append(el("span",name),el("span",old,"muted"),el("span","→","muted"),el("b",value));
      b.append(line);
    }
    for(const ref of (row.files||[]).slice(0,3))b.append(el("small",ref,"fileChange"));
    if(row.removed_files)b.append(el("small",t.removedFiles+" "+row.removed_files,"fileChange"));
    if(row.fields?.length)b.append(el("small",row.fields.join(" · "),"muted"));
  }else if(via.has(n.id)){
    const parent=byId.get(via.get(n.id));
    const b=section(article,t.via,"deltaBox");
    b.append(el("small",t.viaNote),button("↑ "+parent.title,()=>choose(parent,true),"choice blue"));
  }
  claims(article,n);
  if(n.brief_state==="review")article.append(el("p",t.unstable,"amber"));
  for(const w of model.warnings)if(w.startsWith(n.id+" · "))article.append(el("small",w.slice(n.id.length+3),"amber"));
  if(n.omitted_parents?.length)article.append(el("p",t.incomplete,"amber"));
  if(n.progress) section(article,t.progress).append(el("p",[n.progress.count,n.progress.expected].filter(v=>v!=null).join(" / ")));
  for(const key of ["question","reason","issue","lesson","decision"]) {
    if(!n[key])continue;
    if(mode==="tree"&&["decision","issue","reason","lesson"].includes(key)){
      const list=el("ul");list.append(el("li",n[key]));section(article,t[key],key).append(list);continue;
    }
    if(["decision","reason","issue"].includes(key)){
      const b=el("div",null,key==="decision"?"callout em":"callout warn");
      b.append(el("strong",t[key]+"　"),n[key]);article.append(b);
    }else section(article,key==="observation"?t.findings:t[key],key).append(el("p",n[key]));
  }
  if(n.metrics.length){
    const b=section(article,t.metrics);
    for(const m of n.metrics){
      const row=el("div",null,"kpi");row.append(el("span",m.name),el("b",raw(m)));
      if(m.scope||m.protocol)row.append(el("small",[m.scope,m.protocol].filter(Boolean).join(" · ")));
      b.append(row);
    }
  }
  const linked=gates.filter(g=>g.nodes?.includes(n.id));
  if(linked.length){
    const area=section(article,t.gates,"linkedGates");
    for(const g of linked)area.append(button(g.title+" · "+stateName(g.state),()=>{
      sheet(false);
      if(mode!=="tree"){viewOnTree(n);sheet(false);}
      const tile=gateTiles.get(g.id);
      tile.focus();tile.scrollIntoView({block:"center"});
    },"pill"));
  }
  if(entries.length)relatedLiterature(article,n);
  for(const [name,edges] of [["up",n.parents],["down",children.get(n.id)]]) {
    if(!edges.length)continue;
    const b=section(article,t[name]+" · "+edges.length);
    for(const e of edges) {
      const dest=byId.get(e.id);
      const choice=button("",()=>choose(dest,true),"choice");
      choice.append(badge(t[e.kind],e.kind==="revises"?"purple":"blue"),el("span",dest.title));
      b.append(choice);
    }
  }

  const sources=[...(n.report?[n.report]:[]),...n.sources];
  const touched=new Set(row?.files||[]);
  if(sources.length){
    const b=section(article,t.filesLabel+" · "+sources.length);
    sourceChips(b,sources,n.report,touched);
  }
  if(n.brief && n.brief_kind!=="inventory") {
    const d=el("details",null,"block");
    d.append(el("summary",t.preview+(n.truncated?" · "+t.truncated:"")),el("pre",n.brief));
    if(!n.observation&&!n.decision)d.open=true;
    article.append(d);
  }
  $("reading").replaceChildren(article); $("reading").scrollTop=0;$("detail").scrollTop=0;
  if(tour)updateTour();
}
function sourceChips(b,sources,report,touched=new Set()){
    for(const s of sources){
      const missing=s.exists===false;
      const link=el(missing||!s.href?"div":"a",null,"source");
      if(!missing&&s.href){link.href=s.href;link.target="_blank";link.rel="noreferrer noopener";}
      const block=el("span",s===report?t.report+" · "+s.ref.split("/").pop():s.label);
      if(touched.has(s.ref))block.prepend(t.updated+" · ");
      const mismatch=s.expected_sha256&&s.sha256!==s.expected_sha256;
      const state=missing?t.missing:mismatch?t.mismatch:s.external?t.external:s.sha256?"SHA-256 · "+s.sha256.slice(0,12):t.unhashed;
      block.append(el("small",state,missing||mismatch?"red":""));
      if(!missing&&!s.href)block.append(el("small",t.otherDrive+" · "+s.ref));
      link.title=[s.ref,s.sha256].filter(Boolean).join(" · ");
      link.append(block);b.append(link);
    }
  }

const stateName=s=>({pending:t.waiting,unknown:t.unsure}[s]||t[s]);
function stateBadge(s){
  return badge(stateName(s),({passed:"green",accepted:"green",failed:"red",rejected:"red",stale:"amber",blocked:"amber",pending:"blue"})[s]);
}
function nodeLinks(area,ids=[]){
  for(const id of ids){
    const n=byId.get(id);
    if(!n)continue;
    area.append(button(n.title+" →",()=>{
      if(mode==="tree"){choose(n,true);revealTree();}
      else viewOnTree(n);
    },"choice"));
  }
}
function claims(article,n){
  const withdrawn=r=>r.id&&info.withdrawals?.[n.id+"#"+r.id];
  const past=(n.held||[]).filter(withdrawn);
  if(past.length){
    const area=section(article,t.withdrawnLater,"withdrawn callout bad");
    for(const r of past){
      area.append(el("del",r.text));
      for(const hit of withdrawn(r)){
        if(hit.reason)area.append(el("p",hit.reason));
        nodeLinks(area,[hit.by]);
      }
      sourceChips(area,r.sources);
    }
  }
  for(const key of ["held","retracted","acceptance"]){
    const rows=key==="held"?(n.held||[]).filter(r=>!withdrawn(r)):key==="acceptance"?(n.acceptance?[n.acceptance]:[]):n[key];
    if(!rows?.length)continue;
    const area=section(article,t[key],key+" callout "+({held:"em",retracted:"bad",acceptance:""})[key]);
    for(const r of rows){
      if(r.text)area.append(el("strong",r.text));
      if(r.target){
        const dest=byId.get(r.target.split("#")[0]);
        area.append(dest?button(r.target+" → "+dest.title,()=>choose(dest,true),"choice"):el("code",r.target));
      }
      if(r.state)area.append(stateBadge(r.state));
      if(r.revision){
        area.append(el("code"," "+r.revision));
        if(r.revision!==n.revision)area.append(el("div",t.mismatchRev,"callout warn"));
      }
      if(r.scope||r.reason)area.append(el("p",r.scope||r.reason));
      sourceChips(area,r.sources);
    }
  }
}
const gateTiles=new Map();
function governancePanel(){
  $("reviewPanel").querySelector("h3 span").textContent=t.gateTitle;
  $("reviewIntro").textContent=scenarios.length?t.previewOnly:info.summary;
  for(const gate of gates){
    const tile=el("div",null,"gate");
    tile.tabIndex=-1;
    tile.append(el("strong",gate.id+" · "+gate.title,"gn"),stateBadge(gate.state),el("p",gate.criterion,"gd"));
    if(gate.on_fail)tile.append(el("p",t.failure+" · "+gate.on_fail,"gd"));
    nodeLinks(tile,gate.nodes);
    sourceChips(tile,gate.sources);
    gateTiles.set(gate.id,tile);$("checks").append(tile);
  }
  $("outcome").hidden=!scenarios.length;
  const states=new Map(gates.map(g=>[g.id,g.state]));
  let initial;
  for(const s of scenarios){
    const conditions=Object.entries(s.when);
    const matches=conditions.every(([id,v])=>states.get(id)===v);
    const btn=button(s.title+(matches?" · "+t.matches:""),()=>{
      for(const b of $("scenarios").children)pressed(b,b===btn);
      $("outcome").replaceChildren(el("strong",t.decision+" · "+s.decision),el("p",t.action+" · "+s.action),
        el("small",t.conditions+" · "+(conditions.map(([id,v])=>id+" = "+stateName(v)).join(" · ")||t.all)));
    },"pill");
    if(matches)btn.classList.add("matches");
    $("scenarios").append(btn);
    if(!initial||matches)initial=btn;
  }
  initial?.click();
}
function pressed(b,on){
  b.setAttribute("aria-pressed",on);b.classList.toggle("on",on);
}
function sheet(open) {
  const show=mobile.matches&&open;
  if(show&&!$("detail").classList.contains("open"))priorFocus=document.activeElement;
  $("detail").classList.toggle("open",show);
  for(const item of document.querySelectorAll("header,.overview,.board,#warnings"))item.inert=show;
  if(show)$("close").focus({preventScroll:true});
  else if(priorFocus?.isConnected){priorFocus.focus({preventScroll:true});priorFocus=null;}
}
$("close").onclick=()=>sheet(false);
mobile.addEventListener("change",()=>sheet(false));
function choose(n,locate=false,open=true,push=true) {
  if(!n)return;
  current=n;
  markStop();
  if(tour&&tour.index.has(n.id))tour.at=tour.index.get(n.id);
  if(push && location.hash!=="#"+n.id)location.hash=n.id;
  if(mode==="tree"){
    if(!graphNodes.has(n.id)){pathRoot=null;render();}
    else highlight();
    if(locate)center();
  }else{
    for(const b of feed.querySelectorAll("[data-id]"))b.setAttribute("aria-current",b.dataset.id===n.id);
  }
  details();
  if(open&&mobile.matches)sheet(true);
}
window.addEventListener("hashchange",()=>{
  const dest=byId.get(location.hash.slice(1))||byId.get(info.focus);
  if(dest!==current){choose(dest,true,false,false);if(!location.hash)sheet(false);}
});
function step(delta){
  if(mode==="field")return selectEntry(active[active.indexOf(selectedEntry)+delta],false);
  if(tour){visit(tour.at+delta);return;}
  const next=active[active.indexOf(current)+delta];
  choose(next,true,false);
  if(mode==="tree")graphNodes.get(current.id)?.focus({preventScroll:true});
}
function updateTour(){
  $("tour").hidden=!tour;
  if(!tour)return;
  const {stops,at,title}=tour;
  const stop=stops[at], n=byId.get(stop.id);
  $("tourStep").textContent=title+"  "+(at+1)+" / "+stops.length;
  $("tourTitle").textContent=stop.reasons.map(k=>t[k]).join(" · ")+"　"+n.title;
  $("tourTitle").title=t.detail+" · "+n.title;
  $("tourPrev").disabled=!at;
  $("tourNext").disabled=at===stops.length-1;
  $("tour").style.setProperty("--read",100*(at+1)/stops.length+"%");
  $("pos").textContent=(at+1)+" / "+stops.length;
  $("prev").disabled=!at;
  $("following").disabled=at===stops.length-1;
}
function visit(i){
  if(!tour?.stops[i])return;
  choose(byId.get(tour.stops[i].id),true,false);
}
function startTour(stops,title){
  if(!stops.length)return;
  pathRoot=null;zoom=null;mode="tree";
  tour={stops,title,at:0,index:new Map(stops.map((row,i)=>[row.id,i]))};
  current=byId.get(stops[0].id);
  updateTour();render();visit(0);
  revealTree();
  $("tourTitle").focus({preventScroll:true});
}
$("guide").onclick=()=>startTour(info.guide,t.guideTitle);
$("tourTitle").onclick=()=>choose(byId.get(tour.stops[tour.at].id),true);
$("tourPrev").onclick=()=>visit(tour.at-1);
$("tourNext").onclick=()=>visit(tour.at+1);
$("tourClose").onclick=()=>{setMode("tree");$("guide").focus({preventScroll:true});};
$("prev").onclick=()=>step(-1);
$("following").onclick=()=>step(1);
function highlight(){
  if(highlighted===current.id)return;
  for(const id of [highlighted,current.id]){
    if(!id)continue;
    const active=id===current.id;
    graphNodes.get(id)?.setAttribute("aria-current",active);
    graphNodes.get(id)?.classList.toggle("selected",active);
    for(const e of wires.get(id)||[]){
      e.path.classList.toggle("tip-active",active);
      if(e.label)e.label.style.display=active?"":"none";
    }
  }
  highlighted=current.id;
  updateMap();
}
function center(){
  const pt=layout?.get(current?.id);
  if(!pt)return;
  viewport.scrollTo({left:pt.left-viewport.clientWidth/2,top:pt.top-viewport.clientHeight/2,
    behavior:reduced.matches?"instant":"smooth"});
}
function pathNodes(root) {
  const keep=new Set([root]);
  for(const relatives of [n=>n.parents,n=>children.get(n.id)]){
    const stack=[root];
    while(stack.length){
      for(const e of relatives(byId.get(stack.pop())))if(!keep.has(e.id)){keep.add(e.id);stack.push(e.id);}
    }
  }
  return nodes.filter(n=>keep.has(n.id));
}
const revisions=new Set(info.revisions);
const colors={focus:"green",completed:"blue",revisions:"purple",upcoming:"amber",attention:"red",unresolved:"amber",other:"muted"};
function role(n){
  if(n.id===info.focus)return "focus";
  if(n.status==="failed"||n.outcome==="negative")return "attention";
  if(warnings.has(n.id)||n.status==="blocked")return "unresolved";
  if(revisions.has(n.id))return "revisions";
  if(n.status==="running"||n.status==="planned")return "upcoming";
  return n.status==="completed"&&n.parents.length?"completed":"other";
}
function caption(n){
  if(n.metrics.length){
    const m=n.metrics[0];return m.name+" "+raw(m);
  }
  return n.origin==="git"?heading(n):n.decision||n.observation||n.issue||n.question||n.stage||n.id;
}
// Fixed geometry from the two-page Atlas template. Only records and explicit edges feed the map.
function svgButton(parent,name,fn,cls=""){
  const g=svg("g",{class:"svg-node "+cls,role:"button",tabindex:0,"aria-label":name});
  const title=svg("title",{});title.textContent=name;g.append(title);
  g.onclick=fn;
  g.onkeydown=e=>{if(["Enter"," "].includes(e.key)){e.preventDefault();fn();}};
  parent.append(g);return g;
}
const measure=document.createElement("canvas").getContext("2d");
const family=getComputedStyle(document.body).fontFamily;
function svgText(g,x,y,value,size,fill,max,weight=400,anchor="start"){
  const text=svg("text",{x,y,"text-anchor":anchor,"font-size":size,"font-weight":weight,fill});
  let s=shorten(value,Math.ceil(max/size*3));
  measure.font=weight+" "+size+"px "+family;
  if(measure.measureText(s).width>max){
    const chars=Array.from(s);let lo=0,hi=chars.length;
    while(lo+1<hi){
      const m=(lo+hi)>>1;
      if(measure.measureText(chars.slice(0,m).join("")+"…").width<=max)lo=m;else hi=m;
    }
    s=chars.slice(0,lo).join("")+"…";
  }
  text.textContent=s;g.append(text);
}
function box(g,x,y,width,height,fill,stroke,pen=1.6,rx=11,dash="none"){
  g.append(svg("rect",{x,y,width,height,rx,fill,stroke,"stroke-width":pen,"stroke-dasharray":dash}));
}
function arrow(parent,id,color){
  const marker=svg("marker",{id,viewBox:"0 0 10 10",refX:8,refY:5,markerWidth:6,markerHeight:6,orient:"auto"});
  marker.append(svg("polygon",{points:"0,1 9,5 0,9",fill:color}));parent.append(marker);
}
function legendEntry(name,color){
  const item=el("span",name),dot=el("i",null,"dot");dot.style.background=color;item.prepend(dot);return item;
}
let stagePage=0;
function setStage(stage){
  selectedStage=stage;
  if(stage)stagePage=Math.floor(stageNumber(stage)/7);
  filter.value="all";stageQuery=input.value="";
  setMode("list");
  const n=groups.get(stage)?.[0];
  if(n)choose(n,false,false);
  document.querySelector(".toolbar").scrollIntoView({block:"start",behavior:reduced.matches?"instant":"smooth"});
}
function stageMap(){
  if(mode==="field")return fieldMap();
  $("relationships").replaceChildren();
  const root=$("phyloSvg"),legend=$("stageLegend"),start=stagePage*7;
  const shown=stages.slice(start,start+7);
  $("atlasMap").hidden=!shown.length;
  if(!shown.length)return;
  const small=board.clientWidth<700,step=Math.min(76,336/shown.length);
  root.setAttribute("viewBox",small?"0 0 395 459":"0 0 1060 355");
  root.classList.toggle("narrow",small);
  root.replaceChildren();legend.replaceChildren();
  arrow(root,"arr","var(--muted)");arrow(root,"arrGold","var(--emerald)");
  const lines=svg("g",{fill:"none","aria-hidden":"true"});root.append(lines);
  const base=svgButton(root,model.title,()=>setStage(""));
  if(small)base.setAttribute("transform","translate(-5 52) scale(.71)");
  box(base,14,132,154,88,"var(--paper)","var(--emerald)",2.5,12);
  svgText(base,91,156,model.title.split(" · ")[0],12.5,"var(--emerald)",140,800,"middle");
  svgText(base,91,175,countLabel(t.stage,stages.length)+" · "+countLabel(t.nodes,nodes.length),11,"var(--ink2)",140,400,"middle");
  svgText(base,91,194,t.mapAll,10.5,"var(--muted)",142,400,"middle");
  svgText(base,91,210,t.completed+" "+info.completed+" / "+nodes.length,10,"var(--gold-ink)",140,700,"middle");
  const coords=new Map();
  for(const [i,stage] of shown.entries()){
    const index=i+start,k=index%7+1,c=paint(index),records=groups.get(stage);
    const y=186+(i-(shown.length-1)/2)*step;
    coords.set(stage,y);
    const name=seq(index)+" "+stage;
    legend.append(legendEntry(shorten(name,16),c));
    lines.append(svg("path",{d:small?"M114 176 C139 176 127 "+y+" 155 "+y:"M168 176 C220 176 225 "+y+" 275 "+y,stroke:c,"stroke-width":2.2}));
    const g=svgButton(root,name,()=>setStage(stage),stage===selectedStage?"selected":"");
    if(small)g.setAttribute("transform","translate(-120 0)");
    const size=small?210:370;
    box(g,275,y-22,size,40,"var(--c"+k+"-bg)",c,1.6,9);
    svgText(g,290,y-4,name+"  ·  "+countLabel(t.nodes,records.length),12.5,c,size-28,800);
    svgText(g,290,y+11,records.slice(0,5).map(n=>n.title).join(" · "),10.5,"var(--ink2)",size-28);
  }
  if(stages.length>7){
    for(const d of [-1,1]){
      const b=button(d<0?"‹":"›",()=>{stagePage+=d;stageMap();},"tbtn");
      b.disabled=d<0?start===0:start+7>=stages.length;
      b.setAttribute("aria-label",d<0?t.earlier:t.later);legend.append(b);
    }
  }
  if(!focus)return;
  legend.append(legendEntry(focusLabel,"var(--gold)"));
  const edge=[...focus.parents,...children.get(focus.id)].find(e=>e.kind==="revises"||stageOf(byId.get(e.id))!==stageOf(focus));
  const related=edge&&byId.get(edge.id);
  for(const n of [related,focus]){
    if(!n)continue;
    const main=n===focus,y=main?(related?266:134):106,color=main?"var(--emerald)":"var(--c4)";
    const relatedStages=new Set([stageOf(n),...n.parents.map(p=>stageOf(byId.get(p.id)))]);
    for(const stage of relatedStages){
      const v=coords.get(stage);if(v===undefined)continue;
      const dest=y+32+(v-176)*.12;
      lines.append(svg("path",{d:small?"M365 "+v+" Q"+(main?388:378)+" "+v+" "+(main?388:378)+" 352 H"+(main?290:90)+" v13":
        "M645 "+v+" C700 "+v+" 710 "+dest+" 740 "+dest,
        stroke:main?"var(--emerald)":paint(stageNumber(stage)),"stroke-width":main?1.8:1.4,
        "stroke-dasharray":main?"5 3":"4 3","marker-end":main?"url(#arrGold)":"url(#arr)"}));
    }
    const g=svgButton(root,n.title+" · "+t.mapJump,()=>viewOnTree(n),"synthesis");
    if(small)g.setAttribute("transform","translate("+(main&&related?-537:-737)+" "+(367-y)+")");
    const size=small?185:302;
    box(g,742,y,size,main?82:84,main?"var(--gold-soft)":"var(--surface)",color,main?2.5:1.6,11,main?"none":"4 3");
    svgText(g,756,y+21,(main?focusLabel:t.relatedRecord)+" · "+n.title,12,color,size-26,800);
    svgText(g,756,y+39,n.observation||caption(n),11,"var(--ink2)",size-26);
    svgText(g,756,y+55,n.decision||n.issue||label(n),10.5,"var(--ink2)",size-26);
    svgText(g,756,y+72,t.mapJump,10.5,"var(--emerald)",size-26,700);
  }
}
function roadmap(){
  $("reviewIntro").textContent=info.next||info.summary;
  $("reviewChanges").textContent=t.changes+" · "+changesCount+" →";
  $("reviewChanges").onclick=()=>openReview("changes");
  const points=[["completed",nodes.filter(n=>n.status==="completed")],
    ["forks",info.forks.map(id=>byId.get(id))],["joins",info.joins.map(id=>byId.get(id))],
    ["negative",info.negative.map(id=>byId.get(id))],["revisions",info.revisions.map(id=>byId.get(id))],
    ["review",nodes.filter(n=>warnings.has(n.id))],["openWork",nodes.filter(n=>["planned","blocked","running"].includes(n.status))]];
  function show(records,btn,limit=5){
    for(const b of $("scenarios").children)b.classList.toggle("on",b===btn);
    $("outcome").replaceChildren();
    for(const n of records.slice(0,limit)){
      const b=button("",()=>{choose(n,true);if(!mobile.matches)revealTree();});
      b.append(el("strong",n.title+"　"),shorten(n.decision||n.observation||caption(n),90));$("outcome").append(b);
    }
    if(records.length>limit)$("outcome").append(button(t.showMore+" +"+(records.length-limit),()=>show(records,btn,limit+20),"tbtn"));
  }
  if(gates.length||scenarios.length)governancePanel();
  else for(const [key,records] of points){
    if(!records.length)continue;
    const label=t[key]+" · "+records.length;
    const b=button(label,()=>show(records,b),"pill");
    $("scenarios").append(b);
    if($("checks").childElementCount<5){
      const tile=button("",()=>show(records,b),"gate");
      tile.append(el("div",label,"gn"),
        el("div",shorten(records.slice(-2).map(n=>n.title).join(" · "),42),"gd"));
      $("checks").append(tile);
    }
    if(!$("outcome").childElementCount||key==="negative")show(records,b);
  }
  $("reviewPanel").hidden=!gates.length&&!$("scenarios").childElementCount;
  if(phases.length){
    $("road").querySelector(".status-badge").hidden=true;
    for(const phase of phases){
      const tile=el("div",null,"tstep"+(phase.nodes?.includes(info.focus)?" hot":""));
      tile.append(el("div",[phase.start,phase.end].filter(Boolean).join(" – "),"td"),
        el("div",phase.title,"tt"),phase.deliverable||"",el("strong",phase.status));
      nodeLinks(tile,phase.nodes);$("phases").append(tile);
    }
    return;
  }
  for(const [stage,records] of groups){
    const n=records.includes(focus)?focus:records.at(-1);
    const b=button("",()=>setStage(stage),"tstep"+(records.includes(focus)?" hot":""));
    b.append(el("div",seq(stageNumber(stage))+" "+stage,"td"),el("div",n.title,"tt"),
      shorten(n.decision||n.observation||caption(n),42));
    $("phases").append(b);
  }
  $("road").hidden=stages.length<2;
}

const stopLinks=new Map();
function markStop(){
  for(const [key,b] of stopLinks)b.setAttribute("aria-current",key===current?.id);
}
function milestones(){
  if(ladder.length){
    $("landmarks").querySelector("h3 span").textContent=t.ladder;
    for(const [i,r] of ladder.entries()){
      const tile=el("div",null,"lstep");
      tile.append(el("strong",seq(i)+" "+r.title),r.criterion);
      nodeLinks(tile,r.nodes);$("stops").append(tile);
    }
    return;
  }
  const important=new Set([info.focus,info.negative.at(-1),info.revisions.at(-1),info.joins.at(-1)].filter(Boolean));
  for(const id of [...info.negative,...info.revisions])if(important.size<4)important.add(id);
  for(const stop of info.guide)if(important.size<4)important.add(stop.id);
  const stops=info.guide.filter(s=>important.has(s.id));
  if(stops.length<2)return;
  for(const {id,reasons} of stops){
    const n=byId.get(id);
    const b=button("",()=>{choose(n,true);if(!mobile.matches)revealTree();},"lstep");
    b.append(el("strong",seq(stopLinks.size)+" "+n.title),shorten(n.decision||n.observation||caption(n),63));
    stopLinks.set(id,b);$("stops").append(b);
  }
  markStop();
}
function revealTree(){
  if(board.getBoundingClientRect().top<document.querySelector("header").offsetHeight)
    board.scrollIntoView({block:"start",behavior:reduced.matches?"instant":"smooth"});
}
// Work in flow/cross coordinates so both orientations use the same DAG and edge routes.
function graph(items) {
  const w=viewport.clientWidth,compact=w<525,levels=new Map(), rows=[],points=new Map();
  const independent=items.length>1&&items.every(n=>!n.parents.length);
  const columns=Math.max(1,Math.floor((w-18)/(compact?158:199)));
  for(const [i,n] of items.entries()){
    let depth=independent?Math.floor(i/columns):0;
    for(const p of n.parents)if(levels.has(p.id))depth=Math.max(depth,levels.get(p.id)+1);
    levels.set(n.id,depth);
    (rows[depth]??=[]).push(n);
  }
  const wide=horizontal=!independent&&(orientation??(w>=640&&rows.length<=14));
  $("direction").hidden=independent;
  $("direction").setAttribute("aria-pressed",wide);
  const skip=items.some(n=>n.parents.some(p=>levels.get(n.id)-levels.get(p.id)>1));
  const lanes=rows.reduce((max,row)=>Math.max(max,row.length),0);
  const gap=wide?Math.min(42,Math.max(24,Math.floor(w/rows.length)-133)):32;
  const pad=skip?44:14;
  const cardWidth=wide?Math.max(120,Math.min(210,Math.floor((w-36+gap)/rows.length)-gap)):
    compact?Math.max(132,Math.min(174,Math.floor((w-48)/2))):186;
  const cardHeight=wide?84:82;
  const along=wide?cardWidth:cardHeight, across=wide?cardHeight:cardWidth;
  const stride=along+gap, lane=across+(wide?(lanes<=2?74:24):compact?14:32);
  const length=24+stride*rows.length-gap, breadth=2*pad+lane*(lanes-1)+across;
  const width=wide?length:breadth, height=wide?breadth:length;
  $("canvas").style.setProperty("--mapHeight",wide?Math.max(w*410/1060,Math.min(495,height+16))+"px":"clamp(380px,54svh,640px)");
  const xy=(a,b)=>wide?[a,b]:[b,a];
  for(const [depth,row] of rows.entries()){
    const weight=n=>n.parents.reduce((sum,p)=>sum+(points.get(p.id)?.v||0),0)/(n.parents.length||1);
    row.sort((a,b)=>weight(a)-weight(b));
    row.forEach((n,i)=>{
      const u=12+depth*stride+along/2, parent=n.parents.length===1&&points.get(n.parents[0].id);
      const v=row.length===1&&parent?parent.v:breadth/2+(i-(row.length-1)/2)*lane;
      const [x,y]=xy(u,v);
      points.set(n.id,{x,y,u,v});
    });
  }
  layout=points;
  const stage=svg("svg",{class:"stage-band",id:"workSvg",width,height,viewBox:"0 0 "+width+" "+height});
  arrow(stage,"wa","var(--muted)");arrow(stage,"waEm","var(--emerald)");
  const lines=svg("g",{class:"wires","aria-hidden":"true"});
  stage.append(lines);
  let detours=0;
  const pos=(a,b)=>xy(a,b).join(" ");
  const legend=new Set();
  for(const n of items) {
    const target=points.get(n.id), end=target.u-along/2;
    const type=role(n), color=colors[type];
    legend.add(type);
    const parents=n.parents.filter(p=>points.has(p.id)).sort((a,b)=>points.get(a.id).v-points.get(b.id).v);
    for(const [i,p] of parents.entries()){
      const src=points.get(p.id), start=src.u+along/2, v=src.v;
      const dest=target.v+(i-(parents.length-1)/2)*Math.min(21,(across-20)/parents.length);
      const mid=(start+end)/2;
      let d="M"+pos(start,v);
      if(end-start>stride){
        const side=9+detours++%5*6, rail=v+dest<breadth?side:breadth-side;
        const from=start+gap/2,to=end-gap/2;
        const sv=Math.sign(rail-v)*8,sd=Math.sign(dest-rail)*8;
        d+=" L"+pos(from-8,v)+" Q"+pos(from,v)+" "+pos(from,v+sv)+" L"+pos(from,rail-sv)+
          " Q"+pos(from,rail)+" "+pos(from+8,rail)+" L"+pos(to-8,rail)+" Q"+pos(to,rail)+" "+pos(to,rail+sd)+
          " L"+pos(to,dest-sd)+" Q"+pos(to,dest)+" "+pos(to+8,dest)+" L"+pos(end-3,dest);
      }else{
        d+=" C"+pos(mid,v)+" "+pos(mid,dest)+" "+pos(end-3,dest);
      }
      const strong=type==="focus"||p.id===info.focus;
      const wire=svg("path",{d,fill:"none",stroke:strong?"var(--emerald)":color==="purple"?"var(--c4)":
        color==="red"?"var(--bad)":"var(--muted)","stroke-width":strong?3:1.8,
        "marker-end":strong?"url(#waEm)":"url(#wa)","stroke-dasharray":p.kind==="revises"||color==="red"?"5 3":"none",
        "data-kind":p.kind});
      lines.append(wire);
      let label;
      if(!wide&&!compact&&end-start<stride&&p.kind!=="follows"&&parents.length<=2&&children.get(p.id).length<=2){
        const left=(v+dest)>width;
        label=svg("text",{x:(v+dest)/2+(left?-12:12),y:mid+4,"text-anchor":left?"end":"start"});
        label.textContent=t[p.kind];label.style.display="none";lines.append(label);
      }
      for(const id of [p.id,n.id]){
        if(!wires.has(id))wires.set(id,[]);
        wires.get(id).push({path:wire,label});
      }
    }
    const changed=changeRows.get(n.id);
    const b=svgButton(stage,n.title+" · "+label(n)+" · "+caption(n),()=>choose(n),"node "+color);
    b.dataset.id=n.id;
    if(changed)b.dataset.change=changed.kind;
    const f=type==="focus", archived=type==="other", negative=type==="attention";
    const stroke=archived?"var(--line)":type==="upcoming"?"var(--gold)":"var(--"+color+")";
    const fill={green:"emerald-soft",purple:"c4-bg",amber:"gold-soft",blue:"c2-bg",red:"c7-bg",muted:"surface"}[color];
    const x=target.x,y=target.y, ink=archived?"var(--ink)":color==="amber"?"var(--gold-ink)":stroke;
    box(b,x-cardWidth/2,y-cardHeight/2,cardWidth,cardHeight,"var(--"+fill+")",stroke,
      f?2.6:type==="upcoming"?2.4:1.8,11,negative||type==="revisions"?"4 3":"none");
    const line=(dy,text,size,paint,weight=400)=>svgText(b,x,y+dy,text,size,paint,cardWidth-12,weight,"middle");
    const tag=warnings.has(n.id)?t.review:label(n);
    const kind=n.parents.length>1?t.joins+" "+n.parents.length:revisions.has(n.id)?t.revises:n.stage;
    const note=changed?t[changed.kind]:tour&&via.has(n.id)?t.via:"";
    const rows=[
      [(f&&info.focus_source==="explicit"?"★ ":type==="upcoming"?"⚡ ":"")+(n.short_label||n.title),f?12.5:12,ink,800],
      [[kind,tag].filter(Boolean).join(" · "),10.5,"var(--ink2)",f?700:400],
      [n.metrics.length?caption(n):n.observation||n.revision,10,negative?"var(--bad)":"var(--ink2)"],
      [note||(n.metrics.length>1?n.metrics[1].name+" "+raw(n.metrics[1]):n.decision||n.issue),10,f?"var(--emerald)":"var(--muted)",f?700:400]
    ].filter(([value])=>value);
    rows.forEach((row,i)=>line(4+16*(i-(rows.length-1)/2),...row));
    graphNodes.set(n.id,b);
  }
  $("legend").replaceChildren();
  for(const key of Object.keys(colors))if(legend.has(key)){
    const color=key==="upcoming"?"gold":colors[key];
    $("legend").append(legendEntry(key==="focus"?focusLabel:t[key],"var(--"+color+")"));
  }
  feed.append(stage);
  highlight();
  function resize(){
    const w=viewport.clientWidth,h=viewport.clientHeight;
    const auto=Math.min(1,Math.max(wide ? .84 : .92,(w-6)/width));
    scale=zoom==="fit"?Math.min(1,(w-12)/width,(h-12)/height):zoom||auto;
    const extra=Math.max(0,(w-width*scale)/2);
    const top=Math.max(0,(h-height*scale)/2);
    feed.style.width=Math.max(w,Math.ceil(width*scale))+"px";
    feed.style.height=Math.max(h,Math.ceil(height*scale))+"px";
    stage.style.transform="scale("+scale+")";
    stage.style.left=extra+"px";stage.style.top=top+"px";
    for(const [id,pt] of points){pt.left=pt.x*scale+extra;pt.top=pt.y*scale+top;}
    $("fit").textContent=Math.round(scale*100)+"%";
    $("minus").disabled=scale<=.25;$("plus").disabled=scale>=1.6;
  }
  resize();
  const pt=points.get(current.id);
  viewport.scrollLeft=pt.left-viewport.clientWidth/2;
  viewport.scrollTop=pt.top-viewport.clientHeight/2;
  viewport.classList.toggle("pan",viewport.scrollHeight>viewport.clientHeight||viewport.scrollWidth>viewport.clientWidth);
  drawMap();
  if(independent)$("count").title=t.separate;
}
// One batched drawing at layout time. Panning moves the frame without rebuilding the DAG.
const mini=$("minimap");
document.addEventListener("pointerdown",e=>{if(!e.target.closest("#tools"))$("tools").open=false;});
let mapPreference, updateMap=()=>{};
function drawMap(){
  const w=feed.offsetWidth,h=feed.offsetHeight;
  const roomy=viewport.clientWidth>=700&&layout.size>=10&&(h>viewport.clientHeight*1.3||w>viewport.clientWidth*1.3);
  const show=mapPreference??roomy;
  $("toggleMap").setAttribute("aria-pressed",show);mini.hidden=!show;
  if(!show){updateMap=()=>{};return;}
  const sx=108/w, sy=126/h;
  const picture=svg("svg",{viewBox:"0 0 108 126","aria-hidden":"true"});
  const at=p=>[(p.left*sx).toFixed(2),(p.top*sy).toFixed(2)];
  const lines=[],dots=[],hot=[];
  for(const [id,p] of layout){
    const [x,y]=at(p);
    for(const edge of byId.get(id).parents){
      const from=layout.get(edge.id);
      if(from)lines.push("M"+at(from).join(" ")+"L"+x+" "+y);
    }
    (changeRows.has(id)?hot:dots).push("M"+(x-2)+" "+y+"h4");
  }
  for(const [path,color,size] of [[lines,"--line",1],[dots,"--curve",3],[hot,"--blue",3]]){
    picture.append(svg("path",{d:path.join(""),fill:"none",stroke:"var("+color+")",
      "stroke-linecap":"round","stroke-width":size}));
  }
  const frame=svg("rect",{width:viewport.clientWidth*sx,height:viewport.clientHeight*sy,
    rx:3,stroke:"var(--green)",fill:"var(--green)","fill-opacity":.08});
  const selected=svg("circle",{r:3.5,stroke:"var(--paper)",fill:"var(--green)"});
  picture.append(frame,selected);mini.replaceChildren(picture);
  updateMap=()=>{
    frame.setAttribute("x",viewport.scrollLeft*sx);frame.setAttribute("y",viewport.scrollTop*sy);
    const pos=layout.get(current.id);
    if(pos){selected.setAttribute("cx",pos.left*sx);selected.setAttribute("cy",pos.top*sy);}
  };
  updateMap();
}
viewport.addEventListener("scroll",()=>updateMap(),{passive:true});
$("toggleMap").onclick=()=>{mapPreference=mini.hidden;drawMap();};
function panMap(e){
  const box=mini.firstChild.getBoundingClientRect();
  viewport.scrollTo((e.clientX-box.left)*feed.offsetWidth/box.width-viewport.clientWidth/2,
                    (e.clientY-box.top)*feed.offsetHeight/box.height-viewport.clientHeight/2);
}
mini.onpointerdown=e=>{if(e.button===0){mini.setPointerCapture(e.pointerId);panMap(e);}};
mini.onpointermove=e=>{if(mini.hasPointerCapture(e.pointerId))panMap(e);};
mini.onclick=e=>{if(!e.detail)center();};
mini.onkeydown=e=>{
  const direction={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!direction)return;
  e.stopPropagation();e.preventDefault();
  viewport.scrollBy(direction[0]*viewport.clientWidth/2,direction[1]*viewport.clientHeight/2);
};
function setZoom(value){
  zoom=value;
  render();
}
$("direction").onclick=()=>{orientation=!horizontal;setZoom(null);};
$("fit").onclick=()=>setZoom(zoom==="fit"?null:"fit");
$("path").onclick=()=>{pathRoot=pathRoot?null:current.id;setZoom(null);};
$("minus").onclick=()=>setZoom(Math.max(.25,scale-.15));
$("plus").onclick=()=>setZoom(Math.min(1.6,scale+.15));
$("locate").onclick=()=>{pathRoot=null;zoom=null;render();graphNodes.get(current?.id)?.focus({preventScroll:true});};
let drag;
viewport.addEventListener("pointerdown",e=>{
  if(mode!=="tree"||e.pointerType!=="mouse"||e.button!==0||e.target.closest("button,.node"))return;
  viewport.setPointerCapture(e.pointerId);
  drag=[e.clientX+viewport.scrollLeft,e.clientY+viewport.scrollTop];
  viewport.classList.add("drag");
});
viewport.addEventListener("pointermove",e=>{
  if(drag)viewport.scrollTo(drag[0]-e.clientX,drag[1]-e.clientY);
});
viewport.addEventListener("lostpointercapture",()=>{drag=null;viewport.classList.remove("drag");});
function visible(){
  const q=input.value.trim().toLowerCase(),key=filter.value;
  const group=Array.isArray(info[key])?new Set(info[key]):null;
  return nodes.filter(n=>(!selectedStage||stageOf(n)===selectedStage)&&(!q||searchIndex.get(n.id).includes(q))&&
    (key==="all"||key===n.status||key===n.outcome||group?.has(n.id)||(key==="evidence"&&Object.keys(n.evidence_files).length)||(key==="review"&&warnings.has(n.id))));
}
function item(n,note){
  const b=button("",()=>choose(n),"item rowItem");
  b.dataset.id=n.id; b.setAttribute("aria-current",n===current);
  const body=el("span",n.title);body.append(el("small",shorten(note||n.decision||n.observation||n.revision||n.stage)));
  b.append(el("i",null,"dot "+tone(n)),body,el("small",label(n),"badge "+tone(n)));
  return b;
}
const facetButtons=new Map(),typeButtons=new Map();
for(const key of ["all","completed","running","planned","negative","revisions","joins"]){
  const b=button(t[key],()=>{filter.value=key;applyFilters();},"pill");
  typeButtons.set(key,b);$("typeFilters").insertBefore(b,filter.closest("label")||filter);
}
for(const [i,stage] of ["",...stages].entries()){
  const b=button(stage?seq(i-1)+" "+shorten(stage,14):t.all+" "+stages.length,()=>{
    selectedStage=stage;stagePage=Math.floor(Math.max(0,i-1)/7);setMode(mode);
  },"pill");
  b.title=stage||t.mapAll;
  facetButtons.set(stage,b);$("facets").append(b);
}
function fold(open){
  for(const group of feed.querySelectorAll(".group"))group.open=open;
}
$("collapse").onclick=()=>fold(false);
$("expand").onclick=()=>fold(true);
function list(panel,items){
  const shown=new Map();
  for(const n of items.slice(0,listLimit)){
    const stage=stageOf(n);
    if(!shown.has(stage))shown.set(stage,[]);
    shown.get(stage).push(n);
  }
  panel.className="branches";
  for(const [key,records] of shown){
    const idx=stageNumber(key),group=el("details",null,"group branch"),title=el("summary",null,"b-head"),grid=el("div",null,"b-body");
    group.open=true;
    const heading=el("span",null,"b-title"),count=el("span",records.length,"b-badge");
    count.style.background=paint(idx);
    heading.append(count,el("span",seq(idx)+" "+key),el("span"," · "+shorten(records[0].question||records[0].title,48),"b-sub"));
    const toggle=el("span","− "+t.fold,"b-sub");
    group.ontoggle=()=>{toggle.textContent=group.open?"− "+t.fold:"+ "+t.unfold;};
    title.append(heading,toggle);
    for(const n of records){
      const card=button("",()=>choose(n),"item wcard"+(n===focus?" ours":""));
      card.dataset.id=n.id;card.setAttribute("aria-current",n===current);
      card.append(el("span",n.title,"wt"),el("span",[n.id,n.revision||n.level].filter(Boolean).join(" · "),"wa"),
        el("span",shorten(n.observation||n.decision||n.question||n.issue||caption(n),115),"wd"));
      const tags=el("div",null,"tags");
      tags.append(badge(t[n.status],statusTone[n.status]));
      if(n.outcome!=="unassessed")tags.append(badge(t[n.outcome],outcomeTone[n.outcome]));
      if(changeRows.has(n.id))tags.append(badge(t[changeRows.get(n.id).kind],"blue"));
      if(warnings.has(n.id))tags.append(badge(t.review,"red"));
      card.append(tags);grid.append(card);
    }
    group.append(title,grid);panel.append(group);
  }
  if(items.length>listLimit)panel.append(button(t.showMore,()=>{listLimit+=100;render()},"tbtn"));
}
function raw(m){
  const v=String(m.value??"—");
  return m.unit&&!v.endsWith(m.unit)?v+" "+m.unit:v;
}
function number(m){
  const match=String(m.value).trim().match(/^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(%|ms|s|x)?$/i);
  if(!match||!Number.isFinite(Number(match[1])))return null;
  const unit=m.unit||match[2]||"";
  if(m.unit&&match[2]&&m.unit!==match[2])return null;
  return {value:Number(match[1]),unit};
}
function difference(candidate,base){
  const a=number(candidate),b=number(base);
  if(!a||!b)return t.raw;
  const scope=m=>typeof m.scope==="string"&&!/#(?:\/.*)?$/.test(m.scope)?m.scope.trim():"";
  const key=m=>m.protocol?.trim()||scope(m);
  if(!key(candidate)||!key(base))return t.unknown;
  if(key(candidate)!==key(base) || Boolean(candidate.protocol)!==Boolean(base.protocol))return t.different;
  if(scope(candidate)!==scope(base))return t.different;
  const time=["s","ms"];
  if(a.unit!==b.unit && !(time.includes(a.unit)&&time.includes(b.unit)))return t.unit;
  const value=a.unit===b.unit?a.value:a.value*(a.unit==="s"?1000:.001);
  const diff=Number((value-b.value).toPrecision(8));
  if(!Number.isFinite(diff))return t.raw;
  return "Δ "+(diff>0?"+":"")+diff+(b.unit?" "+(b.unit==="%"?"pp":b.unit):"");
}
let baseline;
function metrics(panel,items){
  const rows=items.filter(n=>n.metrics.length);
  if(!rows.length){panel.append(el("p",t.noMetric));return;}
  if(!rows.some(n=>n.id===baseline))baseline=rows[0].id;
  const select=el("select");select.id="baseline";
  for(const n of rows)select.add(new Option(n.title,n.id,false,n.id===baseline));
  select.onchange=()=>{baseline=select.value;render();$("baseline").focus()};
  const control=el("label",t.baseline,"row");control.append(select);panel.append(control,el("small",t.compareNote));
  const names=[...new Set(rows.flatMap(n=>n.metrics.map(m=>m.name)))];
  const table=el("table"),head=table.createTHead().insertRow(),body=table.createTBody();
  for(const name of [t.nodes,...names])head.append(el("th",name));
  for(const n of rows){
    const tr=body.insertRow();
    tr.dataset.id=n.id;
    tr.insertCell().append(button(n.title,()=>choose(n)));
    for(const name of names){
      const td=tr.insertCell(),base=byId.get(baseline).metrics.filter(m=>m.name===name);
      const matches=n.metrics.filter(m=>m.name===name);
      if(!matches.length){td.textContent="—";continue;}
      const m=matches[0];td.append(el("b",matches.map(raw).join(" / ")));
      const delta=matches.length>1||base.length>1?t.duplicate:n.id===baseline?t.base:!base.length?t.raw:
        warnings.has(n.id)||warnings.has(baseline)?t.review:difference(m,base[0]);
      td.append(el("small",delta,"delta-tag"));
      if(m.protocol||m.scope)td.append(el("small",[m.protocol,m.scope].filter(Boolean).join(" · ")));
    }
  }
  panel.append(table);
}
function changes(panel,items){
  const changeRoute=items.filter(n=>changeRows.has(n.id)).map(n=>({id:n.id,reasons:[changeRows.get(n.id).kind]}));
  const bar=el("div",null,"changeHead row");
  const label=handoff?.has_checkpoint?t.since+" · "+handoff.acked_at:source.initial?t.initial:t.last;
  bar.append(el("b",label));
  if(changeRoute.length)bar.append(button(t.tourChanges+" · "+changeRoute.length,
    ()=>startTour(changeRoute,t.changes),"primary"));
  else if(source.initial&&info.guide.length>1)bar.append(button(t.guide,()=>startTour(info.guide,t.guideTitle),"primary"));
  panel.append(bar);
  if(source.project_changed)panel.append(el("p",source.project_fields?.length?
    [t.updated,...source.project_fields].join(" · "):t.summaryChanged));
  if(!source.initial&&!source.project_changed&&!changesCount)panel.append(el("p",t.same));
  let count=0;
  const groups={
    changed:items.filter(n=>changeRows.get(n.id)?.kind==="changed"),
    added:items.filter(n=>changeRows.get(n.id)?.kind==="added"),
    removed:filter.value==="all"&&!selectedStage?source.removed.map(r=>typeof r==="string"?{id:r}:r)
      .filter(r=>r.id.toLowerCase().includes(input.value.trim().toLowerCase())):[],
    via:items.filter(n=>via.has(n.id)),
    pending:items.filter(n=>pending.has(n.id)&&!changeRows.has(n.id)&&!via.has(n.id))
  };
  for(const [key,rows] of Object.entries(groups)){
    if(!rows.length)continue;
    count+=rows.length;
    panel.append(el("h3",t[key]+" · "+rows.length));
    if(key==="via")panel.append(el("small",t.viaNote));
    for(const n of rows.slice(0,listLimit)){
      if(key==="removed"){panel.append(el("p",n.id));continue;}
      const row=changeRows.get(n.id);
      const hint=key==="via"?"← "+byId.get(via.get(n.id)).title:summaryOf(row,n);
      const b=item(n,hint);
      if(pending.has(n.id)&&key!=="pending")b.querySelector("span").append(el("small",t.pending));
      panel.append(b);
    }
  }
  if(Object.values(groups).some(rows=>rows.length>listLimit))panel.append(button(t.showMore,()=>{listLimit+=100;render();}));
  if(!count&&(input.value||filter.value!=="all"||selectedStage))panel.append(el("p",t.noMatch));
  $("count").textContent=source.initial?t.initial:t.changes+" "+(changeRoute.length+groups.removed.length)+" · "+t.via+" "+groups.via.length;
}

let stageQuery="";
/*___RESEARCH_TREE_LANDSCAPE_JS___*/
function render(){
  mini.hidden=true;updateMap=()=>{};
  feed.replaceChildren();feed.removeAttribute("style");graphNodes.clear();wires.clear();highlighted=null;
  $("count").removeAttribute("title");
  const landscape=mode==="field";
  const items=landscape?fieldRows():mode==="tree"?(pathRoot?pathNodes(pathRoot):nodes):visible();
  const tree=mode==="tree";
  board.dataset.mode=mode;
  header(tree);
  $("landmarks").hidden=!stopLinks.size&&!ladder.length;
  $("modes").hidden=!entries.length;
  pressed($("fieldMode"),landscape);pressed($("stageMode"),!landscape);
  $("mapTitle").textContent=landscape?t.field:t.mapTitle;
  $("phyloSvg").setAttribute("aria-label",$("mapTitle").textContent);
  $("phyloSvg").setAttribute("title",$("mapTitle").textContent);
  $("matrix").hidden=!landscape;

  $("fieldFilters").hidden=!landscape;
  $("typeFilters").hidden=landscape;
  input.placeholder=landscape?t.fieldSearch:t.search;
  if(landscape)fieldControls();
  $("roadmap").hidden=!tree||!items.length;
  $("treeHead").hidden=!tree;
  $("workCard").classList.toggle("map-card",tree);
  $("atlasMap").hidden=tree||(!entries.length&&!nodes.length);
  document.querySelector(".toolbar").hidden=tree;
  $("facets").hidden=landscape||stages.length<2;
  $("expand").hidden=$("collapse").hidden=(landscape?field.matrix:mode!=="list")||!items.length;
  $("cardView").hidden=landscape||mode==="list";
  $("tools").hidden=!items.length;
  if(!tree){
    stageMap();
    for(const [set,value] of [[facetButtons,selectedStage],[typeButtons,filter.value]]){
      for(const [key,b] of set){
        b.setAttribute("aria-pressed",key===value);
        b.classList.toggle("on",key===value);
      }
    }
  }
  $("guide").hidden=mode!=="tree"||Boolean(tour)||info.guide.length<2;
  $("path").hidden=Boolean(tour);
  $("path").textContent=pathRoot?t.showAll:t.related;
  $("path").setAttribute("aria-pressed",Boolean(pathRoot));
  $("count").textContent=items.length+" / "+(landscape?entries.length+" "+t.entries:nodes.length+" "+t.nodes);
  $("zoomControls").hidden=mode!=="tree"||!items.length;
  viewport.dataset.mode=mode;
  for(const b of views){
    const on=b.dataset.view==="list"?!tree:b.dataset.view===mode;
    b.setAttribute("aria-pressed",on);b.classList.toggle("active",on);
  }
  $("cardView").setAttribute("aria-pressed",mode==="list");
  if(mode==="tree"&&items.length)graph(items);
  else if(!items.length&&mode!=="changes"){
    const blank=el("div",null,"empty");
    blank.append(el("b",nodes.length||landscape?t.noMatch:t.empty));
    if(nodes.length||landscape)blank.append(button(t.reset,()=>{
      if(landscape)Object.assign(field,{branch:"",type:"",verified:"",query:""});
      else{filter.value="all";selectedStage="";stageQuery="";}
      setMode(mode);
    },"primary"));
    else blank.append(el("p",t.help));
    feed.append(blank);
  }else{
    const panel=el("div",null,"panel reviewRows");
    if(landscape)fieldList(panel,items);
    else ({list,metrics,changes})[mode](panel,items);
    feed.append(panel);
  }
  active=tree||landscape?items:[...feed.querySelectorAll("[data-id]")].map(b=>byId.get(b.dataset.id));
  if(landscape){
    if(!items.includes(selectedEntry))selectedEntry=items[0];
  }else if(!tree&&active.length&&!active.includes(current)){
    current=active[0];
  }
  if(!tree&&!landscape)for(const b of feed.querySelectorAll("[data-id]"))b.setAttribute("aria-current",b.dataset.id===current?.id);
  details(false);
}
function setMode(key){
  tour=null;updateTour();pathRoot=null;
  if(key!=="tree")pageOne=key;
  input.value=key==="field"?field.query:stageQuery;
  const switched=(key==="tree")!==(mode==="tree");
  mode=key;listLimit=100;viewport.scrollTop=0;viewport.scrollLeft=0;render();
  if(mode==="tree"){lastWidth=viewport.clientWidth;lastHeight=viewport.clientHeight;}
  if(switched)revealTree();
}
function openReview(key){
  filter.value="all";stageQuery=input.value="";selectedStage="";
  setMode(key);
  document.querySelector(".toolbar").scrollIntoView({block:"start"});
}
for(const b of views)b.onclick=()=>{
  if(!b.closest(".page-tabs")){setMode(b.dataset.view);return;}
  setMode(b.dataset.view==="list"?pageOne:"tree");
  window.scrollTo({top:0,behavior:reduced.matches?"instant":"smooth"});
};
$("cardView").onclick=()=>setMode("list");
function applyFilters(){
  if(mode==="field"){field.query=input.value;relation=null;}
  else stageQuery=input.value;
  setMode(mode);
}
filter.onchange=applyFilters;
input.oninput=applyFilters;
let lastWidth,lastHeight;
new ResizeObserver(()=>{
  const width=viewport.clientWidth,height=viewport.clientHeight;
  if(mode==="tree"&&(width!==lastWidth||height!==lastHeight)){
    const focused=document.activeElement?.closest(".node")?.dataset.id;
    const prior=priorFocus?.closest(".node")?.dataset.id;
    render();
    if(prior&&graphNodes.has(prior))priorFocus=graphNodes.get(prior);
    if(focused)graphNodes.get(focused)?.focus({preventScroll:true});
  }
  if(mode!=="tree"&&width!==lastWidth)stageMap();
  lastWidth=width;lastHeight=height;
}).observe(viewport);
function dialog(title){
  $("dialog-title").textContent=title;
  const content=$("dialog-content");content.replaceChildren();
  $("dialog").showModal();return content;
}
$("share").onclick=()=>{
  const content=dialog(t.handoff);
  const text=el("textarea");text.readOnly=true;text.rows=11;text.value=data.markdown;
  text.setAttribute("aria-label",t.handoff);
  const row=el("div",null,"row");
  const copy=button(t.copy,async()=>{
    try{await navigator.clipboard.writeText(text.value);copy.textContent=t.copied;}
    catch{text.select();copy.textContent=t.manual;}
  },"primary");
  const download=button(t.download,()=>{
    const a=el("a"),url=URL.createObjectURL(new Blob([text.value],{type:"text/markdown;charset=utf-8"}));
    a.download="yanji-handoff.md";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  row.append(copy,download);content.append(text,row,el("p",t.hint));
};
function schedule(seconds){
  clearInterval(timer);$("refresh").classList.toggle("on",seconds>0);
  if(seconds)timer=setInterval(()=>{if(!$("dialog").open&&!document.hidden)location.reload()},seconds*1000);
}
const refreshKey="refresh-"+location.pathname;
const intervals=[0,30,60,120,300];
const period=()=>intervals.find(v=>v===Number(store(refreshKey)))||0;
$("refresh").onclick=()=>{
  const content=dialog(t.refresh),options=el("div",null,"row");
  for(const seconds of intervals)options.append(button(seconds?seconds+" "+t.seconds:t.off,()=>{
    store(refreshKey,seconds);schedule(seconds);$("dialog").close();
  },seconds===period()?"primary":""));
  content.append(options,el("p",t.loading));
};
document.addEventListener("keydown",event=>{
  if($("dialog").open||event.metaKey||event.ctrlKey||event.altKey)return;
  if(event.key==="Escape"){
    if($("tools").open){$("tools").open=false;return;}
    if($("detail").classList.contains("open"))sheet(false);
    else{
      if(event.target===input){input.value="";applyFilters();}
      input.blur();setMode("tree");
    }
    return;
  }
  if(["INPUT","TEXTAREA","SELECT"].includes(event.target.tagName))return;
  if($("detail").classList.contains("open"))return;
  if(event.key==="/"){
    event.preventDefault();if(mode==="tree")setMode(pageOne);input.focus({preventScroll:true});
    document.querySelector(".toolbar").scrollIntoView({block:"start"});
  }
  if(event.key==="1"||event.key==="2")views[Number(event.key)-1].click();
  if(event.key.toLowerCase()==="t")$("theme").click();
  if(mode==="tree"&&["ArrowDown","ArrowUp","ArrowLeft","ArrowRight"].includes(event.key)&&!$("detail").contains(event.target)){
    event.preventDefault();step(["ArrowDown","ArrowRight"].includes(event.key)?1:-1);
  }
});
milestones();roadmap();schedule(period());render();
lastWidth=viewport.clientWidth;lastHeight=viewport.clientHeight;
})();
