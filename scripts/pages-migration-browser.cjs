// Actual native migration downloads from the same built Pages site.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const root=path.resolve(__dirname,'..'),H=b=>createHash('sha256').update(b).digest('hex');
const files=[
 ['glb','bridge.glb','docs/evidence/three-glb-bridge/bridge.glb',1228,'61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579'],
 ['script','bridge-import.mjs','scripts/three-glb-bridge/bridge-import.mjs',4989,'a9ca96415db4c9ab39c70efd697d716a4d39229374f506e07909a4d59e67d622'],
 ['license','LICENSE-MIT.txt','LICENSE-MIT',1077,'ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227']
].map(([id,name,source,bytes,sha256])=>{
 const raw=fs.readFileSync(path.join(root,source));assert.equal(raw.length,bytes);assert.equal(H(raw),sha256);
 return {id,name,source,bytes,sha256,raw};
});
function contrast(a,b){
 const lum=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
}
async function verifyMigration({browser,base,origin,captureSignals}){
 const result={scope:'Actual original Three.js r188 procedural GLB, exact verifier and MIT native downloads; no browser execution, API parity or device claim',views:[]};
 for(const [label,width,height,noJS] of [['desktop',1440,900,false],['mobile',390,844,false],['no-js',390,844,true]]){
  const ctx=await browser.newContext({acceptDownloads:true,viewport:{width,height},javaScriptEnabled:!noJS,
   reducedMotion:'reduce',...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  const page=await ctx.newPage();captureSignals(page,origin,'migration-'+label);
  const requests=[],prefix=new URL('migration/',base).pathname;
  page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(prefix))requests.push(r.url())});
  await page.goto(base+'?other=keep#developer-index');
  assert.equal(requests.length,0,'migration files must not fetch automatically');
  assert(await page.evaluate(prefix=>!performance.getEntriesByType('resource').some(e=>new URL(e.name).pathname.startsWith(prefix)),prefix));
  if(noJS){
   const native=page.locator('#resources a[href="#threejs-bridge"]');
   assert.equal(await native.count(),1);assert(await native.isVisible());
   await native.focus();assert(await native.evaluate(n=>document.activeElement===n));
   await page.keyboard.press('Enter');
  }else{
   const search=page.locator('#developer-index-search'),kind=page.locator('#developer-index-kind');
   await kind.selectOption('doc');await search.fill('GLTFExporter');
   const link=page.locator('#developer-index-results li a');
   assert.equal(await link.count(),1);
   assert.equal(await link.locator('strong').textContent(),'Three.js GLB interchange lesson');
   const u=new URL(await link.getAttribute('href'),base);
   assert.equal(u.origin,origin);assert.equal(u.hash,'#threejs-bridge');assert.equal(u.searchParams.get('other'),'keep');
   await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
   await page.keyboard.press('Enter');
  }
  await page.waitForURL('**#threejs-bridge');
  assert.equal(requests.length,0,'lesson navigation must not fetch migration files');
  const lesson=page.locator('#threejs-bridge');
  assert(await lesson.isVisible());assert.equal(await lesson.locator('pre code').textContent(),'node bridge-import.mjs ./bridge.glb bridge-output');
  assert.match(await lesson.innerText(),/Historical R28/);assert.match(await lesson.innerText(),/2026 Tria.rs Contributors/);
  assert.equal(await lesson.locator('.migration-actions a').count(),3);
  const downloads=[];
  for(const f of files){
   const link=lesson.locator('#migration-download-'+f.id),relativePath='migration/'+f.name;
   assert.equal(await link.count(),1);assert(await link.isVisible());
   assert.equal(await link.getAttribute('href'),relativePath);assert.equal(await link.getAttribute('download'),f.name);
   const a=await link.evaluate(n=>({height:n.getBoundingClientRect().height,
     bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderTopColor,
     width:innerWidth,scroll:document.documentElement.scrollWidth}));
   const c=s=>[...s.matchAll(/\d+/g)].slice(0,3).map(x=>+x[0]);
   const textContrast=contrast(c(a.color),c(a.bg)),borderContrast=contrast(c(a.border),c(a.bg));
   assert(a.height>=44&&textContrast>=4.5&&borderContrast>=3&&a.width===width&&a.scroll===width);
   await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
   const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
   assert.equal(download.suggestedFilename(),f.name);assert.equal(download.url(),new URL(relativePath,base).href);
   assert.equal(await download.failure(),null);
   const raw=fs.readFileSync(await download.path());assert.deepEqual(raw,f.raw);
   await download.delete();
   downloads.push({filename:f.name,relativePath,bytes:raw.length,sha256:H(raw),keyboard:true,
      access:{minHeight:a.height,textContrast,borderContrast}});
  }
  result.views.push({label,noJavaScript:noJS,initialRequests:0,nativeLessonNavigation:true,downloads});
  await ctx.close();
 }
 assert.equal(result.views.reduce((n,v)=>n+v.downloads.length,0),9);
 return result;
}
module.exports={verifyMigration};
