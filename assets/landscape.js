// Inlined in the dashboard closure only for populated landscapes.
const {branches,links=[]}=model.landscape;
const field={branch:"",type:"",verified:"",query:"",page:0,matrix:false};
function relatedLiterature(article,n){
  const papers=entries.filter(e=>e.related_nodes?.includes(n.id));
  if(papers.length){
    const area=section(article,t.links,"literature");
    for(const e of papers)area.append(button(e.title,()=>jumpEntry(e),"choice"));
  }
}
const literature=new Map(entries.map(e=>[e.id,e]));
const branchRows=new Map(branches.map(b=>[b.id,[]]));
for(const e of entries)branchRows.get(e.branch).push(e);
const authors=e=>Array.isArray(e.authors)?e.authors.join(", "):e.authors;
const typeName=e=>e.type==="other"?t.misc:t[e.type];
const verification=e=>e.verified==="unknown"?t.unverified:t[e.verified];
const branchNames=new Map(branches.map(b=>[b.id,b.title]));
const ours=entries.filter(e=>e.is_ours);
const linkedIds=e=>(e.related_nodes||[]).filter(id=>byId.has(id));
const fieldIndex=new Map(entries.map(e=>[e,[e.title,authors(e),e.date,e.short,e.details,e.skeptic,e.impact,
  ...e.sources.flatMap(s=>[s.label,s.ref])].join(" ").toLowerCase()]));
