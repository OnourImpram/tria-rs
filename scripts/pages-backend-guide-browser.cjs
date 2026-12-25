// Real browser interactions for the backend decision guide and separate
// historical dynamic comparison. No adapter or rendering device is opened.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const routes = ["cpu", "asset-cpu", "webgpu", "webgl2"];
const names = ["CPU only", "CPU + assets", "WebGPU", "WebGL2"];
const source = "https://github.com/OnourImpram/tria-rs/blob/52030ffa162469f3e6af28c33c6acc27470b6224/";
const dynamicRows = [
  ["256 16 moving parents · 1,024 triangles", "17.25 / 19.90", "17.95 / 22.60"],
  ["1,024 64 moving parents · 4,096 triangles", "21.30 / 22.70", "20.05 / 22.70"],
];

async function selected(page, route) {
  assert.equal(await page.locator('input[name="backend-profile"]:checked').inputValue(),route);
  const panel=page.locator(".backend-guide-panel:not([hidden])");
  assert.equal(await panel.count(),1);
  assert.equal(await panel.getAttribute("data-backend-profile"),route);
  assert.equal(await page.locator("#backend-guide-status").textContent(),
    "Selected route: "+names[routes.indexOf(route)]+". No device has been tested.");
  assert.equal(await panel.locator("pre").count(),1);
  assert.equal(await panel.locator(".backend-guide-proof .backend-guide-verified").textContent(),"Verified · scoped");
  for(const link of await panel.locator("a").evaluateAll(nodes=>nodes.map(n=>n.getAttribute("href")))){
    assert(link.startsWith(source),"Unexpected guide source revision: "+link);
  }
}

async function contrastAndTargets(page,width) {
  const actual=await page.evaluate(()=>{
    const rgb=s=>[...s.matchAll(/[\d.]+/g)].slice(0,3).map(x=>+x[0]);
    const lum=s=>rgb(s).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4)
      .reduce((v,x,i)=>v+x*[.2126,.7152,.0722][i],0);
    const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
    const active=document.querySelector(".backend-guide-option:has(input:checked)");
    const inactive=document.querySelector(".backend-guide-option:not(:has(input:checked))");
    const s=getComputedStyle(active), u=getComputedStyle(inactive);
    const body=getComputedStyle(document.body);
    const fallback=document.querySelector(".backend-guide-fallback"),f=getComputedStyle(fallback);
    const code=getComputedStyle(document.querySelector(".backend-guide-panel:not([hidden]) pre"));
    const controls=[...document.querySelectorAll(".backend-guide-option, .backend-guide a, .dynamic-comparison a, .backend-guide-jump")]
      .filter(x=>x.getClientRects().length).map(x=>x.getBoundingClientRect().height);
    const badgeContrasts=[...document.querySelectorAll(".backend-guide-badge")].filter(x=>x.getClientRects().length)
      .map(x=>{const s=getComputedStyle(x);return ratio(s.color,s.backgroundColor);});
    return {inner:innerWidth,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,
      routeBorder:ratio(u.borderColor,body.backgroundColor),routeInterior:ratio(u.borderColor,u.backgroundColor),
      selectedContrast:ratio(s.color,s.backgroundColor),selectedSecondary:ratio(getComputedStyle(active.querySelector("small")).color,s.backgroundColor),
      selectedKicker:ratio(getComputedStyle(active.querySelector(".backend-guide-num")).color,s.backgroundColor),
      fallbackText:ratio(getComputedStyle(fallback.querySelector("div>p:not(.backend-guide-kicker)")).color,f.backgroundColor),
      codeContrast:ratio(code.color,code.backgroundColor),minBadgeContrast:Math.min(...badgeContrasts),
      controlCount:controls.length,minControlHeight:Math.min(...controls),transition:s.transitionDuration,animation:s.animationName};
  });
  assert.equal(actual.inner,width);assert.equal(actual.client,width);assert.equal(actual.scroll,width);
  assert(actual.routeBorder>=3&&actual.routeInterior>=3);
  for(const v of [actual.selectedContrast,actual.selectedSecondary,actual.selectedKicker,actual.fallbackText,actual.codeContrast,actual.minBadgeContrast]) assert(v>=4.5,"Insufficient guide contrast");
  assert(actual.minControlHeight>=44,"Guide target below 44 CSS px");
  assert.equal(actual.transition,"0s");assert.equal(actual.animation,"none");
  return actual;
}

