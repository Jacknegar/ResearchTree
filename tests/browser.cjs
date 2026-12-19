// Optional development check. Node and Playwright are never shipped with the reader.
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const root = path.resolve(__dirname, "..");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "yanji-tests-"));
const otherDrive = path.parse(root).root.toLowerCase() !== path.parse(tmp).root.toLowerCase();
function render(project, name, lang="zh") {
  const output = path.join(tmp, name+".html");
  execFileSync(process.env.PYTHON || "python3", [path.join(root,"scripts/research_tree.py"),
    "--repo",project,"--lang",lang,"sync","--out",output]);
  return pathToFileURL(output).href;
}
function fixture() {
  const folder=path.join(tmp,"test"), records=path.join(folder,".research-tree","nodes");
  fs.mkdirSync(records,{recursive:true});
  const rows=[
    ["a","1000 ms","18.75%","cap64"],
    ["b","1 s","56.25%","cap512"],
    ["c","900 ms","25%","cap64"],
  ];
  for(const [id,latency,acc,protocol] of rows) {
    const meta={id, title:id, metrics:[
      {name:"latency",value:latency,scope:"same"},
      {name:"accuracy",value:acc,protocol},
      {name:"other",value:acc},
    ]};
    fs.writeFileSync(path.join(records,id+".md"),["```research-node",JSON.stringify(meta),"```",""].join("\n"));
  }
  return render(folder,"metrics");
}
function changesFixture() {
  const folder=path.join(tmp,"tracked"),records=path.join(folder,".research-tree","nodes");
  fs.mkdirSync(records,{recursive:true});
  function add(id,parent,status="completed",value=10){
    const meta={id,title:id,status,parents:parent?[{id:parent,kind:"follows"}]:[],
      metrics:[{name:"p95",value,unit:"ms",protocol:"fixed"}]};
    fs.writeFileSync(path.join(records,id+".md"),["```research-node",JSON.stringify(meta),"```",""].join("\n"));
  }
  function cli(...args){
    return execFileSync(process.env.PYTHON||"python3",[path.join(root,"scripts/research_tree.py"),"--repo",folder,"--lang","en",...args],
      {encoding:"utf8"});
  }
  for(let i=0;i<24;i++)add("n"+i,i?"n"+(i-1):null,"running");
  const snapshot=cli("start").match(/^snapshot ([a-f0-9]+)/m)[1];
  cli("ack",snapshot);
  add("n0",null,"completed",7);
  add("n3","n2","blocked");
  return render(folder,"updates","en");
}
const injected='<img src=x onerror="window.__xss=1">';
function stressFixture(){
  const dir=path.join(tmp,"stress"),meta=path.join(dir,".research-tree");
  fs.mkdirSync(path.join(meta,"nodes"),{recursive:true});
  const long="缓存 compression WWW 数据检索 ".repeat(20);
  const branches=Array.from({length:8},(_,i)=>({id:"b"+i,title:"Branch "+i}));
  const entries=branches.map(({id},i)=>({id:"e"+i,branch:id,type:"paper",title:injected,details:injected}));
  fs.writeFileSync(path.join(meta,"landscape.json"),JSON.stringify({version:1,branches,entries}));
  for(const id of ["a","b"]){
    const row={id,title:injected+long,stage:long,parents:id==="b"?[{id:"a",kind:"tests"}]:[],
      metrics:[{name:"latency",value:10,unit:"ms",protocol:"fixed",scope:id==="a"?"warm":"cold"}]};
    fs.writeFileSync(path.join(meta,"nodes",id+".md"),["```research-node",JSON.stringify(row),"```","",
      "## Observation",long,"## Decision",long].join("\n"));
  }
  return render(dir,"stress");
}
async function containment(page){
  assert.ok(await page.locator("#workSvg .node").evaluateAll(nodes=>nodes.length>0&&nodes.every(node=>{
    const r=node.querySelector("rect").getBBox(),texts=[...node.querySelectorAll("text")];
    return texts.length>0&&texts.every(text=>{
      const b=text.getBBox();
      return text.textContent.trim()&&b.x>=r.x&&b.y>=r.y&&b.x+b.width<=r.x+r.width&&b.y+b.height<=r.y+r.height;
    });
  })),"work card text escaped bounds");
}
async function atlasChecks(page){
  const project=path.join(root,"examples/atlas");
  const find=q=>page.locator(q),click=q=>find(q).click(),text=q=>find(q).innerText();
  const pill=(key,value)=>click('[data-filter="'+key+'"] [data-value="'+value+'"]');
  const selected=()=>find("#feed [data-entry][aria-current=true]").getAttribute("data-entry");
  const tree='[data-view="tree"]',back='[data-view="list"]';
  const demo=render(project,"atlas");
  await page.setViewportSize({width:1440,height:900});
  for(const lang of ["zh","en"]){
    const url=lang==="zh"?demo:render(project,"atlas-en","en");
    for(const theme of ["light","dark"]){
      await page.goto("about:blank");
      await page.goto(url);
      if(await page.evaluate(()=>document.documentElement.dataset.theme)!==theme)await click("#theme");
      assert.equal(await page.evaluate(()=>document.documentElement.dataset.theme),theme);
      assert.equal(await find("#phyloSvg .fieldBranch").count(),5);
      assert.equal(await find("#phyloSvg .relationship").count(),5);
      assert.equal(await find("#relationships button").count(),5);
      assert.equal(await find("#feed .wcard").count(),12);
      if(lang==="en")assert.doesNotMatch(await text("body"),/[一-鿿]/);
      await click("#collapse");
      assert.equal(await find(".branch[open]").count(),0);
      await click("#expand");
      await pill("branch","audit");
      assert.equal(await find(".wcard").count(),3);
      await pill("type","critique");
      assert.equal(await find(".wcard").count(),2);
      await pill("verified","disputed");
      assert.equal(await selected(),"miss");
      await click("#following");
      assert.equal(await selected(),"bias");
      assert.ok(await find("#following").isDisabled());
      await click("#prev");
      await click("#matrix");
      assert.equal(await selected(),"miss");
      await click('tr[data-entry="bias"]');
      assert.equal(await text("#reading h2"),"Rare-key selection bias");
      await click("#matrix");
      assert.equal(await selected(),"bias");
      await pill("verified","verified");
      assert.equal(await find(".wcard").count(),0);
      await pill("type","ours");
      assert.equal(await selected(),"scope");
      await page.keyboard.press("/");
      await find("#search").fill("warm-only");
      await click("#stageMode");
      assert.equal(await find(".wcard").count(),10);
      await find("#filter").selectOption("negative");
      assert.equal(await find(".wcard").count(),2);
      await find(".wcard").first().click();
      await click("#following");
      assert.ok(await find("#following").isDisabled());
      await click("#prev");
      assert.ok(await find("#prev").isDisabled());
      await click(tree);
      await click(back);
      assert.equal(await find("#filter").inputValue(),"negative");
      await click("#fieldMode");
      assert.equal(await find("#search").inputValue(),"warm-only");
      assert.equal(await selected(),"scope");
      const edge=find("#phyloSvg .relationship").first();
      await edge.scrollIntoViewIfNeeded();
      const point=await edge.locator("path").last().evaluate(p=>{
        const pt=p.getPointAtLength(p.getTotalLength()/2).matrixTransform(p.getScreenCTM());
        return {x:pt.x,y:pt.y};
      });
      await page.mouse.click(point.x,point.y);
      assert.match(await text("#reading"),/Thresholds require fixed ordering/);
      await find("#relationships button").nth(1).click();
      assert.match(await text("#reading"),/Store gaps/);
      await edge.press("Enter");
      assert.match(await text("#reading"),/Thresholds require fixed ordering/);
      await click('[data-entry="scope"]');
      assert.equal(await find("#reading .callout").count(),2);
      assert.ok(await find(otherDrive?"#reading div.source":"#reading a.source").isVisible());
      await click(".workLinks button");
      assert.equal(await find(".node[aria-current=true]").getAttribute("data-id"),"limit");
      for(const selector of [".held.em",".retracted.bad",".acceptance .warn",".linkedGates",".literature"])
        assert.ok(await find("#reading "+selector).isVisible(),selector);
      assert.match(await text("#reading"),/SHA-256/);
      assert.equal(await find("#stops .lstep").count(),4);
      assert.equal(await find("#phases .tstep").count(),5);
      assert.equal(await find("#checks .gate").count(),4);
      assert.match(await text("#reviewIntro"),/仅预览|preview/);
      if(lang==="en")assert.doesNotMatch(await text("body"),/[一-鿿]/);
      const before=await text("#checks");
      assert.match(await text("#outcome"),/Hold launch/);
      await find("#scenarios button").nth(1).click();
      assert.match(await text("#outcome"),/Allow pilot/);
      assert.equal(await text("#checks"),before);
      assert.match(await text("#scenarios .matches"),/Cold miss/);
      await click(".retracted button");
      assert.equal(await find(".node[aria-current=true]").getAttribute("data-id"),"packed");
      assert.match(await text("#reading .withdrawn"),/even after restart/);
      assert.equal(await find("#reading .held").count(),0);
      await click(".revised button");
      await click(".literature button");
      assert.equal(await selected(),"scope");
      assert.equal(await find("#search").inputValue(),"warm-only");
      assert.equal(await find('.pill.on[data-value="ours"]').count(),1);
    }
  }
  await page.goto(stressFixture());
  assert.equal(await find(".fieldBranch").count(),7);
  await find("#stageLegend button").last().click();
  assert.equal(await find(".fieldBranch").count(),1);
  assert.equal(await text("#reading h2"),injected);
  await click(tree);
  assert.ok((await text("#reading h2")).startsWith(injected));
  assert.equal(await find("img").count(),0);
  assert.equal(await page.evaluate(()=>window.__xss),undefined);
  await containment(page);
  await click("#tools summary");
  await click("#direction");
  await containment(page);
  await click(back);
  await click('[data-view="metrics"]');
  assert.equal(await find(".delta-tag").last().innerText(),"对照条件不同");
  for(const [width,height] of [[320,700],[375,812],[768,1024],[844,390],[1024,768],[1440,900]]){
    await page.setViewportSize({width,height});
    await page.goto("about:blank");
    await page.goto(demo);
    const fits=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"atlas "+width);
    await fits();
    const card=find(".wcard").first();
    await card.click();
    if(width<761){
      assert.ok(await find("#detail.open").isVisible());
      await page.keyboard.press("Escape");
      assert.ok(await card.evaluate(el=>document.activeElement===el));
    }
    await click("#matrix");
    await fits();
    await click(tree);
    await fits();
    await containment(page);
    if(width<761){
      const node=find('.node[data-id="limit"]');
      await node.press("Enter");
      await click("#close");
      assert.ok(await node.evaluate(el=>document.activeElement===el));
    }
  }
  console.log("PASS · dual atlas, claims, preview, scope, containment, injection and mobile focus");
}
async function test() {
  const demo=render(path.join(root,"examples/search"),"example");
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:["--disable-gpu"]});
  const issues=[];
  try {
    const page=await browser.newPage({offline:true,reducedMotion:"reduce",viewport:{width:1440,height:940}});
    page.setDefaultTimeout(3500);
    page.on("request",r=>{if(!r.url().startsWith("file:"))issues.push(r.url());});
    page.on("pageerror",e=>issues.push(e.message));
    await page.goto(demo);
    const locator=q=>page.locator(q),click=async q=>locator(q).click();
    assert.ok(await locator("#atlasMap").isVisible());
    assert.equal(await locator(".prop-grid .prop").count(),3);
    assert.equal(await locator("#phyloSvg .svg-node").count(),8);
    assert.equal(await locator(".branch").count(),5);
    assert.equal(await locator(".wcard").count(),8);
    await click("#collapse");
    assert.equal(await locator(".branch[open]").count(),0);
    await click("#expand");
    await click('#phyloSvg [aria-label="③ 缓存"]');
    assert.equal(await locator(".wcard").count(),2);
    await click("#facets .pill:first-of-type");
    await page.keyboard.press("2");
    assert.ok(await locator("#workSvg").isVisible());
    assert.equal(await locator(".node[aria-current=true]").getAttribute("data-id"),"03-cache");
    assert.doesNotMatch(await locator("#reviewPanel").innerText(),/G1\s*·/);
    await click("#focusCard");
    assert.equal(await locator(".node[aria-current=true]").getAttribute("data-id"),"06-merge");
    assert.equal(await locator(".ladder .lstep").count(),4);
    await click("#scenarios .pill:last-child");
    assert.match(await locator("#outcome").innerText(),/低内存/);
    assert.equal(await locator(".node").count(),8);
    assert.equal(await locator(".wires path").count(),8);
    assert.equal(await locator(".tip-active").count(),4);
    if(otherDrive){
      assert.equal(await locator("#reading a").count(),0);
      assert.equal(await locator("#reading div.source").count(),2);
      assert.match(await locator("#reading").innerText(),/附件在其他盘/);
    }else{
      assert.equal(await locator("#reading a").count(),2);
    }
    await click('[data-id="03-cache"]');
    assert.match(await locator("#reading").innerText(),/暂停整页缓存/);
    assert.equal(await locator("#reading .badge.green").count(),1);
    assert.equal(await locator("#reading .badge.amber").count(),1);
    await click("#tools summary");
    await click("#direction");
    assert.equal(await locator("#direction").getAttribute("aria-pressed"),"false");
    await click("#direction");
    await click("#path");
    assert.equal(await locator(".node").count(),6);
    await click("#path");
    await click("#plus");
    await click("#fit");
    await click("#locate");
    await click("#tools summary");
    await page.keyboard.press("/");
    assert.equal(await page.evaluate(()=>document.activeElement.id),"search");
    await locator("#search").fill("暂停整页缓存");
    assert.equal(await locator(".item").count(),1);
    await page.keyboard.press("Escape");
    await page.keyboard.press("1");
    await locator("#filter").selectOption("joins");
    assert.equal(await locator(".item").count(),1);
    await click('[data-view="tree"]');
    await click("#guide");
    assert.match(await locator("#tourStep").innerText(),/1 \/ 5/);
    await page.keyboard.press("ArrowDown");
    assert.match(await locator("#tourTitle").innerText(),/负结果/);
    await click("#tourNext");
    assert.match(await locator("#tourTitle").innerText(),/修正/);
    await click("#tourNext");
    assert.match(await locator("#tourTitle").innerText(),/汇合/);
    await click("#tourClose");
    assert.ok(await locator("#tour").isHidden());
    await click('[data-view="list"]');
    await click('[data-view="changes"]');
    assert.match(await locator("#feed").innerText(),/首次盘点/);
    await click("#share");
    assert.match(await locator("textarea").inputValue(),/负结果/);
    await page.keyboard.press("Escape");
    await click("#theme");
    assert.equal(await page.evaluate(()=>document.documentElement.dataset.theme),"dark");
    await page.goto(fixture());
    await click('[data-view="metrics"]');
    const cells=await locator(".delta-tag").allTextContents();
    assert.deepEqual(cells.slice(3),["Δ 0 ms","对照条件不同","缺少共同对照条件","Δ -100 ms","Δ +6.25 pp","缺少共同对照条件"]);
    await locator("#baseline").selectOption("b");
    assert.equal(await locator(".delta-tag").first().innerText(),"Δ 0 s");
    console.log("PASS · branch focus, 8 edges, status/outcome, search, handoff, keyboard, dark mode and metric guards");
    const updates=changesFixture();
    await page.goto(updates);
    assert.equal(await locator(".bubble").innerText(),"2");
    await click('[data-view="tree"]');
    assert.equal(await locator(".node[data-change]").count(),2);
    assert.ok(await locator("#minimap").isVisible());
    await locator("#minimap").click({position:{x:60,y:15}});
    assert.equal(await locator("#viewport").evaluate(el=>el.scrollTop),0);
    await locator("#minimap").press("ArrowDown");
    assert.ok(await locator("#viewport").evaluate(el=>el.scrollTop>0));
    await click("#tools summary");
    await click("#toggleMap");
    assert.ok(await locator("#minimap").isHidden());
    await click('[data-view="list"]');
    await click('[data-view="changes"]');
    assert.equal(await locator(".item").count(),24);
    assert.match(await locator("#feed").innerText(),/Downstream · 22/);
    await click('.item[data-id="n0"]');
    assert.deepEqual(await locator(".pair").evaluateAll(rows=>rows.map(row=>[...row.children].map(c=>c.textContent))),
      [["Execution","Running","→","Completed"],["p95","10","→","7 ms"]]);
    await click("#share");
    assert.match(await locator("textarea").inputValue(),/p95 10 → 7 ms/);
    await page.keyboard.press("Escape");
    await click(".changeHead button");
    assert.equal(await locator("#tourStep").innerText(),"Changes 1 / 2");
    await click("#tourNext");
    assert.match(await locator("#tourTitle").innerText(),/Changed.*n3/);
    assert.match(await locator(".pair").innerText(),/Running\s*→\s*Blocked/);
    await page.keyboard.press("Escape");
    await click('[data-view="list"]');
    await click('[data-view="changes"]');
    await click('.item[data-id="n4"]');
    await click(".deltaBox .choice");
    assert.equal(await locator("#reading h2").innerText(),"n3");
    assert.ok(await locator("a.linkButton").isVisible());
    await click("button.linkButton");
    assert.ok(await locator('.node[data-id="n3"][aria-current="true"]').isVisible());
    console.log("PASS · changed statuses, numeric pairs, folded pending rows, downstream links, map, export and both tours");
    for(const [width,height] of [[320,700],[375,812],[768,1024],[844,390],[1024,768],[1440,900]]) {
      await page.setViewportSize({width,height});
      await page.goto(demo);
      assert.ok(await locator("#phyloSvg").isVisible());
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"atlas overflow "+width);
      await click('[data-view="tree"]');
      await page.waitForFunction(()=>document.querySelectorAll(".node").length===8);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,"overflow "+width);
      await click('[data-id="06-merge"]');
      if(width<761) {
        assert.ok(await locator("#detail.open").isVisible());
        await click("#close");
        assert.ok(!await locator("#detail").isVisible());
        await click('[data-id="03-cache"]');
        await page.keyboard.press("Escape");
        assert.ok(!await locator("#detail").isVisible());
        await click("#guide");
        await click("#tourNext");
        await click("#tourTitle");
        assert.ok(await locator("#detail.open").isVisible());
        assert.match(await locator("#reading").innerText(),/暂停整页缓存/);
        await click("#close");
        await click("#tourClose");
      }
      await page.goto(updates);
      await click('[data-view="changes"]');
      await click(".changeHead button");
      await click("#tourNext");
      assert.equal(await locator("#workSvg .node[data-change]").count(),2);
      assert.ok(await page.locator(".node text").evaluateAll(tags=>tags.length>0&&tags.every(tag=>tag.getBBox().width<=tag.parentNode.querySelector("rect").getBBox().width)));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert.ok(await page.evaluate(()=>document.getElementById("tour").scrollWidth<=document.getElementById("tour").clientWidth));
      assert.ok(await page.evaluate(()=>document.getAnimations().length===0));
      console.log("PASS ·",width,height,"horizontal fit, selection and reduced motion");
    }
    await atlasChecks(page);
    assert.deepEqual(issues,[]);
  } finally { await browser.close(); }
}
test().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>fs.rmSync(tmp,{recursive:true,force:true}));

