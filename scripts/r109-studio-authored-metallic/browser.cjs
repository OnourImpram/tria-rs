// Strict test-only OLD/desired observer. Does not alter product code or build.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),{createHash}=require('node:crypto'),{chromium}=require('playwright');
const SHA=b=>createHash('sha256').update(b).digest('hex'),metadata=b=>({bytes:b.length,sha256:SHA(b)});
const [root,pages,out,expectedHtml,mode='old']=process.argv.slice(2);
assert(['old','desired'].includes(mode));assert(/^[a-f0-9]{64}$/.test(expectedHtml));
const html=fs.readFileSync(path.join(pages,'studio/index.html'));assert.equal(SHA(html),expectedHtml);
const fixture=fs.readFileSync(path.join(root,'scripts/r109-studio-authored-metallic/static.glb'));
const animated=fs.readFileSync(path.join(root,'scripts/r109-studio-authored-metallic/animated.glb'));
fs.mkdirSync(out);
const receipt={schema:'tria-r109-authored-metallic-browser-v1',mode,studio:metadata(html),fixtures:{static:metadata(fixture),animated:metadata(animated)},captures:{},events:[],actions:{},healthy:[],errors:[],external:[],http:[]};
const server=http.createServer((req,res)=>{ if(new URL(req.url,'http://localhost').pathname==='/studio/index.html'){res.writeHead(200,{'Content-Type':'text/html'});res.end(html)}else if(new URL(req.url,'http://localhost').pathname==='/favicon.ico'){res.writeHead(204);res.end()}else{res.writeHead(404);res.end()} });
const save=(name,b)=>{const p=path.join(out,name);fs.writeFileSync(p,b,{flag:'wx'});return {file:name,...metadata(b)}};
const read=x=>fs.readFileSync(path.join(out,x.file));
const same=(a,b,visual=true)=>{for(const k of ['doc','glb',...(visual?['pixels']:[])])assert.deepEqual(read(a[k]),read(b[k]),k)};
function documentFactor(b){const d=JSON.parse(b);return d.materials[d.nodes.find(n=>n.name==='Unique').material].metallic}
function glbDoc(b){assert.equal(b.subarray(0,4).toString(),'glTF');assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);assert.equal(b.readUInt32LE(16),0x4e4f534a);return JSON.parse(b.subarray(20,20+b.readUInt32LE(12)).toString())}
function glbFactor(b,name='Unique'){const d=glbDoc(b),n=d.nodes.find(n=>n.name===name);return d.materials[d.meshes[n.mesh].primitives[0].material].pbrMetallicRoughness.metallicFactor}
function factor(x,v){assert.equal(documentFactor(read(x.doc)),v);assert.equal(glbFactor(read(x.glb)),v);for(const n of ['Shared A','Shared B'])assert.equal(glbFactor(read(x.glb),n),.5)}
function changedOnly(a,b){const d=JSON.parse(read(a.doc)),e=JSON.parse(read(b.doc)),i=e.nodes.find(n=>n.name==='Unique').material;assert.equal(e.materials[i].metallic,.875);e.materials[i].metallic=.125;assert.deepEqual(e,d);const x=glbDoc(read(a.glb)),y=glbDoc(read(b.glb)),n=y.nodes.find(n=>n.name==='Unique'),i2=y.meshes[n.mesh].primitives[0].material;y.materials[i2].pbrMetallicRoughness.metallicFactor=.125;assert.deepEqual(x,y);assert.notDeepEqual(read(a.pixels),read(b.pixels));}
async function main(){
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 let browser;
 try{
  browser=await chromium.launch({headless:true,...(process.env.TRIA_R109_CHROMIUM?{executablePath:process.env.TRIA_R109_CHROMIUM}:{}) ,args:['--no-sandbox']});receipt.browser=browser.version();receipt.playwright=require('playwright/package.json').version;
  const context=await browser.newContext({viewport:{width:1440,height:900},acceptDownloads:true});const page=await context.newPage();
  page.on('pageerror',e=>receipt.errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')receipt.errors.push(m.text())});page.on('request',r=>{if(r.url().startsWith('http')&&!r.url().startsWith(base+'/'))receipt.external.push(r.url())});page.on('response',r=>{if(r.status()>=400)receipt.http.push(r.url())});await context.route('**/*',r=>/^https?:/.test(r.request().url())&&!r.request().url().startsWith(base+'/')?r.abort():r.continue());
  await page.addInitScript(()=>{window.__r109=[];for(const type of ['click','change','keydown'])document.addEventListener(type,e=>{if(e.target instanceof Element){const t=e.target.closest('button,input,[role=treeitem]');if(t)window.__r109.push({type,id:t.id,node:t.dataset.nodeId??null,trusted:e.isTrusted,key:e.key??null,value:t.value??null,files:t.id==='file'?[...t.files].map(f=>({name:f.name,bytes:f.size})):null})}},true)});
  const idle=()=>page.waitForFunction(()=>typeof studio!=='undefined'&&studio&&!dirty&&!busy&&document.getElementById('backend').textContent==='CPU · Rust/WASM',{},{timeout:90000});
  const serial=()=>page.evaluate(()=>Number(document.getElementById('cpu').dataset.renderSerial));
  const frame=async prev=>{await page.waitForFunction(prev=>Number(document.getElementById('cpu').dataset.renderSerial)>prev,prev,{timeout:90000});await idle()};
  // Do not mutate the clock or camera from the observer. A real click pauses
  // the UI, and three consecutive animation-frame samples must now agree.
  const stable=async()=>{await idle();const handle=await page.waitForFunction(async()=>{
    const read=()=>{if(playing||dirty||busy||document.getElementById('play').getAttribute('aria-label')!=='Play')return null;const doc=JSON.parse(studio.export_scene_json());return {serial:Number(document.getElementById('cpu').dataset.renderSerial),time:doc.time,camera:doc.camera}};
    const samples=[read()];if(!samples[0])return false;
    for(let i=0;i<2;i++){await new Promise(r=>requestAnimationFrame(r));samples.push(read())}
    return samples.every(x=>x&&JSON.stringify(x)===JSON.stringify(samples[0]))?samples:false;
  },{},{timeout:90000});try{return await handle.jsonValue()}finally{await handle.dispose()}};
  const mark=()=>page.evaluate(()=>window.__r109.length);
  const tracked=async(n,id,type)=>{const a=await page.evaluate(n=>window.__r109.slice(n),n);assert(a.some(e=>e.id===id&&e.type===type&&e.trusted),[id,type,a]);return a};
  const click=async id=>{const n=await mark();await page.locator('#'+id).click();return tracked(n,id,'click')};
  const load=async(b,name)=>{const s=await serial(),n=await mark(),pending=page.waitForEvent('filechooser');await click('open');const chooser=await pending;const fixturePath=path.resolve(root,'scripts/r109-studio-authored-metallic',name);assert.deepEqual(fs.readFileSync(fixturePath),b);await chooser.setFiles(fixturePath);await frame(s);const a=await tracked(n,'file','change');assert(a.some(e=>e.id==='file'&&JSON.stringify(e.files)===JSON.stringify([{name,bytes:b.length}])));return a};
  const pick=async name=>{await click('tab-tree');const nodes=await page.evaluate(()=>JSON.parse(studio.scene_tree_json()));const node=nodes.find(x=>x.name===name);assert(node);const n=await mark(),s=await serial();await page.locator('#tree > [role=treeitem]').filter({hasText:name}).click();await frame(s);const a=await page.evaluate(n=>window.__r109.slice(n),n);assert(a.some(e=>e.type==='click'&&e.trusted&&Number(e.node)===node.id));assert.equal(await page.evaluate(()=>studio.selected_name()),name);return node.id};
  const cap=async name=>{const stableSamples=await stable();const q=await page.evaluate(()=>{const c=document.getElementById('cpu'),encode=v=>{let s='';for(let i=0;i<v.length;i+=16384)s+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(s)};return {pixels:encode(c.getContext('2d').getImageData(0,0,c.width,c.height).data),doc:studio.export_scene_json(),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null,serial:Number(c.dataset.renderSerial),dimensions:[c.width,c.height],history:JSON.parse(studio.edit_history_preview_json()),selected:studio.selected_name(),eligible:studio.can_export_static_glb(),native:typeof studio.selected_authored_metallic_json==='function'?JSON.parse(studio.selected_authored_metallic_json()):null,methods:[typeof studio.selected_authored_metallic_json,typeof studio.apply_selected_authored_metallic],control:!!document.getElementById('authored-metallic-controls'),override:document.getElementById('mat-enable').checked,metal:Number(document.getElementById('mat-metal').value)}});
   const doc=JSON.parse(q.doc);assert.deepEqual(stableSamples[2],{serial:q.serial,time:doc.time,camera:doc.camera});
   const r={...q,stableSamples,pixels:save(name+'.rgba',Buffer.from(q.pixels,'base64')),doc:save(name+'.json',Buffer.from(q.doc)),glb:q.glb===null?null:save(name+'.glb',Buffer.from(q.glb,'base64'))};assert(r.serial>0);assert.equal(r.pixels.bytes,r.dimensions[0]*r.dimensions[1]*4);receipt.captures[name]=r;return r};
  await page.goto(base+'/studio/index.html?scene=gltf-pbr-gallery#cpu');await idle();
  assert.equal(await page.locator('#play').getAttribute('aria-label'),'Pause');
  receipt.actions.pause=await click('play');await stable();
  assert.equal(await page.locator('#play').getAttribute('aria-label'),'Play');
  receipt.actions.animated=await load(animated,'animated.glb');await pick('Unique');let a=await cap('animated');assert(!a.eligible&&a.native===null);receipt.healthy.push('animated-denied');
  receipt.actions.static=await load(fixture,'static.glb');const shared=await pick('Shared A');let s=await cap('shared');assert(s.eligible&&s.native===null);receipt.healthy.push('shared-denied');
  const id=await pick('Unique');await click('tab-inspector');const before=await cap('before');factor(before,.125);assert.equal(before.history.undoCount,0);assert.equal(before.history.redoCount,0);receipt.healthy.push('exact-committed-original');
  const prev=await serial();receipt.actions.override=await click('mat-enable');await frame(prev);
  await page.locator('#mat-metal').focus();const n=await mark(),v=await serial();await page.keyboard.press('End');for(let i=0;i<6;i++)await page.keyboard.press('ArrowLeft');await frame(v);receipt.actions.slider=await tracked(n,'mat-metal','keydown');const temporary=await cap('temporary');assert.equal(temporary.metal,.88);assert(temporary.override);factor(temporary,.125);same(before,temporary,false);assert.notDeepEqual(read(before.pixels),read(temporary.pixels));assert.deepEqual(before.history,temporary.history);receipt.healthy.push('temporary-not-authored');
  const v2=await serial();receipt.actions.reset=await click('mat-reset');await frame(v2);const reset=await cap('reset');same(before,reset);assert.deepEqual(before.history,reset.history);receipt.healthy.push('temporary-reset');
  if(mode==='old'){assert.deepEqual(before.methods,['undefined','undefined']);assert(!before.control);assert.equal(reset.native,null);receipt.targetPassed=false;receipt.expectedRed='authored metallic control and native methods absent; actual trusted temporary change leaves exports and history unchanged';}
  else{
   assert.deepEqual(before.methods,['function','function']);assert(before.control);assert.deepEqual(before.native,{nodeId:String(id),metallic:.125});
   const field=page.locator('#authored-metallic');await field.click();await page.keyboard.press('Control+A');await page.keyboard.type('0.875');const draft=await cap('draft');same(before,draft);assert.deepEqual(before.history,draft.history);
   const v3=await serial();receipt.actions.apply=await click('apply-authored-metallic');await frame(v3);const edited=await cap('edited');factor(edited,.875);changedOnly(before,edited);assert.deepEqual(edited.native,{nodeId:String(id),metallic:.875});assert.equal(edited.history.undoCount,1);assert.equal(edited.history.redoCount,0);
   await click('tab-tree');const v4=await serial();receipt.actions.undo=await click('undo-edit');await frame(v4);const undone=await cap('undone');same(before,undone);assert.equal(undone.history.undoCount,0);assert.equal(undone.history.redoCount,1);
   // Direct invalid API calls are defense-in-depth controls, not UI action proof.
   for(const [label,tid,expected,next] of [['wrong-id',shared,.125,.875],['rounded-stale',id,.125+2**-30,.875],['rounded-noop',id,.125,.125+2**-30],['outside',id,.125,1+2**-25],['negative-tiny',id,.125,-(2**-150)]]) {
    const result=await page.evaluate(a=>{try{return {value:studio.apply_selected_authored_metallic(...a),threw:false}}catch(e){return {value:null,threw:true}}},[tid,expected,next]);assert(result.value===false||result.threw);const denied=await cap('denied-'+label);same(undone,denied);assert.deepEqual(undone.history,denied.history);receipt.healthy.push(label);
   }
   const v5=await serial();receipt.actions.redo=await click('redo-edit');await frame(v5);const redone=await cap('redone');same(edited,redone);assert.equal(redone.history.undoCount,1);assert.equal(redone.history.redoCount,0);
   // Real browser download of committed GLB, not merely native readback.
   const pending=page.waitForEvent('download');receipt.actions.download=await click('export-glb');const download=await pending;const dest=path.join(out,'download.glb');await download.saveAs(dest);assert.equal(await download.failure(),null);assert.deepEqual(fs.readFileSync(dest),read(redone.glb));receipt.download={file:'download.glb',...metadata(fs.readFileSync(dest))};
   receipt.targetPassed=true;
  }
  receipt.events=await page.evaluate(()=>window.__r109);assert.deepEqual(receipt.errors,[]);assert.deepEqual(receipt.external,[]);assert.deepEqual(receipt.http,[]);await context.close();
  fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify({healthy:receipt.healthy,targetPassed:receipt.targetPassed,mode,studio:receipt.studio}));if(mode==='old')process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
