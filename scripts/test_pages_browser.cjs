// Actual browser proof of the generated GitHub Pages site at a repository subpath.
// Requires the existing pinned Playwright test tooling; no production dependency.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require('playwright');
const {score, assertPicture} = require('./browser-evidence.cjs');
const {verifySdkTaskFinder} = require('./pages-tasks/browser.cjs');
const {verifyAnimationExport} = require('./pages-tasks/animation-export-browser.cjs');
const {verifyMeshSnapshot} = require('./pages-tasks/mesh-snapshot-browser.cjs');
const {verifyMaterialVariantLesson} = require('./pages-tasks/material-variant-browser.cjs');
const {verifyAtomicGrouping} = require('./pages-tasks/atomic-grouping-browser.cjs');
const {verifyUniqueGeometry} = require('./pages-tasks/unique-geometry-browser.cjs');
const {verifyTextureInspection} = require('./pages-tasks/texture-inspection-browser.cjs');
const {verifySceneJsonLesson} = require('./pages-tasks/scene-json-browser.cjs');
const {verifyNormalRepairLesson} = require('./pages-tasks/normal-repair-browser.cjs');
const {verifyBackendGuide} = require('./pages-backend-guide-browser.cjs');
const {verifyDeveloperIndex} = require('./pages-developer-index-browser.cjs');
const {verifyStudioPreset,verifyStudioSource} = require('./pages-studio-preset-browser.cjs');
const {verifyMaterialLab} = require('./pages-material-lab-browser.cjs');
const {verifyMigration} = require('./pages-migration-browser.cjs');
const {view:hierarchyView,target:hierarchyTarget} = require('./r64-studio-hierarchy/hierarchy-keyboard-browser.cjs');

