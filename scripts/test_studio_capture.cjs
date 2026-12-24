// Browser-only synchronization controls; the production smoke suite separately
// tests real Rust/WASM WebGL2, WebGPU and CPU scenes.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {mkdtempSync,existsSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {inspectStudioCanvas}=require('./browser-evidence.cjs');
const {awaitStudioGpuFence}=require('./studio-gpu-fence.cjs');

(async()=>{
  const output=mkdtempSync(join(tmpdir(),'tria-capture-control-'));
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined});
  try{
    const page=await browser.newPage({viewport:{width:500,height:340},reducedMotion:'reduce'});
    page.setDefaultTimeout(10000);
    await page.setContent(`<!DOCTYPE html><output id="backend">Fixture CPU</output>
      <canvas id="cpu" width="420" height="280"></canvas><script>
      let dirty=true, serial=0, skip=0, blank=0, skipped=0;
      let requestedScene=0, paintedScene=0, stale=0;
      const c=document.getElementById('cpu'),ctx=c.getContext('2d');
      function tick(){
        if(dirty){
          if(skip>0){skip--;skipped++;}
          else{
            if(blank>0){blank--;ctx.fillStyle='#080b11';}
            else{
              if(stale>0){stale--;}else{paintedScene=requestedScene;}
              const gradient=ctx.createLinearGradient(0,0,420,280);
              const colors=paintedScene===0 ? ['#d02312','#aabbee','#153781'] : ['#164914','#ebe271','#96315a'];
              gradient.addColorStop(0,colors[0]);gradient.addColorStop(.5,colors[1]);gradient.addColorStop(1,colors[2]);
              ctx.fillStyle=gradient;
            }
            ctx.fillRect(0,0,420,280);c.dataset.renderedScene=String(requestedScene);c.dataset.renderSerial=String(++serial);dirty=false;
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

    // Simulated GPU: a fresh submission marker exists while the pixels are
    // still blank. The delayed native-fence substitute finishes that frame
    // without publishing another serial. Capture must wait, not retry early.
    await page.evaluate(()=>{
      blank=1;
      document.getElementById('backend').textContent='Fixture WebGPU';
      globalThis.__triaCaptureFence=async()=>{
        await new Promise(r=>setTimeout(r,120));
        const gradient=ctx.createLinearGradient(0,0,420,280);
        gradient.addColorStop(0,'#d02312');gradient.addColorStop(.5,'#aabbee');gradient.addColorStop(1,'#153781');
        ctx.fillStyle=gradient;ctx.fillRect(0,0,420,280);
        return {kind:'mock-webgpu'};
      };
    });
    const fenced=await inspectStudioCanvas(page,canvas,join(output,'fenced.png'),0,'Fixture WebGPU');
    assert.equal(fenced.captureAttempts,1);
    assert.equal(fenced.gpuFence.kind,'mock-webgpu');
    assert(fenced.gpuFence.ms>=100);
    assert.equal(fenced.gpuFence.serial,fenced.renderSerial);
    assert.equal(fenced.rejectedCaptures.length,0);
    console.log('Delayed GPU fence: waited for rendered pixels before first capture',fenced.gpuFence);

    await page.evaluate(()=>{
      globalThis.__triaCaptureFence=async()=>{
        c.dataset.renderSerial=String(++serial);
        return {kind:'mock-webgpu'};
      };
    });
    await assert.rejects(awaitStudioGpuFence(page,'cpu',0,'Fixture WebGPU',fenced.renderSerial),
      /Studio frame changed during GPU fence/);
    await page.evaluate(()=>{
      globalThis.__triaCaptureFence=()=>new Promise(()=>{});
    });
    await assert.rejects(awaitStudioGpuFence(page,'cpu',0,'Fixture WebGPU',fenced.renderSerial,40),
      /evidence fence timed out/);
    await page.evaluate(()=>{
      delete globalThis.__triaCaptureFence;
      document.getElementById('backend').textContent='Fixture CPU';
    });
    console.log('GPU fence controls: changed serial and bounded timeout rejected');

    // A successful render marker can precede the compositor's new image:
    // accept no previously accepted scene, even when that image is nonblank.
    await page.evaluate(()=>{requestedScene=1;stale=1;});
    const distinct=await inspectStudioCanvas(page,canvas,join(output,'distinct.png'),1,'Fixture CPU',[recovered.sha256]);
    assert.equal(distinct.captureAttempts,2);
    assert.equal(distinct.rejectedCaptures[0].sha256,recovered.sha256);
    assert(distinct.rejectedCaptures[0].renderSerial>recovered.renderSerial);
    assert(distinct.renderSerial>distinct.rejectedCaptures[0].renderSerial);
    assert.match(distinct.rejectedCaptures[0].reason,/Identical canvas across distinct scenes/);
    assert.notEqual(distinct.sha256,recovered.sha256);
    assert(existsSync(join(output,'distinct-attempt1.png')));
    console.log('Transient nonblank stale capture: duplicate hash rejected, then distinct fresh frame');

    await page.evaluate(()=>{requestedScene=2;stale=3;});
    await assert.rejects(
      inspectStudioCanvas(page,canvas,join(output,'duplicate.png'),2,'Fixture CPU',[recovered.sha256,distinct.sha256]),
      /Identical canvas across distinct scenes/);
    assert(!existsSync(join(output,'duplicate.png')));
    for(let i=1;i<=3;i++)assert(existsSync(join(output,'duplicate-attempt'+i+'.png')));
    console.log('Persistent nonblank stale canvas: all three duplicate captures rejected');

    await canvas.evaluate(el=>{el.style.opacity='0';});
    await assert.rejects(inspectStudioCanvas(page,canvas,join(output,'invisible.png'),2,'Fixture CPU'),/Empty or localized canvas/);
    assert(!existsSync(join(output,'invisible.png')));
    for(let i=1;i<=3;i++)assert(existsSync(join(output,'invisible-attempt'+i+'.png')));
    console.log('Persistent invisible canvas: all three real captures rejected');
  }finally{
    await browser.close();
    rmSync(output,{recursive:true,force:true});
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
