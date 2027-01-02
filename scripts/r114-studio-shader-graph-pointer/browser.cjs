'use strict';
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),{createHash}=require('node:crypto'),{createRequire}=require('node:module'),{gunzipSync}=require('node:zlib');
const H=b=>createHash('sha256').update(b).digest('hex'),P=b=>({bytes:b.length,sha256:H(b)});
const [phase,rootArg,htmlArg,bindingArg,outArg]=process.argv.slice(2);A(['old','new'].includes(phase));A.equal(process.argv.length,7);
const root=fs.realpathSync(rootArg),htmlPath=fs.realpathSync(htmlArg),bindingPath=fs.realpathSync(bindingArg),out=path.resolve(outArg);A(!fs.existsSync(out));fs.mkdirSync(out);
const helper=path.join(root,'scripts/r77-studio-shader-editor/shader-editor-browser.cjs'),original=fs.readFileSync(helper);
A.equal(H(original),'6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7');
const source=original.toString('utf8'),endMarker='main().catch(e=>{console.error(e);process.exitCode=2});';
A.equal(source.split(endMarker).length,2);A.equal(source.slice(source.indexOf(endMarker)+endMarker.length).trim(),'');
const req=createRequire(helper);
const {state,capture,tick,waitFrame,equalSource,sameStable}=new Function('require','Buffer','process','console',source.slice(0,source.indexOf(endMarker))+'\nreturn {state,capture,tick,waitFrame,equalSource,sameStable};')(req,Buffer,process,console);
const template=fs.readFileSync(path.join(root,'apps/studio/index.html')),editor=fs.readFileSync(path.join(root,'apps/studio/node_editor.js')),html=fs.readFileSync(htmlPath),bindingBytes=fs.readFileSync(bindingPath),binding=JSON.parse(bindingBytes);
A.deepEqual([binding.schema,binding.kind,binding.mode],['tria-build-input-binding-v1','studio','fresh_build']);
A.equal(binding.inputs.files['apps/studio/index.html'],H(template));A.equal(binding.inputs.files['apps/studio/node_editor.js'],H(editor));A.equal(binding.outputs['dist/Tria-Studio.html'],H(html));A(html.includes(Buffer.from(editor.toString('utf8').replaceAll('</script','<\\/script'))));
const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);A(m);const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});A.equal(H(wasm),binding.embedded_wasm_sha256);
A.equal(H(editor)==='69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9',phase==='old');
const scope='Actual trusted browser graph layout pointer ownership; native CPU/WASM graph/WGSL/frame invariant; no GPU shader execution or physical device claim';
const shapes=s=>s.boxes.map(b=>[b.nodeIndex,b.transform]);const shape=(s,id)=>shapes(s).find(x=>x[0]===String(id))[1];
const view=async p=>p.locator('#node-editor-mount svg').getAttribute('viewBox');
async function snap(p,stem){const c=await capture(p,out,stem);c.viewBox=await view(p);A.equal(c.state.scene,7);A.equal(c.state.playing,false);A.equal(c.state.engine,'cpu');A.equal(c.state.backend,'CPU · Rust/WASM');A.equal(c.state.boxes.length,21);A.equal(c.state.serial,c.pixels.serial);return c}
function sameNative(a,b){equalSource(a.state,b.state);sameStable(a.state,b.state);A.equal(a.files.rgba.sha256,b.files.rgba.sha256);A.equal(a.state.serial,b.state.serial)}
async function events(p){return p.evaluate(()=>window.__r114GraphEvents.slice())}
async function point(p,id){
 const box=p.locator('#node-editor-mount svg g[data-node-index="'+id+'"] rect');await box.scrollIntoViewIfNeeded();const r=await box.boundingBox();A(r&&r.width>0&&r.height>0);const x=r.x+r.width/2,y=r.y+r.height/2;
 const hit=await p.evaluate(([x,y])=>document.elementFromPoint(x,y)?.closest('g[data-node-index]')?.getAttribute('data-node-index'),[x,y]);A.equal(hit,String(id),'actual visible hit target');
 return {id:String(id),x,y,rect:r};
}
async function setup(browser,origin,url,signals){
 const c=await browser.newContext({viewport:{width:1440,height:900},hasTouch:true,reducedMotion:'reduce'});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(15000);
 p.on('pageerror',e=>signals.errors.push(e.message));p.on('console',m=>{if(m.type()==='error')signals.errors.push(m.text())});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});p.on('response',r=>{if(r.status()>=400)signals.http.push(r.status())});p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push(r.failure()?.errorText)});
 await p.goto(url,{waitUntil:'load'});await waitFrame(p);await tick(p);
 A.equal(await p.locator('#node-editor-mount svg g[data-node-index]').count(),21);
 await p.evaluate(()=>{window.__r114GraphEvents=[];for(const type of ['pointerdown','pointermove','pointerup','pointercancel','keydown','click','change'])document.addEventListener(type,e=>{window.__r114GraphEvents.push({type,trusted:e.isTrusted,pointer:e.pointerId??null,pointerType:e.pointerType??null,buttons:e.buttons??null,x:e.clientX??null,y:e.clientY??null,key:e.key??null,node:e.target.closest?.('g[data-node-index]')?.getAttribute('data-node-index')??null,tag:e.target.tagName,id:e.target.id||null,text:e.target.textContent?.trim().slice(0,40)??null})},true)});
 return {p,c};
}
async function cancellation(browser,origin,url,signals){
 const {p,c}=await setup(browser,origin,url,signals);try{
  const hit=await point(p,0),before=await snap(p,'cancel-before'),cdp=await c.newCDPSession(p);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:hit.x,y:hit.y,id:1}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});await tick(p);
  const cancelled=await snap(p,'cancel-cancelled');sameNative(before,cancelled);A.deepEqual(shapes(before.state),shapes(cancelled.state));
  await p.mouse.move(hit.x+26,hit.y+12);await tick(p);
  const later=await snap(p,'cancel-later');sameNative(before,later);
  const ev=await events(p),down=ev.find(x=>x.type==='pointerdown'&&x.pointerType==='touch'&&x.node===hit.id);A(down?.trusted&&Number.isInteger(down.pointer)&&down.pointer>0);
  const cancel=ev.find(x=>x.type==='pointercancel'&&x.pointer===down.pointer&&x.pointerType==='touch');A(cancel?.trusted);
  const motion=ev.find((x,i)=>i>ev.indexOf(cancel)&&x.type==='pointermove'&&x.pointerType==='mouse'&&x.pointer!==down.pointer&&x.buttons===0);A(motion?.trusted&&Math.abs(motion.x-(hit.x+26))<=2&&Math.abs(motion.y-(hit.y+12))<=2);
  A.deepEqual(shapes(later.state).slice(1),shapes(before.state).slice(1));
  const passed=shape(later.state,0)===shape(before.state,0)&&later.viewBox===before.viewBox;
  if(!passed)A.notEqual(shape(later.state,0),shape(before.state,0),'actual unrelated pointer changed cancelled node');
  return {kind:'cancel',hit,events:ev,owner:down.pointer,independent:motion.pointer,passed,caps:{before,cancelled,later}};
 }finally{await c.close()}
}
async function healthy(browser,origin,url,signals){
 const {p,c}=await setup(browser,origin,url,signals);try{
  const hit=await point(p,0),before=await snap(p,'ordinary-before');
  await p.mouse.move(hit.x,hit.y);await p.mouse.down();await p.mouse.move(hit.x+26,hit.y+12);await tick(p);
  const moved=await snap(p,'ordinary-moved');sameNative(before,moved);A.notEqual(shape(moved.state,0),shape(before.state,0));A.deepEqual(shapes(moved.state).slice(1),shapes(before.state).slice(1));
  await p.mouse.up();await tick(p);const released=await snap(p,'ordinary-released');sameNative(before,released);A.deepEqual(shapes(released.state),shapes(moved.state));
  await p.mouse.move(hit.x+48,hit.y+24);await tick(p);const later=await snap(p,'ordinary-later');sameNative(before,later);A.deepEqual(shapes(later.state),shapes(released.state));A.equal(later.viewBox,released.viewBox);
  await p.locator('#node-editor-mount').getByRole('button',{name:'Reset Layout',exact:true}).press('Enter');await tick(p);const reset=await snap(p,'ordinary-reset');sameNative(before,reset);A.deepEqual(shapes(reset.state),shapes(before.state));A.equal(reset.viewBox,before.viewBox);
  const preset=p.locator('#shader-preset');await preset.focus();await preset.press('ArrowDown');await waitFrame(p,reset.state.serial);await tick(p);const changed=await capture(p,out,'ordinary-changed');changed.viewBox=await view(p);
  A.equal(changed.state.preset,'1');A.notEqual(changed.state.graph,before.state.graph);A.notEqual(changed.state.wgsl,before.state.wgsl);
  await preset.press('Home');await waitFrame(p,changed.state.serial);await tick(p);const restored=await snap(p,'ordinary-restored');equalSource(before.state,restored.state);sameStable(before.state,restored.state);A.equal(before.files.rgba.sha256,restored.files.rgba.sha256);A.deepEqual(shapes(restored.state),shapes(before.state));A.equal(restored.viewBox,before.viewBox);
  const ev=await events(p),down=ev.find(x=>x.type==='pointerdown'&&x.node===hit.id&&x.pointerType==='mouse');A(down?.trusted&&down.pointer>0);A(ev.some(x=>x.type==='pointermove'&&x.pointer===down.pointer&&x.trusted&&x.buttons===1));A(ev.some(x=>x.type==='pointerup'&&x.pointer===down.pointer&&x.trusted));
  A(ev.some(x=>x.type==='keydown'&&x.key==='Enter'&&x.trusted&&x.text==='Reset Layout'));A(ev.some(x=>x.type==='change'&&x.id==='shader-preset'&&x.trusted));
  return {kind:'ordinary',hit,events:ev,owner:down.pointer,passed:true,caps:{before,moved,released,later,reset,changed,restored}};
 }finally{await c.close()}
}
(async()=>{
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://127.0.0.1');if(u.pathname==='/tria-rs/studio/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html);return}if(u.pathname.endsWith('/favicon.ico')){res.writeHead(204).end();return}res.writeHead(404).end('not found')});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+'/tria-rs/studio/?scene=live-shader-graph&keep=opaque%20value#cpu',signals={errors:[],external:[],http:[]};
 let browser;try{browser=await req('playwright').chromium.launch({headless:true,args:['--no-sandbox']});
 const cases=[await cancellation(browser,origin,url,signals),await healthy(browser,origin,url,signals)];A.deepEqual(signals,{errors:[],external:[],http:[]});
 const passed=cases[0].passed;const report={schema:'tria-r114-graph-pointer-browser-v1',phase,scope,source:{template:P(template),editor:P(editor),studio:P(html),binding:P(bindingBytes),compilerCount:Object.keys(binding.inputs.files).length,compilerSHA256:binding.inputs.sha256,embeddedWasm:P(wasm),helper:P(original)},browser:browser.version(),playwright:req('playwright/package.json').version,cases,signals,passed};
 fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(report,null,2),{flag:'wx'});A.equal(fs.readdirSync(out).length,31);
 console.log(JSON.stringify({schema:report.schema,phase,passed,rawFiles:31,cancelledNodeChanged:!passed}));if(!passed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
})().catch(e=>{console.error('R114_GRAPH_SETUP_FAILURE',e);process.exitCode=2});