const root = fs.realpathSync(path.resolve(process.argv[2] || 'pages'));
const evidence = path.resolve(process.argv[3] || 'dist/pages-browser-evidence');
fs.mkdirSync(evidence, {recursive:true});
const prefix = '/tria-rs/';
const MIME = {'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8',
  '.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.png':'image/png','.jpg':'image/jpeg',
  '.jpeg':'image/jpeg','.webp':'image/webp','.avif':'image/avif','.svg':'image/svg+xml','.glb':'model/gltf-binary','.txt':'text/plain; charset=utf-8'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const report = {scope:'Actual local HTTP built Pages preview and CPU/WASM canvas; not a live GPU or deployed-site claim',
  status:'running',views:[],errors:[],externalRequests:[],httpFailures:[]};

function serve() {
  return new Promise((resolve,reject)=>{
    const server=http.createServer((req,res)=>{
      try {
        const pathname=new URL(req.url,'http://127.0.0.1').pathname;
        if (pathname===prefix+'favicon.ico' || pathname==='/favicon.ico') {res.writeHead(204).end();return;}
        if (!pathname.startsWith(prefix)) {res.writeHead(404).end();return;}
        let rel=decodeURIComponent(pathname.slice(prefix.length));
        if(rel==='' || rel.endsWith('/')) rel+='index.html';
        const file=path.resolve(root,rel);
        assert(file.startsWith(root+path.sep));
        assert(fs.realpathSync(file)===file && fs.statSync(file).isFile());
        const ext=path.extname(file).toLowerCase();
        assert(MIME[ext], 'Unexpected resource extension: '+ext);
        res.writeHead(200,{'Content-Type':MIME[ext],'Cache-Control':'no-store'});
        res.end(fs.readFileSync(file));
      } catch {
        res.writeHead(404).end();
      }
    });
    server.once('error',reject);
    server.listen(0,'127.0.0.1',()=>resolve(server));
  });
}

function captureSignals(page, origin, label) {
  page.on('pageerror',e=>report.errors.push({label,kind:'pageerror',message:e.message}));
  page.on('console',m=>{if(m.type()==='error') report.errors.push({label,kind:'console',message:m.text()});});
  page.on('request',r=>{
    const url=r.url();
    if(/^https?:/.test(url) && new URL(url).origin!==origin) report.externalRequests.push({label,url});
  });
  page.on('response',r=>{
    if(r.status()>=400) report.httpFailures.push({label,url:r.url(),status:r.status()});
  });
  page.on('requestfailed',r=>{
    if(r.failure()?.errorText==='net::ERR_ABORTED') return; // documented navigation cancellation, not an HTTP 4xx
    report.httpFailures.push({label,url:r.url(),error:r.failure()?.errorText});
  });
}

// R64: use the exact old/red and corrected/green browser oracle unchanged.
// The raw view record stays outside published Pages; a second, independent
// Python gate replays every keyboard/control observation against the build.
async function verifyHierarchyKeyboard(browser,base,origin) {
  const folder=path.join(__dirname,'r64-studio-hierarchy');
  const studio=fs.readFileSync(path.join(root,'studio/index.html'));
  const raw={schema:'tria-pages-studio-hierarchy-v1',
    scope:'Actual built Studio CPU WASM hierarchy keyboard and focus only',
    studio:{bytes:studio.length,sha256:sha(studio)},
    fixtures:{browser:sha(fs.readFileSync(path.join(folder,'hierarchy-keyboard-browser.cjs'))),
      guard:sha(fs.readFileSync(path.join(folder,'verify-hierarchy-keyboard.py')))},
    playwright:require('playwright/package.json').version,browser:browser.version(),
    views:[],signals:{errors:[],external:[],http:[]},targetPassed:false};
  assert.equal(raw.playwright,'1.62.1');
  try {
    for(const [label,w,h] of [['desktop',1440,900],['mobile',390,844]])
      raw.views.push(await hierarchyView(browser,base,origin,label,w,h,raw.signals));
    raw.targetPassed=raw.views.every(hierarchyTarget);
  } finally {
    // Preserve complete/partial actual observations even on a genuine failure;
    // never overwrite an earlier evidence file.
    const bytes=Buffer.from(JSON.stringify(raw,null,2)+'\n');
    const name='studio-hierarchy-report.json';
    fs.writeFileSync(path.join(evidence,name),bytes,{flag:'wx'});
    report.hierarchyKeyboard={name,bytes:bytes.length,sha256:sha(bytes),studioSha256:raw.studio.sha256,
      views:raw.views.map(v=>v.label),keyboardDirections:raw.views.reduce((n,v)=>n+v.navigation.length,0),
      nativeHealthyControls:raw.views.length*4,targetPassed:raw.targetPassed};
  }
  assert.deepEqual(raw.signals,{errors:[],external:[],http:[]},'Hierarchy browser fixture is not healthy');
  assert.equal(raw.views.length,2);
  assert(raw.targetPassed,'Hierarchy keyboard/focus regression');
}

async function screenshot(page,label,options={}) {
  const file=path.join(evidence,label+'.png');
  const data=await page.screenshot({path:file,...options});
  return {name:path.basename(file),sha256:sha(data),bytes:data.length};
}

async function widthCheck(frame, expected, tag) {
  const d=await frame.evaluate(()=>({inner:innerWidth,client:document.documentElement.clientWidth,
    scroll:document.documentElement.scrollWidth}));
  assert(d.scroll<=expected+1 && d.inner<=expected+1,'Horizontal page overflow at '+tag+': '+JSON.stringify(d));
  return {...d,expected};
}

async function cpuWitness(page, frame, scene, name, label) {
  await frame.waitForFunction(({scene,name})=>{
    const c=document.getElementById('cpu');
    return c && !c.hidden && c.width>0 && c.height>0 &&
      c.dataset.renderedScene===String(scene) && Number(c.dataset.renderSerial)>0 &&
      document.getElementById('backend')?.textContent.includes('CPU') &&
      document.getElementById('name')?.textContent===name;
  },{scene,name},{timeout:60000});
  // Existing graphics smoke briefly isolates the canvas using visibility:hidden.
  // Reduced motion must not introduce a visibility transition on nonanimated HUD text.
  const hudIsolation=await frame.evaluate(async()=>{
    const hud=document.getElementById('backend');
    const before={text:hud.innerText,visibility:getComputedStyle(hud).visibility,
      transition:getComputedStyle(hud).transitionDuration};
    const style=document.createElement('style');
    style.textContent='body *:not(canvas):not(:has(canvas)) {visibility:hidden !important;}';
    document.head.append(style);
    try {
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      const isolated=getComputedStyle(hud).visibility;
      style.remove();
      const after={text:hud.innerText,visibility:getComputedStyle(hud).visibility};
      return {before,isolated,after};
    } finally {style.remove();}
  });
  assert.match(hudIsolation.before.text,/CPU/);
  assert.equal(hudIsolation.before.transition,'0s');
  assert.equal(hudIsolation.before.visibility,'visible');
  assert.equal(hudIsolation.isolated,'hidden');
  assert.deepEqual(hudIsolation.after,{text:hudIsolation.before.text,visibility:'visible'});
  const cpu=frame.locator('#cpu');
  await cpu.scrollIntoViewIfNeeded();
  const raw=await cpu.evaluate(c=>{
    const w=Math.min(96,c.width),h=Math.min(64,c.height);
    const probe=document.createElement('canvas');probe.width=w;probe.height=h;
    const ctx=probe.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingEnabled=false;
    ctx.drawImage(c,0,0,w,h);
    return {w,h,rgba:Array.from(ctx.getImageData(0,0,w,h).data),sourceWidth:c.width,sourceHeight:c.height,
      scene:c.dataset.renderedScene,serial:Number(c.dataset.renderSerial)};
  });
  const rawScore=score(raw.rgba,raw.w,raw.h);
  assertPicture(rawScore,'studio');
  const file=path.join(evidence,label+'-cpu-canvas.png');
  const png=await cpu.screenshot({path:file});
  // Composited visible canvas as well as native CPU canvas bytes, independent
  // of the HUD. This works for the actual same-origin iframe and full Studio.
  const visible=await page.evaluate(async encoded=>{
    const img=new Image();img.src='data:image/png;base64,'+encoded;await img.decode();
    const w=Math.min(96,img.width),h=Math.min(64,img.height),probe=document.createElement('canvas');
    probe.width=w;probe.height=h;const ctx=probe.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingEnabled=false;
    ctx.drawImage(img,0,0,w,h);
    return {w,h,rgba:Array.from(ctx.getImageData(0,0,w,h).data),width:img.width,height:img.height};
  },png.toString('base64'));
  const visibleScore=score(visible.rgba,visible.w,visible.h);
  assertPicture(visibleScore,'studio');
  return {scene,name,hudIsolation,backend:await frame.locator('#backend').innerText(),serial:raw.serial,
    canvasWidth:raw.sourceWidth,canvasHeight:raw.sourceHeight,rawPixels:{...rawScore,sha256:sha(Buffer.from(raw.rgba))},
    visiblePixels:{...visibleScore,width:visible.width,height:visible.height},
    screenshot:{name:path.basename(file),sha256:sha(png),bytes:png.length}};
}

const SCENE_SLUGS=['gltf-pbr-gallery','physical-pbr-matrix','csm-shadows','clustered-64-lights',
  'gpu-skin-morph-ik','physics-sandbox','gaussian-splatting','live-shader-graph',
  'deterministic-particles','terrain-lod-octree'];

async function sceneInventory(page) {
  return page.locator('#gallery-grid .scene-card').evaluateAll(cards=>cards.map(card=>({
    slug:card.dataset.scene,
    visible:!card.hidden&&getComputedStyle(card).display!=='none',
    image:card.querySelector('.scene-image')?.getAttribute('href'),
    live:card.querySelector('.scene-link')?.getAttribute('href'),
    guide:!!card.querySelector('.scene-guide summary'),
    source:card.querySelector('.scene-source')?.getAttribute('href'),
  })));
}

const SOURCE_REVISION='5eb7081541b8d589fe745fd1b38f6885406d786a';
const SOURCE_RANGES=['367-398','400-529','531-703','705-864','866-1017','1019-1189','1191-1247','1390-1476','1506-1585','1587-1790'];
function exactSceneSources(rows) {
  assert.deepEqual(rows.map(row=>row.source),SOURCE_RANGES.map(range=>
    'https://github.com/OnourImpram/tria-rs/blob/'+SOURCE_REVISION+'/apps/studio/src/scenes.rs#L'+range.replace('-','-L')));
}

async function recipeDiscovery(page,width,label,{staticOnly=false}={}) {
  const rows=await sceneInventory(page);
  exactSceneSources(rows);
  const recipeSection=page.locator('#recipes');
  assert(await recipeSection.isVisible());
  const recipes=await recipeSection.locator('.recipe-card').evaluateAll(cards=>cards.map(card=>({
    id:card.id,command:card.querySelector('pre code').textContent.trim(),
    live:card.querySelector('.recipe-links a').getAttribute('href'),
    source:card.querySelector('.recipe-links a:last-child').getAttribute('href'),
    preLabel:card.querySelector('pre').getAttribute('aria-label'),
  })));
  const slugs=['physical-pbr-matrix','physics-sandbox'];
  assert.deepEqual(recipes,slugs.map((slug,i)=>({
    id:'recipe-'+slug,
    command:'cargo run --locked --manifest-path apps/studio/Cargo.toml --example scene_recipe -- '+slug+' recipe-'+(i?'physics':'pbr'),
    live:'studio/?scene='+slug,
    source:'https://github.com/OnourImpram/tria-rs/blob/main/apps/studio/examples/scene_recipe.rs',
    preLabel:i?'Physics sandbox recipe command':'Physical PBR recipe command',
  })));
  const comparison=page.locator('#comparison');
  assert(await comparison.isVisible());
  assert.match(await comparison.locator('h2').innerText(),/Honest numbers/);
  assert.match(await comparison.innerText(),/Three\.js retained a small median advantage in both tested workloads \(about 8% and 17% in Tria completion latency\)\./);
  const tableRows=await comparison.locator('tbody tr').evaluateAll(rows=>rows.map(row=>
    [...row.querySelectorAll('th,td')].map(cell=>cell.textContent.trim().replace(/\s+/g,' '))));
  assert.deepEqual(tableRows,[['256 3,072 triangles','18.30 / 21.90','17.00 / 18.20'],
    ['1,024 12,288 triangles','29.20 / 32.50','25.00 / 26.10']]);
  assert.match(await comparison.locator('#comparison-scope').innerText(),/Google SwiftShader fallback/);
  assert.match(await comparison.locator('#alpha-proof-title').innerText(),/20 \/ 20 alpha probes/);
  assert.match(await comparison.locator('#ab-proof-title').innerText(),/4\.25× \/ 4\.89× faster completion/);
  assert.deepEqual(await comparison.locator('.comparison-links a').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('href'))),[
    'https://github.com/OnourImpram/tria-rs/actions/runs/51773981096',
    'https://github.com/OnourImpram/tria-rs/blob/main/docs/R45_SCOPED_COMPARISON.md']);
  const postProof=comparison.locator('aside[aria-labelledby="post-proof-title"]');
  assert(await postProof.isVisible());
  assert.equal(await postProof.locator('h3').innerText(),'2.61× / 2.02× faster completion');
  assert.match(await postProof.innerText(),/65\.35 to 25\.05 ms \(256 cubes\).*58\.25 to 28\.80 ms \(1,024 cubes\)/);
  assert.match(await postProof.innerText(),/All paired CPU and GPU RGBA captures were unchanged/);
  assert.match(await postProof.innerText(),/not cumulative multiplication of speedups, physical GPU execution, interactive FPS, or a cross-engine ranking/);
  assert.equal(await postProof.locator('a').getAttribute('href'),'https://github.com/OnourImpram/tria-rs/actions/runs/51773796916');
  for(const section of [recipeSection,comparison]) {
    const links=await section.locator('a').evaluateAll(nodes=>nodes.map(n=>({height:n.getBoundingClientRect().height,href:n.getAttribute('href')})));
    assert(links.every(l=>l.height>=44),'Tutorial/evidence link target below 44 CSS pixels');
  }
  if(staticOnly) {
    const disclosure=page.locator('[data-scene="physical-pbr-matrix"] .scene-guide');
    await disclosure.locator('summary').focus();
    await page.keyboard.press('Space');
    assert(await disclosure.evaluate(el=>el.open));
    assert(await disclosure.locator('.scene-source').isVisible());
    assert(await disclosure.locator('.scene-recipe-link').isVisible());
    return {sourceLinks:rows.length,recipes,tableRows,static:true,nativeDisclosure:true};
  }
  // Keyboard-only path through the native disclosure, then the local recipe anchor.
  const pbr=page.locator('[data-scene="physical-pbr-matrix"] .scene-guide');
  await pbr.locator('summary').focus();
  await page.keyboard.press('Space');
  assert(await pbr.evaluate(el=>el.open));
  assert(await pbr.locator('.scene-source').evaluate(n=>n.getBoundingClientRect().height>=44));
  assert(await pbr.locator('.scene-recipe-link').evaluate(n=>n.getBoundingClientRect().height>=44));
  await page.keyboard.press('Tab');
  assert(await pbr.locator('a').first().evaluate(el=>document.activeElement===el));
  await page.keyboard.press('Tab');
  assert(await pbr.locator('.scene-source').evaluate(el=>document.activeElement===el));
  await page.keyboard.press('Tab');
  assert(await pbr.locator('.scene-recipe-link').evaluate(el=>document.activeElement===el));
  await page.keyboard.press('Enter');
  assert.equal(new URL(page.url()).hash,'#recipe-physical-pbr-matrix');
  const recipeTarget=page.locator('#recipe-physical-pbr-matrix pre');
  await recipeTarget.focus();
  assert(await recipeTarget.evaluate(el=>document.activeElement===el));
  const dimensions=await widthCheck(page,width,label+' recipe/evidence');
  await recipeSection.scrollIntoViewIfNeeded();
  const recipeScreenshot=await screenshot(page,label+'-recipes');
  await comparison.scrollIntoViewIfNeeded();
  const comparisonScreenshot=await screenshot(page,label+'-comparison');
  return {sourceLinks:rows.length,recipes,tableRows,dimensions,keyboard:true,recipeScreenshot,comparisonScreenshot};
}

