'use strict';
// Real Chromium trusted page-delivered keyboard/mouse; not OS shortcut or AT proof.
const A=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), http=require('node:http');
const {createHash}=require('node:crypto');
const H=b=>createHash('sha256').update(b).digest('hex'), M=b=>({bytes:b.length,sha256:H(b)});
const ids=['tab-scenes','tab-inspector','tab-tree'], panes=['pane-scenes','pane-inspector','pane-tree'];
const cases=[
 ['alt-left',1,'Alt+ArrowLeft','ArrowLeft',[true,false,false,false],1,false],
 ['alt-right',1,'Alt+ArrowRight','ArrowRight',[true,false,false,false],1,false],
 ['ctrl-home',1,'Control+Home','Home',[false,true,false,false],1,false],
 ['meta-end',1,'Meta+End','End',[false,false,true,false],1,false],
 ['ctrl-meta-left',1,'Control+Meta+ArrowLeft','ArrowLeft',[false,true,true,false],1,false],
 ['left-wrap',0,'ArrowLeft','ArrowLeft',[false,false,false,false],2,true],
 ['right-wrap',2,'ArrowRight','ArrowRight',[false,false,false,false],0,true],
 ['home',1,'Home','Home',[false,false,false,false],0,true],
 ['end',1,'End','End',[false,false,false,false],2,true],
 ['left',1,'ArrowLeft','ArrowLeft',[false,false,false,false],0,true],
 ['right',1,'ArrowRight','ArrowRight',[false,false,false,false],2,true],
 ['shift-only',1,'Shift+ArrowRight','ArrowRight',[false,false,false,true],2,true],
 ['enter',1,'Enter','Enter',[false,false,false,false],1,false],
 ['space',1,'Space',' ',[false,false,false,false],1,false],
 ['escape',1,'Escape','Escape',[false,false,false,false],1,false],
 ['letter',1,'a','a',[false,false,false,false],1,false],
 ['click',1,null,null,null,2,false],
];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
function write(dir,id,value){const b=Buffer.from(JSON.stringify(value,null,2)+'\n');const file=id+'.json';fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});return {file,...M(b)}}
async function settle(p){await p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))}
async function install(p){
 await p.evaluate(()=>{
  const q={keys:[],clicks:[]};
  q.snapshot=()=>({focus:document.activeElement.id,tabs:[...document.querySelectorAll('.tabs button')].map(b=>({id:b.id,role:b.getAttribute('role'),controls:b.getAttribute('aria-controls'),selected:b.getAttribute('aria-selected'),tabIndex:b.tabIndex})),
   panes:[...document.querySelectorAll('.pane[role=tabpanel]')].map(b=>({id:b.id,role:b.getAttribute('role'),labelledBy:b.getAttribute('aria-labelledby'),hidden:b.hidden})),
   address:{url:location.href,timeOrigin:performance.timeOrigin,historyLength:history.length,navigations:performance.getEntriesByType('navigation').length},
   runtime:{ready:!!studio,backend:$('backend').textContent,forcedCpu,scene:mode,visible:!$('cpu').hidden&&$('gpu').hidden,serial:Number($('cpu').dataset.renderSerial)}});
  window.addEventListener('keydown',e=>q.keys.push({key:e.key,id:e.target.id,trusted:e.isTrusted,repeat:e.repeat,prevented:e.defaultPrevented,alt:e.altKey,ctrl:e.ctrlKey,meta:e.metaKey,shift:e.shiftKey,altGraph:e.getModifierState('AltGraph')}));
  window.addEventListener('click',e=>q.clicks.push({id:e.target.closest('button')?.id??null,trusted:e.isTrusted}));
  Object.defineProperty(window,'__r110Tabs',{value:q});
 });
}
function expected(s,index){
 A.equal(s.focus,ids[index]);
 A.deepEqual(s.tabs,ids.map((id,i)=>({id,role:'tab',controls:panes[i],selected:String(i===index),tabIndex:i===index?0:-1})));
 A.deepEqual(s.panes,panes.map((id,i)=>({id,role:'tabpanel',labelledBy:ids[i],hidden:i!==index})));
 A.equal(s.runtime.ready,true);A.equal(s.runtime.forcedCpu,true);A.equal(s.runtime.backend,'CPU · Rust/WASM');A.equal(s.runtime.visible,true);A.equal(s.runtime.scene,0);A(Number.isSafeInteger(s.runtime.serial)&&s.runtime.serial>0);
 A(Number.isSafeInteger(s.address.historyLength)&&s.address.historyLength>0);A.equal(s.address.navigations,1);
}
async function main(){
 A.equal(process.argv.length,5);const pages=fs.realpathSync(process.argv[2]), prep=fs.realpathSync(process.argv[3]), dir=path.resolve(process.argv[4]);fs.mkdirSync(dir);
 const bindingRaw=read(prep),source=JSON.parse(bindingRaw),html=read(path.join(pages,'studio/index.html'));
 A.equal(source.schema,'tria-r109-studio-metallic-ordinary-v1');A.deepEqual(M(html),source.studio);A.equal(source.source.commit,process.env.GITHUB_SHA);A.deepEqual(source.runner,source.compileOrigin);A.equal(source.reusedCurrentPagesBuild,true);
 const signals={pageErrors:[],consoleErrors:[],external:[],requestFailed:[],http:[],unexpectedNavigation:[]};
 const prefix='/tria-rs/studio/';
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico','/tria-rs/favicon.ico',prefix+'favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}if(u.pathname===prefix){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);return}res.writeHead(404).end('Not found')});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+prefix+'?scene=gltf-pbr-gallery&keep=r110-tab-ownership#cpu';
 let browser;
 try{
  const {chromium}=require('playwright');browser=await chromium.launch({headless:true});A.equal(require('playwright/package.json').version,'1.62.1');A.equal(browser.version(),'151.0.7922.34');
  const context=await browser.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce'});
  try{
   await context.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
   const p=await context.newPage();p.setDefaultTimeout(90000);
   p.on('pageerror',e=>signals.pageErrors.push(e.message));p.on('console',e=>{if(e.type()==='error')signals.consoleErrors.push(e.text())});
   p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});
   p.on('requestfailed',r=>signals.requestFailed.push({url:r.url(),error:r.failure()?.errorText??null}));
   p.on('response',r=>{if(r.status()>=400)signals.http.push({url:r.url(),status:r.status()})});
   await p.goto(url,{waitUntil:'load'});
   await p.waitForFunction(()=>{const c=$('cpu');return studio&&!busy&&!dirty&&!playing&&!document.hidden&&!c.hidden&&$('gpu').hidden&&$('backend').textContent==='CPU · Rust/WASM'&&c.dataset.renderedScene===String(mode)&&Number(c.dataset.renderSerial)>0});
   await settle(p);
   // One current document with no earlier/later navigation target: demarcate
   // page-level ownership without letting browser Back/Forward leave the test.
   const session=await context.newCDPSession(p);await session.send('Page.resetNavigationHistory');
   const nav=await session.send('Page.getNavigationHistory');A.equal(nav.currentIndex,0);A.equal(nav.entries.length,1);A.equal(nav.entries[0].url,url);
   p.on('framenavigated',f=>{if(f===p.mainFrame())signals.unexpectedNavigation.push(f.url())});
   await install(p);const records=[];
   for(const [id,initial,chord,key,mods,target,prevented] of cases){
    // Click is real setup, then discard only setup events before the measured action.
    await p.locator('#'+ids[initial]).click();await settle(p);
    const before=await p.evaluate(()=>{const q=window.__r110Tabs;q.keys.length=0;q.clicks.length=0;return q.snapshot()});
    expected(before,initial);A.equal(before.address.url,url);
    if(chord)await p.keyboard.press(chord);else await p.locator('#'+ids[target]).click();
    await settle(p);
    const {after,keys,clicks}=await p.evaluate(()=>{const q=window.__r110Tabs;return {after:q.snapshot(),keys:q.keys,clicks:q.clicks}});
    const principal=keys.filter(e=>e.key===key);
    const record={id,initial,chord,key,mods,target,prevented,before,after,keys,clicks,principal};
    records.push({id,raw:write(dir,id,record)});
    expected(after,target);A.deepEqual(after.address,before.address);A.equal(after.runtime.scene,before.runtime.scene);
    if(chord){
     A.equal(principal.length,1);A.deepEqual(principal[0],{key,id:ids[initial],trusted:true,repeat:false,prevented,alt:mods[0],ctrl:mods[1],meta:mods[2],shift:mods[3],altGraph:false});
     const modifierNames=['Alt','Control','Meta','Shift'], names=modifierNames.filter((_,i)=>mods[i]);
     A.deepEqual(keys.map(e=>e.key),[...names,key]);
     const active=[false,false,false,false];
     for(const [i,name] of names.entries()){
      active[modifierNames.indexOf(name)]=true;
      A.deepEqual(keys[i],{key:name,id:ids[initial],trusted:true,repeat:false,prevented:false,alt:active[0],ctrl:active[1],meta:active[2],shift:active[3],altGraph:false});
     }
    }else A.deepEqual(keys,[]);
    const activation=['enter','space','click'].includes(id);
    A.deepEqual(clicks,activation?[{id:ids[target],trusted:true}]:[]);
   }
   const finalNav=await session.send('Page.getNavigationHistory');A.equal(finalNav.currentIndex,0);
   A.deepEqual(finalNav.entries.map(x=>[x.id,x.url]),nav.entries.map(x=>[x.id,x.url]));await session.detach();
   A(Object.values(signals).every(v=>v.length===0),signals);
   console.log(JSON.stringify({schema:'tria-r110-studio-tab-browser-v1',source:source.source,runner:source.runner,prepared:M(bindingRaw),studio:M(html),browser:browser.version(),playwright:'1.62.1',history:{entries:nav.entries.map(x=>[x.id,x.url]),currentIndex:nav.currentIndex,finalEntries:finalNav.entries.map(x=>[x.id,x.url]),finalCurrentIndex:finalNav.currentIndex},records,signals,modified:5,healthy:12,controlledOnly:['AltGraph'],scope:'trusted page-delivered Chromium keyboard and mouse, real Studio DOM/focus/ARIA, no OS navigation/AT/physical GPU claim'},null,2));
  }finally{await context.close()}
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R110_STUDIO_TAB_BROWSER_FAILURE',e);process.exitCode=2});