async function dynamicEvidence(page) {
  const box=page.locator("#dynamic-comparison");
  assert(await box.isVisible());
  assert.equal(await box.locator("h2").innerText(),"Moving hierarchy. Mixed timings.");
  assert.equal(await box.locator("caption").innerText(),"Parent update through native queue-fence completion, milliseconds (lower is better)");
  const rows=await box.locator("tbody tr").evaluateAll(nodes=>nodes.map(row=>[...row.querySelectorAll("th,td")].map(n=>n.textContent.trim().replace(/\s+/g," "))));
  // <small> is a block in the layout; textContent needs an explicit space in HTML.
  assert.deepEqual(rows,dynamicRows);
  assert.equal(await page.locator("#comparison tbody tr").count(),2,"Historical static comparator must remain separate");
  const text=await box.innerText();
  assert.match(text,/small median differences went in opposite directions/);
  assert.match(text,/Exact historical R45 source d726a864/);
  assert.match(text,/Google SwiftShader fallback/);
  assert.match(text,/16 measured passes per route and workload/);
  assert.match(text,/Four independent phase image pairs per size were byte-identical, foreground IoU 1 and RGB MAE 0/);
  assert.match(text,/0\.961 \(mixed blocks, 0\.886 and 1\.033\)/);
  assert.match(text,/1\.062 \(blocks 1\.076 and 1\.049\)/);
  assert.match(text,/not GPU execution time, interactive FPS, a physical device comparison, or a cumulative speedup/);
  const links=await box.locator(".comparison-links a").evaluateAll(nodes=>nodes.map(n=>n.getAttribute("href")));
  assert.deepEqual(links,[
    "https://github.com/OnourImpram/tria-rs/actions/runs/51774887903/job/160060643317",
    "https://github.com/OnourImpram/tria-rs/blob/d726a8644b2efef3544d9582a1376e3e3d945a1b/docs/DYNAMIC_HIERARCHY_RUNNER.md"
  ]);
  return {rows,links,scope:"historical actual d726 hierarchy comparison; mixed software-adapter medians"};
}

async function captureRegion(page,selector,evidence,name) {
  const file=path.join(evidence,name+".png");
  const bytes=await page.locator(selector).screenshot({path:file,animations:"disabled"});
  return {name:path.basename(file),sha256:createHash("sha256").update(bytes).digest("hex"),bytes:bytes.length};
}

