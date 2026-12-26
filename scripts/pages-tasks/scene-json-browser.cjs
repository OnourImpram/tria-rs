// Actual native same-site structural scene JSON lesson download, not browser script execution.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const filename='save-reopen-static-scene.mjs',relativePath='recipes/'+filename;
const command='node save-reopen-static-scene.mjs';
const contrast=(a,b)=>{
 const lum=s=>s.match(/[\d.]+/g).slice(0,3).map(Number).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
};
async function inspectSceneJsonLesson({browser,base,origin,captureSignals}) {
 const out={scope:'Actual user-triggered structural scene JSON lesson download; not browser execution or lossless/session export',views:[]};
 for(const [label,width,height,noJavaScript] of [['desktop',1440,900,false],['mobile',390,844,false],['no-js',390,844,true]]){
  const context=await browser.newContext({acceptDownloads:true,viewport:{width,height},reducedMotion:'reduce',javaScriptEnabled:!noJavaScript,...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  try{
   const page=await context.newPage();captureSignals(page,origin,label+'-scene-json');
   const requests=[],prefix=new URL('recipes/',base).pathname;
   page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(prefix))requests.push(r.url());});
   await page.goto(base+'#sdk-task-batch-node-transforms');
   assert.equal(requests.length,0);
   const card=page.locator('#sdk-task-batch-node-transforms');
   assert(await card.isVisible());
   await card.locator('.sdk-task-disclosure > summary').focus();await page.keyboard.press('Space');
   assert(await card.locator('.sdk-task-disclosure').evaluate(n=>n.open));
   const old=card.locator('.sdk-task-download');
   assert(await old.isVisible());assert.equal(await old.getAttribute('href'),'recipes/batch-node-transforms.mjs');assert.equal(await old.getAttribute('download'),'batch-node-transforms.mjs');
   assert.equal(await card.locator('.sdk-task-disclosure .sdk-task-command code').textContent(),'node batch-node-transforms.mjs');
   const section=card.locator('#scene-json-lesson'),link=card.locator('#scene-json-download');
   const present=await section.count(),links=await link.count();
   const row={label,noJavaScript,positiveOriginalBatch:true,initialRecipeRequests:requests.length,present,links,targetPassed:false};
   if(present===1&&links===1){
    const summary=section.locator(':scope > summary');
    assert(await section.isVisible()&&await summary.isVisible());assert(!await section.evaluate(n=>n.open));assert(!await link.isVisible());
    const summaryStyle=await summary.evaluate(n=>({height:n.getBoundingClientRect().height,bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,transition:getComputedStyle(n).transitionDuration}));
    const summaryContrast=contrast(summaryStyle.color,summaryStyle.bg);
    assert(summaryStyle.height>=44&&summaryContrast>=4.5&&summaryStyle.transition==='0s');
    await summary.focus();assert(await summary.evaluate(n=>document.activeElement===n));await page.keyboard.press('Space');
    assert(await section.evaluate(n=>n.open));assert(await link.isVisible());
    assert.equal(await section.locator('#scene-json-command').textContent(),command);
    row.disclosure={defaultClosed:true,keyboardOpen:true,summaryMinHeight:summaryStyle.height,summaryTextContrast:summaryContrast,transition:summaryStyle.transition};
    assert.equal(await link.getAttribute('href'),relativePath);assert.equal(await link.getAttribute('download'),filename);
    const copy=await section.innerText();assert.match(copy,/structural scene document/i);assert.match(copy,/not a lossless GLB export or a running-session save/i);assert.match(copy,/export before the next draw/i);assert.match(copy,/independently authored world-space references/i);assert.match(copy,/Invalid JSON preserves the previous scene and resources/i);assert.match(copy,/successful replacement retires old handles/i);assert.match(copy,/image texture bindings are not preserved/i);
    const d=await link.evaluate(n=>({height:n.getBoundingClientRect().height,width:innerWidth,scroll:document.documentElement.scrollWidth,bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderTopColor,transition:getComputedStyle(n).transitionDuration}));
    const textContrast=contrast(d.color,d.bg),borderContrast=contrast(d.border,d.bg);
    assert(d.height>=44&&d.width===width&&d.scroll<=width+1&&textContrast>=4.5&&borderContrast>=3&&d.transition==='0s');
    await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
    const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
    assert.equal(download.suggestedFilename(),filename);assert.equal(download.url(),new URL(relativePath,base).href);assert.equal(await download.failure(),null);
    const raw=fs.readFileSync(await download.path()),canonical=fs.readFileSync(path.join(__dirname,'scene-json',filename));
    assert.deepEqual(raw,canonical);await download.delete();
    row.download={filename,relativePath,bytes:raw.length,sha256:sha(raw),keyboard:true,access:{minHeight:d.height,textContrast,borderContrast,transition:d.transition}};
    await summary.focus();assert(await summary.evaluate(n=>document.activeElement===n));await page.keyboard.press("Space");
    assert(!await section.evaluate(n=>n.open));assert(!await link.isVisible());row.disclosure.keyboardClose=true;
    row.targetPassed=true;
   }
   if(!noJavaScript){
    await page.locator('#sdk-task-search').fill('exportSceneJson');
    const matches=await page.locator('.sdk-task').evaluateAll(nodes=>nodes.filter(n=>!n.hidden&&getComputedStyle(n).display!=='none').map(n=>n.dataset.sdkTask));
    assert.deepEqual(matches,row.targetPassed?['batch-node-transforms']:[]);
    assert.equal(await page.locator('#sdk-task-status').textContent(),(row.targetPassed?'1':'0')+' of 6 tasks');
    row.searchExposesExistingCard=row.targetPassed;
    await page.locator('#sdk-task-search').fill('importSceneJson');
    const imported=await page.locator('.sdk-task').evaluateAll(nodes=>nodes.filter(n=>!n.hidden&&getComputedStyle(n).display!=='none').map(n=>n.dataset.sdkTask));
    assert.deepEqual(imported,row.targetPassed?['batch-node-transforms']:[]);
    assert.equal(await page.locator('#sdk-task-status').textContent(),(row.targetPassed?'1':'0')+' of 6 tasks');
    row.importSearchExposesExistingCard=row.targetPassed;
   }
   out.views.push(row);
  }finally{await context.close();}
 }
 out.positiveViews=out.views.filter(v=>v.positiveOriginalBatch&&v.initialRecipeRequests===0).length;
 out.targetViews=out.views.filter(v=>v.targetPassed).length;
 return out;
}
async function verifySceneJsonLesson(args){
 const out=await inspectSceneJsonLesson(args);
 assert(out.positiveViews===3&&out.targetViews===3,'R62_STATIC_SCENE_JSON_LESSON_REQUIRED: '+JSON.stringify(out));
 return out;
}
module.exports={inspectSceneJsonLesson,verifySceneJsonLesson};
