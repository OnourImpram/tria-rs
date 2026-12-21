// Run with Playwright installed locally or resolvable through NODE_PATH.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const { readFileSync, writeFileSync, mkdirSync } = require('node:fs');
const target = pathToFileURL(resolve('dist/Tria-Studio.html')).href;
const output = resolve(process.argv[2] || 'dist/test');
mkdirSync(output, {recursive:true});
(async () => {
 const browser=await chromium.launch({executablePath: process.env.CHROME_BIN || undefined,
   args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface']});
 try{
 const page=await browser.newPage({viewport:{width:1320,height:820},reducedMotion:'reduce'});
 page.setDefaultTimeout(60000);
 const errors=[],external=[];
 page.on('pageerror', e=>{errors.push(e.message);console.error(e)});
 page.on('console', m=>{if(m.type()==='error')errors.push(m.text());console.error(m.text().slice(0,500))});
 page.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
 const read=id=>page.locator('#'+id).innerText();
 const wait=(id,text)=>page.waitForFunction(([id,value])=>document.getElementById(id).textContent.includes(value),[id,text],{timeout:60000});
 const snap=async name=>{await page.waitForTimeout(280);await page.screenshot({path:resolve(output,name+'.png'),fullPage:true})};
 const counts=async()=>Promise.all(['backend','instances','draw','tri'].map(read));
 await page.goto(target);
 try{await wait('instances','16')}catch(e){console.error(await read('notice'));throw e}
 const atlas=await counts();
 console.log(atlas);
 assert.match(atlas[0],/WebGPU/);
 await snap('studio');
 const rect=await page.locator('#viewport').boundingBox();
 await page.mouse.click(rect.x+rect.width/2,rect.y+rect.height/2);
 const hit=await read('picked');assert.notEqual(hit,'—');
 await page.mouse.down();await page.mouse.move(rect.width*.6,400,{steps:4});await page.mouse.up();
 await page.mouse.wheel(0,80);
 await page.click('#reset');
 const save=page.waitForEvent('download');
 await page.click('#shot');
 const png=await save;
 await png.saveAs(resolve(output,'export.png'));
 const pixelTest=await page.evaluate(async data=>{
   const img=new Image();
   img.src='data:image/png;base64,'+data;
   await img.decode();
   const c=document.createElement('canvas');
   c.width=img.width;c.height=img.height;
   const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
   const pixels=ctx.getImageData(0,0,c.width,c.height).data;
   const clear=Array.from(pixels.slice(0,3));
   let covered=0;
   for(let i=0;i<pixels.length;i+=4){
     if(pixels[i]>60||pixels[i+1]>60||pixels[i+2]>60)covered++;
   }
   return {clear,covered};
 },readFileSync(resolve(output,'export.png')).toString('base64'));
 console.log('Pixels',pixelTest);
 assert(pixelTest.clear.every((c,i)=>Math.abs(c-[13,24,36][i])<=2));
 assert(pixelTest.covered>10000);
 const check=await page.evaluate(async()=>{
   const canvas=document.querySelector('#gpu');return [canvas.width,canvas.height]
 });
 assert(check[0]>200 && check[1]>200);
 await page.locator('#choices button').nth(1).click();await wait('instances','35');
 const material=await counts();assert.equal(material[2],'1');
 await page.locator('#choices button').nth(2).click();await wait('instances','648');
 const motion=await counts();assert.equal(motion[2],'1');
 await page.click('#play');await page.waitForTimeout(700);await page.click('#play');
 await page.locator('#light').press('ArrowRight');
 assert.equal(await page.inputValue('#light'),'-15');
 await page.selectOption('#engine','cpu');await wait('backend','CPU');
 await snap('cpu');
 await page.selectOption('#post','2');
 await page.waitForFunction(()=>{
   const c=document.querySelector('#cpu');
   const p=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
   let bright=0;for(let i=0;i<p.length;i+=16){if(p[i]!==p[i+1]||p[i]!==p[i+2])return false;if(p[i]>80)bright++}
   return bright>1000;
 });
 await page.selectOption('#post','1');
 await page.waitForFunction(()=>{const p=document.querySelector('#cpu').getContext('2d').getImageData(0,0,1,1).data;return p[0]!==p[2]});
 await page.selectOption('#post','0');
 await page.locator('#choices button').nth(3).click();
 await wait('name','Şerit');await page.waitForFunction(()=>document.getElementById('tri').textContent==='4');
 assert.equal(await read('instances'),'1');
 const before=await page.evaluate(()=>document.querySelector('#cpu').toDataURL());
 await page.click('#play');await page.waitForTimeout(330);await page.click('#play');
 assert(await page.evaluate(old=>document.querySelector('#cpu').toDataURL()!==old,before));
 await page.setInputFiles('#file',{name:'test.obj',mimeType:'text/plain',buffer:Buffer.from('v -1 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n')});
 await wait('name','test.obj');await page.waitForFunction(()=>document.getElementById('tri').textContent==='1');
 assert.equal(await read('instances'),'1');
 assert.equal(await read('tri'),'1');
 await page.setInputFiles('#file',{name:'bad.glb',mimeType:'application/octet-stream',buffer:Buffer.from('glTF')});
 await wait('notice','açılamadı');assert.equal(await read('name'),'test.obj');
 await page.setInputFiles('#file',resolve('crates/tria-assets/fixtures/gallery.glb'));
 await wait('name','gallery.glb');await wait('instances','16');
 await page.setViewportSize({width:390,height:844});
 await page.goto(target+'#cpu');await page.reload();await wait('backend','CPU');
 await wait('instances','16');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
 await snap('mobile');
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 const sha256=require('node:crypto').createHash('sha256').update(readFileSync(resolve('dist/Tria-Studio.html'))).digest('hex');
 const report={sha256,chromium:browser.version(),pixelTest,atlas,hit,material,motion,exportDimensions:check,
   checks:['local file startup','WebGPU','pick','orbit and wheel input','PNG export','sRGB background and object pixels','CPU grayscale','CPU glow','animated morph and joint pixels','35 materials','648 instances','play and pause','light input','CPU switch','OBJ','bad GLB recovery','local gallery GLB','mobile width','CPU-only startup'],errors,external};
 writeFileSync(resolve(output,'browser.json'),JSON.stringify(report,null,2)+'\n');
 console.log(report);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
