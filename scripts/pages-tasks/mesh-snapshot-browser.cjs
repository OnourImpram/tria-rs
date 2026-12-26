// Actual native same-site stored-mesh lesson download, not browser script execution.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const filename='inspect-and-edit-mesh.mjs',relativePath='recipes/'+filename;
const command='node inspect-and-edit-mesh.mjs';
const contrast=(a,b)=>{
 const lum=s=>s.match(/[\d.]+/g).slice(0,3).map(Number).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
};
async function inspectMeshSnapshot({browser,base,origin,captureSignals}) {
 const out={scope:'Actual user-triggered stored-mesh lesson download; not browser execution or live GPU geometry readback',views:[]};
 for(const [label,width,height,noJavaScript] of [['desktop',1440,900,false],['mobile',390,844,false],['no-js',390,844,true]]){
  const context=await browser.newContext({acceptDownloads:true,viewport:{width,height},reducedMotion:'reduce',javaScriptEnabled:!noJavaScript,...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  try{
   const page=await context.newPage();captureSignals(page,origin,label+'-mesh-snapshot');
   const requests=[],prefix=new URL('recipes/',base).pathname;
   page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(prefix))requests.push(r.url());});
   await page.goto(base+'#sdk-task-derive-mesh-edges');
   assert.equal(requests.length,0);
   const card=page.locator('#sdk-task-derive-mesh-edges');
   assert(await card.isVisible());
   await card.locator(':scope > details.sdk-task-disclosure > summary').focus();await page.keyboard.press('Space');
   assert(await card.locator(':scope > details.sdk-task-disclosure').evaluate(n=>n.open));
   const old=card.locator('.sdk-task-download');
   assert(await old.isVisible());assert.equal(await old.getAttribute('href'),'recipes/derive-mesh-edges.mjs');assert.equal(await old.getAttribute('download'),'derive-mesh-edges.mjs');
   assert.equal(await card.locator('.sdk-task-disclosure .sdk-task-command code').textContent(),'node derive-mesh-edges.mjs');
   const section=card.locator('#mesh-snapshot-lesson'),link=card.locator('#mesh-snapshot-download');
   const present=await section.count(),links=await link.count();
   const row={label,noJavaScript,positiveOriginalEdges:true,initialRecipeRequests:requests.length,present,links,targetPassed:false};
   if(present===1&&links===1){
    assert(await section.isVisible()&&await link.isVisible());assert.equal(await card.locator('#mesh-snapshot-command').textContent(),command);
    assert.equal(await link.getAttribute('href'),relativePath);assert.equal(await link.getAttribute('download'),filename);
    const copy=await section.innerText();assert.match(copy,/owned local/i);assert.match(copy,/not world/i);assert.match(copy,/explicit/i);
    const d=await link.evaluate(n=>({height:n.getBoundingClientRect().height,width:innerWidth,scroll:document.documentElement.scrollWidth,bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderTopColor,transition:getComputedStyle(n).transitionDuration}));
    const textContrast=contrast(d.color,d.bg),borderContrast=contrast(d.border,d.bg);
    assert(d.height>=44&&d.width===width&&d.scroll<=width+1&&textContrast>=4.5&&borderContrast>=3&&d.transition==='0s');
    await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
    const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
    assert.equal(download.suggestedFilename(),filename);assert.equal(download.url(),new URL(relativePath,base).href);assert.equal(await download.failure(),null);
    const raw=fs.readFileSync(await download.path()),canonical=fs.readFileSync(path.join(__dirname,'geometry',filename));
    assert.deepEqual(raw,canonical);await download.delete();
    row.download={filename,relativePath,bytes:raw.length,sha256:sha(raw),keyboard:true,access:{minHeight:d.height,textContrast,borderContrast,transition:d.transition}};
    row.targetPassed=true;
   }
   if(!noJavaScript){
    await page.locator('#sdk-task-search').fill('readMesh');
    const matches=await page.locator('.sdk-task').evaluateAll(nodes=>nodes.filter(n=>!n.hidden&&getComputedStyle(n).display!=='none').map(n=>n.dataset.sdkTask));
    assert.deepEqual(matches,row.targetPassed?['derive-mesh-edges']:[]);
    assert.equal(await page.locator('#sdk-task-status').textContent(),(row.targetPassed?'1':'0')+' of 6 tasks');
    row.searchExposesExistingCard=row.targetPassed;
   }
   out.views.push(row);
  }finally{await context.close();}
 }
 out.positiveViews=out.views.filter(v=>v.positiveOriginalEdges&&v.initialRecipeRequests===0).length;
 out.targetViews=out.views.filter(v=>v.targetPassed).length;
 return out;
}
async function verifyMeshSnapshot(args){
 const out=await inspectMeshSnapshot(args);
 assert(out.positiveViews===3&&out.targetViews===3,'R57_MESH_SNAPSHOT_LESSON_REQUIRED: '+JSON.stringify(out));
 return out;
}
module.exports={inspectMeshSnapshot,verifyMeshSnapshot};
