// Rendered scene evidence only. Keep this scorer independent of the browser for regression tests.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');

function score(samples, width, height) {
  assert.equal(samples.length, width * height * 4);
  const exact = new Set(), bins = new Map(), keys = [];
  for (let i = 0; i < samples.length; i += 4) {
    const [r,g,b] = [samples[i],samples[i+1],samples[i+2]];
    exact.add((r << 16) | (g << 8) | b);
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
  return {colors:exact.size, coverage:changed/keys.length,
          occupiedCells:counts.filter((n,i)=>n>0 && n >= totals[i]*0.02).length};
}
function assertPicture(stats, kind) {
  const required = kind==='web' ? {colors:100,coverage:0.05,cells:4} : {colors:16,coverage:0.004,cells:2};
  assert(stats.colors>=required.colors && stats.coverage>=required.coverage && stats.occupiedCells>=required.cells,
    'Empty or localized canvas: '+JSON.stringify(stats));
}
function assertBackend(label, expected, boot, scene) {
  assert.match(label, expected, 'Wrong backend at scene '+scene);
  if (boot) assert.equal(label, boot, 'Backend changed at scene '+scene);
}
function assertWidth(dimensions, expected, scene) {
  assert(dimensions.document<=expected+1 && dimensions.viewport<=expected+1,
    'Page exceeds configured viewport at '+scene+': '+JSON.stringify({expected,...dimensions}));
}
async function inspectCanvas(page, locator, outPath, kind) {
  // Cropping the canvas element alone is insufficient: fixed/absolute labels can overlap it.
  // Hide all non-canvas content except its ancestors, preserving geometry and canvas visibility.
  const png = await locator.screenshot({path:outPath,
    style:'body *:not(canvas):not(:has(canvas)) {visibility:hidden !important;}'});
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
  assertPicture(stats,kind);
  return stats;
}
module.exports={score,assertPicture,assertBackend,assertWidth,inspectCanvas};
