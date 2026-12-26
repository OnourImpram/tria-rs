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
 return page.locator('.sdk-task').evaluateAll(nodes=>nodes.map(n=>({id:n.dataset.sdkTask,visible:!n.hidden&&getComputedStyle(n).display!=='none',code:n.querySelector('pre code').textContent,source:n.querySelector('.sdk-task-links a').getAttribute('href'),download:[...n.querySelectorAll('a.sdk-task-download[download]')].map(a=>({href:a.getAttribute('href'),filename:a.getAttribute('download')})),fixtureDownload:[...n.querySelectorAll('a.sdk-task-fixture-download')].map(a=>({href:a.getAttribute('href'),filename:a.getAttribute('download')})),command:n.querySelector('.sdk-task-command code').textContent})));
}
async function inventory(page){
 const rows=await rawRows(page);
 assert.equal(await page.locator(".sdk-task > details.sdk-task-disclosure").count(),6);
 for(const id of expected){const card=page.locator('[data-sdk-task="'+id+'"]');assert.equal(await card.locator(":scope > details.sdk-task-disclosure > summary").count(),1);assert.equal(await card.locator(":scope > details").count(),(id==="share-and-release"||id==="render-and-pick"||id==="batch-node-transforms")?2:1);}
 assert.deepEqual(rows.map(r=>r.id),expected);
 for(let i=0;i<rows.length;i++){
  const r=rows[i],c=catalog[i],bytes=fs.readFileSync(path.join(root,'snippets',r.id+'.mjs'));
  assert.equal(r.code,bytes.toString("utf8"),'displayed bytes differ from actual executed snippet');
  assert.equal(r.source,src+c.source);
  assert.deepEqual(r.download,[{href:'recipes/'+r.id+'.mjs',filename:r.id+'.mjs'}]);
  const asset=r.id==='sample-a-model-clip';
  assert.deepEqual(r.fixtureDownload,asset?[{href:'recipes/ribbon.glb',filename:'ribbon.glb'}]:[]);
  assert.equal(r.command,'node '+r.id+'.mjs'+(asset?' ./ribbon.glb':''));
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

async function downloadRecipe(page,card,id,base){
 const link=card.locator('.sdk-task-download'),filename=id+'.mjs',relativePath='recipes/'+filename;
 assert(await link.isVisible());
 const a=await link.evaluate(n=>({height:n.getBoundingClientRect().height,
   bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,
   border:getComputedStyle(n).borderTopColor}));
 const c=s=>[...s.matchAll(/\d+/g)].slice(0,3).map(x=>+x[0]);
 const textContrast=contrast(c(a.color),c(a.bg)),borderContrast=contrast(c(a.border),c(a.bg));
 assert(a.height>=44&&textContrast>=4.5&&borderContrast>=3);
 await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
 const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
 assert.equal(download.suggestedFilename(),filename);
 assert.equal(download.url(),new URL(relativePath,base).href);
 assert.equal(await download.failure(),null);
 const raw=fs.readFileSync(await download.path());
 const canonical=fs.readFileSync(path.join(root,'snippets',filename));
 assert.deepEqual(raw,canonical,'downloaded bytes differ from executed canonical snippet');
 await download.delete();
 return {id,filename,relativePath,bytes:raw.length,sha256:H(raw),keyboard:true,
   access:{minHeight:a.height,textContrast,borderContrast}};
}

// A separate original binary download, not another .mjs or SDK test count.
async function downloadRibbonFixture(page,card,base){
 const link=card.locator('.sdk-task-fixture-download'),filename='ribbon.glb',relativePath='recipes/'+filename;
 assert.equal(await link.count(),1);assert(await link.isVisible());
 assert.equal(await link.getAttribute('href'),relativePath);
 assert.equal(await link.getAttribute('download'),filename);
 assert.equal(await card.locator('.sdk-task-links a').last().getAttribute('href'),src+'crates/tria-assets/fixtures/ribbon.glb');
 const a=await link.evaluate(n=>({height:n.getBoundingClientRect().height,
   bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,
   border:getComputedStyle(n).borderTopColor}));
 const c=s=>[...s.matchAll(/\d+/g)].slice(0,3).map(x=>+x[0]);
 const textContrast=contrast(c(a.color),c(a.bg)),borderContrast=contrast(c(a.border),c(a.bg));
 assert(a.height>=44&&textContrast>=4.5&&borderContrast>=3);
 await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
 const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
 assert.equal(download.suggestedFilename(),filename);
 assert.equal(download.url(),new URL(relativePath,base).href);
 assert.equal(await download.failure(),null);
 const raw=fs.readFileSync(await download.path());
 const canonical=fs.readFileSync(path.join(root,'../../crates/tria-assets/fixtures',filename));
 assert.equal(canonical.length,2664);
 assert.equal(H(canonical),'c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0');
 assert.deepEqual(raw,canonical,'downloaded bytes differ from the original recipe fixture');
 await download.delete();
 return {filename,relativePath,bytes:raw.length,sha256:H(raw),keyboard:true,
   access:{minHeight:a.height,textContrast,borderContrast},command:'node sample-a-model-clip.mjs ./ribbon.glb'};
}

async function verifySdkTaskFinder({browser,base,origin,captureSignals,screenshot}) {
  const taskReport={scope:"Six static learning recipes, actual source/clipboard/discovery controls; not SDK unit-test totals",views:[]};
  const downloads={scope:"Actual user-triggered native same-site file downloads, not script execution",views:[]};
  taskReport.recipeDownloads=downloads;
  const fixtureDownloads={scope:'Actual user-triggered original self-contained GLB fixture downloads, not SDK execution',views:[]};
  taskReport.fixtureDownloads=fixtureDownloads;
  for(const [label,width,height] of [["desktop",1440,900],["mobile",390,844]]){
   const ctx=await browser.newContext({acceptDownloads:true,viewport:{width,height},reducedMotion:"reduce",...(label==="mobile"?{isMobile:true,hasTouch:true}:{})});
   await ctx.grantPermissions(["clipboard-read","clipboard-write"],{origin});
   const page=await ctx.newPage();captureSignals(page,origin,label+"-sdk-tasks");
   const requests=[],recipePrefix=new URL('recipes/',base).pathname;
   page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(recipePrefix))requests.push(r.url());});
   await page.goto(base+"?preview=cpu&scene-search=physics#sdk-task-finder");
   await inventory(page);await visible(page,expected);
   const dimensions=await validateWidth(page,width),accessibility=await colorAndTargets(page),landing=await screenshot(page,label+"-sdk-tasks-all");
   assert.equal(requests.length,0,'recipe files must not fetch automatically');
   assert(await page.evaluate(prefix=>!performance.getEntriesByType('resource').some(e=>new URL(e.name).pathname.startsWith(prefix)),recipePrefix));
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
   const copied=[],downloaded=[];
   for(const id of expected){
    const card=page.locator('[data-sdk-task="'+id+'"]');await card.locator('.sdk-task-disclosure > summary').focus();
    await page.keyboard.press("Space");assert(await card.locator(".sdk-task-disclosure").evaluate(x=>x.open));
    await page.keyboard.press("Tab");assert(await card.locator("pre").evaluate(x=>document.activeElement===x));
    await page.keyboard.press("Tab");assert(await card.locator(".sdk-task-copy").evaluate(x=>document.activeElement===x));
    await page.keyboard.press("Enter");
    await page.waitForFunction(id=>document.querySelector('[data-sdk-task="'+id+'"] .sdk-task-copy-status')?.textContent==="Copied the complete snippet.",id);
    const actual=await page.evaluate(()=>navigator.clipboard.readText());
    assert.equal(actual,fs.readFileSync(path.join(root,"snippets",id+".mjs"),"utf8"));
    copied.push({id,sha256:H(Buffer.from(actual)),bytes:Buffer.byteLength(actual)});
    assert(await card.locator(".sdk-task-copy").evaluate(x=>x.getBoundingClientRect().height>=44));
    downloaded.push(await downloadRecipe(page,card,id,base));
    if(id==='sample-a-model-clip'){
     fixtureDownloads.views.push({label,download:await downloadRibbonFixture(page,card,base),initialRecipeRequests:0});
    }
    await validateWidth(page,width);
    if(id==="render-and-pick") await screenshot(page,label+"-sdk-tasks-opened");
    await card.locator(".sdk-task-disclosure > summary").click();
   }
   const requestsBeforeInvalidQuery=requests.length;
   await page.goto(base+"?other=keep&task-topic=__proto__&task-search="+encodeURIComponent("<img src=x onerror=alert(1)>")+"#sdk-task-finder");
   await visible(page,[]);assert.equal(await page.locator(".sdk-task-topics [aria-pressed=true]").getAttribute("data-sdk-topic"),"all");
   assert.equal(await search.inputValue(),"<img src=x onerror=alert(1)>"); assert.equal(await page.locator("img").count(),14); assert.equal(await page.locator('img[src="x"]').count(),0);
   assert.equal(new URL(page.url()).searchParams.get("other"),"keep");
   await inventory(page);
   assert.equal(requests.length,requestsBeforeInvalidQuery,'query cannot start recipe downloads');
   await page.goto(base+"?task-search="+"x".repeat(500)+"&other=keep#sdk-task-finder");await visible(page,[]);
   assert.equal((await search.inputValue()).length,120);assert.equal(new URL(page.url()).searchParams.get("task-search").length,120);
   assert.equal(new URL(page.url()).searchParams.get("other"),"keep");
   taskReport.views.push({label,dimensions,accessibility,landing,filtered,copied,keyboard:true,queryRestored:true,unknownTopicSafe:true,markupPlain:true,queryBound:120});
   downloads.views.push({label,files:downloaded,initialRecipeRequests:0,invalidQueryLinksExact:true});
   await ctx.close();
  }
  const nojs=await browser.newContext({acceptDownloads:true,viewport:{width:390,height:844},javaScriptEnabled:false});
  const page=await nojs.newPage();captureSignals(page,origin,"no-js-sdk-tasks");
  const noJsRequests=[],recipePrefix=new URL('recipes/',base).pathname;
  page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(recipePrefix))noJsRequests.push(r.url());});
  await page.goto(base);
  assert.equal(noJsRequests.length,0,'no-JavaScript recipe files must not fetch automatically');
  const rows=await inventory(page);assert(rows.every(r=>r.visible));assert(!await page.locator("#sdk-task-tools").isVisible());
  const card=page.locator('[data-sdk-task="render-and-pick"]');await card.locator(".sdk-task-disclosure > summary").focus();await page.keyboard.press("Space");
  assert(await card.locator(".sdk-task-disclosure").evaluate(n=>n.open));assert(await card.locator("pre").isVisible());assert(!await card.locator(".sdk-task-copy").isVisible());
  const noJsFiles=[];
  for(const id of expected){
   const node=page.locator('[data-sdk-task="'+id+'"]');
   const summary=node.locator('.sdk-task-disclosure > summary'),details=node.locator('.sdk-task-disclosure');
   if(!await details.evaluate(n=>n.open)){
    await summary.focus();assert(await summary.evaluate(n=>document.activeElement===n));
    await page.keyboard.press('Space');
   }
   assert(await details.evaluate(n=>n.open));
   noJsFiles.push(await downloadRecipe(page,node,id,base));
   if(id==='sample-a-model-clip'){
    fixtureDownloads.noJavaScript={native:true,download:await downloadRibbonFixture(page,node,base),initialRecipeRequests:0};
   }
   await summary.focus();assert(await summary.evaluate(n=>document.activeElement===n));
   await page.keyboard.press('Space');assert(!await details.evaluate(n=>n.open));
  }
  downloads.noJavaScript={files:noJsFiles,native:true};
  taskReport.noJavaScript={visible:6,nativeDisclosure:true,copyHidden:true}; await nojs.close();
  const fallback=await browser.newContext({acceptDownloads:true});await fallback.addInitScript(()=>Object.defineProperty(navigator,"clipboard",{value:{writeText:async()=>{throw Error("synthetic denial")}}}));
  const blocker=await fallback.newPage();captureSignals(blocker,origin,"copy-denial-sdk-tasks");await blocker.goto(base);
  const one=blocker.locator('[data-sdk-task="render-and-pick"]');await one.locator(".sdk-task-disclosure > summary").click();await one.locator(".sdk-task-copy").click();
  assert.match(await one.locator(".sdk-task-copy-status").textContent(),/Clipboard unavailable; complete snippet selected/);
  const manual=await one.locator("textarea.sdk-task-manual-copy").evaluate(n=>({value:n.value,start:n.selectionStart,end:n.selectionEnd,focused:document.activeElement===n,readOnly:n.readOnly,hidden:n.hidden}));
  assert.equal(manual.value,fs.readFileSync(path.join(root,"snippets/render-and-pick.mjs"),"utf8"));
  assert.equal(manual.start,0);assert.equal(manual.end,manual.value.length);assert(manual.focused&&manual.readOnly&&!manual.hidden);
  taskReport.syntheticClipboardDenial={honest:true,exactReadonlyFieldSelection:true,bytes:Buffer.byteLength(manual.value)};
  downloads.clipboardDenied=await downloadRecipe(blocker,one,'render-and-pick',base);
  await fallback.close();
  assert.deepEqual(fixtureDownloads.views.map(x=>x.label),['desktop','mobile']);
  assert(fixtureDownloads.noJavaScript.native);
  return taskReport;
}
module.exports={verifySdkTaskFinder};
