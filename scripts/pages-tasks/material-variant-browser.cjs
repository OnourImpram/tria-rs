// Actual native same-site authored colorway lesson download, not browser execution.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const filename='select-material-variant.mjs',relativePath='recipes/'+filename;
const command='node select-material-variant.mjs';
const contrast=(a,b)=>{
 const lum=s=>s.match(/[\d.]+/g).slice(0,3).map(Number).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
 return (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
};
async function inspectMaterialVariantLesson({browser,base,origin,captureSignals}) {
 const out={scope:'Actual user-triggered load-time material variant lesson download, not browser execution or Studio variant switching',views:[]};
 for(const [label,width,height,noJavaScript] of [['desktop',1440,900,false],['mobile',390,844,false],['no-js',390,844,true]]){
  const context=await browser.newContext({acceptDownloads:true,viewport:{width,height},reducedMotion:'reduce',javaScriptEnabled:!noJavaScript,...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
  try{
   const page=await context.newPage();captureSignals(page,origin,label+'-material-variant-lesson');
   const requests=[],prefix=new URL('recipes/',base).pathname;
   page.on('request',r=>{const p=new URL(r.url()).pathname;if(p.startsWith(prefix)||p.endsWith('/examples/material-study.glb'))requests.push(r.url());});
   await page.goto(base+'#local-material-lab');assert.equal(requests.length,0);
   const lab=page.locator('#local-material-lab'),old=lab.locator('#material-lab-download'),open=lab.locator('#material-lab-open');
   assert(await lab.isVisible()&&await old.isVisible()&&await open.isVisible());
   assert.equal(await old.getAttribute('href'),'examples/material-study.glb');assert.equal(await old.getAttribute('download'),'material-study.glb');
   assert.equal(await open.getAttribute('href'),'studio/#cpu');
   const section=lab.locator('#material-variant-lesson'),link=lab.locator('#material-variant-download');
   const present=await section.count(),links=await link.count();
   const row={label,noJavaScript,positiveOriginalGlb:true,positiveOriginalStudio:true,initialRequests:requests.length,present,links,targetPassed:false};
   if(present===1&&links===1){
    assert(await section.isVisible()&&await link.isVisible());assert.equal(await lab.locator('#material-variant-command').textContent(),command);
    assert.equal(await link.getAttribute('href'),relativePath);assert.equal(await link.getAttribute('download'),filename);
    const copy=await section.innerText();assert.match(copy,/zero-based ordinal/i);assert.match(copy,/load-time/i);assert.match(copy,/not.*Studio/i);
    const d=await link.evaluate(n=>({height:n.getBoundingClientRect().height,width:innerWidth,scroll:document.documentElement.scrollWidth,
      bg:getComputedStyle(document.body).backgroundColor,color:getComputedStyle(n).color,border:getComputedStyle(n).borderTopColor,transition:getComputedStyle(n).transitionDuration}));
    const textContrast=contrast(d.color,d.bg),borderContrast=contrast(d.border,d.bg);
    assert(d.height>=44&&d.width===width&&d.scroll<=width+1&&textContrast>=4.5&&borderContrast>=3&&d.transition==='0s');
    await link.focus();assert(await link.evaluate(n=>document.activeElement===n));
    const [download]=await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
    assert.equal(download.suggestedFilename(),filename);assert.equal(download.url(),new URL(relativePath,base).href);assert.equal(await download.failure(),null);
    const raw=fs.readFileSync(await download.path()),canonical=fs.readFileSync(path.join(__dirname,'materials',filename));
    assert.deepEqual(raw,canonical);await download.delete();
    row.download={filename,relativePath,bytes:raw.length,sha256:sha(raw),keyboard:true,access:{minHeight:d.height,textContrast,borderContrast,transition:d.transition}};
    row.targetPassed=true;
   }
   out.views.push(row);
  }finally{await context.close();}
 }
 out.positiveViews=out.views.filter(v=>v.positiveOriginalGlb&&v.positiveOriginalStudio&&v.initialRequests===0).length;
 out.targetViews=out.views.filter(v=>v.targetPassed).length;
 return out;
}
async function verifyMaterialVariantLesson(args){
 const out=await inspectMaterialVariantLesson(args);
 assert(out.positiveViews===3&&out.targetViews===3,'R58_MATERIAL_VARIANT_LESSON_REQUIRED: '+JSON.stringify(out));
 return out;
}
module.exports={inspectMaterialVariantLesson,verifyMaterialVariantLesson};