async function verifyBackendGuide({browser,base,origin,captureSignals,evidence}) {
  const result={scope:"Actual static backend decision guide and historical comparator UI; no local GPU probe or performance measurement",views:[]};
  for(const [label,width,height] of [["desktop",1440,900],["mobile",390,844]]){
    const context=await browser.newContext({viewport:{width,height},reducedMotion:"reduce",...(label==="mobile"?{isMobile:true,hasTouch:true}:{})});
    // Canary failures prove that merely selecting a route never requests a
    // canvas context or WebGPU adapter. Existing Studio launch is not invoked.
    await context.addInitScript(()=>{
      window.__backendGuideDeviceCalls=[];
      for(const [proto,method] of [[window.HTMLCanvasElement?.prototype,"getContext"],
        [window.OffscreenCanvas?.prototype,"getContext"],[window.GPU?.prototype,"requestAdapter"]]){
        if(!proto||typeof proto[method]!=="function")continue;
        Object.defineProperty(proto,method,{configurable:true,value:function(){
          window.__backendGuideDeviceCalls.push(method);
          throw Error("Backend guide must not probe device capability");
        }});
      }
    });
    const page=await context.newPage();captureSignals(page,origin,label+"-backend-guide");
    const search="?preview=cpu&scene-search=physics&scene-topic=motion&task-search=ownership&task-topic=scene&keep=1&keep=2#backend-guide";
    await page.goto(base+search);
    await selected(page,"cpu");
    assert.equal(await page.getByRole("group",{name:"Choose a route"}).count(),1);
    const found=[];
    for(const route of ["asset-cpu","cpu","webgpu","webgl2"]){
      await page.locator('label[for="backend-'+route+'"]').click();
      await selected(page,route);
      const u=new URL(page.url());
      for(const [key,value] of Object.entries({"backend-profile":route,"preview":"cpu","scene-search":"physics",
        "scene-topic":"motion","task-search":"ownership","task-topic":"scene"}))assert.equal(u.searchParams.get(key),value);
      assert.deepEqual(u.searchParams.getAll("keep"),["1","2"]);
      assert.equal(u.hash,"#backend-guide");
      const access=await contrastAndTargets(page,width);
      assert.equal(await page.evaluate(()=>window.__backendGuideDeviceCalls.length),0);
      found.push({route,access,screenshot:await captureRegion(page,"#backend-guide",evidence,label+"-backend-"+route)});
    }
    await page.reload();await selected(page,"webgl2");
    await page.locator("#backend-webgl2").focus();await page.keyboard.press("ArrowLeft");await selected(page,"webgpu");
    assert.deepEqual(await page.evaluate(()=>({active:document.activeElement.id,
      outline:getComputedStyle(document.activeElement.closest("label")).outlineStyle,
      width:getComputedStyle(document.activeElement.closest("label")).outlineWidth})),{active:"backend-webgpu",outline:"solid",width:"3px"});
    // Both existing discovery controls preserve the selected route.
    await page.locator("#gallery-search").fill("shader");
    assert.equal(new URL(page.url()).searchParams.get("backend-profile"),"webgpu");
    await page.locator("#sdk-task-search").fill("pickPixel");
    assert.equal(new URL(page.url()).searchParams.get("backend-profile"),"webgpu");
    await page.evaluate(()=>history.pushState(null,"","?backend-profile=asset-cpu&scene-search=physics#backend-guide"));
    await page.goBack();await selected(page,"webgpu");
    await page.goForward();await selected(page,"asset-cpu");
    assert.equal(await page.evaluate(()=>window.__backendGuideDeviceCalls.length),0);
    await page.goto(base+"?backend-profile="+encodeURIComponent("<img src=x onerror=alert(1)>")+"&scene-search=physics#backend-guide");
    await selected(page,"cpu");assert.equal(await page.locator('img[src="x"]').count(),0);
    assert.equal(await page.evaluate(()=>window.__backendGuideDeviceCalls.length),0);
    await page.goto(base+"?backend-profile=webgpu&backend-profile=webgl2");
    await selected(page,"cpu");await page.locator('label[for="backend-asset-cpu"]').click();
    assert.deepEqual(new URL(page.url()).searchParams.getAll("backend-profile"),["asset-cpu"]);
    assert.equal(await page.evaluate(()=>window.__backendGuideDeviceCalls.length),0);
    const dynamic=await dynamicEvidence(page);
    dynamic.screenshot=await captureRegion(page,"#dynamic-comparison",evidence,label+"-dynamic-evidence");
    result.views.push({label,width,routes:found,dynamic,keyboard:true,queryPreserved:true,historyRoundTrip:true,unknownAndDuplicateSafe:true,deviceCalls:0});
    await context.close();
    const staticContext=await browser.newContext({viewport:{width,height},javaScriptEnabled:false,reducedMotion:"reduce"});
    const staticPage=await staticContext.newPage();captureSignals(staticPage,origin,label+"-backend-guide-no-js");
    await staticPage.goto(base+"?backend-profile=webgpu#backend-guide");
    assert.equal(await staticPage.locator(".backend-guide-panel:visible").count(),4);
    assert.equal(await staticPage.locator("#backend-guide-select:visible").count(),0);
    assert.equal(await staticPage.locator(".backend-guide-proof:visible").count(),4);
    const dimensions=await staticPage.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth]);
    assert.deepEqual(dimensions,[width,width]);
    await dynamicEvidence(staticPage);
    result.views.at(-1).noJS={visibleRoutes:4,dynamicVisible:true,screenshot:await captureRegion(staticPage,"#backend-guide",evidence,label+"-backend-no-js")};
    await staticContext.close();
  }
  return result;
}
module.exports={verifyBackendGuide};