function fieldRows(){
  const q=field.query.trim().toLowerCase();
  return [...branchRows.values()].flat().filter(e=>(!field.branch||field.branch===e.branch)&&
    (!field.type||(field.type==="ours"?e.is_ours:e.type===field.type))&&
    (!field.verified||field.verified===e.verified)&&fieldIndex.get(e).includes(q));
}
function fieldHeader(){
  $("project").textContent=model.title;
  $("sub").replaceChildren(el("strong",fieldCounts()+" · "+t.linked+" "+new Set(entries.flatMap(linkedIds)).size),
    el("br"),el("em",model.question));
  $("focusCard").hidden=true;$("indexFacts").hidden=false;$("indexFacts").replaceChildren();
  $("inspectorTitle").textContent=t.field;
  const facts=[[t.skeptics,entries.filter(e=>e.type==="critique"||e.verified==="disputed")],
    [t.checked,entries.filter(e=>e.verified==="verified")],[focusLabel,focus?[focus]:[]]];
  for(const [i,[title,rows]] of facts.entries()){
    const sample=rows[0], b=button("",()=>i===2?viewOnTree(sample):jumpEntry(sample),"prop p"+(i+1));
    const pt=el("span",null,"pt");
    pt.append(el("span","P"+(i+1)+" · "+title),el("span",i===2?"":rows.length));
    b.disabled=!sample;
    b.append(pt,el("span",sample?.title||t.noMatch,"prop-text"));$("indexFacts").append(b);
  }
}
const fieldCounts=()=>t.branch+" "+branches.length+" · "+t.entries+" "+entries.length;
function filterBranch(id){
  field.branch=id;
  if(id)field.page=Math.floor(branches.findIndex(b=>b.id===id)/7);
  applyFilters();
}
function fieldControls(){
  $("matrix").textContent=field.matrix?t.cards:t.matrix;
  $("fieldFilters").replaceChildren();
  const types=["paper","blog","repo","critique","benchmark","other",...(ours.length?["ours"]:[])];
  for(const [key,title,options] of [["type",t.sourceType,types.map(type=>[type,typeName({type})])],
    ["verified",t.verification,["verified","partial","disputed","unknown"].map(verified=>[verified,verification({verified})])],
    ["branch",t.branch,branches.map(b=>[b.id,b.title])]]){
    const row=el("div",null,"trow");row.dataset.filter=key;
    row.append(el("span",title,"filterName"));
    for(const [value,name] of [["",t.all],...options]){
      const b=button(name,()=>{
        if(key==="branch")filterBranch(value);
        else{field[key]=value;applyFilters();}
      },"pill"+(value==="ours"?" ours":""));
      b.dataset.value=value;pressed(b,field[key]===value);row.append(b);
    }
    $("fieldFilters").append(row);
  }
}
function fieldMap(){
  const root=$("phyloSvg"),legend=$("stageLegend"),strip=$("relationships");
  const small=board.clientWidth<700,shown=branches.slice(field.page*7,field.page*7+7);
  root.replaceChildren();legend.replaceChildren();strip.replaceChildren();
  root.classList.toggle("narrow",small);
  root.setAttribute("viewBox",small?"0 0 410 455":"0 0 1060 355");
  arrow(root,"fieldArrow","var(--emerald)");
  const lines=svg("g",{fill:"none"});root.append(lines);
  const x=small?122:245,w=small?202:382,end=x+w,r=small?100:170;
  const reset=svgButton(root,model.title,()=>filterBranch(""));
  box(reset,4,140,r,74,"var(--paper)","var(--emerald)",2.5);
  for(const [i,v] of [model.title,fieldCounts(),t.all].entries())
    svgText(reset,4+r/2,162+18*i,v,i?11:13,"var(--emerald)",r-10,i?500:800,"middle");
  const coords=new Map();
  for(const [i,b] of shown.entries()){
    const y=177+(i-(shown.length-1)/2)*Math.min(68,336/shown.length),c=paint(i),rows=branchRows.get(b.id);
    coords.set(b.id,y);
    const name=seq(field.page*7+i)+" "+b.title;
    legend.append(legendEntry(shorten(name,22),c));
    lines.append(svg("path",{d:"M"+(4+r)+" 177 C"+(x-12)+" 177 "+(x-20)+" "+y+" "+x+" "+y,stroke:c,"stroke-width":2}));
    const g=svgButton(root,name,()=>filterBranch(b.id),"fieldBranch"+(field.branch===b.id?" selected":""));
    box(g,x,y-21,w,42,"var(--c"+(i+1)+"-bg)",c);
    svgText(g,x+10,y-4,name,13,c,w-55,800);
    svgText(g,end-11,y-4,String(rows.length),12,c,32,800,"end");
    svgText(g,x+10,y+12,rows.slice(0,3).map(e=>e.title).join(" · "),11,"var(--ink2)",w-20);
  }
  if(branches.length>7)for(const d of [-1,1]){
    const b=button(d<0?"‹":"›",()=>{field.page+=d;fieldMap();},"tbtn");
    b.disabled=d<0?!field.page:(field.page+1)*7>=branches.length;
    b.setAttribute("aria-label",d<0?t.prevBranches:t.moreBranches);legend.append(b);
  }
  const highlights=ours.length?ours:entries.filter(e=>e.related_nodes?.includes(info.focus));
  for(const [i,e] of highlights.slice(0,2).entries()){
    const id=linkedIds(e)[0]||focus?.id,y=small?367:highlights.length===1?133:64+i*150;
    const left=small?5+i*203:792,size=small?195:260,v=coords.get(e.branch);
    if(v!=null)lines.append(svg("path",{d:small?
      "M"+end+" "+v+" H"+(400-6*i)+" V"+(350+i*7)+" H"+(left+95)+" V367":
      "M"+end+" "+v+" C710 "+v+" 735 "+(y+38)+" 792 "+(y+38),
      stroke:"var(--emerald)","stroke-dasharray":"5 4","marker-end":"url(#fieldArrow)"}));
    const g=svgButton(root,e.title,()=>id?viewOnTree(byId.get(id)):jumpEntry(e),"synthesis");
    box(g,left,y,size,78,"var(--gold-soft)","var(--gold)",2);
    [e.is_ours?t.ours:focusLabel,e.title,id?t.mapJump:e.short].forEach((s,k)=>
      svgText(g,left+12,y+20+k*20,s,k===1?13:11,k===1?"var(--ink)":"var(--emerald)",size-24,700));
  }
  for(const [i,l] of links.entries()){
    const a=literature.get(l.from),b=literature.get(l.to),u=coords.get(a.branch),v=coords.get(b.branch);
    const name=a.title+" → "+b.title;
    const inspect=()=>{relation=l;details();sheet(true);};
    const pill=button(shorten(a.title,22)+" → "+shorten(b.title,22),inspect,"pill");
    pill.title=name;pill.setAttribute("aria-label",name);strip.append(pill);
    if(u==null||v==null)continue;
    const bend=end+36+(i%5)*(small?11:24);
    const d="M"+end+" "+(u-8)+" C"+bend+" "+(u-16)+" "+bend+" "+(v+16)+" "+end+" "+(v+8);
    const g=svgButton(root,name,inspect,"relationship");
    g.append(svg("path",{d,fill:"none",stroke:"var(--emerald)","stroke-width":1.6,"stroke-dasharray":"4 4","marker-end":"url(#fieldArrow)"}),
      svg("path",{d,fill:"none",stroke:"transparent","stroke-width":12,"pointer-events":"stroke"}));
  }
}
function entryTags(e){
  const tags=el("div",null,"tags");
  tags.append(badge(typeName(e),({paper:"blue",repo:"green",blog:"amber",critique:"red",benchmark:"purple"})[e.type]),
    badge(verification(e),({verified:"green",partial:"amber",disputed:"red"})[e.verified]));
  if(e.is_ours)tags.append(badge(t.ours,"amber"));
  if(linkedIds(e).length)tags.append(badge(t.linked+" "+linkedIds(e).length,"blue"));
  return tags;
}
function fieldList(panel,items){
  if(field.matrix){
    panel.className="tbl-wrap reviewRows";
    const table=el("table"),head=table.createTHead().insertRow(),body=table.createTBody();
    for(const key of ["branch","titleAuthors","sourceType","date","finding","skeptic","impact","verification"])head.append(el("th",t[key]));
    for(const e of items){
      const tr=body.insertRow();tr.dataset.entry=e.id;tr.tabIndex=0;
      tr.classList.toggle("ours",!!e.is_ours);
      tr.onclick=()=>selectEntry(e);
      tr.onkeydown=ev=>{if(["Enter"," "].includes(ev.key)){ev.preventDefault();selectEntry(e);}};
      for(const v of [branchNames.get(e.branch),[e.title,authors(e)].filter(Boolean).join(" · "),typeName(e),e.date,e.short,e.skeptic,e.impact,verification(e)])
        tr.insertCell().textContent=v||"—";
    }
    panel.append(table);return;
  }
  panel.className="branches";
  for(const [i,b] of branches.entries()){
    const rows=items.filter(e=>e.branch===b.id);
    if(!rows.length)continue;
    const group=el("details",null,"group branch"),head=el("summary",null,"b-head"),grid=el("div",null,"b-body");
    group.open=true;
    const count=el("span",rows.length,"b-badge");count.style.background=paint(i);
    const title=el("span",null,"b-title");
    title.append(count,el("span",seq(i)+" "+b.title),b.summary?el("span"," · "+b.summary,"b-sub"):"");
    const toggle=el("span",null,"b-sub");
    group.ontoggle=()=>toggle.textContent=group.open?"− "+t.fold:"+ "+t.unfold;
    head.append(title,toggle);
    for(const e of rows){
      const card=button("",()=>selectEntry(e),"wcard"+(e.is_ours?" ours":""));
      card.dataset.entry=e.id;
      card.append(el("span",e.title,"wt"),el("span",[authors(e),e.date].filter(Boolean).join(" · "),"wa"),
        el("span",e.short,"wd"),entryTags(e));
      grid.append(card);
    }
    group.append(head,grid);panel.append(group);
  }
}
function selectEntry(e,open=true){
  if(!e)return;
  selectedEntry=e;relation=null;details();
  if(open)sheet(true);
}
function jumpEntry(e){
  sheet(false);
  if(!fieldRows().includes(e))Object.assign(field,{query:"",branch:"",type:"",verified:""});
  field.page=Math.floor(branches.findIndex(b=>b.id===e.branch)/7);
  selectedEntry=e;relation=null;setMode("field");
  const card=feed.querySelector("[aria-current=true]");
  card?.focus({preventScroll:true});card?.scrollIntoView({block:"nearest"});
  sheet(true);
}
function entryDetails(article){
  const e=selectedEntry;
  for(const b of feed.querySelectorAll("[data-entry]"))b.setAttribute("aria-current",b.dataset.entry===e?.id);
  if(relation){
    const a=literature.get(relation.from),b=literature.get(relation.to);
    article.append(el("h2",t.relationship),badge(relation.kind,"purple"),
      button(a.title,()=>jumpEntry(a),"choice")," → ",button(b.title,()=>jumpEntry(b),"choice"),el("p",relation.reason));
  }else if(e){
    const tags=entryTags(e);tags.append(badge(branchNames.get(e.branch),"blue"));
    article.append(el("h2",e.title),tags,el("small",[authors(e),e.date].filter(Boolean).join(" · "),"metadata"));
    for(const k of ["short","details"])if(e[k])article.append(el("p",e[k]));
    for(const [key,cls] of [["skeptic","warn"],["impact","em"]])
      if(e[key])section(article,t[key],"callout "+cls).append(el("p",e[key]));
    if(e.sources.length)sourceChips(section(article,t.filesLabel),e.sources);
    const edges=links.filter(l=>l.from===e.id||l.to===e.id);
    if(edges.length){
      const area=section(article,t.links);
      for(const l of edges){
        const out=l.from===e.id,dest=literature.get(out?l.to:l.from);
        area.append(button(l.kind+(out?" → ":" ← ")+dest.title,()=>jumpEntry(dest),"choice"),el("small",l.reason));
      }
    }
    if(linkedIds(e).length)nodeLinks(section(article,t.linked,"workLinks"),linkedIds(e));
  }else article.append(el("p",t.noMatch));
  $("reading").replaceChildren(article);$("reading").scrollTop=0;$("detail").scrollTop=0;
}
$("fieldMode").onclick=()=>setMode("field");
$("stageMode").onclick=()=>setMode("list");
$("matrix").onclick=()=>{field.matrix=!field.matrix;setMode("field");};