async function galleryFilters(page,width,label) {
  const tools=page.locator('#gallery-tools');
  const search=page.locator('#gallery-search');
  const status=page.locator('#gallery-status');
  const empty=page.locator('#gallery-empty');
  const reset=page.locator('#gallery-reset');
  const topic=name=>page.locator('#gallery-topic-'+name);
  await tools.waitFor({state:'visible'});
  async function expectScenes(expected,selected) {
    const rows=await sceneInventory(page);
    assert.deepEqual(rows.map(r=>r.slug),SCENE_SLUGS,'Original scene inventory changed');
    exactSceneSources(rows);
    assert(rows.every(r=>r.image==='studio/?scene='+r.slug&&r.live===r.image&&r.guide),'Missing exact original Studio link or exercise');
    assert.deepEqual(rows.filter(r=>r.visible).map(r=>r.slug),expected);
    assert.equal(await status.textContent(),`${expected.length} of 10 scenes`);
    assert.equal(await empty.isVisible(),expected.length===0);
    assert.deepEqual(await page.locator('[data-gallery-topic][aria-pressed="true"]').evaluateAll(nodes=>
      nodes.map(n=>n.dataset.galleryTopic)),[selected]);
  }
  await expectScenes(SCENE_SLUGS,'all');
  assert(await reset.isDisabled());
  await topic('motion').click();
  const motion=['gpu-skin-morph-ik','physics-sandbox','deterministic-particles'];
  await expectScenes(motion,'motion');
  await tools.scrollIntoViewIfNeeded();
  const filteredScreenshot=await screenshot(page,label+'-gallery-filter');
  await search.fill('RIGID BODIES');
  await expectScenes(['physics-sandbox'],'motion');
  const guide=page.locator('[data-scene="physics-sandbox"] .scene-guide');
  await guide.locator('summary').click();
  assert(await guide.evaluate(node=>node.open),'Practice guide did not open');
  assert.match(await guide.innerText(),/Drop a sphere, box or capsule/);
  assert.equal(await guide.locator('a').first().getAttribute('href'),
    'https://github.com/OnourImpram/tria-rs/blob/main/crates/tria-physics/src/lib.rs');
  await topic('materials').click();
  await expectScenes([],'materials');
  assert(await empty.isVisible()&&!await reset.isDisabled());
  await reset.click();
  await expectScenes(SCENE_SLUGS,'all');
  assert.equal(await search.inputValue(),'');
  assert(await search.evaluate(node=>node===document.activeElement));
  await search.fill('INVERSE KINEMATICS');
  await expectScenes(['gpu-skin-morph-ik'],'all');
  await reset.click();
  await search.fill('shader graph');
  await topic('shaders').click();
  await expectScenes(['live-shader-graph'],'shaders');
  const saved=new URL(page.url());
  assert.equal(saved.searchParams.get('scene-search'),'shader graph');
  assert.equal(saved.searchParams.get('scene-topic'),'shaders');
  assert.equal(saved.searchParams.get('preview'),'cpu');
  await page.reload({waitUntil:'load'});
  await tools.waitFor({state:'visible'});
  await expectScenes(['live-shader-graph'],'shaders');
  assert.equal(await search.inputValue(),'shader graph');
  await reset.click();
  await expectScenes(SCENE_SLUGS,'all');
  const cleared=new URL(page.url());
  assert.equal(cleared.searchParams.has('scene-search'),false);
  assert.equal(cleared.searchParams.has('scene-topic'),false);
  assert.equal(cleared.searchParams.get('preview'),'cpu');
  const resourceLinks=await page.locator('#resources .resource-grid a').count();
  assert.equal(resourceLinks,22);
  assert(await page.locator('#resources').isVisible());
  const dimensions=await widthCheck(page,width,label+' gallery reset');
  return {originalScenes:SCENE_SLUGS,topicMotion:motion,combinedSearch:['physics-sandbox'],
    emptyCount:0,aliasSearch:['gpu-skin-morph-ik'],restoredSearch:['live-shader-graph'],
    resetCount:10,practiceOpened:true,resourceLinks,dimensions,filteredScreenshot};
}

