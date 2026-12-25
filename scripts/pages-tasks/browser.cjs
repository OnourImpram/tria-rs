// Actual browser task-finder controls on the same assembled Pages artifact.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
const root=__dirname;
const H=b=>createHash("sha256").update(b).digest("hex");
const catalog=JSON.parse(fs.readFileSync(path.join(root,"catalog.json")));
const expected=catalog.map(c=>c.id);
const src='https://github.com/OnourImpram/tria-rs/blob/4c5f6f0bab50547fada38fb4cb25a0ab9bf7e799/';
function contrast(a,b){
 const lum=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
}
async function rawRows(page){
 return page.locator('.sdk-task').evaluateAll(nodes=>nodes.map(n=>({id:n.dataset.sdkTask,visible:!n.hidden&&getComputedStyle(n).display!=='none',code:n.querySelector('pre code').textContent,source:n.querySelector('.sdk-task-links a').getAttribute('href')})));
}
async function inventory(page){
 const rows=await rawRows(page);
 assert.deepEqual(rows.map(r=>r.id),expected);
 for(let i=0;i<rows.length;i++){
  const r=rows[i],c=catalog[i],bytes=fs.readFileSync(path.join(root,'snippets',r.id+'.mjs'));
  assert.equal(r.code,bytes.toString("utf8"),'displayed bytes differ from actual executed snippet');
  assert.equal(r.source,src+c.source);
 }
 return rows;
}
async function visible(page,names){
 const rows=await rawRows(page);assert.deepEqual(rows.filter(r=>r.visible).map(r=>r.id),names);
 assert.equal(await page.locator('#sdk-task-status').textContent(),names.length+" of 6 tasks");
 assert.equal(await page.locator('#sdk-task-empty').isVisible(),!names.length);
}
async function validateWidth(page,width){
 const d=await page.evaluate(()=>({inner:innerWidth,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
 assert(d.inner===width&&d.client===width&&d.scroll<=width,"Unexpected viewport overflow");
 return d;
}
async function colorAndTargets(page){
 const data=await page.evaluate(()=>{
  const s=document.querySelector('#sdk-task-search'),b=document.querySelector('[data-sdk-topic="render"]'),a=document.querySelector('[data-sdk-topic="all"]');
  return {body:getComputedStyle(document.body).backgroundColor,border:getComputedStyle(s).borderColor,unselected:getComputedStyle(b).borderColor,
    selected:getComputedStyle(a).backgroundColor,selectedText:getComputedStyle(a).color,animation:getComputedStyle(a).animationName,transition:getComputedStyle(a).transitionDuration,
    targets:[...document.querySelectorAll('#sdk-task-tools input,#sdk-task-tools button,.sdk-task summary,.sdk-task .sdk-task-links a')].map(n=>[n.textContent||n.id,n.getBoundingClientRect().height])}
 });
 const c=s=>[...s.matchAll(/\d+/g)].slice(0,3).map(x=>+x[0]), bg=c(data.body);
 const inputContrast=contrast(c(data.border),bg),buttonContrast=contrast(c(data.unselected),bg),selectedContrast=contrast(c(data.selected),c(data.selectedText));
 assert(inputContrast>=3&&buttonContrast>=3&&selectedContrast>=4.5);
 assert(data.targets.every(x=>x[1]>=44));
 assert.equal(data.animation,"none");assert.equal(data.transition,"0s");
 return {inputContrast,buttonContrast,selectedContrast,targets:data.targets.length,transition:data.transition,animation:data.animation};
}

async function verifySdkTaskFinder({browser,base,origin,captureSignals,screenshot}) {
  const taskReport={scope:"Six static learning recipes, actual source/clipboard/discovery controls; not SDK unit-test totals",views:[]};
  for(const [label,width,height] of [["desktop",1440,900],["mobile",390,844]]){
   const ctx=await browser.newContext({viewport:{width,height},reducedMotion:"reduce",...(label==="mobile"?{isMobile:true,hasTouch:true}:{})});
   await ctx.grantPermissions(["clipboard-read","clipboard-write"],{origin});
   const page=await ctx.newPage();captureSignals(page,origin,label+"-sdk-tasks");await page.goto(base+"?preview=cpu&scene-search=physics#sdk-task-finder");
   await inventory(page);await visible(page,expected);
   const dimensions=await validateWidth(page,width),accessibility=await colorAndTargets(page),landing=await screenshot(page,label+"-sdk-tasks-all");
   const search=page.locator("#sdk-task-search"),reset=page.locator("#sdk-task-reset");
   await search.fill("PICKPIXEL");await visible(page,["render-and-pick"]);
   await search.fill("outline");await visible(page,["derive-mesh-edges"]);
   await search.fill("parent position");await visible(page,["parent-and-place"]);
   await reset.click();await visible(page,expected);assert(await search.evaluate(n=>document.activeElement===n));
   await page.locator('.sdk-task-topics [data-sdk-topic="scene"]').click();await visible(page,["parent-and-place","batch-node-transforms","share-and-release"]);
   await search.fill("ownership");await visible(page,["share-and-release"]);
   assert.equal(await page.locator('.sdk-task-topics [aria-pressed="true"]').getAttribute("data-sdk-topic"),"scene");
   const filtered=await screenshot(page,label+"-sdk-tasks-filtered");
   const u=new URL(page.url());assert.equal(u.searchParams.get('task-search'),'ownership');assert.equal(u.searchParams.get('task-topic'),'scene');
   assert.equal(u.searchParams.get('scene-search'),'physics');assert.equal(u.searchParams.get('preview'),'cpu');assert.equal(u.hash,'#sdk-task-finder');
   await page.reload();await visible(page,["share-and-release"]);assert.equal(await search.inputValue(),"ownership");
   await search.fill("no such task");await visible(page,[]);
   await reset.click();await visible(page,expected);
   // Actual clipboard roundtrip for every exact displayed complete snippet.
   const copied=[];
   for(const id of expected){
    const card=page.locator('[data-sdk-task="'+id+'"]');await card.locator('summary').focus();
    await page.keyboard.press("Space");assert(await card.locator("details").evaluate(x=>x.open));
    await page.keyboard.press("Tab");assert(await card.locator("pre").evaluate(x=>document.activeElement===x));
    await page.keyboard.press("Tab");assert(await card.locator(".sdk-task-copy").evaluate(x=>document.activeElement===x));
    await page.keyboard.press("Enter");
    await page.waitForFunction(id=>document.querySelector('[data-sdk-task="'+id+'"] .sdk-task-copy-status')?.textContent==="Copied the complete snippet.",id);
    const actual=await page.evaluate(()=>navigator.clipboard.readText());
    assert.equal(actual,fs.readFileSync(path.join(root,"snippets",id+".mjs"),"utf8"));
    copied.push({id,sha256:H(Buffer.from(actual)),bytes:Buffer.byteLength(actual)});
    assert(await card.locator(".sdk-task-copy").evaluate(x=>x.getBoundingClientRect().height>=44));
    await validateWidth(page,width);
    if(id==="render-and-pick") await screenshot(page,label+"-sdk-tasks-opened");
    await card.locator("summary").click();
   }
   await page.goto(base+"?other=keep&task-topic=__proto__&task-search="+encodeURIComponent("<img src=x onerror=alert(1)>")+"#sdk-task-finder");
   await visible(page,[]);assert.equal(await page.locator(".sdk-task-topics [aria-pressed=true]").getAttribute("data-sdk-topic"),"all");
   assert.equal(await search.inputValue(),"<img src=x onerror=alert(1)>"); assert.equal(await page.locator("img").count(),14); assert.equal(await page.locator('img[src="x"]').count(),0);
   assert.equal(new URL(page.url()).searchParams.get("other"),"keep");
   await page.goto(base+"?task-search="+"x".repeat(500)+"&other=keep#sdk-task-finder");await visible(page,[]);
   assert.equal((await search.inputValue()).length,120);assert.equal(new URL(page.url()).searchParams.get("task-search").length,120);
   assert.equal(new URL(page.url()).searchParams.get("other"),"keep");
   taskReport.views.push({label,dimensions,accessibility,landing,filtered,copied,keyboard:true,queryRestored:true,unknownTopicSafe:true,markupPlain:true,queryBound:120});
   await ctx.close();
  }
  const nojs=await browser.newContext({viewport:{width:390,height:844},javaScriptEnabled:false});
  const page=await nojs.newPage();captureSignals(page,origin,"no-js-sdk-tasks");await page.goto(base);
  const rows=await inventory(page);assert(rows.every(r=>r.visible));assert(!await page.locator("#sdk-task-tools").isVisible());
  const card=page.locator('[data-sdk-task="render-and-pick"]');await card.locator("summary").focus();await page.keyboard.press("Space");
  assert(await card.locator("details").evaluate(n=>n.open));assert(await card.locator("pre").isVisible());assert(!await card.locator(".sdk-task-copy").isVisible());
  taskReport.noJavaScript={visible:6,nativeDisclosure:true,copyHidden:true}; await nojs.close();
  const fallback=await browser.newContext();await fallback.addInitScript(()=>Object.defineProperty(navigator,"clipboard",{value:{writeText:async()=>{throw Error("synthetic denial")}}}));
  const blocker=await fallback.newPage();captureSignals(blocker,origin,"copy-denial-sdk-tasks");await blocker.goto(base);
  const one=blocker.locator('[data-sdk-task="render-and-pick"]');await one.locator("summary").click();await one.locator(".sdk-task-copy").click();
  assert.match(await one.locator(".sdk-task-copy-status").textContent(),/Clipboard unavailable; complete snippet selected/);
  const manual=await one.locator("textarea.sdk-task-manual-copy").evaluate(n=>({value:n.value,start:n.selectionStart,end:n.selectionEnd,focused:document.activeElement===n,readOnly:n.readOnly,hidden:n.hidden}));
  assert.equal(manual.value,fs.readFileSync(path.join(root,"snippets/render-and-pick.mjs"),"utf8"));
  assert.equal(manual.start,0);assert.equal(manual.end,manual.value.length);assert(manual.focused&&manual.readOnly&&!manual.hidden);
  taskReport.syntheticClipboardDenial={honest:true,exactReadonlyFieldSelection:true,bytes:Buffer.byteLength(manual.value)};await fallback.close();
  return taskReport;
}
module.exports={verifySdkTaskFinder};
