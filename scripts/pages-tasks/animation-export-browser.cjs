// Native same-site learning download; separate from the six canonical snippets.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const filename='export-model-clip.mjs',relativePath='recipes/'+filename;
const command='node export-model-clip.mjs ./ribbon.glb ./ribbon-animated.glb';
const contrast=(a,b)=>{
 const lum=s=>s.match(/[\d.]+/g).slice(0,3).map(Number).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
};
async function inspectAnimationExport({browser,base,origin,captureSignals}) {
 const out={scope:'Actual user-triggered retained-animation lesson download, not browser execution or general interchange parity',views:[]};
 for(const [label,width,height,noJavaScript] of [['desktop',1440,900,false],['mobile',390,844,false],['no-js',390,844,true]]){
  const context=await browser.newContext({acceptDownloads:true,viewport:{width,height},reducedMotion:'reduce',javaScriptEnabled:!noJavaScript,...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  try {
   const page=await context.newPage();captureSignals(page,origin,label+'-animation-export');
   const requests=[],prefix=new URL('recipes/',base).pathname;
   page.on('request',r=>{if(new URL(r.url()).pathname.startsWith(prefix))requests.push(r.url());});
   await page.goto(base+'#sdk-task-sample-a-model-clip');
   assert.equal(requests.length,0);
   const card=page.locator('#sdk-task-sample-a-model-clip');
   assert(await card.isVisible());
   const summary=card.locator('summary');
   await summary.focus();await page.keyboard.press('Space');
   assert(await card.locator('details').evaluate(n=>n.open));
   const sample=card.locator('.sdk-task-download'),ribbon=card.locator('.sdk-task-fixture-download');
   assert(await sample.isVisible()&&await ribbon.isVisible());
   assert.equal(await sample.getAttribute('href'),'recipes/sample-a-model-clip.mjs');
   assert.equal(await ribbon.getAttribute('href'),'recipes/ribbon.glb');
   assert.equal(await ribbon.getAttribute('download'),'ribbon.glb');
   assert.equal(await card.locator('.sdk-task-disclosure .sdk-task-command code').textContent(),'node sample-a-model-clip.mjs ./ribbon.glb');
   const section=card.locator('#animation-export-lesson'),link=card.locator('#animation-export-download');
   const present=await section.count(),links=await link.count();
   const row={label,noJavaScript,positiveOriginalClip:true,positiveOriginalRibbon:true,initialRecipeRequests:requests.length,present,links,targetPassed:false};
   if(present===1&&links===1){
    assert(await section.isVisible()&&await link.isVisible());
    assert.equal(await card.locator('#animation-export-command').textContent(),command);
    assert.equal(await link.getAttribute('href'),relativePath);assert.equal(await link.getAttribute('download'),filename);
    assert.match(await section.innerText(),/does not overwrite/i);
    const d=await link.evaluate(n=>({height:n.getBoundingClientRect().height,width:innerWidth,scroll:document.documentElement.scrollWidth,
      bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderTopColor,transition:getComputedStyle(n).transitionDuration}));
    const textContrast=contrast(d.color,d.bg),borderContrast=contrast(d.border,d.bg);
    assert(d.height>=44&&d.width===width&&d.scroll<=width+1&&textContrast>=4.5&&borderContrast>=3&&d.transition==='0s');
    await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
    const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
    assert.equal(download.suggestedFilename(),filename);assert.equal(download.url(),new URL(relativePath,base).href);assert.equal(await download.failure(),null);
    const raw=fs.readFileSync(await download.path()),canonical=fs.readFileSync(path.join(__dirname,'advanced',filename));
    assert.deepEqual(raw,canonical);await download.delete();
    row.download={filename,relativePath,bytes:raw.length,sha256:sha(raw),keyboard:true,access:{minHeight:d.height,textContrast,borderContrast,transition:d.transition}};
    row.targetPassed=true;
    if(!noJavaScript){
     const search=page.locator('#sdk-task-search');await search.fill('exportGlb');
     assert.deepEqual(await page.locator('.sdk-task').evaluateAll(nodes=>nodes.filter(n=>!n.hidden&&getComputedStyle(n).display!=='none').map(n=>n.dataset.sdkTask)),['sample-a-model-clip']);
     assert.equal(await page.locator('#sdk-task-status').textContent(),'1 of 6 tasks');
     row.searchExposesExistingCard=true;
    }
   }
   out.views.push(row);
  } finally{await context.close();}
 }
 out.positiveViews=out.views.filter(v=>v.positiveOriginalClip&&v.positiveOriginalRibbon&&v.initialRecipeRequests===0).length;
 out.targetViews=out.views.filter(v=>v.targetPassed).length;
 return out;
}
async function verifyAnimationExport(args){
 const out=await inspectAnimationExport(args);
 assert(out.positiveViews===3&&out.targetViews===3,'R56_EXPORT_LESSON_REQUIRED: '+JSON.stringify(out));
 return out;
}
module.exports={inspectAnimationExport,verifyAnimationExport};
