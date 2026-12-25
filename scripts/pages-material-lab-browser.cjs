// Real downloadable authored GLB and local Studio CPU import. Analytic baked
// and legacy solid-color references are generated locally for tests only.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {execFileSync}=require('node:child_process');
const sha=b=>createHash('sha256').update(b).digest('hex');
const pinned={
  sample:'4110ce226208c90738ab17a949c8bc3d497defed20c42959efbd2a055cabd3f9',
  baked:'d9d854c13b4e7bcb4b565952ecfe74181fad26c01a331049930320a8649f3984',
  legacy:'d35e23165a0e08fc76c7fc0b645855fab8868a6dc8a79b1da29619739578445a'
};
const generator=path.join(__dirname,'pages_material_lab.py');
function reference(variant){
  const raw=execFileSync('python3',['-B',generator,'--variant',variant],{maxBuffer:1024*1024});
  assert.equal(sha(raw),pinned[variant]);return raw;
}
function diffPixels(a,b) {
  assert.equal(a.length,b.length);assert.equal(a.length%4,0);
  let count=0;for(let i=0;i<a.length;i+=4)if(a[i]!==b[i]||a[i+1]!==b[i+1]||a[i+2]!==b[i+2]||a[i+3]!==b[i+3])count++;
  return count;
}
async function nativeLocal(page,bytes,filename,evidence,label,variant) {
  // The normal built-in boot and actual Open Asset/file chooser are both
  // required before a local authored scene can be counted.
  await page.waitForFunction(()=>{const c=document.getElementById('cpu');return c&&!c.hidden&&
    c.dataset.renderedScene==='0'&&Number(c.dataset.renderSerial)>0&&document.getElementById('backend').textContent.includes('CPU');},null,{timeout:60000});
  const prior=Number(await page.locator('#cpu').getAttribute('data-renderSerial'));
  const chooser=page.waitForEvent('filechooser');
  await page.locator('#open').click();
  await (await chooser).setFiles({name:filename,mimeType:'model/gltf-binary',buffer:bytes});
  await page.waitForFunction(({filename,prior})=>{const c=document.getElementById('cpu');return c&&!c.hidden&&
    c.dataset.renderedScene==='10'&&Number(c.dataset.renderSerial)>prior&&
    document.getElementById('name').textContent===filename&&document.getElementById('backend').textContent.includes('CPU');},{filename,prior},{timeout:60000});
  const witness=await page.evaluate(()=>{
    const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data,colors=new Set();
    for(let i=0;i<b.length;i+=4)colors.add((b[i]<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3]);
    let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
    return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),width:c.width,height:c.height,
      name:document.getElementById('name').textContent,backend:document.getElementById('backend').textContent,
      triangles:document.getElementById('tri').textContent,draws:document.getElementById('draw').textContent,
      uniqueColors:colors.size,rgbaBase64:btoa(raw)};
  });
  const raw=Buffer.from(witness.rgbaBase64,'base64');delete witness.rgbaBase64;
  assert.equal(raw.length,witness.width*witness.height*4);assert(witness.uniqueColors>4);
  assert.equal(witness.triangles,'12');assert.equal(witness.draws,'6');
  const name='material-lab-'+label+'-'+variant+'.rgba';fs.writeFileSync(path.join(evidence,name),raw);
  return {raw,witness:{...witness,rgba:{name,bytes:raw.length,sha256:sha(raw)},glbBytes:bytes.length,glbSha256:sha(bytes)}};
}
async function verifyMaterialLab({browser,base,origin,captureSignals,screenshot,evidence}) {
  const out={scope:'Actual authored local GLB download and native CPU import, compared to independent baked/legacy material oracles; no physical GPU, upload or EXT re-export claim',views:[]};
  const sample=reference('sample'),baked=reference('baked'),legacy=reference('legacy');
  const studioUrl=new URL('studio/#cpu',base).href;
  for(const [label,width,height] of [['desktop',1440,900],['mobile',390,844]]) {
    const ctx=await browser.newContext({viewport:{width,height},reducedMotion:'reduce',acceptDownloads:true,
      ...(label==='mobile'?{isMobile:true,hasTouch:true}:{})});
    const page=await ctx.newPage();captureSignals(page,origin,'material-lab-'+label);
    const modelRequests=[];page.on('request',r=>{if(new URL(r.url()).pathname.endsWith('.glb'))modelRequests.push(r.url());});
    await page.goto(base);
    const lab=page.locator('#local-material-lab');
    assert(await lab.isVisible());assert.match(await lab.innerText(),/Open Asset/);
    assert.equal(await lab.locator('#material-lab-download').getAttribute('href'),'examples/material-study.glb');
    assert.equal(await lab.locator('#material-lab-download').getAttribute('download'),'material-study.glb');
    assert.equal(await lab.locator('#material-lab-open').getAttribute('href'),'studio/#cpu');
    assert.deepEqual(modelRequests,[],'No automatic model fetch');
    const access=await lab.evaluate(el=>{
      const lum=x=>{const a=x.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*a[0]+.7152*a[1]+.0722*a[2]};
      const ratio=(x,y)=>(Math.max(lum(x),lum(y))+.05)/(Math.min(lum(x),lum(y))+.05);
      const links=[...el.querySelectorAll('.material-lab-actions a')];
      return {width:innerWidth,scroll:document.documentElement.scrollWidth,
        heights:links.map(n=>n.getBoundingClientRect().height),
        contrast:links.map(n=>{const c=getComputedStyle(n),bg=c.backgroundColor==='rgba(0, 0, 0, 0)'?getComputedStyle(document.body).backgroundColor:c.backgroundColor;return ratio(c.color,bg)})};
    });
    assert(access.scroll<=width+1&&access.heights.length===2&&access.heights.every(h=>h>=44));
    assert(access.contrast.length===2&&access.contrast.every(c=>c>=4.5),JSON.stringify(access));
    await lab.scrollIntoViewIfNeeded();
    const instructions=await screenshot(page,'material-lab-'+label+'-instructions');
    const downloadEvent=page.waitForEvent('download');
    await lab.locator('#material-lab-download').click();
    const download=await downloadEvent;assert.equal(download.suggestedFilename(),'material-study.glb');
    const got=fs.readFileSync(await download.path());assert(got.equals(sample),'Browser download bytes differ from authored GLB');
    await lab.locator('#material-lab-open').click();await page.waitForURL(studioUrl);
    const actual=await nativeLocal(page,got,'material-study.glb',evidence,label,'sample');
    const screenshotProof=await screenshot(page,'material-lab-'+label+'-native-cpu');
    const references=[];
    for(const [variant,bytes] of [['baked',baked],['legacy',legacy]]) {
      const p=await ctx.newPage();captureSignals(p,origin,'material-lab-'+label+'-'+variant);
      await p.goto(studioUrl);
      const value=await nativeLocal(p,bytes,'material-lab-'+variant+'.glb',evidence,label,variant);
      references.push(value);await p.close();
    }
    const [want,old]=references;
    assert.equal(actual.witness.width,want.witness.width);assert.equal(actual.witness.height,want.witness.height);
    assert.equal(old.witness.width,want.witness.width);assert.equal(old.witness.height,want.witness.height);
    const comparisons={sampleToBaked:diffPixels(actual.raw,want.raw),sampleToLegacy:diffPixels(actual.raw,old.raw),bakedToLegacy:diffPixels(want.raw,old.raw)};
    out.views.push({label,download:{filename:download.suggestedFilename(),bytes:got.length,sha256:sha(got)},noAutomaticFetch:true,access,
      actual:actual.witness,baked:want.witness,legacy:old.witness,comparisons,instructions,screenshot:screenshotProof});
    await ctx.close();
  }
  // A real download is still available without landing JavaScript.
  const nojs=await browser.newContext({viewport:{width:390,height:844},javaScriptEnabled:false,acceptDownloads:true});
  const noPage=await nojs.newPage();captureSignals(noPage,origin,'material-lab-no-js');
  await noPage.goto(base);
  assert(await noPage.locator('#material-lab-download').isVisible());
  assert(await noPage.locator('#material-lab-open').isVisible());
  const requested=noPage.waitForEvent('download');await noPage.locator('#material-lab-download').click();
  const dn=await requested;assert.equal(dn.suggestedFilename(),'material-study.glb');
  assert(fs.readFileSync(await dn.path()).equals(sample));await nojs.close();
  out.noJavaScript={downloadExact:true,studioLinkVisible:true};
  // Always publish the exact raw receipts before this strict desired-result
  // guard, so a failed prior importer produces a useful classified witness.
  out.desired=out.views.every(v=>v.comparisons.sampleToBaked===0&&v.comparisons.bakedToLegacy>0&&
      v.comparisons.sampleToLegacy===v.comparisons.bakedToLegacy);
  fs.writeFileSync(path.join(evidence,'material-lab-report.json'),JSON.stringify(out,null,2)+'\n');
  assert(out.desired,'Material lab: authored GLB must match the independent baked color/sampler oracle, not the legacy collapse');
  return out;
}
module.exports={verifyMaterialLab};
