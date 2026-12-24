// Browser-only synchronization controls; the production smoke suite separately
// tests real Rust/WASM WebGL2, WebGPU and CPU scenes.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {mkdtempSync,existsSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {inspectStudioCanvas}=require('./browser-evidence.cjs');

(async()=>{
  const output=mkdtempSync(join(tmpdir(),'tria-capture-control-'));
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined});
  try{
    const page=await browser.newPage({viewport:{width:500,height:340},reducedMotion:'reduce'});
    page.setDefaultTimeout(10000);
    await page.setContent(`<!DOCTYPE html><output id="backend">Fixture CPU</output>
      <canvas id="cpu" width="420" height="280"></canvas><script>
      let dirty=true, serial=0, skip=0, blank=0, skipped=0;
      const c=document.getElementById('cpu'),ctx=c.getContext('2d');
      function tick(){
        if(dirty){
          if(skip>0){skip--;skipped++;}
          else{
            if(blank>0){blank--;ctx.fillStyle='#080b11';}
            else{
              const gradient=ctx.createLinearGradient(0,0,420,280);
              gradient.addColorStop(0,'#d02312');gradient.addColorStop(.5,'#aabbee');gradient.addColorStop(1,'#153781');
              ctx.fillStyle=gradient;
            }
            ctx.fillRect(0,0,420,280);c.dataset.renderedScene='0';c.dataset.renderSerial=String(++serial);dirty=false;
          }
        }
        requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
      </script>`);
    await page.waitForFunction(()=>Number(document.getElementById('cpu').dataset.renderSerial)>0);
    const canvas=page.locator('#cpu');
    const baseline=await page.evaluate(()=>serial);
    await page.evaluate(()=>{skip=1;});
    const delayed=await inspectStudioCanvas(page,canvas,join(output,'fresh.png'),0,'Fixture CPU');
    assert.equal(await page.evaluate(()=>skipped),1);
    assert(delayed.renderSerial>baseline);
    assert.equal(delayed.captureAttempts,1);
    console.log('Skipped frame control: retried real draw, passed fresh serial',delayed.renderSerial);

    await page.evaluate(()=>{blank=1;});
    const recovered=await inspectStudioCanvas(page,canvas,join(output,'recovered.png'),0,'Fixture CPU');
    assert.equal(recovered.captureAttempts,2);
    assert.equal(recovered.rejectedCaptures[0].colors,1);
    assert(existsSync(join(output,'recovered-attempt1.png')));
    console.log('Transient blank capture: one rejected image, then real nonblank fresh frame');

    await canvas.evaluate(el=>{el.style.opacity='0';});
    await assert.rejects(inspectStudioCanvas(page,canvas,join(output,'invisible.png'),0,'Fixture CPU'),/Empty or localized canvas/);
    assert(!existsSync(join(output,'invisible.png')));
    for(let i=1;i<=3;i++)assert(existsSync(join(output,'invisible-attempt'+i+'.png')));
    console.log('Persistent invisible canvas: all three real captures rejected');
  }finally{
    await browser.close();
    rmSync(output,{recursive:true,force:true});
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