async function landing(page,base,width,label) {
  const response=await page.goto(base+'?preview=cpu',{waitUntil:'load'});
  assert.equal(response.status(),200);
  await page.locator('main').waitFor({state:'visible'});
  await page.locator('#load-studio').waitFor({state:'visible'});
  assert.match(await page.title(),/Tria/i);
  const dimensions=await widthCheck(page,width,label+' landing');
  const images=page.locator('img');
  assert(await images.count()>0,'No landing render images');
  for(const image of await images.all()){
    await image.scrollIntoViewIfNeeded();
    await image.evaluate(async img=>{await img.decode();});
    const result=await image.evaluate(img=>({ok:img.complete&&img.naturalWidth>0&&img.naturalHeight>0,
      src:img.getAttribute('src')||img.currentSrc,alt:img.getAttribute('alt')}));
    assert(result.ok,'Unloaded landing image: '+JSON.stringify(result));
    assert(result.alt!==null,'Missing image alt attribute');
  }
  await page.evaluate(()=>scrollTo(0,0));
  const imageCount=await images.count();
  const desktopOrMobile=await screenshot(page,label+'-landing',{fullPage:true});
  const gallery=await galleryFilters(page,width,label);
  const recipes=await recipeDiscovery(page,width,label);
  const tab=page.locator('#quickstart-tab-web');
  await tab.click();
  assert.equal(await tab.getAttribute('aria-selected'),'true');
  assert(await page.locator('#quickstart-panel-web').isVisible(),'Web quickstart panel hidden');
  assert(!await page.locator('#quickstart-panel-rust').isVisible(),'Rust quickstart still visible');
  const cli=page.locator('#quickstart-tab-cli');
  await cli.click();
  assert.equal(await cli.getAttribute('aria-selected'),'true');
  assert(await page.locator('#quickstart-panel-cli').isVisible(),'CLI quickstart panel hidden');
  assert(!await page.locator('#quickstart-panel-web').isVisible(),'Web quickstart still visible');
  const rust=page.locator('#quickstart-tab-rust');
  await rust.click();
  assert.equal(await rust.getAttribute('aria-selected'),'true');
  assert(await page.locator('#quickstart-panel-rust').isVisible(),'Rust quickstart panel hidden');
  const deep=page.locator('a[href*="studio/"][href*="scene=physics-sandbox"]').first();
  assert(await deep.count(),'Missing physics showcase deep link');
  const href=await deep.getAttribute('href');
  const target=new URL(href,page.url());
  assert.equal(target.pathname,prefix+'studio/');
  assert.equal(target.searchParams.get('scene'),'physics-sandbox');
  assert.equal(target.origin,new URL(base).origin);
  const before=page.locator('#demo-stage iframe');
  if(await before.count()) {
    const src=await before.getAttribute('src');
    assert(!src||src==='about:blank','Studio iframe loaded before explicit start click');
  }
  await page.locator('#load-studio').click();
  await page.locator('#demo-stage iframe').waitFor({state:'visible'});
  await page.waitForFunction(()=>document.querySelector('#demo-stage iframe')?.getAttribute('src')?.includes('#cpu'));
  const element=await page.locator('#demo-stage iframe').elementHandle();
  const frame=await element.contentFrame();
  assert(frame,'No actual Studio iframe');
  await frame.waitForURL(url=>url.pathname===prefix+'studio/'&&url.hash==='#cpu',{timeout:60000});
  const iframe=await cpuWitness(page,frame,0,'glTF PBR Gallery',label+'-preview');
  const status=await page.locator('#demo-status').innerText();
  const preview=await screenshot(page,label+'-preview');
  return {label,dimensions,imageCount,gallery,recipes,quickstartTabs:['web','cli','rust'],deepLink:href,
    iframe:{...iframe,status,url:frame.url()},screenshots:[desktopOrMobile,preview]};
}

