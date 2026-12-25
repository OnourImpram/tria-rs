// Actual native CPU/WASM preset sharing checks. Route selection only changes
// the URL to open; it is never a physical GPU or current-scene-state claim.
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const path = require('node:path');
const expected = (base,scene,mode) => new URL('studio/?scene='+scene+(mode==='auto'?'':'#'+mode),base).href;
async function nativeScene(page,id,name,previous=0) {
  await page.waitForFunction(({id,name,previous})=>{
    const c=document.getElementById('cpu');
    return c&&!c.hidden&&Number(c.dataset.renderedScene)===id&&Number(c.dataset.renderSerial)>previous&&
      document.getElementById('backend').textContent.includes('CPU')&&document.getElementById('name').textContent===name;
  },{id,name,previous},{timeout:60000});
  return page.evaluate(async()=>{
    const c=document.getElementById('cpu'),bytes=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
    const colors=new Set();for(let i=0;i<bytes.length;i+=4) colors.add((bytes[i]<<24)|(bytes[i+1]<<16)|(bytes[i+2]<<8)|bytes[i+3]);
    const sum=await crypto.subtle.digest('SHA-256',bytes);
    return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),name:document.getElementById('name').textContent,
      backend:document.getElementById('backend').textContent,width:c.width,height:c.height,uniqueColors:colors.size,
      rgbaSha256:[...new Uint8Array(sum)].map(n=>n.toString(16).padStart(2,'0')).join('')};
  });
}
async function copy(page,keyboard=false) {
  const button=page.locator('#preset-share-copy');
  assert(await button.isVisible()&&await button.isEnabled(),'Missing enabled Share preset control');
  if(keyboard) { await button.focus(); await page.keyboard.press('Enter'); }
  else await button.click();
  await page.waitForFunction(()=>document.getElementById('preset-share-status')?.textContent.includes('Copied preset link.'));
  return page.evaluate(()=>navigator.clipboard.readText());
}
async function verifyStudioPreset({browser,base,origin,captureSignals,screenshot,root}) {
  const out={scope:'Actual local CPU/WASM scene identity, clipboard and exact canonical preset link; no camera/local state or GPU result',views:[]};
  for(const [label,width,height] of [['desktop',1440,900],['mobile',390,844]]) {
    const ctx=await browser.newContext({viewport:{width,height},reducedMotion:'reduce',
      ...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
    await ctx.grantPermissions(['clipboard-read','clipboard-write'],{origin});
    const page=await ctx.newPage();captureSignals(page,origin,'preset-share-'+label);
    // index.html spelling and unrelated private query are deliberately not
    // included in the proposed canonical authored preset link.
    const address=base+'studio/index.html?scene=physics-sandbox&private-note=local-only#cpu';
    await page.goto(address);
    const original=await nativeScene(page,5,'6-DOF Physics Sandbox');
    assert(original.uniqueColors>32);
    await page.locator('#choices button').nth(1).click();
    const switched=await nativeScene(page,1,'Physical PBR Matrix',original.serial);
    assert(switched.uniqueColors>32&&switched.rgbaSha256!==original.rgbaSha256);
    assert.equal(page.url(),address,'Active share must not rewrite the existing address');
    const section=page.locator('#preset-share');
    assert(await section.isVisible(),'Missing Share preset interface');
    const select=section.locator('#preset-share-startup');
    assert.equal(await select.inputValue(),'cpu');
    assert.deepEqual(await select.locator('option').evaluateAll(o=>o.map(x=>x.value)),['auto','cpu','webgl2']);
    assert.match(await section.innerText(),/default/i);assert.match(await section.innerText(),/not.*(?:edits|state|local)/i);
    const copied=await copy(page,true);
    assert.equal(copied,expected(base,'physical-pbr-matrix','cpu'));
    const recipient=await ctx.newPage();captureSignals(recipient,origin,'preset-share-reopen-'+label);
    await recipient.goto(copied);
    const reopened=await nativeScene(recipient,1,'Physical PBR Matrix');
    assert(reopened.uniqueColors>32);
    // Same exact preset/default camera, same browser + viewport and paused time
    // reproduce raw CPU bytes; do not compare cross-platform/image timings.
    assert.equal(reopened.width,switched.width);assert.equal(reopened.height,switched.height);
    assert.equal(reopened.rgbaSha256,switched.rgbaSha256);
    await recipient.close();
    const alternatives=[];
    for(const mode of ['webgl2','auto','cpu']){
      await select.selectOption(mode);
      assert.equal(await copy(page),expected(base,'physical-pbr-matrix',mode));
      alternatives.push({mode,urlPath:new URL(expected(base,'physical-pbr-matrix',mode)).pathname,
        hash:new URL(expected(base,'physical-pbr-matrix',mode)).hash});
      assert.equal(page.url(),address);
      assert.equal(await page.locator('#backend').textContent(),'CPU · Rust/WASM');
      assert.equal(await page.locator('#cpu').getAttribute('data-rendered-scene'),'1');
    }
    // Actual native controls are independent of copied startup preference.
    const access=await section.evaluate(el=>{
      const controls=[...el.querySelectorAll('button,select')], c=getComputedStyle;
      const lum=x=>{const a=x.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*a[0]+.7152*a[1]+.0722*a[2]};
      const ratio=(x,y)=>(Math.max(lum(x),lum(y))+.05)/(Math.min(lum(x),lum(y))+.05);
      return {minHeight:Math.min(...controls.map(n=>n.getBoundingClientRect().height)),scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth,
        fields:controls.map(n=>({contrast:ratio(c(n).color,c(n).backgroundColor),border:ratio(c(n).borderTopColor,c(n).backgroundColor)}))};
    });
    assert(access.minHeight>=44&&access.scrollWidth<=width+1);
    assert(access.fields.every(f=>f.contrast>=4.5&&f.border>=3),JSON.stringify(access));
    await section.scrollIntoViewIfNeeded();
    const image=await screenshot(page,'studio-preset-share-'+label);
    out.views.push({label,original,switched,reopened,copied,alternatives,keyboard:true,actualBackendUnchanged:true,access,image});await ctx.close();
  }
  // A rejected clipboard operation must give the exact canonical URL, not
  // an imaginary copy and not the private query or the local filename.
  const denied=await browser.newContext({viewport:{width:390,height:844},reducedMotion:'reduce'});
  await denied.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{throw Error('synthetic permission denial')}}}));
  const page=await denied.newPage();captureSignals(page,origin,'preset-share-denied');
  await page.goto(base+'studio/?scene=physics-sandbox&token=private-value#cpu');
  await nativeScene(page,5,'6-DOF Physics Sandbox');
  await page.locator('#preset-share-copy').click();
  const manual=page.locator('#preset-share-manual');
  await manual.waitFor({state:'visible'});
  const field=await manual.evaluate(n=>({value:n.value,start:n.selectionStart,end:n.selectionEnd,readonly:n.readOnly,focus:document.activeElement===n}));
  assert.equal(field.value,expected(base,'physics-sandbox','cpu'));assert(field.readonly&&field.focus);
  assert.equal(field.start,0);assert.equal(field.end,field.value.length);
  assert.match(await page.locator('#preset-share-status').textContent(),/Clipboard unavailable.*selected/i);
  // An actual user-supplied local OBJ renders a local scene, not a shareable
  // built-in preset. No generated link or previously selected text survives.
  const fileName='local-private-asset.obj';
  await page.locator('#file').setInputFiles({name:fileName,mimeType:'text/plain',buffer:Buffer.from('o Tiny\nv -1 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n')});
  const local=await nativeScene(page,10,fileName);
  assert(await page.locator('#preset-share-copy').isDisabled());
  assert(await page.locator('#preset-share-startup').isDisabled());
  assert(!await manual.isVisible());assert.equal(await manual.inputValue(),'');
  assert.match(await page.locator('#preset-share-status').textContent(),/Local assets.*not share/i);
  await page.locator('#choices button').nth(1).click();await nativeScene(page,1,'Physical PBR Matrix',local.serial);
  assert(await page.locator('#preset-share-copy').isEnabled());
  assert.equal(await manual.inputValue(),'');assert(!await manual.isVisible());
  out.clipboardDenial={exactReadonlySelection:true,privateQueryExcluded:true,localAssetRendered:local.scene,localDisabled:true,localStateCleared:true,recovered:true};
  await denied.close();
  // The offline standalone artifact remains usable without a hosted origin;
  // the share interface must not pretend there is a public file URL.
  const offline=await browser.newContext({viewport:{width:1000,height:800},reducedMotion:'reduce'});
  const file=await offline.newPage();captureSignals(file,origin,'preset-share-offline');
  await file.goto(pathToFileURL(path.join(root,'studio/index.html')).href+'#cpu');
  await nativeScene(file,0,'glTF PBR Gallery');
  assert(await file.locator('#preset-share-copy').isDisabled());
  assert(await file.locator('#preset-share-startup').isDisabled());
  assert.match(await file.locator('#preset-share-status').textContent(),/hosted Studio/i);
  out.offline={nativeCpu:true,shareDisabled:true};
  await offline.close();
  return out;
}

