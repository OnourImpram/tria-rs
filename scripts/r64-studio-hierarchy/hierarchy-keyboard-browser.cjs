// R64 TEST ONLY: actual keyboard/browser oracle on a root-pinned built Studio.
// No mock DOM, no WASM mutation, no new API, no GPU/accessibility certification.
// Run only after root supplies immutable accepted source and actual Studio bytes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const {createHash} = require('node:crypto');
const {execFileSync} = require('node:child_process');
const sha = b => createHash('sha256').update(b).digest('hex');
const SCENES = [[0,'glTF PBR Gallery','gltf-pbr-gallery'],[1,'Physical PBR Matrix','physical-pbr-matrix']];
const NAV = [['ArrowDown',1,2],['ArrowUp',2,1],['Home',2,0],['End',2,36],['ArrowUp',0,0],['ArrowDown',36,36]];

async function nativeScene(page,id,name,previous=0) {
  await page.waitForFunction(({id,name,previous})=>{
    const c=document.getElementById('cpu');
    return c && !c.hidden && c.width>0 && c.height>0 &&
      c.dataset.renderedScene===String(id) && Number(c.dataset.renderSerial)>previous &&
      document.getElementById('backend')?.textContent==='CPU · Rust/WASM' &&
      document.getElementById('name')?.textContent===name;
  },{id,name,previous},{timeout:60000});
  const r=await page.evaluate(async()=>{
    const c=document.getElementById('cpu'), bytes=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
    const colors=new Set();
    for(let i=0;i<bytes.length;i+=4) colors.add((bytes[i]<<24)|(bytes[i+1]<<16)|(bytes[i+2]<<8)|bytes[i+3]);
    const sum=await crypto.subtle.digest('SHA-256',bytes);
    return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),name:document.getElementById('name').textContent,
      backend:document.getElementById('backend').textContent,width:c.width,height:c.height,uniqueColors:colors.size,
      rgbaSha256:[...new Uint8Array(sum)].map(n=>n.toString(16).padStart(2,'0')).join('')};
  });
  assert(r.uniqueColors>32 && r.serial>previous,'Native CPU frame is not a healthy scene witness');
  return r;
}
// Only read existing native scene data and DOM. No direct calls to select/pick
// or implementation-specific new focus state. Every mutation below is through
// actual existing UI keyboard/pointer controls.
async function snapshot(page) {
  return page.evaluate(()=>{
    const tree=document.getElementById('tree'), rows=[...tree.querySelectorAll('[role=treeitem]')];
    const active=document.activeElement;
    const nodes=JSON.parse(studio.scene_tree_json());
    const prep=rows.map(n=>({text:n.textContent,tab:n.tabIndex,level:n.getAttribute('aria-level'),
      role:n.getAttribute('role'),selected:n.getAttribute('aria-selected')}));
    return {native:nodes,rows:prep,picked:document.getElementById('picked').textContent,
      active:{index:rows.indexOf(active),id:active.id,tag:active.tagName,
        license:active===document.querySelector('details.lic summary')},
      camera:{yaw,pitch,zoom,time:t,playing},treeScroll:tree.scrollTop,
      pageScroll:scrollY,scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth};
  });
}
function healthyState(s,nativeMetadata=null) {
  assert(s.native.length===s.rows.length && s.native.length>=2);
  assert.deepEqual(s.rows.map(x=>x.role),s.rows.map(()=> 'treeitem'));
  assert.deepEqual(s.rows.map(x=>x.text),s.native.map(n=>n.name+(n.visible?'':' (culled)')));
  assert.deepEqual(s.rows.map(x=>x.selected),s.native.map(n=>String(n.selected)));
  const n=s.native.filter(n=>n.selected);assert(n.length<=1);
  assert.equal(s.picked,n.length?n[0].name:'—');
  const meta=s.native.map(({selected,...r})=>r);
  if(nativeMetadata)assert.deepEqual(meta,nativeMetadata,'Native node order or metadata drifted');
  assert.equal(new Set(s.native.map(n=>n.id)).size,s.native.length);
  assert(s.scrollWidth<=s.viewport+1 && !s.camera.playing);
  return meta;
}
function selected(s){return s.native.flatMap((r,i)=>r.selected?[i]:[])}
function stops(s){return s.rows.flatMap((r,i)=>r.tab===0?[i]:[])}
const row = (page,i) => page.locator('#tree > [role=treeitem]').nth(i);
async function hierarchyTab(page) {
  await page.locator('#tab-tree').click();
  await page.locator('#pane-tree').waitFor({state:'visible'});
  assert.equal(await page.locator('#tab-tree').getAttribute('aria-selected'),'true');
  await row(page,1).waitFor({state:'visible'});
}
async function observeKey(page,key) {
  // Capture before target handlers; read defaultPrevented only after dispatch.
  await page.evaluate(()=>{window.__r64ObservedKeys=[];window.__r64ObserveActive=true});
  await page.keyboard.press(key);
  await page.waitForFunction(()=>window.__r64ObservedKeys?.length===1);
  const e=await page.evaluate(()=>{window.__r64ObserveActive=false;return window.__r64ObservedKeys[0]});
  assert.equal(e.key,key);
  return e;
}
async function keyAccess(page,sourceIndex) {
  return page.evaluate(i=>{
    const tree=document.querySelector('#tree');
    const rows=Array.from(tree.querySelectorAll('[role=treeitem]'));
    const active=rows[i], cs=getComputedStyle(active), rect=active.getBoundingClientRect(), tr=tree.getBoundingClientRect();
    const rgba=v=>{const a=v.match(/[\d.]+/g).map(Number);return [...a.slice(0,3),a[3]??1]};
    const over=(f,b)=>[...f.slice(0,3).map((v,i)=>v*f[3]+b[i]*(1-f[3])),1];
    const bg=el=>{if(!el)return [0,0,0,1]; const c=rgba(getComputedStyle(el).backgroundColor);
      return c[3]===1?c:over(c,bg(el.parentElement))};
    const lum=a=>a.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
      .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
    const ratio=(a,b)=>(Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
    const duration=v=>Math.max(...v.split(',').map(s=>Number.parseFloat(s)*(s.trim().endsWith('ms')?1:1000)));
    const desc=(tree.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean).map(id=>document.getElementById(id));
    return {focusIndex:rows.indexOf(document.activeElement),focusVisible:active.matches(':focus-visible'),
      outlineStyle:cs.outlineStyle,outlineWidth:Number.parseFloat(cs.outlineWidth),outlineContrast:ratio(rgba(cs.outlineColor),bg(active)),
      outlineTreeContrast:ratio(rgba(cs.outlineColor),bg(tree)),textContrast:ratio(rgba(cs.color),bg(active)),
      minHeight:Math.min(...rows.map(n=>n.getBoundingClientRect().height)),
      transitionMs:Math.max(...rows.map(n=>duration(getComputedStyle(n).transitionDuration))),
      visibleWithinTree:rect.top>=tr.top-1&&rect.bottom<=tr.bottom+1,
      help:desc.map(n=>n?.textContent||'').join(' '),helpVisible:desc.length>0&&desc.every(n=>n&&n.getClientRects().length>0&&!n.hidden),
      treeRole:tree.getAttribute('role')};
  },sourceIndex);
}
async function view(browser,base,origin,label,width,height,signals) {
  const ctx=await browser.newContext({viewport:{width,height},reducedMotion:'reduce',
    ...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  try {
    await ctx.route('**/*',route=>{
      const url=route.request().url();
      if(/^https?:/.test(url)&&new URL(url).origin!==origin)return route.abort();
      return route.continue();
    });
    const page=await ctx.newPage();
    page.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
    page.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
    page.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
    page.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
    page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
    await page.goto(base+'studio/?scene='+SCENES[0][2]+'#cpu');
    const gallery=await nativeScene(page,0,SCENES[0][1]);
    await hierarchyTab(page);
    const galleryInitial=await snapshot(page);healthyState(galleryInitial);
    assert.deepEqual(selected(galleryInitial),[]);
    // Actual built-in second preset, no synthetic hierarchy.
    await page.locator('#tab-scenes').click();
    await page.locator('#choices button').nth(1).click();
    const pbr=await nativeScene(page,1,SCENES[1][1],gallery.serial);
    assert.notEqual(pbr.rgbaSha256,gallery.rgbaSha256);
    await hierarchyTab(page);
    const initial=await snapshot(page), meta=healthyState(initial);
    assert.equal(meta.length,37,'Authored PBR root, backdrop and 35 spheres');
    assert.deepEqual(meta.slice(0,3).map(n=>[n.name,n.depth]),[
      ['Physical PBR Matrix',0],['Transmission Backdrop',1],['EON Copper · Rough 0.00',1]]);
    assert(meta.slice(1).every(n=>n.depth===1));assert.deepEqual(selected(initial),[]);
    await page.evaluate(()=>{
      window.__r64ObservedKeys=[];window.__r64ObserveActive=false;
      document.addEventListener('keydown', e=>{
        if(!window.__r64ObserveActive||!e.target.closest('#tree > [role=treeitem]'))return;
        const index=Array.from(document.querySelectorAll('#tree > [role=treeitem]')).indexOf(e.target);
        const observed=window.__r64ObservedKeys;
        setTimeout(()=>observed.push({key:e.key,index,prevented:e.defaultPrevented}),0);
      },true);
    });
    // Real Tab entry, not a synthetic "focus arrived" boolean.
    await page.locator('#clear-pick').focus();
    await page.keyboard.press('Tab');
    const enterTree=await snapshot(page);healthyState(enterTree,meta);
    assert.equal(enterTree.active.index,0);
    await page.keyboard.press('Tab');
    const leaveTree=await snapshot(page);healthyState(leaveTree,meta);
    await page.keyboard.press('Shift+Tab');
    const reenterTree=await snapshot(page);healthyState(reenterTree,meta);
    assert.equal(reenterTree.active.index,0);
    await page.keyboard.press('Shift+Tab');
    const leaveBackward=await snapshot(page);healthyState(leaveBackward,meta);
    assert.equal(leaveBackward.active.id,'clear-pick');
    // Independent real Enter and Space activation. Each selection causes an
    // actual DOM regeneration; capture old element's connection, not a fake event.
    const activation=[];
    for(const [key,i] of [['Enter',2],['Space',3]]){
      await row(page,i).focus();
      const before=await snapshot(page);healthyState(before,meta);
      assert.equal(before.active.index,i);
      const old=await row(page,i).elementHandle();
      await page.keyboard.press(key);
      await page.waitForFunction(i=>JSON.parse(studio.scene_tree_json())[i].selected,i);
      const after=await snapshot(page);healthyState(after,meta);
      assert.deepEqual(selected(after),[i],'Existing native keyboard selection must work');
      assert.deepEqual(after.camera,before.camera,'Tree activation leaked viewport shortcut');
      const rowReplaced=await old.evaluate(el=>!el.isConnected);
      await old.dispose();
      activation.push({key,index:i,before,after,rowReplaced,access:await keyAccess(page,i)});
    }
    // Six observations avoid cascading false negatives on old code: every
    // direction's source row is freshly focused, then actual one-key navigation.
    const navigation=[];
    for(const [key,from,to] of NAV){
      await row(page,from).focus();
      const before=await snapshot(page);healthyState(before,meta);assert.equal(before.active.index,from);
      const event=await observeKey(page,key);
      const after=await snapshot(page);healthyState(after,meta);
      assert.deepEqual(selected(after),[3],'Navigation must not select a node');
      assert.deepEqual(after.camera,before.camera,'Arrow leaked viewport shortcut');
      assert.equal(event.index,from);
      navigation.push({key,from,to,event,before,after});
    }
    // Use keyboard Tab into a currently selected row, then actual End, to
    // examine focus-visible and text/target geometry. On old code still
    // measure the legitimate actual focus row rather than assuming success.
    await row(page,2).focus();
    const accessBefore=await snapshot(page);healthyState(accessBefore,meta);
    await observeKey(page,'End');
    const accessAfter=await snapshot(page);healthyState(accessAfter,meta);
    assert(accessAfter.active.index>=0);
    const access=await keyAccess(page,accessAfter.active.index);
    // Real external keyboard clear must not steal focus into tree.
    await page.locator('#clear-pick').focus();
    await page.keyboard.press('Enter');
    await page.waitForFunction(()=>JSON.parse(studio.scene_tree_json()).every(n=>!n.selected));
    const clear=await snapshot(page);healthyState(clear,meta);
    assert.deepEqual(selected(clear),[]);assert.equal(clear.active.id,'clear-pick');
    // Positive external pick, not merely a focus assertion on an inert canvas.
    // Fixed center-first positions; each actual attempt waits for a new CPU frame.
    const picks=[];
    let previous=pbr.serial;
    for(const [fx,fy] of [[0.5,0.5],[0.43,0.5],[0.57,0.5]]){
      const c=page.locator('#cpu');await c.scrollIntoViewIfNeeded();
      const box=await c.boundingBox();assert(box&&box.width>0&&box.height>0);
      previous=Number(await c.getAttribute('data-render-serial'));
      await c.click({position:{x:box.width*fx,y:box.height*fy}});
      const frame=await nativeScene(page,1,SCENES[1][1],previous);
      const s=await snapshot(page);healthyState(s,meta);
      assert.equal(s.active.id,'viewport','External canvas pick stole focus');
      picks.push({fraction:[fx,fy],frame,state:s});
      if(selected(s).length===1)break;
    }
    assert.equal(selected(picks.at(-1).state).length,1,'No positive actual canvas selection; baseline inconclusive');
    // Scene change with prior last focused row and external control focus.
    await row(page,36).focus();
    const departing=await snapshot(page);healthyState(departing,meta);
    await page.locator('#tab-scenes').click();
    await page.locator('#choices button').nth(0).click();
    const switched=await nativeScene(page,0,SCENES[0][1],picks.at(-1).frame.serial);
    const externalScene=await page.evaluate(()=>({isSceneButton:document.activeElement===document.querySelector('#choices button'),activeId:document.activeElement.id}));
    assert(externalScene.isSceneButton,'Preset refresh stole external focus');
    await hierarchyTab(page);
    const reloaded=await snapshot(page);const reloadedMeta=healthyState(reloaded);
    // Scene IDs are process-local monotonic, not stable across recreation.
    const originalShape=galleryInitial.native.map(({id,selected,...n})=>n);
    assert.deepEqual(reloaded.native.map(({id,selected,...n})=>n),originalShape);
    const priorIds=new Set([...galleryInitial.native,...initial.native].map(n=>n.id));
    assert(reloaded.native.every(n=>!priorIds.has(n.id)),'Fresh preset reused a prior logical node ID');
    assert.deepEqual(selected(reloaded),[]);
    await page.locator('#clear-pick').focus();await page.keyboard.press('Tab');
    const resetFocus=await snapshot(page);healthyState(resetFocus,reloadedMeta);
    assert.equal(resetFocus.active.index,0);
    return {label,width,height,gallery,pbr,switched,galleryInitial,initial,enterTree,leaveTree,reenterTree,leaveBackward,
      activation,navigation,accessBefore,accessAfter,access,clear,picks,departing,externalScene,reloaded,resetFocus};
  } finally { await ctx.close() }
}
function target(v){
  const all=[v.galleryInitial,v.initial,v.enterTree,v.leaveTree,v.reenterTree,v.leaveBackward,v.clear,...v.activation.flatMap(x=>[x.before,x.after]),
    ...v.navigation.flatMap(x=>[x.before,x.after]),v.accessBefore,v.accessAfter,...v.picks.map(x=>x.state),v.departing,v.reloaded,v.resetFocus];
  const validLevels=s=>s.rows.every((r,i)=>r.level===String(s.native[i].depth+1));
  const help=v.access.help;
  return all.every(s=>stops(s).length===1&&validLevels(s))&&
    stops(v.galleryInitial)[0]===0&&stops(v.initial)[0]===0&&v.enterTree.active.index===0&&v.leaveTree.active.license&&v.reenterTree.active.index===0&&
    v.activation.every(x=>x.rowReplaced&&x.after.active.index===x.index&&stops(x.after)[0]===x.index&&
      x.access.focusIndex===x.index&&x.access.focusVisible&&x.access.visibleWithinTree&&x.access.outlineStyle!=='none'&&
      x.access.outlineWidth>=2&&x.access.outlineContrast>=3&&x.access.outlineTreeContrast>=3&&x.access.textContrast>=4.5&&x.access.minHeight>=44&&x.access.transitionMs===0)&&
    v.navigation.every(x=>x.event.prevented&&x.after.active.index===x.to&&stops(x.after)[0]===x.to)&&
    v.accessAfter.active.index===36&&v.access.focusVisible&&v.access.visibleWithinTree&&v.access.outlineStyle!=='none'&&
    v.access.outlineWidth>=2&&v.access.outlineContrast>=3&&v.access.outlineTreeContrast>=3&&v.access.textContrast>=4.5&&
    v.access.minHeight>=44&&v.access.transitionMs===0&&v.access.helpVisible&&v.access.treeRole==='tree'&&
    /(?:up|↑)/i.test(help)&&/(?:down|↓)/i.test(help)&&/home/i.test(help)&&/end/i.test(help)&&/enter/i.test(help)&&/space/i.test(help)&&
    stops(v.reloaded)[0]===0&&stops(v.resetFocus)[0]===0;
}
async function main(){
  if(![5,6].includes(process.argv.length))throw Error('Usage: node hierarchy-keyboard-browser.cjs SOURCE PREVIEW PROOF_CONFIG.json [STUDIO_BINDING.json]');
  const source=fs.realpathSync(process.argv[2]),preview=fs.realpathSync(process.argv[3]);
  const cfg=JSON.parse(fs.readFileSync(process.argv[4]));
  const H=/^[0-9a-f]{64}$/, G=/^[0-9a-f]{40}$/;
  assert(G.test(cfg.sourceCommit)&&G.test(cfg.sourceTree)&&H.test(cfg.templateSha256)&&H.test(cfg.studioSha256));
  assert(Number.isSafeInteger(cfg.studioBytes)&&cfg.studioBytes>0&&cfg.studioBytes<=8*1024*1024);
  assert(['provider-original','hosted-build'].includes(cfg.mode),'No unbound proof mode');
  if(cfg.mode==='provider-original'){
    assert(process.argv.length===5&&Number.isSafeInteger(cfg.providerArtifact)&&cfg.providerArtifact>0);
  }else{
    assert(process.argv.length===6&&!Object.hasOwn(cfg,'providerArtifact'));
    assert.equal(cfg.acceptedMain,'0ee78676809bbe507e9ff48d6924e01a017a0df1');
    assert.equal(cfg.acceptedTree,'f948f958f91e5d276e5efb52dd2dd5108f98a4da');
    assert.equal(cfg.studioInputCount,213);assert.equal(cfg.studioInputSha256,'c9f4c1351e01835b0ff21afa6cfebe2c9ea3f231ac85fa5e36bd523749828b61');
    assert(Number.isSafeInteger(cfg.buildRunId)&&cfg.buildRunId>0&&Number.isSafeInteger(cfg.buildRunAttempt)&&cfg.buildRunAttempt>0&&/^[A-Za-z0-9_-]+$/.test(cfg.buildJobName));
    assert.equal(cfg.buildRunId,Number(process.env.GITHUB_RUN_ID));assert.equal(cfg.buildRunAttempt,Number(process.env.GITHUB_RUN_ATTEMPT));
    assert.equal(cfg.buildJobName,process.env.GITHUB_JOB);assert.equal(cfg.sourceCommit,process.env.GITHUB_SHA);
    assert(H.test(cfg.studioBindingSha256)&&H.test(cfg.embeddedWasmSha256));
    const rawBinding=fs.readFileSync(process.argv[5]);assert.equal(sha(rawBinding),cfg.studioBindingSha256);
    const binding=JSON.parse(rawBinding);assert.equal(binding.kind,'studio');assert.equal(binding.schema,'tria-build-input-binding-v1');assert.equal(binding.mode,'fresh_build');
    assert.equal(binding.inputs.sha256,cfg.studioInputSha256);assert.equal(Object.keys(binding.inputs.files).length,cfg.studioInputCount);
    const ordered=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));assert.equal(sha(Buffer.from(JSON.stringify(ordered))),cfg.studioInputSha256);
    assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':cfg.studioSha256});assert.equal(binding.embedded_wasm_sha256,cfg.embeddedWasmSha256);
  }
  const git=(...args)=>execFileSync('git',['-C',source,...args]);
  assert.equal(git('rev-parse','HEAD').toString().trim(),cfg.sourceCommit);
  assert.equal(git('rev-parse','HEAD^{tree}').toString().trim(),cfg.sourceTree);
  const template=git('show','HEAD:apps/studio/index.html');
  assert.equal(sha(template),cfg.templateSha256);
  assert.deepEqual(fs.readFileSync(path.join(source,'apps/studio/index.html')),template);
  const built=fs.realpathSync(path.join(preview,'studio/index.html'));
  assert.equal(built,path.join(preview,'studio/index.html'));
  const html=fs.readFileSync(built);assert.equal(html.length,cfg.studioBytes);assert.equal(sha(html),cfg.studioSha256);
  assert(!html.includes(Buffer.from('/*GLUE*/'))&&!html.includes(Buffer.from('__WASM__')));
  if(cfg.mode==='hosted-build'){
    const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
    const wasm=require('node:zlib').gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});
    assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),cfg.embeddedWasmSha256);
  }
  // Use only already installed pinned Playwright from root's exact source/tool
  // environment. No download, no new dependency, no executable override.
  const pwPath=require.resolve('playwright',{paths:[source,__dirname]});
  const {chromium}=require(pwPath);
  const version=require(require.resolve('playwright/package.json',{paths:[source,__dirname]})).version;
  assert.equal(version,'1.62.1');
  const server=http.createServer((req,res)=>{
    const u=new URL(req.url,'http://127.0.0.1');
    if(['/tria-rs/studio/','/tria-rs/studio/index.html'].includes(u.pathname)){
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);return;
    }
    if(['/favicon.ico','/tria-rs/favicon.ico','/tria-rs/studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
    res.writeHead(404).end();
  });
  await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
  const origin='http://127.0.0.1:'+server.address().port;
  let browser;
  try {
    browser=await chromium.launch({headless:true});
    const signals={errors:[],external:[],http:[]};
    const out={schema:'tria-r64-studio-hierarchy-keyboard-v1',scope:'Actual built Studio CPU WASM hierarchy keyboard and focus only',
      source:cfg,playwright:version,browser:browser.version(),views:[],signals};
    for(const [label,w,h] of [['desktop',1440,900],['mobile',390,844]])out.views.push(await view(browser,origin+'/tria-rs/',origin,label,w,h,signals));
    assert.deepEqual(signals,{errors:[],external:[],http:[]},'Browser fixture is not healthy');
    out.targetPassed=out.views.every(target);
    process.stdout.write(JSON.stringify(out,null,2)+'\n');
    process.exitCode=out.targetPassed?0:1;
  } finally { if(browser)await browser.close();await new Promise(ok=>server.close(ok)); }
}
if(require.main===module)main().catch(e=>{console.error('R64_HIERARCHY_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
module.exports={view,target};