(async()=>{
  let server,browser,page;
  try {
    server=await serve();
    const origin='http://127.0.0.1:'+server.address().port;
    const base=origin+prefix;
    browser=await chromium.launch({headless:true,...(process.env.TRIA_PAGES_CHROMIUM ? {executablePath:process.env.TRIA_PAGES_CHROMIUM,args:['--no-sandbox','--disable-dev-shm-usage','--disable-gpu']} : {})});
    report.browser=browser.version();
    for(const [label,width,height] of [['desktop',1440,900],['mobile',390,844]]){
      const context=await browser.newContext({viewport:{width,height},reducedMotion:'reduce',
        ...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
      page=await context.newPage(); page.setDefaultTimeout(60000);
      captureSignals(page,origin,label);
      const view=await landing(page,base,width,label);
      report.views.push(view);
      if(label==='desktop'){
        // Test the actual authored gallery link's scene slug, explicitly append
        // the pre-existing #cpu selector for deterministic CPU-only execution.
        const link=new URL(view.deepLink,base);link.hash='cpu';
        await page.goto(link.href,{waitUntil:'load'});
        view.deepLinkCPU=await cpuWitness(page,page.mainFrame(),5,'6-DOF Physics Sandbox','desktop-physics-deep-link');
        view.studioScreenshot=await screenshot(page,'desktop-physics-studio',{fullPage:true});
      } else {
        // Old public root URL must forward the old backend hash to the new Studio.
        await page.goto(base+'#cpu',{waitUntil:'load'});
        await page.waitForURL(url=>url.pathname===prefix+'studio/'&&url.hash==='#cpu',{timeout:60000});
        view.legacyCPU=await cpuWitness(page,page.mainFrame(),0,'glTF PBR Gallery','mobile-legacy-cpu');
        view.legacyLayout=await widthCheck(page,width,'mobile legacy Studio');
        view.studioScreenshot=await screenshot(page,'mobile-legacy-studio',{fullPage:true});
      }
      await context.close();
      page=null;
    }
    // Progressive enhancement is part of the contract: all ten original
    // gallery links and exercise summaries remain available without JS.
    const noJs=await browser.newContext({viewport:{width:390,height:844},javaScriptEnabled:false});
    const staticPage=await noJs.newPage();
    captureSignals(staticPage,origin,'no-js');
    await staticPage.goto(base,{waitUntil:'load'});
    const staticRows=await sceneInventory(staticPage);
    assert.deepEqual(staticRows.map(r=>r.slug),SCENE_SLUGS);
    assert(staticRows.every(r=>r.visible&&r.image==='studio/?scene='+r.slug&&r.live===r.image&&r.guide));
    assert(!await staticPage.locator('#gallery-tools').isVisible());
    report.noJavaScript={visibleScenes:staticRows.length,originalDeepLinks:true,toolsHidden:true,
      recipes:await recipeDiscovery(staticPage,390,'no-js',{staticOnly:true})};
    await noJs.close();
    report.sdkTaskFinder = await verifySdkTaskFinder({browser,base,origin,captureSignals,screenshot});
    report.animationExport = await verifyAnimationExport({browser,base,origin,captureSignals});
    report.meshSnapshot = await verifyMeshSnapshot({browser,base,origin,captureSignals});
    report.materialVariantLesson = await verifyMaterialVariantLesson({browser,base,origin,captureSignals});
    report.atomicGrouping = await verifyAtomicGrouping({browser,base,origin,captureSignals});
    report.uniqueGeometry = await verifyUniqueGeometry({browser,base,origin,captureSignals});
    report.textureInspection = await verifyTextureInspection({browser,base,origin,captureSignals});
    report.sceneJsonLesson = await verifySceneJsonLesson({browser,base,origin,captureSignals});
    report.normalRepairLesson = await verifyNormalRepairLesson({browser,base,origin,captureSignals});
    report.backendGuide = await verifyBackendGuide({browser,base,origin,captureSignals,evidence});
    report.developerIndex = await verifyDeveloperIndex({browser,base,origin,captureSignals,screenshot});
    report.studioPreset = await verifyStudioPreset({browser,base,origin,captureSignals,screenshot,root});
    report.studioSource = await verifyStudioSource({browser,base,origin,captureSignals,root});
    report.materialLab = await verifyMaterialLab({browser,base,origin,captureSignals,screenshot,evidence});
    report.migration = await verifyMigration({browser,base,origin,captureSignals});
    await verifyHierarchyKeyboard(browser,base,origin);
    assert.deepEqual(report.errors,[]);
    assert.deepEqual(report.externalRequests,[]);
    assert.deepEqual(report.httpFailures,[]);
    assert.equal(report.views.length,2);
    report.status='passed';
  } catch(err) {
    report.status='failed';report.failure=String(err?.stack||err);
    if(page&&!page.isClosed()) {
      try {report.failureScreenshot=await screenshot(page,'failure',{fullPage:true});} catch {}
    }
    process.exitCode=1;
  } finally {
    if(browser)await browser.close();
    if(server)await new Promise(resolve=>server.close(resolve));
    fs.writeFileSync(path.join(evidence,'report.json'),JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify(report,null,2));
  }
})();