// R55: the active authored preset must expose its real immutable Rust source.
// Existing scene, share and local-file behavior remain independent of this link.
const PRESET_SOURCE_RANGES = [
  ['gltf-pbr-gallery','L367-L398'],
  ['physical-pbr-matrix','L400-L529'],
  ['csm-shadows','L531-L703'],
  ['clustered-64-lights','L705-L864'],
  ['gpu-skin-morph-ik','L866-L1017'],
  ['physics-sandbox','L1019-L1189'],
  ['gaussian-splatting','L1191-L1247'],
  ['live-shader-graph','L1390-L1476'],
  ['deterministic-particles','L1506-L1585'],
  ['terrain-lod-octree','L1587-L1790']
];
const PRESET_SOURCE_ROOT='https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs';
const expectedPresetSource=i=>PRESET_SOURCE_ROOT+'#'+PRESET_SOURCE_RANGES[i][1];

async function readPresetSource(page) {
  const link=page.locator('#preset-source-link'),count=await link.count();
  if(count!==1)return {count,visible:false,href:null};
  const info=await link.evaluate(n=>{
    const c=getComputedStyle(n),r=n.getBoundingClientRect();
    const lum=x=>{const a=x.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*a[0]+.7152*a[1]+.0722*a[2]};
    const ratio=(x,y)=>(Math.max(lum(x),lum(y))+.05)/(Math.min(lum(x),lum(y))+.05);
    return {href:n.getAttribute('href'),tag:n.tagName,target:n.getAttribute('target'),rel:n.getAttribute('rel'),
      text:n.textContent.trim(),help:document.getElementById('preset-source-help')?.textContent.trim()||'',
      sectionHidden:document.getElementById('preset-source')?.hidden,tabIndex:n.tabIndex,
      height:r.height,width:innerWidth,scroll:document.documentElement.scrollWidth,
      textContrast:ratio(c.color,c.backgroundColor),borderContrast:ratio(c.borderTopColor,c.backgroundColor),
      transition:c.transitionDuration};
  });
  return {count,visible:await link.isVisible(),...info};
}
function activePresetSource(x,i,width){
  return x.count===1&&x.visible&&x.href===expectedPresetSource(i)&&x.tag==='A'&&
    x.target==='_blank'&&new Set(x.rel?.split(/\s+/)).size===2&&x.rel.split(/\s+/).includes('noopener')&&x.rel.split(/\s+/).includes('noreferrer')&&
    x.text==='Read authored Rust preset'&&/authored preset defaults/i.test(x.help)&&/not.*(?:edits|local assets)/i.test(x.help)&&
    !x.sectionHidden&&x.tabIndex===0&&x.height>=44&&x.width===width&&x.scroll<=width+1&&
    x.textContrast>=4.5&&x.borderContrast>=3&&x.transition==='0s';
}
const hiddenPresetSource=x=>x.count===1&&!x.visible&&x.sectionHidden===true&&x.href===null;

