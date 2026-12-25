// Rendered scene evidence only. Keep this scorer independent of the browser for regression tests.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const {writeFileSync} = require('node:fs');
const {awaitStudioGpuFence,studioFrameState,assertStudioFrame} = require('./studio-gpu-fence.cjs');
const ISOLATE_STYLE = 'body *:not(canvas):not(:has(canvas)) {visibility:hidden !important;}';

function score(samples, width, height) {
  assert.equal(samples.length, width * height * 4);
  const exact = new Map(), bins = new Map(), keys = [];
  for (let i = 0; i < samples.length; i += 4) {
    const [r,g,b] = [samples[i],samples[i+1],samples[i+2]];
    const rgb=(r << 16) | (g << 8) | b;
    exact.set(rgb,(exact.get(rgb)||0)+1);
    const bin = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
    bins.set(bin, (bins.get(bin) || 0) + 1);
    keys.push(bin);
  }
  const dominant = [...bins].sort((a,b)=>b[1]-a[1])[0][0];
  const counts = Array(16).fill(0), totals = Array(16).fill(0);
  let changed = 0;
  keys.forEach((key,i)=>{
    const x=i%width, y=Math.floor(i/width);
    const cell=Math.floor(y*4/height)*4+Math.floor(x*4/width);
    totals[cell]++;
    if (key!==dominant) { changed++; counts[cell]++; }
  });
  const [commonRgb, commonCount]=[...exact].reduce((a,b)=>a[1]>=b[1]?a:b);
  return {colors:exact.size, coverage:changed/keys.length,
          dominantRgb:[commonRgb>>16&255,commonRgb>>8&255,commonRgb&255],
          dominantRgbCoverage:commonCount/keys.length,
          occupiedCells:counts.filter((n,i)=>n>0 && n >= totals[i]*0.02).length};
}
function assertPicture(stats, kind) {
  const required = kind==='web' ? {colors:100,coverage:0.05,cells:4} : {colors:16,coverage:0.004,cells:2};
  assert(stats.colors>=required.colors && stats.coverage>=required.coverage && stats.occupiedCells>=required.cells,
    'Empty or localized canvas: '+JSON.stringify(stats));
}
// Fixed Studio GPU Gaussian-splat showcase has a different clear color
// from the preceding physics sandbox. A stale physics image can change
// slightly while retaining the wrong scene. Keep all prior gates; do not
// generalize this witness to arbitrary scenes or CPU.
function splatBackgroundWitness(samples,width,height){
  assert.equal(samples.length,width*height*4);
  const expected=[6,9,18],tolerance=2,minimum=0.9;
  const regions=[[0.02,0.07],[0.93,0.98]].map(([left,right])=>{
    let total=0,matching=0;
    for(let y=0;y<height;y++)for(let x=0;x<width;x++){
      const px=(x+0.5)/width,py=(y+0.5)/height;
      if(px<left||px>=right||py<0.08||py>=0.13)continue;
      total++;
      const i=4*(y*width+x);
      if(expected.every((channel,k)=>Math.abs(samples[i+k]-channel)<=tolerance))matching++;
    }
    return {total,matching,fraction:total?matching/total:0};
  });
  return {expected,tolerance,minimum,regions};
}
function assertSplatBackground(witness){
  assert(witness.regions.every(region=>region.fraction>=witness.minimum),
    'Wrong Gaussian-splat showcase background (possible stale physics canvas): '+JSON.stringify(witness));
}
function assertBackend(label, expected, boot, scene) {
  assert.match(label, expected, 'Wrong backend at scene '+scene);
  if (boot) assert.equal(label, boot, 'Backend changed at scene '+scene);
}
function assertWidth(dimensions, expected, scene) {
  assert(dimensions.document<=expected+1 && dimensions.viewport<=expected+1,
    'Page exceeds configured viewport at '+scene+': '+JSON.stringify({expected,...dimensions}));
}
async function sampleCanvas(page, png, splatWitness=false) {
  const sample=await page.evaluate(async bytes=>{
    const image=new Image(); image.src='data:image/png;base64,'+bytes; await image.decode();
    const w=Math.min(128,image.width),h=Math.min(96,image.height);
    // Sample actual composited pixels without interpolation (including WebGPU swapchains).
    const c=document.createElement('canvas'); c.width=w; c.height=h;
    const ctx=c.getContext('2d',{willReadFrequently:true}); ctx.imageSmoothingEnabled=false;
    ctx.drawImage(image,0,0,w,h);
    return {w,h,sourceWidth:image.width,sourceHeight:image.height,rgba:Array.from(ctx.getImageData(0,0,w,h).data)};
  },png.toString('base64'));
  const stats={...score(sample.rgba,sample.w,sample.h),width:sample.sourceWidth,height:sample.sourceHeight,
    sha256:crypto.createHash('sha256').update(png).digest('hex')};
  if(splatWitness)stats.splatBackground=splatBackgroundWitness(sample.rgba,sample.w,sample.h);
  return stats;
}
async function inspectCanvas(page, locator, outPath, kind) {
  // Fixed/absolute HTML can overlap the canvas, so exclude it in the capture.
  const png = await locator.screenshot({path:outPath, style:ISOLATE_STYLE});
  const stats = await sampleCanvas(page,png);
  assertPicture(stats,kind);
  return stats;
}
async function inspectStudioCanvas(page, locator, outPath, scene, backend, previousHashes=[]) {
  // Install isolation before drawing, not during the screenshot. A paused
  // WebGPU/WebGL swapchain may be blank/stale after an unrelated repaint.
  const style = await page.addStyleTag({content:ISOLATE_STYLE});
  const id = await locator.evaluate(canvas=>canvas.id);
  const rejected = [];
  let lastError;
  try {
    for(let attempt=1;attempt<=3;attempt++){
      const before=await page.evaluate(async canvasId=>{
        // First settle the style change. Then schedule an actual fresh Studio
        // render, even in prefers-reduced-motion mode.
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
        const serial=Number(document.getElementById(canvasId)?.dataset.renderSerial || 0);
        dirty=true;
        return serial;
      },id);
      const handle=await page.waitForFunction(([canvasId,index,serial,label])=>{
        const current=document.getElementById('backend')?.textContent;
        if(current!==label)return {backend:current,changed:true};
        const c=document.getElementById(canvasId);
        const after=Number(c?.dataset.renderSerial || 0);
        return c && !c.hidden && c.dataset.renderedScene===String(index) && after>serial
          ? {serial:after,backend:current} : false;
      },[id,scene,before,backend]);
      const completion=await handle.jsonValue();
      await handle.dispose();
      assert(!completion.changed, 'Backend changed while capturing scene '+scene+': '+completion.backend);
      let fence, frameState, png, stats;
      try {
        // A successful submission marker is not GPU completion. The WebGPU
        // queue can still be rendering for many rAF ticks on software adapters.
        fence=await awaitStudioGpuFence(page,id,scene,backend,completion.serial);
        // Fence completion does not itself mean composition. Keep the existing
        // compositor settling steps and capture the actual visible canvas.
        await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
        frameState=await studioFrameState(page,id);
        assertStudioFrame(frameState,scene,backend,fence.serial,true);
        png=await locator.screenshot();
        assertStudioFrame(await studioFrameState(page,id),scene,backend,fence.serial,true);
        stats=await sampleCanvas(page,png,scene===6&&/WebGPU|WebGL2/.test(backend));
        assertPicture(stats,'studio');
        if(stats.splatBackground)assertSplatBackground(stats.splatBackground);
        // A nonblank image can still be a stale composite of an earlier scene.
        assert(!previousHashes.includes(stats.sha256),
          'Identical canvas across distinct scenes: '+scene+' (sha256='+stats.sha256+')');
        writeFileSync(outPath,png);
        return {...stats,renderSerial:fence.serial,gpuFence:fence,canvasState:frameState,
          captureAttempts:attempt,rejectedCaptures:rejected};
      } catch(error) {
        rejected.push({...stats,renderSerial:fence?.serial??completion.serial,gpuFence:fence,
          canvasState:frameState??await studioFrameState(page,id),reason:error.message});
        if(png)writeFileSync(outPath.replace(/\.png$/,'-attempt'+attempt+'.png'),png);
        console.error('Rejected composited scene '+scene+' capture '+attempt+': '+JSON.stringify(rejected.at(-1)));
        lastError=error;
        // Do not queue yet more work on a stalled GPU. The failed gate must
        // surface the bounded fence timeout or missing native queue explicitly.
        if(/evidence fence timed out|No configured WebGPU device queue|Native GPU evidence fence not installed/.test(error.message))
          throw error;
      }
    }
    throw lastError;
  } finally {
    await style.evaluate(node=>node.remove());
  }
}
module.exports={score,assertPicture,assertBackend,assertWidth,inspectCanvas,inspectStudioCanvas,splatBackgroundWitness,assertSplatBackground};
