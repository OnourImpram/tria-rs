'use strict';
// Genuine trusted browser clicks and real CPU/WASM canvas PNG downloads.
// Only the app's requestAnimationFrame callbacks are held/released to make the
// inter-frame replacement deterministic; actual render/toBlob/download unchanged.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),{createHash}=require('node:crypto');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const markers=[['scenes','const SCENES = [','// Exact scene-builder file'],['state','let t = 0, yaw =','const forcedCpu ='],['replacement','function resetCamera() {','function resetGpuCanvas() {'],['render','function renderFrame() {','function tick(now) {'],['shot-handler',"$('shot').onclick =","$('play').onclick ="]];
function spans(b){const t=b.toString('utf8');return Object.fromEntries(markers.map(([id,a,z])=>{A.equal(t.split(a).length,2);A.equal(t.split(z).length,2);A(t.indexOf(a)<t.indexOf(z));return[id,H(t.slice(t.indexOf(a),t.indexOf(z)))]}))}
const write=(d,n,b)=>{fs.writeFileSync(path.join(d,n),b,{flag:'wx'});return{file:n,...M(b)}};
async function ready(p,scene,after=0){await p.waitForFunction(({scene,after})=>{let c=$('cpu');return studio&&!dirty&&!busy&&!playing&&!document.hidden&&!c.hidden&&$('gpu').hidden&&$('backend').textContent==='CPU · Rust/WASM'&&mode===scene&&c.dataset.renderedScene===String(scene)&&Number(c.dataset.renderSerial)>after},{scene,after},{timeout:90000})}
async function snap(p){return p.evaluate(()=>window.__r112Png.snap())}
async function capture(p,d,n){
 const a=await p.evaluate(()=>{const c=$('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=32768)raw+=String.fromCharCode(...b.subarray(i,i+32768));return{state:window.__r112Png.snap(),rgba:btoa(raw)}});
 const b=Buffer.from(a.rgba,'base64');A.equal(b.length,a.state.width*a.state.height*4);return{state:a.state,rgba:write(d,n+'.rgba',b)}
}
async function install(p){
 await p.evaluate(()=>{
  const realRAF=window.requestAnimationFrame.bind(window),realEncode=HTMLCanvasElement.prototype.toBlob;
  const held=[];let hold=false,serial=0;const ids=new WeakMap();
  const q={events:[],encodes:[],held,hold(){hold=true},release(){hold=false;for(const f of held.splice(0))realRAF(f)},
   snap(){if(!ids.has(studio))ids.set(studio,++serial);const c=$('cpu');return{exhibit:ids.get(studio),mode,renderSerial:Number(c.dataset.renderSerial),renderedScene:c.dataset.renderedScene,backend:$('backend').textContent,width:c.width,height:c.height,visible:!c.hidden&&$('gpu').hidden&&!document.hidden,playing,dirty,held:held.length,encodes:q.encodes.length,href:location.href,timeOrigin:performance.timeOrigin}}};
  window.requestAnimationFrame=f=>realRAF(t=>{if(hold)held.push(f);else f(t)});
  HTMLCanvasElement.prototype.toBlob=function(cb,...args){q.encodes.push({canvas:this.id,mode,serial:Number(this.dataset.renderSerial),type:args[0]??null});return realEncode.call(this,cb,...args)};
  window.addEventListener('click',e=>{const b=e.target.closest('button');if(b)q.events.push({trusted:e.isTrusted,id:b.id,index:[...$('choices').children].indexOf(b),mode})});
  Object.defineProperty(window,'__r112Png',{value:q});
 });
}
async function getDownload(p,dir,label,dl){const file=path.join(dir,label+'.png');await dl.saveAs(file);const b=fs.readFileSync(file);A(b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])));return{filename:dl.suggestedFilename(),file:label+'.png',...M(b)}}
async function main(){
 A.equal(process.argv.length,6);const root=fs.realpathSync(process.argv[2]),htmlPath=fs.realpathSync(process.argv[3]),d=path.resolve(process.argv[4]),phase=process.argv[5];A(['old','new'].includes(phase));fs.mkdirSync(d);
 const template=fs.readFileSync(path.join(root,'apps/studio/index.html')),html=fs.readFileSync(htmlPath);A.deepEqual(spans(template),spans(html));if(phase==='old')A.equal(H(template),'079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47');
 const source={template:M(template),studio:M(html),segments:spans(template)};
 const signals={pageErrors:[],consoleErrors:[],external:[],requestFailed:[],http:[]},downloads=[];
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://127.0.0.1');if(u.pathname.endsWith('/favicon.ico'))return res.writeHead(204).end();if(u.pathname==='/tria-rs/studio/')return res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);res.writeHead(404).end('not found')});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port;let browser;
 try{
  const{chromium}=require('playwright');browser=await chromium.launch({headless:true});A.equal(require('playwright/package.json').version,'1.62.1');A.equal(browser.version(),'151.0.7922.34');
  const context=await browser.newContext({viewport:{width:1440,height:900},reducedMotion:'reduce',acceptDownloads:true});const p=await context.newPage();p.setDefaultTimeout(90000);
  await context.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
  p.on('pageerror',e=>signals.pageErrors.push(e.message));p.on('console',e=>{if(e.type()==='error')signals.consoleErrors.push(e.text())});
  p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});p.on('requestfailed',r=>signals.requestFailed.push(r.url()));p.on('response',r=>{if(r.status()>=400)signals.http.push(r.status())});p.on('download',dl=>downloads.push(dl));
  await p.goto(origin+'/tria-rs/studio/?scene=gltf-pbr-gallery#cpu',{waitUntil:'load'});await ready(p,0);await p.locator('#choices > button').nth(1).scrollIntoViewIfNeeded();await ready(p,0);await install(p);
  const first=await capture(p,d,'initial');A(first.state.visible);A.equal(first.state.mode,0);
  await p.evaluate(()=>window.__r112Png.hold());await p.waitForFunction(()=>window.__r112Png.held.length===1,null,{polling:50,timeout:10000});
  const held=await snap(p);A.equal(held.renderSerial,first.state.renderSerial);
  // Real user clicks, no dispatchEvent or direct product handler invocation.
  const shot=await p.locator('#shot').boundingBox(),choice=await p.locator('#choices > button').nth(1).boundingBox();A(shot&&choice);
  await p.mouse.click(shot.x+shot.width/2,shot.y+shot.height/2);const requested=await snap(p);A.equal(requested.mode,0);A.equal(requested.renderSerial,first.state.renderSerial);A.equal(requested.encodes,0);
  await p.mouse.click(choice.x+choice.width/2,choice.y+choice.height/2);const switched=await snap(p);A.equal(switched.mode,1);A.notEqual(switched.exhibit,first.state.exhibit);A.equal(switched.renderSerial,first.state.renderSerial);A.equal(switched.encodes,0);
  await p.evaluate(()=>window.__r112Png.release());await ready(p,1,first.state.renderSerial);
  const replacement=await capture(p,d,'replacement');A.equal(replacement.state.mode,1);A.notEqual(replacement.rgba.sha256,first.rgba.sha256);
  const staleEncodeCount=replacement.state.encodes;let stale=null;
  // Exact old defect: real encode owned by replacement, not the clicked Exhibit.
  if(phase==='old'){
   A.equal(staleEncodeCount,1);
   await p.waitForFunction(()=>window.__r112Png.encodes.length===1);
   const end=Date.now()+10000;while(downloads.length===0&&Date.now()<end)await new Promise(r=>setTimeout(r,20));
   A.equal(downloads.length,1);stale=await getDownload(p,d,'stale',downloads[0]);A.equal(stale.filename,'Tria-Studio-physical-pbr-matrix.png');
  }else{A.equal(staleEncodeCount,0);A.equal(downloads.length,0)}
  const healthyShot=await p.locator('#shot').boundingBox();A(healthyShot);const healthyPromise=p.waitForEvent('download',{timeout:20000});await p.mouse.click(healthyShot.x+healthyShot.width/2,healthyShot.y+healthyShot.height/2);const dl=await healthyPromise;
  const healthy=await getDownload(p,d,'healthy',dl);A.equal(healthy.filename,'Tria-Studio-physical-pbr-matrix.png');const final=await capture(p,d,'healthy-frame');
  A.equal(final.rgba.sha256,replacement.rgba.sha256);A.equal(final.state.exhibit,replacement.state.exhibit);A.equal(final.state.encodes,staleEncodeCount+1);
  if(stale)A.equal(stale.sha256,healthy.sha256);
  const events=await p.evaluate(()=>({clicks:window.__r112Png.events,encodes:window.__r112Png.encodes}));
  A.deepEqual(events.clicks.map(e=>[e.trusted,e.index,e.id,e.mode]),[[true,-1,'shot',0],[true,1,'',1],[true,-1,'shot',1]]);
  A.equal(events.encodes.length,phase==='old'?2:1);A(events.encodes.every(e=>e.canvas==='cpu'&&e.mode===1&&e.type==='image/png'));
  A(Object.values(signals).every(v=>v.length===0));
  const receipt={schema:'tria-r112-studio-png-browser-v1',phase,source,browser:browser.version(),playwright:'1.62.1',first,held,requested,switched,replacement,final,stale,healthy,events,signals,scope:'trusted page clicks; controlled app RAF scheduling; actual CPU/WASM and genuine PNG download; no GPU or OS claim'};
  write(d,'receipt.json',Buffer.from(JSON.stringify(receipt,null,2)+'\n'));console.log(JSON.stringify(receipt,null,2));await context.close();
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R112_PNG_BROWSER_FAILURE',e);process.exitCode=2});