async function verifyStudioSource({browser,base,origin,captureSignals,root,sourceScreenshot}) {
  const fs=require('node:fs'),out={scope:'Actual native CPU/WASM active preset source discoverability, user-activated intercepted link only; authored defaults, not current edits or GPU claim',views:[]};
  // Existing static gallery links are the independent positive-control oracle.
  const landing=await browser.newContext({viewport:{width:1000,height:800},reducedMotion:'reduce'});
  const lp=await landing.newPage();captureSignals(lp,origin,'preset-source-landing');
  await lp.goto(base);
  const gallery=await lp.locator('.scene-source').evaluateAll(links=>links.map(a=>({slug:a.closest('.scene-card').dataset.scene,href:a.getAttribute('href')})));
  assert.deepEqual(gallery,PRESET_SOURCE_RANGES.map(([slug,range])=>({slug,href:PRESET_SOURCE_ROOT+'#'+range})));
  out.landingExactSourceLinks=gallery.length;await landing.close();
  const fixture=fs.readFileSync(path.join(root,'examples/material-study.glb'));
  for(const [label,width,height] of [['desktop',1440,900],['mobile',390,844]]) {
    const ctx=await browser.newContext({viewport:{width,height},reducedMotion:'reduce',...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
    const intercepted=[];let explicit=false;
    // No request may leave this local preview. Only the user's exact source
    // destination is fulfilled by the harness; the GitHub page is not fetched.
    await ctx.route('**/*',async route=>{
      const request=route.request(),url=new URL(request.url());
      if(!['http:','https:'].includes(url.protocol)||url.origin===origin)return route.continue();
      const h=await request.allHeaders();
      intercepted.push({url:request.url(),referer:h.referer||null,explicit,method:request.method()});
      if(explicit&&request.url().split('#')[0]===PRESET_SOURCE_ROOT)return route.fulfill({status:200,contentType:'text/html',body:'<!doctype html><title>Intercepted source navigation</title>'});
      return route.abort();
    });
    const page=await ctx.newPage();captureSignals(page,origin,'preset-source-'+label);
    const address=base+'studio/index.html?scene=physics-sandbox&private-note=local-only#cpu';
    await page.goto(address);
    const initial=await nativeScene(page,5,'6-DOF Physics Sandbox');
    const initialSource=await readPresetSource(page);
    assert(initial.uniqueColors>32);
    await page.locator('#choices button').nth(1).click();
    const switched=await nativeScene(page,1,'Physical PBR Matrix',initial.serial);
    const switchedSource=await readPresetSource(page);
    assert(switched.uniqueColors>32&&switched.rgbaSha256!==initial.rgbaSha256);
    assert.equal(page.url(),address);assert.equal(intercepted.length,0,'No automatic source request');
    let userNavigation=null;
    if(activePresetSource(switchedSource,1,width)){
      const link=page.locator('#preset-source-link');
      await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
      explicit=true;
      const [popup]=await Promise.all([ctx.waitForEvent('page'),page.keyboard.press('Enter')]);
      await popup.waitForURL(expectedPresetSource(1));await popup.waitForLoadState('domcontentloaded');
      assert.equal(await popup.title(),'Intercepted source navigation');
      userNavigation={keyboard:true,url:popup.url(),requests:[...intercepted],openerUrlUnchanged:page.url()===address};
      await popup.close();explicit=false;
    }
    if(sourceScreenshot)await sourceScreenshot(page,'source-'+label);
    // A failed local chooser import may not replace the currently authored scene.
    await page.locator('#file').setInputFiles({name:'invalid-private.glb',mimeType:'model/gltf-binary',buffer:Buffer.from('glTF')});
    await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('Could not load asset:'));
    const failedScene=await nativeScene(page,1,'Physical PBR Matrix');
    const failedSource=await readPresetSource(page);
    assert.equal(failedScene.rgbaSha256,switched.rgbaSha256);
    // Real successful file chooser import is a local scene, never an authored link.
    const privateName='local-private-source-name.glb';
    await page.locator('#file').setInputFiles({name:privateName,mimeType:'model/gltf-binary',buffer:fixture});
    const local=await nativeScene(page,10,privateName,failedScene.serial);
    const localSource=await readPresetSource(page);
    assert(local.uniqueColors>4&&local.rgbaSha256!==switched.rgbaSha256);
    assert(await page.locator('#preset-share-copy').isDisabled());
    await page.locator('#choices button').nth(1).click();
    const recovered=await nativeScene(page,1,'Physical PBR Matrix',local.serial);
    const recoveredSource=await readPresetSource(page);
    assert.equal(recovered.rgbaSha256,switched.rgbaSha256);
    assert(await page.locator('#preset-share-copy').isEnabled());
    assert.equal(page.url(),address);
    out.views.push({label,width,positiveNative:{initial,switched,failedScene,local,recovered},initialSource,switchedSource,failedSource,localSource,recoveredSource,userNavigation,
      sourceRequests:intercepted.length,sourceTargetPassed:activePresetSource(initialSource,5,width)&&activePresetSource(switchedSource,1,width)&&activePresetSource(failedSource,1,width)&&
        hiddenPresetSource(localSource)&&activePresetSource(recoveredSource,1,width)&&!!userNavigation&&userNavigation.keyboard&&userNavigation.openerUrlUnchanged&&
        userNavigation.url===expectedPresetSource(1)&&JSON.stringify(userNavigation.requests.map(x=>({...x,url:x.url.split('#')[0]})))===JSON.stringify([{url:PRESET_SOURCE_ROOT,referer:null,explicit:true,method:'GET'}])&&intercepted.length===1});
    await ctx.close();
  }
  const offline=await browser.newContext({viewport:{width:1000,height:800},reducedMotion:'reduce'});
  let offlineRequests=0;await offline.route('**/*',route=>{if(/^https?:/.test(route.request().url())){offlineRequests++;return route.abort()}return route.continue()});
  const file=await offline.newPage();captureSignals(file,origin,'preset-source-offline');
  await file.goto(pathToFileURL(path.join(root,'studio/index.html')).href+'#cpu');
  const offlineScene=await nativeScene(file,0,'glTF PBR Gallery');
  assert(offlineScene.uniqueColors>32);assert(await file.locator('#preset-share-copy').isDisabled());
  const offlineSource=await readPresetSource(file);
  out.offline={nativeCpu:true,source:offlineSource,requests:offlineRequests,targetPassed:activePresetSource(offlineSource,0,1000)&&offlineRequests===0};
  await offline.close();
  const noJS=await browser.newContext({viewport:{width:390,height:844},javaScriptEnabled:false,reducedMotion:'reduce'});
  const doc=await noJS.newPage();captureSignals(doc,origin,'preset-source-no-js');
  await doc.goto(base+'studio/?scene=physics-sandbox#cpu');
  assert.match(await doc.locator('noscript').innerText(),/Enable JavaScript and WebAssembly/);
  const noJsSource=await readPresetSource(doc);
  out.noJavaScript={nativeFallback:true,source:noJsSource,targetPassed:hiddenPresetSource(noJsSource)};
  await noJS.close();
  out.positiveViews=out.views.length;out.targetViews=out.views.filter(v=>v.sourceTargetPassed).length;
  out.status=out.targetViews===2&&out.offline.targetPassed&&out.noJavaScript.targetPassed?'passed':'missing-authored-source-link';
  if(out.status!=='passed'){
    const error=new Error('R55_PRESET_SOURCE_REQUIRED: native scene controls passed; exact current authored source link missing or invalid');
    error.receipt=out;throw error;
  }
  return out;
}

module.exports={verifyStudioPreset,verifyStudioSource};
